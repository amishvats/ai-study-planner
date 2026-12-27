from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, time, timedelta

from app.services.scheduler.blocks import chop_slots, fill_block
from app.services.scheduler.slots import build_free_slots
from app.services.scheduler.types import (
    PlanResult, PlanWarning, Slot, SubjectInput, TimeBlock, TopicInput,
)

DEFAULT_WINDOW_DAYS = 28        # used when the student gives no "study until" date
REVISION_DAYS = 2               # held back before an exam when the exam sets the deadline
MIN_WINDOW_FOR_REVISION = 7
MAX_BLOCKS_PER_SUBJECT_PER_DAY = 3   # soft limit: preferred, but never leaves time unused


def _deadlines(subjects, today, study_until, default_days, warnings) -> dict[int, date]:
    last_day: dict[int, date] = {}
    for s in subjects:
        wanted = study_until.get(s.id) if isinstance(study_until, dict) else study_until
        deadline = wanted if wanted is not None else today + timedelta(days=default_days - 1)
        if s.exam_date is not None:
            day_before_exam = s.exam_date - timedelta(days=1)
            if deadline >= day_before_exam:                      # the exam is what limits us
                if wanted is not None and deadline > day_before_exam:
                    warnings.append(PlanWarning("capped_by_exam", f"{s.name or s.id}: study date moved to the day before the exam.", s.id))
                deadline = day_before_exam
                if (deadline - today).days + 1 >= MIN_WINDOW_FOR_REVISION:
                    deadline -= timedelta(days=REVISION_DAYS)    # keep the last days free for revision
        last_day[s.id] = deadline
    return last_day


def plan_normal(
    subjects: Sequence[SubjectInput],
    topics: Sequence[TopicInput],
    availability: Sequence[TimeBlock],
    college_hours: Sequence[TimeBlock],
    today: date,
    *,
    study_until: date | dict[int, date] | None = None,   # one date for all subjects, or {subject_id: date}
    now: time | None = None,
    busy: Iterable[Slot] = (),
    default_days: int = DEFAULT_WINDOW_DAYS,
) -> PlanResult:
    """Spread every topic over the free time before each subject's deadline.

    Free blocks are handed out in time order. For each block we pick the subject that has
    received the least time relative to its credits (weighted fair share), so over time each
    subject gets time proportional to its credits, and a finished subject's share flows to the rest.
    """
    result = PlanResult()
    by_id = {s.id: s for s in subjects}
    last_day = _deadlines(subjects, today, study_until, default_days, result.warnings)

    queues: dict[int, list[list]] = defaultdict(list)
    for t in sorted(topics, key=lambda t: t.order):
        if t.subject_id in by_id and t.minutes > 0:
            queues[t.subject_id].append([t, t.minutes])

    # Subjects whose deadline already passed can't be planned.
    for sid in list(queues):
        if last_day[sid] < today:
            result.warnings.append(PlanWarning("deadline_passed", f"{by_id[sid].name or sid}: the study deadline is already over.", sid))
            result.unscheduled_topic_ids += [t.id for t, _ in queues.pop(sid)]
            result.finish_dates[sid] = None
    if not queues:
        return result

    horizon_end = max(last_day[sid] for sid in queues)
    slots = build_free_slots(availability, college_hours, today, horizon_end, now=now, busy=busy)
    if not slots:
        result.warnings.append(PlanWarning("no_free_time", "No free study time found. Check your availability and college hours."))
        result.unscheduled_topic_ids += [t.id for q in queues.values() for t, _ in q]
        return result

    served: dict[int, int] = defaultdict(int)
    per_day: dict[tuple[date, int], int] = defaultdict(int)
    for block in chop_slots(slots):
        candidates = [sid for sid in queues if queues[sid] and block.date <= last_day[sid]]
        if not candidates:
            continue
        sid = min(candidates, key=lambda s: (
            per_day[(block.date, s)] >= MAX_BLOCKS_PER_SUBJECT_PER_DAY,   # prefer subjects under today's cap
            served[s] / by_id[s].credits,                                 # then whoever is furthest behind
            last_day[s],                                                  # then the nearest deadline
            s,
        ))
        sessions = fill_block(block, queues[sid])
        result.sessions += sessions
        served[sid] += sum(x.minutes for x in sessions)
        per_day[(block.date, sid)] += 1

    for sid in sorted({t.subject_id for t in topics if t.subject_id in by_id and t.minutes > 0} - set(result.finish_dates)):
        left = queues.get(sid, [])
        if not left:
            result.finish_dates[sid] = max(x.date for x in result.sessions if x.subject_id == sid)
            continue
        short = sum(m for _, m in left)
        result.finish_dates[sid] = None
        result.unscheduled_topic_ids += [t.id for t, _ in left]
        name = by_id[sid].name or sid
        result.warnings.append(PlanWarning(
            "overflow",
            f"{name}: {short / 60:.1f}h of study doesn't fit before {last_day[sid]}. "
            "Move the date later, add study hours, or drop some topics.",
            sid, short,
        ))
    return result
