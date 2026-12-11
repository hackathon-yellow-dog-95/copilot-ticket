"""The Ticket domain service: every Ticket rule lives here, and HTTP routes only call this."""

from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Comment, Priority, Role, Ticket, User


class TicketError(Exception):
    """Base for domain refusals; the API maps each subclass to an HTTP status."""


class TicketNotFound(TicketError):
    """The Ticket doesn't exist or isn't visible to the acting User."""


class InvalidRequester(TicketError):
    """The chosen Requester is unknown or Deactivated."""


def raise_ticket(
    session: Session,
    actor: User,
    *,
    title: str,
    description: str,
    priority: Priority = Priority.MEDIUM,
    requester_id: int | None = None,
) -> Ticket:
    """Agents may raise a Ticket for any active User; everyone else is always the Requester."""
    requester = actor
    if actor.role == Role.AGENT and requester_id is not None:
        requester = session.get(User, requester_id)
        if requester is None or requester.deactivated:
            raise InvalidRequester()
    ticket = Ticket(
        title=title, description=description, priority=priority, requester=requester
    )
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket


def _visible_to(actor: User) -> Select[tuple[Ticket]]:
    """Customers only ever see Tickets where they are the Requester; Agents see all."""
    query = select(Ticket)
    if actor.role != Role.AGENT:
        query = query.where(Ticket.requester_id == actor.id)
    return query


def get_ticket(session: Session, actor: User, number: int) -> Ticket:
    ticket = session.scalar(_visible_to(actor).where(Ticket.number == number))
    if ticket is None:
        raise TicketNotFound()
    return ticket


@dataclass(frozen=True)
class TicketPage:
    items: list[Ticket]
    total: int


def list_tickets(session: Session, actor: User, *, page: int, page_size: int) -> TicketPage:
    """Visible Tickets, most recently updated first."""
    query = _visible_to(actor)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by(Ticket.updated_at.desc(), Ticket.number.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return TicketPage(items=list(items), total=total or 0)


def add_comment(session: Session, actor: User, number: int, *, body: str) -> Comment:
    """Any User who can see the Ticket may comment; it bumps the Ticket's last-updated time."""
    ticket = get_ticket(session, actor, number)
    comment = Comment(ticket_number=ticket.number, author=actor, body=body)
    session.add(comment)
    ticket.updated_at = func.now()
    session.commit()
    session.refresh(comment)
    return comment


TimelineEntry = Comment


def get_timeline(session: Session, actor: User, number: int) -> list[TimelineEntry]:
    """The Ticket's Comments (and, later, Ticket Events), oldest first."""
    ticket = get_ticket(session, actor, number)
    comments = session.scalars(
        select(Comment)
        .where(Comment.ticket_number == ticket.number)
        .order_by(Comment.created_at, Comment.id)
    ).all()
    return list(comments)
