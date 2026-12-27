from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import APP_TZ
from app.core.db import get_db
from app.core.security import decode_access_token
from app.models import User

# tokenUrl tells Swagger's "Authorize" button where to send the login form.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_now() -> datetime:
    """The current time in IST. A dependency so tests can replace it with a fixed clock."""
    return datetime.now(APP_TZ)


Now = Annotated[datetime, Depends(get_now)]


async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DbSession) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_id = decode_access_token(token)
    if user_id is None:
        raise unauthorized
    user = await db.get(User, user_id)
    if user is None:  # token was valid but the account no longer exists
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
