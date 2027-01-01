"""Accounts: register, log in and log out.

A login is a cookie that page scripts cannot read. The database has only a hash of it, and only an
Argon2 hash of the password.
"""

import secrets
from datetime import timedelta
from hashlib import sha256
from typing import Annotated
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.exc import IntegrityError

from errors import ApiError
from storage import LoginSession, User, name_key, now

COOKIE = "halma_session"
SESSION_LENGTH = timedelta(days=90)
MIN_PASSWORD = 8

hasher = PasswordHasher()


class NewAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    password: str = Field(min_length=MIN_PASSWORD, max_length=200)


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    password: str = Field(max_length=200)


class SessionOut(BaseModel):
    name: str | None = Field(description="Your account; null for a guest")


def hash_token(token: str) -> str:
    """Only this is stored, so the database does not give access to a seat or an account."""
    return sha256(token.encode()).hexdigest()


# Shared checks


async def current_user(request: Request) -> User | None:
    token = request.cookies.get(COOKIE)
    return request.app.state.storage.user_of_session(hash_token(token)) if token else None


async def same_origin(request: Request) -> None:
    """Refuse changes that a page from elsewhere asks for: the browser adds the cookie to those too."""
    origin = request.headers.get("origin")
    if request.method != "GET" and origin is not None:
        if urlsplit(origin).netloc != request.headers.get("host"):
            raise ApiError(403, "wrong_origin", "Changes have to come from the pages of this server")


UserDep = Annotated[User | None, Depends(current_user)]


# Endpoints


router = APIRouter(prefix="/api")


@router.post("/accounts", status_code=201)
async def register(body: NewAccount, request: Request, response: Response) -> SessionOut:
    """Create an account and log in to it."""
    # Hashing is slow on purpose, so it must not hold up the games
    password_hash = await run_in_threadpool(hasher.hash, body.password)
    user = User(name=body.name, name_key=name_key(body.name), password_hash=password_hash)
    try:
        request.app.state.storage.add(user)
    except IntegrityError:
        raise ApiError(409, "name_taken", f"The name {body.name} is taken")
    start_session(user, request, response)
    return SessionOut(name=user.name)


@router.get("/session")
async def get_session(user: UserDep) -> SessionOut:
    """Who you are logged in as."""
    return SessionOut(name=user.name if user else None)


@router.post("/session", status_code=201)
async def log_in(body: Login, request: Request, response: Response) -> SessionOut:
    user = request.app.state.storage.find_user(body.name)
    try:
        if user is None:
            raise VerifyMismatchError
        await run_in_threadpool(hasher.verify, user.password_hash, body.password)
    except VerifyMismatchError:
        raise ApiError(401, "wrong_login", "The name or the password is wrong")
    start_session(user, request, response)
    return SessionOut(name=user.name)


@router.delete("/session", status_code=204)
async def log_out(request: Request, response: Response) -> None:
    if token := request.cookies.get(COOKIE):
        request.app.state.storage.end_session(hash_token(token))
    response.delete_cookie(COOKIE)


def start_session(user: User, request: Request, response: Response) -> None:
    token = secrets.token_urlsafe(32)
    request.app.state.storage.add(
        LoginSession(token_hash=hash_token(token), user_id=user.id, expires_at=now() + SESSION_LENGTH)
    )
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(SESSION_LENGTH.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
