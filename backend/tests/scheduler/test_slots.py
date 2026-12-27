from datetime import date

from app.services.scheduler.blocks import chop_slots
from app.services.scheduler.slots import build_free_slots
from app.services.scheduler.types import Slot
from tests.scheduler.helpers import TODAY, block, t


def spans(slots):
    return [(s.date, s.start.strftime("%H:%M"), s.end.strftime("%H:%M")) for s in slots]


def test_college_hours_are_subtracted_from_availability():
    avail = [block(0, "09:00", "22:00")]
    college = [block(0, "09:00", "16:00")]
    slots = build_free_slots(avail, college, TODAY, TODAY)
    assert spans(slots) == [(TODAY, "16:00", "22:00")]


def test_college_hours_in_the_middle_split_the_slot():
    slots = build_free_slots([block(0, "08:00", "20:00")], [block(0, "12:00", "14:00")], TODAY, TODAY)
    assert spans(slots) == [(TODAY, "08:00", "12:00"), (TODAY, "14:00", "20:00")]


def test_weekday_mapping_monday_is_zero():
    # Only Tuesday (day 1) is available; TODAY is a Monday.
    slots = build_free_slots([block(1, "18:00", "20:00")], [], TODAY, date(2027, 1, 6))
    assert spans(slots) == [(date(2027, 1, 5), "18:00", "20:00")]


def test_busy_slots_are_removed():
    busy = [Slot(TODAY, t("19:00"), t("20:00"))]
    slots = build_free_slots([block(0, "18:00", "22:00")], [], TODAY, TODAY, busy=busy)
    assert spans(slots) == [(TODAY, "18:00", "19:00"), (TODAY, "20:00", "22:00")]


def test_now_trims_todays_slots_only():
    avail = [block(0, "18:00", "22:00"), block(1, "18:00", "22:00")]
    slots = build_free_slots(avail, [], TODAY, date(2027, 1, 5), now=t("19:30"))
    assert spans(slots) == [(TODAY, "19:30", "22:00"), (date(2027, 1, 5), "18:00", "22:00")]


def test_no_availability_means_no_slots():
    assert build_free_slots([], [], TODAY, date(2027, 1, 10)) == []


def test_chop_splits_long_slots_evenly_and_drops_tiny_ones():
    long_slot = Slot(TODAY, t("18:00"), t("19:10"))   # 70 min -> 35 + 35
    tiny = Slot(TODAY, t("21:00"), t("21:15"))        # 15 min -> dropped
    blocks = chop_slots([long_slot, tiny])
    assert [(b.end - b.start) for b in blocks] == [35, 35]


def test_chop_keeps_a_normal_hour_whole():
    blocks = chop_slots([Slot(TODAY, t("18:00"), t("19:00"))])
    assert [(b.end - b.start) for b in blocks] == [60]
