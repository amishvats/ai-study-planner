from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession, Now
from app.models import User
from app.schemas.auth import UserRead
from app.services.streaks import refresh_streak
from app.schemas.availability import AvailabilityRead, AvailabilityUpdate

router = APIRouter(tags=["users"])


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUser, db: DbSession, now: Now) -> User:
    await refresh_streak(db, user, now)   # keeps the streak honest even if the student was away
    await db.commit()
    return user


@router.get("/me/availability", response_model=AvailabilityRead)
async def get_availability(user: CurrentUser) -> AvailabilityRead:
    return AvailabilityRead(availability=user.availability, college_hours=user.college_hours)


@router.put("/me/availability", response_model=AvailabilityRead)
async def set_availability(body: AvailabilityUpdate, db: DbSession, user: CurrentUser) -> AvailabilityRead:
    # mode="json" turns time objects into "18:00:00" strings so they fit in a JSON column.
    user.availability = [b.model_dump(mode="json") for b in body.availability]
    user.college_hours = [b.model_dump(mode="json") for b in body.college_hours]
    await db.commit()
    return AvailabilityRead(availability=user.availability, college_hours=user.college_hours)
