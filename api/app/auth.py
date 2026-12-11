from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine, get_session
from app.models import Role, User

router = APIRouter(prefix="/auth", tags=["auth"])
_hasher = PasswordHasher()

SESSION_COOKIE = "session"
SESSION_LIFETIME = timedelta(hours=8)
_JWT_ALGORITHM = "HS256"
_DUMMY_HASH = _hasher.hash("not-a-real-password")

DbSession = Annotated[Session, Depends(get_session)]


class RegisterRequest(BaseModel):
    email: EmailStr
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    password: str = Field(min_length=8, max_length=1024)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: Role
    deactivated: bool


def find_user_by_email(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(func.lower(User.email) == email.lower()))


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: RegisterRequest, session: DbSession) -> User:
    user = User(
        email=body.email.lower(),
        display_name=body.display_name,
        password_hash=_hasher.hash(body.password),
        role=Role.CUSTOMER,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from exc
    return user


def _issue_token(user: User) -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user.id), "iat": now, "exp": now + SESSION_LIFETIME}
    return jwt.encode(claims, get_settings().jwt_secret, algorithm=_JWT_ALGORITHM)


def _not_signed_in() -> HTTPException:
    return HTTPException(status_code=401, detail="Not signed in")


def get_current_user(
    session: DbSession,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    """Resolve the session cookie to a User, re-reading Role and Deactivated on every request."""
    if not token:
        raise _not_signed_in()
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[_JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise _not_signed_in() from exc
    user = session.get(User, user_id)
    if user is None or user.deactivated:
        raise _not_signed_in()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_agent(user: CurrentUser) -> User:
    if user.role != Role.AGENT:
        raise HTTPException(status_code=403, detail="Agents only")
    return user


AgentUser = Annotated[User, Depends(require_agent)]


@router.post("/login", response_model=UserOut)
def login(body: LoginRequest, response: Response, session: DbSession) -> User:
    user = find_user_by_email(session, body.email)
    if user is None:
        # Spend the same hashing time as a real check so timing doesn't reveal unknown emails.
        _password_matches(_DUMMY_HASH, body.password)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.deactivated or not _password_matches(user.password_hash, body.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    response.set_cookie(
        SESSION_COOKIE,
        _issue_token(user),
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        httponly=True,
        samesite="strict",
        secure=get_settings().cookie_secure,
    )
    return user


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="strict",
        secure=get_settings().cookie_secure,
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


def _password_matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def seed_first_agent() -> None:
    """Create the first Agent from settings unless a User with that email already exists."""
    settings = get_settings()
    with Session(get_engine()) as session:
        if find_user_by_email(session, settings.seed_agent_email) is not None:
            return
        session.add(
            User(
                email=settings.seed_agent_email.lower(),
                display_name=settings.seed_agent_display_name,
                password_hash=_hasher.hash(settings.seed_agent_password),
                role=Role.AGENT,
            )
        )
        try:
            session.commit()
        except IntegrityError:
            # Another API replica seeded it concurrently.
            session.rollback()
