from datetime import timedelta

from app.services.scheduler.normal import plan_normal
from tests.scheduler.helpers import TODAY, block, every_day, minutes_by, subject, topic


def run(subjects, topics, avail=None, college=None, **kw):
    return plan_normal(subjects, topics, avail if avail is not None else every_day(), college or [], TODAY, **kw)


def many_topics(subject_id, n, start_id, minutes=60):
    return [topic(start_id + i, subject_id, minutes) for i in range(n)]


def test_time_is_split_by_credits():
    subjects = [subject(1, credits=4), subject(2, credits=2)]
    topics = many_topics(1, 30, 100) + many_topics(2, 30, 200)
    r = run(subjects, topics, study_until=TODAY + timedelta(days=6))   # more work than time
    got = minutes_by(r.sessions, lambda s: s.subject_id)
    assert 1.8 <= got[1] / got[2] <= 2.2


def test_unused_share_is_given_to_the_other_subject():
    subjects = [subject(1, credits=4), subject(2, credits=1)]
    topics = many_topics(1, 1, 100) + many_topics(2, 10, 200)       # subject 1 needs only 1 hour
    r = run(subjects, topics, study_until=TODAY + timedelta(days=6))
    got = minutes_by(r.sessions, lambda s: s.subject_id)
    assert got[1] == 60 and got[2] == 600 and not r.warnings


def test_sessions_never_overlap_college_hours_or_each_other():
    college = [block(d, "09:00", "17:00") for d in range(5)]
    avail = [block(d, "08:00", "22:00") for d in range(7)]
    topics = many_topics(1, 10, 100) + many_topics(2, 10, 200)
    r = run([subject(1), subject(2)], topics, avail=avail, college=college, study_until=TODAY + timedelta(days=6))
    assert r.sessions
    for s in r.sessions:
        for c in college:
            if c.day == s.date.weekday():
                assert s.end <= c.start or s.start >= c.end, f"{s} overlaps college hours {c}"
    by_day: dict = {}
    for s in sorted(r.sessions, key=lambda s: (s.date, s.start)):
        prev = by_day.get(s.date)
        assert prev is None or s.start >= prev, "sessions overlap"
        by_day[s.date] = s.end


def test_nothing_is_scheduled_after_the_deadline():
    until = TODAY + timedelta(days=3)
    r = run([subject(1)], many_topics(1, 40, 100), study_until=until)
    assert max(s.date for s in r.sessions) <= until


def test_default_window_is_four_weeks_when_no_date_given():
    r = run([subject(1)], many_topics(1, 200, 100))
    assert max(s.date for s in r.sessions) == TODAY + timedelta(days=27)


def test_exam_date_caps_the_deadline_and_reserves_revision_days():
    exam = TODAY + timedelta(days=14)
    r = run([subject(1, exam=exam)], many_topics(1, 200, 100))
    # last allowed study day = exam - 1; two revision days held back before that
    assert max(s.date for s in r.sessions) == exam - timedelta(days=3)


def test_explicit_earlier_deadline_beats_the_exam_and_keeps_all_days():
    exam = TODAY + timedelta(days=30)
    until = TODAY + timedelta(days=10)
    r = run([subject(1, exam=exam)], many_topics(1, 200, 100), study_until=until)
    assert max(s.date for s in r.sessions) == until      # no revision cut: student chose the date


def test_overflow_is_reported_with_minutes_and_unscheduled_topics():
    topics = many_topics(1, 20, 100)                       # 1200 min needed
    r = run([subject(1)], topics, study_until=TODAY + timedelta(days=1))   # 2 days * 240 = 480 min
    [w] = [w for w in r.warnings if w.code == "overflow"]
    assert w.subject_id == 1 and w.minutes_short == 1200 - 480
    assert len(r.unscheduled_topic_ids) == 20 - 8
    assert r.finish_dates[1] is None


def test_everything_fits_gives_no_warnings_and_a_finish_date():
    r = run([subject(1)], many_topics(1, 4, 100), study_until=TODAY + timedelta(days=6))
    assert r.warnings == [] and r.unscheduled_topic_ids == []
    assert r.finish_dates[1] == max(s.date for s in r.sessions)


def test_every_topic_gets_exactly_its_minutes_when_it_fits():
    topics = [topic(1, 1, 45), topic(2, 1, 90), topic(3, 1, 25)]
    r = run([subject(1)], topics, study_until=TODAY + timedelta(days=6))
    assert minutes_by(r.sessions, lambda s: s.topic_id) == {1: 45, 2: 90, 3: 25}


def test_topics_are_studied_in_syllabus_order():
    topics = [topic(3, 1, 60, order=3), topic(1, 1, 60, order=1), topic(2, 1, 60, order=2)]
    r = run([subject(1)], topics, study_until=TODAY + timedelta(days=6))
    first_seen = []
    for s in sorted(r.sessions, key=lambda s: (s.date, s.start)):
        if s.topic_id not in first_seen:
            first_seen.append(s.topic_id)
    assert first_seen == [1, 2, 3]


def test_both_subjects_appear_on_the_first_day():
    topics = many_topics(1, 10, 100) + many_topics(2, 10, 200)
    r = run([subject(1), subject(2)], topics, study_until=TODAY + timedelta(days=6))
    assert {s.subject_id for s in r.sessions if s.date == TODAY} == {1, 2}


def test_no_availability_reports_no_free_time():
    r = run([subject(1)], many_topics(1, 3, 100), avail=[])
    assert [w.code for w in r.warnings] == ["no_free_time"] and r.sessions == []


def test_deadline_in_the_past_is_reported():
    r = run([subject(1)], many_topics(1, 3, 100), study_until=TODAY - timedelta(days=1))
    assert "deadline_passed" in [w.code for w in r.warnings] and r.sessions == []


def test_deadline_today_uses_only_today():
    r = run([subject(1)], many_topics(1, 20, 100), study_until=TODAY)
    assert {s.date for s in r.sessions} == {TODAY}


def test_subject_with_no_topics_is_fine():
    r = run([subject(1), subject(2)], many_topics(1, 2, 100), study_until=TODAY + timedelta(days=3))
    assert {s.subject_id for s in r.sessions} == {1} and r.warnings == []
