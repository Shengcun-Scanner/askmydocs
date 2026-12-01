"""Account registration and login endpoints."""

import asyncio

# Why FastAPI routers? They group API operations by resource while retaining
# dependency injection, validation, and OpenAPI documentation.
from fastapi import APIRouter, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import create_access_token, hash_password, verify_password
from app.deps import DbSession
from app.exceptions import AuthenticationError, DuplicateEmailError
from app.models import User
from app.schemas import TokenResponse, UserCreate, UserLogin, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, session: DbSession) -> User:
    """Create an account after checking email uniqueness and hashing its password."""
    existing = await session.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise DuplicateEmailError("An account with this email already exists")
    user = User(
        email=payload.email,
        password_hash=await asyncio.to_thread(hash_password, payload.password),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise DuplicateEmailError("An account with this email already exists") from exc
    await session.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, session: DbSession) -> TokenResponse:
    """Verify credentials and return a signed bearer token."""
    user = await session.scalar(select(User).where(User.email == payload.email))
    valid_password = False
    if user is not None:
        valid_password = await asyncio.to_thread(
            verify_password, payload.password, user.password_hash
        )
    if user is None or not valid_password:
        raise AuthenticationError("Invalid email or password")
    return TokenResponse(access_token=create_access_token(user.id))
