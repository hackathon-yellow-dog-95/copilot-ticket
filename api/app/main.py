from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import auth, tickets, users
from app.db import get_session


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    auth.seed_first_agent()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Helpdesk Ticketing API",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

api = APIRouter(prefix="/api")


@api.get("/health")
def health(session: Annotated[Session, Depends(get_session)]) -> dict[str, str]:
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ok", "database": "ok"}


api.include_router(auth.router)
api.include_router(tickets.router)
api.include_router(users.router)
app.include_router(api)
tickets.register_error_handlers(app)
users.register_error_handlers(app)
