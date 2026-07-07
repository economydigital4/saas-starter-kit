"""Authentication endpoints: register, login, and current-user lookup."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.database import get_db
from app.core.security import create_access_token
from app.schemas.schemas import Token, UserOut, UserRegister, UserLogin
from app.services import organizations as org_service
from app.services import users as user_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=Token,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user (optionally bootstrapping their first org)",
)
def register(
    payload: UserRegister,
    db: Annotated[Session, Depends(get_db)],
) -> Token:
    if user_service.get_by_email(db, payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = user_service.create_user(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
    )

    # Convenience: bootstrap a first organization so a brand-new user lands in
    # a usable workspace instead of an empty account.
    org_name = payload.organization_name or f"{payload.full_name}'s Workspace"
    org_service.create_organization(db, name=org_name, owner=user)

    db.commit()
    return Token(access_token=create_access_token(user.id))


@router.post("/login", response_model=Token, summary="Exchange credentials for a JWT")
def login(
    payload: UserLogin,
    db: Annotated[Session, Depends(get_db)],
) -> Token:
    user = user_service.authenticate(
        db, email=payload.email, password=payload.password
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut, summary="Return the authenticated user")
def me(current_user: CurrentUser) -> UserOut:
    return current_user
