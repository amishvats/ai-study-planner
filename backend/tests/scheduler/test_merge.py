from datetime import date

from app.services.scheduler import PlannedSession, merge_adjacent
from tests.scheduler.helpers import t

D = date(2027, 1, 4)


def ps(start, end, topic=1, subject=1, day=D):
    return PlannedSession(day, t(start), t(end), subject, topic)


def test_touching_blocks_of_same_topic_are_merged():
    out = merge_adjacent([ps("18:00", "18:25"), ps("18:25", "19:00")])
    assert [(s.start, s.end) for s in out] == [(t("18:00"), t("19:00"))]


def test_merge_never_exceeds_the_block_cap():
    out = merge_adjacent([ps("18:00", "19:00"), ps("19:00", "19:30")])
    assert len(out) == 2


def test_different_topic_gap_or_day_are_not_merged():
    assert len(merge_adjacent([ps("18:00", "18:30", topic=1), ps("18:30", "19:00", topic=2)])) == 2
    assert len(merge_adjacent([ps("18:00", "18:30"), ps("18:40", "19:10")])) == 2
    assert len(merge_adjacent([ps("18:00", "18:30"), ps("18:30", "19:00", day=date(2027, 1, 5))])) == 2


def test_output_is_sorted_even_if_input_is_not():
    out = merge_adjacent([ps("19:00", "19:30", topic=2), ps("18:00", "18:30", topic=1)])
    assert [s.topic_id for s in out] == [1, 2]
