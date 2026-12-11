"""User administration. Role and Deactivated changes go only through `change_role` and `set_deactivated`.

Deactivating or demoting an Agent unassigns all their non-Closed Tickets."""

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ticket_service
from app.auth import AgentUser, DbSession, UserOut
from app.models import Role, User

router = APIRouter(prefix="/users", tags=["users"])


class UserAdminError(Exception):
    """Base for refusals of a User administration change; the API maps it to 409."""


class CannotDemoteSelf(UserAdminError):
    """An Agent can't demote themselves."""


class CannotDeactivateSelf(UserAdminError):
    """An Agent can't deactivate themselves."""


class UserChange(BaseModel):
    role: Role | None = None
    deactivated: bool | None = None


def change_role(session: Session, actor: User, user: User, role: Role) -> None:
    """Promote or demote a User. An Agent can't demote themselves."""
    if user.id == actor.id and role != Role.AGENT:
        raise CannotDemoteSelf()
    user.role = role
    if role != Role.AGENT:
        ticket_service.unassign_all(session, actor, user)


def set_deactivated(session: Session, actor: User, user: User, deactivated: bool) -> None:
    """Deactivate or reactivate a User. An Agent can't deactivate themselves."""
    if user.id == actor.id and deactivated:
        raise CannotDeactivateSelf()
    user.deactivated = deactivated
    if deactivated:
        ticket_service.unassign_all(session, actor, user)


@router.get("", response_model=list[UserOut])
def list_users(_: AgentUser, session: DbSession) -> list[User]:
    return list(session.scalars(select(User).order_by(User.id)))


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserChange, actor: AgentUser, session: DbSession) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if body.role is not None:
        change_role(session, actor, user, body.role)
    if body.deactivated is not None:
        set_deactivated(session, actor, user, body.deactivated)
    session.commit()
    return user


_ERROR_DETAILS: dict[type[UserAdminError], str] = {
    CannotDemoteSelf: "You can't demote yourself",
    CannotDeactivateSelf: "You can't deactivate yourself",
}


def register_error_handlers(app: FastAPI) -> None:
    """Map User administration refusals to HTTP responses."""

    async def handle(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": _ERROR_DETAILS[type(exc)]}, status_code=409)

    for error in _ERROR_DETAILS:
        app.add_exception_handler(error, handle)
