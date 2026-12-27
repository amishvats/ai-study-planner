from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import CurrentUser, DbSession
from app.models import Subject, Topic, Unit
from app.routers.subjects import get_owned_subject
from app.schemas.unit import TopicCreate, TopicRead, ReorderRequest, TopicUpdate, UnitCreate, UnitRead, UnitUpdate

router = APIRouter(tags=["units & topics"])


async def renumber_units(db: AsyncSession, subject_id: int) -> None:
    """Make unit numbers follow position again (1, 2, 3...) after one was deleted. Caller commits."""
    units = await db.scalars(select(Unit).where(Unit.subject_id == subject_id).order_by(Unit.order, Unit.id))
    for position, unit in enumerate(units, start=1):
        if unit.number != position:
            unit.number = position


async def get_owned_unit(db: DbSession, user: CurrentUser, unit_id: int) -> Unit:
    """A unit belongs to a subject, which belongs to a user: ownership is checked through the join."""
    unit = await db.scalar(
        select(Unit).join(Subject, Unit.subject_id == Subject.id)
        .where(Unit.id == unit_id, Subject.user_id == user.id)
        .options(selectinload(Unit.topics))
    )
    if unit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unit not found")
    return unit


async def get_owned_topic(db: DbSession, user: CurrentUser, topic_id: int) -> Topic:
    topic = await db.scalar(
        select(Topic).join(Unit, Topic.unit_id == Unit.id).join(Subject, Unit.subject_id == Subject.id)
        .where(Topic.id == topic_id, Subject.user_id == user.id)
    )
    if topic is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topic not found")
    return topic


@router.post("/subjects/{subject_id}/units", response_model=UnitRead, status_code=status.HTTP_201_CREATED)
async def create_unit(subject_id: int, body: UnitCreate, db: DbSession, user: CurrentUser) -> Unit:
    await get_owned_subject(db, user, subject_id)
    max_number, max_order = (
        await db.execute(select(func.coalesce(func.max(Unit.number), 0), func.coalesce(func.max(Unit.order), -1)).where(Unit.subject_id == subject_id))
    ).one()
    unit = Unit(
        subject_id=subject_id, title=body.title, number=body.number or max_number + 1, order=max_order + 1,
        topics=[Topic(order=i, **t.model_dump()) for i, t in enumerate(body.topics)],
    )
    db.add(unit)
    await db.commit()
    return unit


@router.get("/subjects/{subject_id}/units", response_model=list[UnitRead])
async def list_units(subject_id: int, db: DbSession, user: CurrentUser) -> list[Unit]:
    await get_owned_subject(db, user, subject_id)
    result = await db.scalars(
        select(Unit).where(Unit.subject_id == subject_id).order_by(Unit.order).options(selectinload(Unit.topics))
    )
    return list(result)


@router.put("/subjects/{subject_id}/units/order", response_model=list[UnitRead])
async def reorder_units(subject_id: int, body: ReorderRequest, db: DbSession, user: CurrentUser) -> list[Unit]:
    """Put the subject's units in a new order. `ids` must list every unit of the subject exactly once."""
    await get_owned_subject(db, user, subject_id)
    units = list(await db.scalars(select(Unit).where(Unit.subject_id == subject_id).options(selectinload(Unit.topics))))
    by_id = {u.id: u for u in units}
    if sorted(body.ids) != sorted(by_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The list must contain every unit of this subject exactly once.")
    for position, unit_id in enumerate(body.ids):
        by_id[unit_id].order = position
        by_id[unit_id].number = position + 1   # unit numbers follow position, same as after a delete
    await db.commit()
    return [by_id[i] for i in body.ids]


@router.patch("/units/{unit_id}", response_model=UnitRead)
async def update_unit(unit_id: int, body: UnitUpdate, db: DbSession, user: CurrentUser) -> Unit:
    unit = await get_owned_unit(db, user, unit_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(unit, field, value)
    await db.commit()
    return unit


@router.delete("/units/{unit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_unit(unit_id: int, db: DbSession, user: CurrentUser) -> Response:
    unit = await get_owned_unit(db, user, unit_id)
    subject_id = unit.subject_id
    await db.delete(unit)
    await db.flush()                      # the unit must be gone before we count what is left
    await renumber_units(db, subject_id)  # no gap where the deleted unit was
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/units/{unit_id}/topics", response_model=TopicRead, status_code=status.HTTP_201_CREATED)
async def create_topic(unit_id: int, body: TopicCreate, db: DbSession, user: CurrentUser) -> Topic:
    unit = await get_owned_unit(db, user, unit_id)
    topic = Topic(unit_id=unit.id, order=max((t.order for t in unit.topics), default=-1) + 1, **body.model_dump())
    db.add(topic)
    await db.commit()
    return topic


@router.put("/units/{unit_id}/topics/order", response_model=list[TopicRead])
async def reorder_topics(unit_id: int, body: ReorderRequest, db: DbSession, user: CurrentUser) -> list[Topic]:
    """Put a unit's topics in a new order. `ids` must list every topic of the unit exactly once."""
    unit = await get_owned_unit(db, user, unit_id)
    by_id = {t.id: t for t in unit.topics}
    if sorted(body.ids) != sorted(by_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The list must contain every topic of this unit exactly once.")
    for position, topic_id in enumerate(body.ids):
        by_id[topic_id].order = position
    await db.commit()
    return [by_id[i] for i in body.ids]


@router.patch("/topics/{topic_id}", response_model=TopicRead)
async def update_topic(topic_id: int, body: TopicUpdate, db: DbSession, user: CurrentUser) -> Topic:
    topic = await get_owned_topic(db, user, topic_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(topic, field, value)
    topic.is_user_edited = True
    await db.commit()
    return topic


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(topic_id: int, db: DbSession, user: CurrentUser) -> Response:
    await db.delete(await get_owned_topic(db, user, topic_id))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
