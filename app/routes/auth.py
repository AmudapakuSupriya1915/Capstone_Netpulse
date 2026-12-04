from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import JWT_ACCESS_TOKEN_MINUTES
from app.db.database import get_session
from app.db.models import UserRow
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Username already exists"}},
)
def register(
    request: RegisterRequest,
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> UserResponse:
    if session.scalar(select(UserRow.id).where(UserRow.username == request.username)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is already taken.",
        )

    user = UserRow(
        username=request.username,
        hashed_password=hash_password(request.password.get_secret_value()),
        role="viewer",
        is_active=True,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is already taken.",
        ) from error
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={401: {"description": "Invalid credentials"}},
)
def login(
    request: LoginRequest,
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> TokenResponse:
    user = session.scalar(select(UserRow).where(UserRow.username == request.username))
    valid_password = verify_password(
        request.password.get_secret_value(),
        user.hashed_password if user is not None else None,
    )
    if not valid_password or user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(
        access_token=create_access_token(user.username),
        expires_in=JWT_ACCESS_TOKEN_MINUTES * 60,
    )


@router.get("/me", response_model=UserResponse)
def me(user: Annotated[UserRow, Depends(get_current_user)]) -> UserResponse:
    created_at = user.created_at or datetime.now(UTC)
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    else:
        created_at = created_at.astimezone(UTC)
    return UserResponse(
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=created_at,
    )
