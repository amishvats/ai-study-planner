from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal

from app.services.scheduler.blocks import chop_slots, fill_block
from app.services.scheduler.slots import build_free_slots
from app.services.scheduler.types import PlanResult, PlanWarning, Slot, SubjectInput, TimeBlock, TopicInput, to_min

MAX_CRASH_DAYS = 60     # safety cap on how far ahead a crash plan can run

LimitUnit = Literal["hours", "days"]
CrashLimit = tuple[LimitUnit, int]    # ("hours", 2) = "I have 2 hours left", ("days", 2) = "my exam is in 2 days"
ALL_DAY = [TimeBlock(d, time(0, 0), time(23, 59)) for d in range(7)]


@dataclass(frozen=True)
class RankedTopic:
    topic: TopicInput
    share: float              # this topic's share of its subject's past-paper marks (0..1)
    cumulative_share: float   # running total down the subject's ranking
    credits: int


def rank_crash_topics(subjects: Sequence[SubjectInput], topics: Sequence[TopicInput]) -> list[RankedTopic]:
    """Rank topics by how much of each subject's past marks they carry. Subjects with no PYQ data are left out."""
    credits = {s.id: s.credits for s in subjects}
    per_subject: dict[int, list[TopicInput]] = defaultdict(list)
    for t in topics:
        if t.subject_id in credits:
            per_subject[t.subject_id].append(t)

    ranked: list[RankedTopic] = []
    for sid, items in per_subject.items():
        total = sum(t.pyq_score for t in items)
        if total <= 0:
            continue
        running = 0.0
        for t in sorted(items, key=lambda t: (-t.pyq_score, t.difficulty, t.order)):   # ties: easier first
            running += t.pyq_score / total
            ranked.append(RankedTopic(t, t.pyq_score / total, min(running, 1.0), credits[sid]))
    # Global order: biggest share first; ties -> more credits, easier, stable ids.
    ranked.sort(key=lambda r: (-r.share, -r.credits, r.topic.difficulty, r.topic.subject_id, r.topic.order))
    return ranked


def select_crash_topics(
    ranked: Sequence[RankedTopic], coverage_percent: int = 70, time_budget_minutes: int | None = None
) -> list[RankedTopic]:
    """Pick the 'important' topics: by time budget if given, otherwise by coverage per subject."""
    if time_budget_minutes is not None:
        picked, used = [], 0
        for r in ranked:
            if r.share > 0 and used + r.topic.minutes <= time_budget_minutes:
                picked.append(r)
                used += r.topic.minutes
        return picked
    target = coverage_percent / 100
    # Include a topic while the subject hasn't reached the target BEFORE it: the topic that crosses the line is in.
    return [r for r in ranked if r.share > 0 and r.cumulative_share - r.share < target - 1e-9]


def crash_window(
    limit: CrashLimit,
    availability: Sequence[TimeBlock],
    college_hours: Sequence[TimeBlock],
    today: date,
    now: time | None,
    busy: Iterable[Slot] = (),
) -> tuple[list[Slot], int]:
    """The free slots a time limit gives you, and how many study minutes fit in them.

    * days:  today + the next days, inside the student's usual free hours (college hours stay blocked).
    * hours: "I have N hours left". Study starts right now and runs back to back, because someone with
             two hours before an exam can't wait for their usual evening slot.
    """
    unit, amount = limit
    if unit == "days":
        slots = build_free_slots(availability, college_hours, today, today + timedelta(days=amount - 1), now=now, busy=busy)
        return slots, sum(b.minutes for b in chop_slots(slots))

    start_min = -(-to_min(now or time(0, 0)) // 5) * 5          # round up to the next 5 minutes
    start = datetime.combine(today, time(0, 0)) + timedelta(minutes=start_min)
    end = start + timedelta(hours=amount)
    raw = build_free_slots(ALL_DAY, [], start.date(), end.date(), now=start.time(), busy=busy)
    slots = []
    for sl in raw:
        stop = min(to_min(sl.end), to_min(end.time())) if sl.date == end.date() else to_min(sl.end)
        if stop > to_min(sl.start):
            slots.append(Slot(sl.date, sl.start, time(stop // 60, stop % 60)))
    return slots, min(amount * 60, sum(b.minutes for b in chop_slots(slots)))


def plan_crash(
    subjects: Sequence[SubjectInput],
    topics: Sequence[TopicInput],
    availability: Sequence[TimeBlock],
    college_hours: Sequence[TimeBlock],
    today: date,
    *,
    coverage_percent: int = 70,
    time_budget_minutes: int | None = None,
    limit: CrashLimit | None = None,
    now: time | None = None,
    busy: Iterable[Slot] = (),
) -> PlanResult:
    """Study only the most important topics, most important first, starting today.

    Without `limit` the length is an output (coverage % or time budget decide what is "important").
    With `limit` the student's real time decides: we take the most important topics that fit into it.
    """
    result = PlanResult()
    names = {s.id: s.name or s.id for s in subjects}
    ranked = rank_crash_topics(subjects, topics)

    with_data = {r.topic.subject_id for r in ranked}
    for s in subjects:
        if s.id not in with_data and any(t.subject_id == s.id for t in topics):
            result.warnings.append(PlanWarning(
                "no_priority_data", f"{names[s.id]}: no past-paper data, so topics can't be ranked. Upload a PYQ for this subject.", s.id))

    if limit:
        slots, budget = crash_window(limit, availability, college_hours, today, now, busy)
        picked = select_crash_topics(ranked, time_budget_minutes=budget)
    else:
        picked = select_crash_topics(ranked, coverage_percent, time_budget_minutes)
        slots = build_free_slots(availability, college_hours, today, today + timedelta(days=MAX_CRASH_DAYS - 1), now=now, busy=busy)
    picked_ids = {r.topic.id for r in picked}
    result.unscheduled_topic_ids = [r.topic.id for r in ranked if r.topic.id not in picked_ids]

    if limit and not slots:
        result.warnings.append(PlanWarning("no_free_time", "No free study time in that window. Check your availability and college hours, or try more days."))
        return result
    if limit and ranked and not picked:
        shortest = min(r.topic.minutes for r in ranked)
        result.warnings.append(PlanWarning("too_short", f"That's less time than the shortest important topic needs ({shortest} min). Try a bit longer."))
        return result
    if picked and not slots:
        result.warnings.append(PlanWarning("no_free_time", "No free study time found. Check your availability and college hours."))
        result.unscheduled_topic_ids += sorted(picked_ids)
        return result

    queue = [[r.topic, r.topic.minutes] for r in picked if r.topic.minutes > 0]
    for block in chop_slots(slots):
        if not queue:
            break
        result.sessions += fill_block(block, queue)

    if queue:
        short = sum(m for _, m in queue)
        result.unscheduled_topic_ids += [t.id for t, _ in queue]
        where = f"in your {limit[1]} {limit[0] if limit[1] != 1 else limit[0][:-1]}" if limit else f"in the next {MAX_CRASH_DAYS} days"
        result.warnings.append(PlanWarning("overflow", f"About {short} min of important topics don't fit {where}.", None, short))
    return result
