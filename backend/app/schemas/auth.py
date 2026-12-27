from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SignupRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class UserRead(BaseModel):
    """What we return about a user. Note: no password_hash field, so it can never leak."""

    model_config = ConfigDict(from_attributes=True)  # allow building from an ORM object

    id: int
    email: EmailStr
    name: str
    current_streak: int
    longest_streak: int
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
