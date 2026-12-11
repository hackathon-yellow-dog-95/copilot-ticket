"""The Ticket domain service: every Ticket rule lives here, and HTTP routes only call this."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Comment, EventKind, Priority, Role, Status, Ticket, TicketEvent, User


class TicketError(Exception):
    """Base for domain refusals; the API maps each subclass to an HTTP status."""


class TicketNotFound(TicketError):
    """The Ticket doesn't exist or isn't visible to the acting User."""


class InvalidRequester(TicketError):
    """The chosen Requester is unknown or Deactivated."""


class InvalidAssignee(TicketError):
    """The chosen Assignee is unknown, Deactivated or not an Agent."""


class TicketForbidden(TicketError):
    """The acting User can see the Ticket but may not make this change."""


class TicketClosed(TicketError):
    """Closed is terminal: the Ticket can't change Status or take Comments."""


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


def list_tickets(
    session: Session,
    actor: User,
    *,
    page: int,
    page_size: int,
    status: Status | None = None,
    priority: Priority | None = None,
    title_contains: str | None = None,
    assignee: Literal["me", "none"] | int | None = None,
) -> TicketPage:
    """Visible Tickets matching every given filter, most recently updated first.
    The Assignee filter is for Agents only and is ignored for anyone else."""
    query = _visible_to(actor)
    if status is not None:
        query = query.where(Ticket.status == status)
    if priority is not None:
        query = query.where(Ticket.priority == priority)
    if title_contains:
        query = query.where(Ticket.title.icontains(title_contains, autoescape=True))
    if actor.role == Role.AGENT and assignee is not None:
        if assignee == "none":
            query = query.where(Ticket.assignee_id.is_(None))
        else:
            query = query.where(Ticket.assignee_id == (actor.id if assignee == "me" else assignee))
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by(Ticket.updated_at.desc(), Ticket.number.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return TicketPage(items=list(items), total=total or 0)


def add_comment(session: Session, actor: User, number: int, *, body: str) -> Comment:
    """Any User who can see a non-Closed Ticket may comment; it bumps the Ticket's
    last-updated time. The Requester commenting on a Resolved Ticket Reopens it."""
    ticket = get_ticket(session, actor, number)
    _ensure_not_closed(ticket)
    comment = Comment(ticket_number=ticket.number, author=actor, body=body)
    session.add(comment)
    ticket.updated_at = func.now()
    if ticket.status == Status.RESOLVED and ticket.requester_id == actor.id:
        _set_status(session, ticket, actor, Status.OPEN)
    session.commit()
    session.refresh(comment)
    return comment


def _record(
    session: Session,
    ticket: Ticket,
    actor: User,
    kind: EventKind,
    old: str | None,
    new: str | None,
) -> None:
    """Write a Ticket Event in the caller's transaction; `actor` caused the change."""
    session.add(
        TicketEvent(
            ticket_number=ticket.number, actor=actor, kind=kind, old_value=old, new_value=new
        )
    )
    ticket.updated_at = func.now()


def _user_value(user: User | None) -> str | None:
    return None if user is None else str(user.id)


def _set_assignee(session: Session, ticket: Ticket, actor: User, assignee: User | None) -> None:
    if _user_value(ticket.assignee) == _user_value(assignee):
        return
    _record(
        session, ticket, actor, EventKind.ASSIGNEE,
        _user_value(ticket.assignee), _user_value(assignee),
    )
    ticket.assignee = assignee


def _set_status(session: Session, ticket: Ticket, actor: User, status: Status) -> None:
    """Change Status and keep the In Progress invariant: entering In Progress with no
    Assignee assigns the acting Agent."""
    if ticket.status == status:
        return
    _record(session, ticket, actor, EventKind.STATUS, ticket.status, status)
    ticket.status = status
    if status == Status.IN_PROGRESS and ticket.assignee is None:
        _set_assignee(session, ticket, actor, actor)


def _ensure_not_closed(ticket: Ticket) -> None:
    if ticket.status == Status.CLOSED:
        raise TicketClosed()


def _may_set_status(actor: User, ticket: Ticket, status: Status) -> bool:
    """Agents may set any Status; the Requester may Reopen or Close. Rights add up."""
    if actor.role == Role.AGENT:
        return True
    if ticket.requester_id != actor.id:
        return False
    reopening = ticket.status == Status.RESOLVED and status == Status.OPEN
    return reopening or status == Status.CLOSED


def change_status(session: Session, actor: User, number: int, *, status: Status) -> Ticket:
    ticket = get_ticket(session, actor, number)
    _ensure_not_closed(ticket)
    if not _may_set_status(actor, ticket, status):
        raise TicketForbidden()
    _set_status(session, ticket, actor, status)
    session.commit()
    session.refresh(ticket)
    return ticket


def unassign(session: Session, ticket: Ticket, actor: User) -> None:
    """Remove the Assignee, keeping the In Progress invariant: an In Progress Ticket
    drops back to Open. Records Ticket Events by `actor`; the caller commits."""
    _set_assignee(session, ticket, actor, None)
    if ticket.status == Status.IN_PROGRESS:
        _set_status(session, ticket, actor, Status.OPEN)


def assign_ticket(
    session: Session, actor: User, number: int, *, assignee_id: int | None
) -> Ticket:
    """Agents may assign a non-Closed Ticket to any active Agent, or unassign it."""
    ticket = get_ticket(session, actor, number)
    _ensure_not_closed(ticket)
    if actor.role != Role.AGENT:
        raise TicketForbidden()
    if assignee_id is None:
        unassign(session, ticket, actor)
    else:
        assignee = session.get(User, assignee_id)
        if assignee is None or assignee.deactivated or assignee.role != Role.AGENT:
            raise InvalidAssignee()
        _set_assignee(session, ticket, actor, assignee)
    session.commit()
    session.refresh(ticket)
    return ticket


def _ensure_may_edit_text(actor: User, ticket: Ticket) -> None:
    """Agents may edit title and description until Closed; the Requester only while Open."""
    if actor.role == Role.AGENT:
        return
    if ticket.requester_id != actor.id or ticket.status != Status.OPEN:
        raise TicketForbidden()


def edit_ticket(
    session: Session,
    actor: User,
    number: int,
    *,
    title: str | None = None,
    description: str | None = None,
    priority: Priority | None = None,
) -> Ticket:
    """Partial update. Fields left as None or equal to the current value aren't edits;
    every actual Priority change writes a Ticket Event."""
    ticket = get_ticket(session, actor, number)
    _ensure_not_closed(ticket)
    if title is not None and title != ticket.title:
        _ensure_may_edit_text(actor, ticket)
        ticket.title = title
    if description is not None and description != ticket.description:
        _ensure_may_edit_text(actor, ticket)
        ticket.description = description
    if priority is not None and priority != ticket.priority:
        if actor.role != Role.AGENT:
            raise TicketForbidden()
        _record(session, ticket, actor, EventKind.PRIORITY, ticket.priority, priority)
        ticket.priority = priority
    ticket.updated_at = func.now()
    session.commit()
    session.refresh(ticket)
    return ticket


TimelineEntry = Comment | TicketEvent


def get_timeline(session: Session, actor: User, number: int) -> list[TimelineEntry]:
    """The Ticket's Comments and Ticket Events, oldest first.

    A Comment and the Ticket Event it triggers share created_at (same transaction), so
    Comments sort before Ticket Events at equal times.
    """
    ticket = get_ticket(session, actor, number)
    comments = session.scalars(select(Comment).where(Comment.ticket_number == ticket.number))
    events = session.scalars(select(TicketEvent).where(TicketEvent.ticket_number == ticket.number))
    return sorted(
        [*comments, *events],
        key=lambda e: (e.created_at, isinstance(e, TicketEvent), e.id),
    )
