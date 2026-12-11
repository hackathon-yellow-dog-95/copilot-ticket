"""User administration. Role and Deactivated changes go only through `change_role` and `set_deactivated`.

Deactivating or demoting an Agent unassigns all their non-Closed Tickets."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import AgentUser, DbSession, UserOut
from app.models import Role, Status, Ticket, User
from app.ticket_service import unassign

router = APIRouter(prefix="/users", tags=["users"])


class UserChange(BaseModel):
    role: Role | None = None
    deactivated: bool | None = None


def change_role(session: Session, actor: User, user: User, role: Role) -> None:
    """Promote or demote a User. An Agent can't demote themselves."""
    if user.id == actor.id and role != Role.AGENT:
        raise HTTPException(status_code=409, detail="You can't demote yourself")
    user.role = role
    if role != Role.AGENT:
        _unassign_all(session, actor, user)


def set_deactivated(session: Session, actor: User, user: User, deactivated: bool) -> None:
    """Deactivate or reactivate a User. An Agent can't deactivate themselves."""
    if user.id == actor.id and deactivated:
        raise HTTPException(status_code=409, detail="You can't deactivate yourself")
    user.deactivated = deactivated
    if deactivated:
        _unassign_all(session, actor, user)


def _unassign_all(session: Session, actor: User, user: User) -> None:
    """An Agent leaving active duty gives up all their non-Closed Tickets."""
    tickets = session.scalars(
        select(Ticket).where(Ticket.assignee_id == user.id, Ticket.status != Status.CLOSED)
    )
    for ticket in tickets:
        unassign(session, ticket, actor)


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
