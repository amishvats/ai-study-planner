from datetime import date, time

from app.services.scheduler.types import SubjectInput, TimeBlock, TopicInput

# 2027-01-04 is a Monday, so weekday numbers line up with our "0 = Monday" convention.
TODAY = date(2027, 1, 4)


def t(hhmm: str) -> time:
    h, m = hhmm.split(":")
    return time(int(h), int(m))


def block(day: int, start: str, end: str) -> TimeBlock:
    return TimeBlock(day=day, start=t(start), end=t(end))


def every_day(start: str = "18:00", end: str = "22:00") -> list[TimeBlock]:
    return [block(d, start, end) for d in range(7)]


def subject(id: int, credits: int = 3, exam: date | None = None) -> SubjectInput:
    return SubjectInput(id=id, name=f"S{id}", credits=credits, exam_date=exam)


def topic(id: int, subject_id: int, minutes: int = 60, order: int | None = None,
          pyq: float = 0.0, difficulty: int = 2) -> TopicInput:
    return TopicInput(id=id, subject_id=subject_id, minutes=minutes, order=order if order is not None else id,
                      pyq_score=pyq, difficulty=difficulty, title=f"T{id}")


def minutes_by(sessions, key):
    out: dict = {}
    for s in sessions:
        out[key(s)] = out.get(key(s), 0) + s.minutes
    return out
