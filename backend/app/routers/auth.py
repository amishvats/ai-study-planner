from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.deps import CurrentUser, DbSession
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.auth import SignupRequest, Token, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest, db: DbSession) -> User:
    email = body.email.lower()
    existing = await db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    user = User(
        email=email,
        password_hash=hash_password(body.password),
        name=body.name,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:  # two signups raced past the check above; the DB unique index caught it
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    return user


@router.post("/login", response_model=Token)
async def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession) -> Token:
    # OAuth2 form fields are literally named "username"/"password"; we treat username as the email.
    user = await db.scalar(select(User).where(User.email == form.username.lower()))
    # Same error for "no such user" and "wrong password" so attackers can't probe which emails exist.
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id))


@router.post("/refresh", response_model=Token)
async def refresh(user: CurrentUser) -> Token:
    """Swap a still-valid token for a fresh one. The app calls this on every visit, which is what makes the
    15 days count from the last visit instead of from the login. An expired token can't be refreshed (401)."""
    return Token(access_token=create_access_token(user.id))
