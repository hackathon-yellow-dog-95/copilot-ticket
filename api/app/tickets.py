from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app import ticket_service
from app.auth import CurrentUser, DbSession
from app.models import Comment, EventKind, Priority, Status, Ticket, TicketEvent, User

router = APIRouter(prefix="/tickets", tags=["tickets"])


class TicketCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    priority: Priority = Priority.MEDIUM
    requester_id: int | None = None


class UserRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    display_name: str


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    title: str
    description: str
    status: Status
    priority: Priority
    requester: UserRef
    assignee: UserRef | None
    created_at: datetime
    updated_at: datetime


class TicketPage(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    page_size: int


@router.get("", response_model=TicketPage)
def list_tickets(
    user: CurrentUser,
    session: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    status: Status | None = None,
    priority: Priority | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    assignee: Annotated[str | None, Query(pattern=r"^(me|none|[0-9]{1,9})$")] = None,
) -> TicketPage:
    result = ticket_service.list_tickets(
        session, user, page=page, page_size=page_size,
        status=status, priority=priority, title_contains=q,
        assignee=assignee if assignee in (None, "me", "none") else int(assignee),
    )
    return TicketPage(
        items=[TicketOut.model_validate(t) for t in result.items],
        total=result.total,
        page=page,
        page_size=page_size,
    )


@router.post("", status_code=201, response_model=TicketOut)
def raise_ticket(body: TicketCreate, user: CurrentUser, session: DbSession) -> Ticket:
    return ticket_service.raise_ticket(
        session, user, title=body.title, description=body.description, priority=body.priority,
        requester_id=body.requester_id,
    )


@router.get("/{number}", response_model=TicketOut)
def get_ticket(number: int, user: CurrentUser, session: DbSession) -> Ticket:
    return ticket_service.get_ticket(session, user, number)


class TicketEdit(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ] | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] | None = None
    priority: Priority | None = None


@router.patch("/{number}", response_model=TicketOut)
def edit_ticket(number: int, body: TicketEdit, user: CurrentUser, session: DbSession) -> Ticket:
    return ticket_service.edit_ticket(
        session, user, number,
        title=body.title, description=body.description, priority=body.priority,
    )


class StatusChange(BaseModel):
    status: Status


@router.post("/{number}/status", response_model=TicketOut)
def change_status(
    number: int, body: StatusChange, user: CurrentUser, session: DbSession
) -> Ticket:
    return ticket_service.change_status(session, user, number, status=body.status)


class AssigneeChange(BaseModel):
    assignee_id: int | None


@router.post("/{number}/assignee", response_model=TicketOut)
def assign_ticket(
    number: int, body: AssigneeChange, user: CurrentUser, session: DbSession
) -> Ticket:
    return ticket_service.assign_ticket(session, user, number, assignee_id=body.assignee_id)


class CommentCreate(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]


class CommentOut(BaseModel):
    """A Timeline entry for a Comment; `type` tells it apart from Ticket Events."""

    model_config = ConfigDict(from_attributes=True)

    type: Literal["comment"] = "comment"
    id: int
    author: UserRef
    body: str
    created_at: datetime


class TicketEventOut(BaseModel):
    """A Timeline entry for a Ticket Event. Values are Status/Priority values, or for
    Assignee events the User (None when unassigned)."""

    type: Literal["event"] = "event"
    id: int
    actor: UserRef
    kind: EventKind
    old_value: str | UserRef | None
    new_value: str | UserRef | None
    created_at: datetime

    @classmethod
    def from_event(cls, session: DbSession, event: TicketEvent) -> "TicketEventOut":
        def value(raw: str | None) -> str | UserRef | None:
            if raw is None or event.kind != EventKind.ASSIGNEE:
                return raw
            return UserRef.model_validate(session.get(User, int(raw)))

        return cls(
            id=event.id,
            actor=UserRef.model_validate(event.actor),
            kind=event.kind,
            old_value=value(event.old_value),
            new_value=value(event.new_value),
            created_at=event.created_at,
        )


TimelineEntryOut = Annotated[CommentOut | TicketEventOut, Field(discriminator="type")]


@router.post("/{number}/comments", status_code=201, response_model=CommentOut)
def add_comment(
    number: int, body: CommentCreate, user: CurrentUser, session: DbSession
) -> Comment:
    return ticket_service.add_comment(session, user, number, body=body.body)


@router.get("/{number}/timeline", response_model=list[TimelineEntryOut])
def get_timeline(number: int, user: CurrentUser, session: DbSession) -> list[TimelineEntryOut]:
    return [
        CommentOut.model_validate(e)
        if isinstance(e, Comment)
        else TicketEventOut.from_event(session, e)
        for e in ticket_service.get_timeline(session, user, number)
    ]


_ERROR_RESPONSES: dict[type[ticket_service.TicketError], tuple[int, str]] = {
    ticket_service.TicketNotFound: (404, "Ticket not found"),
    ticket_service.InvalidRequester: (422, "Requester must be an active User"),
    ticket_service.InvalidAssignee: (422, "Assignee must be an active Agent"),
    ticket_service.TicketForbidden: (403, "You may not make this change to the Ticket"),
    ticket_service.TicketClosed: (409, "The Ticket is Closed and can't be changed"),
    ticket_service.InvalidTransition: (409, "That Status change isn't valid from the current Status"),
}


def register_error_handlers(app: FastAPI) -> None:
    """Map domain refusals from the Ticket service to HTTP responses."""

    async def handle(_: Request, exc: Exception) -> JSONResponse:
        status_code, default_detail = _ERROR_RESPONSES[type(exc)]
        return JSONResponse({"detail": str(exc) or default_detail}, status_code=status_code)

    for error in _ERROR_RESPONSES:
        app.add_exception_handler(error, handle)
