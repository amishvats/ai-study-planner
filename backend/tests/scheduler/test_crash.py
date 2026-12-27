from datetime import timedelta

from app.services.scheduler.crash import plan_crash, rank_crash_topics, select_crash_topics
from tests.scheduler.helpers import TODAY, every_day, subject, topic

SUBJ = [subject(1)]
TOPICS = [topic(1, 1, 60, pyq=50), topic(2, 1, 60, pyq=30), topic(3, 1, 60, pyq=10), topic(4, 1, 60, pyq=10)]


def test_topics_are_ranked_by_pyq_score_with_running_coverage():
    ranked = rank_crash_topics(SUBJ, TOPICS)
    assert [r.topic.id for r in ranked][:2] == [1, 2]
    assert [round(r.cumulative_share, 2) for r in ranked] == [0.5, 0.8, 0.9, 1.0]


def test_ties_prefer_easier_topics():
    topics = [topic(1, 1, 60, pyq=10, difficulty=3), topic(2, 1, 60, pyq=10, difficulty=1)]
    assert [r.topic.id for r in rank_crash_topics(SUBJ, topics)] == [2, 1]


def test_coverage_cutoff_stops_after_reaching_the_target():
    picked = select_crash_topics(rank_crash_topics(SUBJ, TOPICS), coverage_percent=70)
    assert [r.topic.id for r in picked] == [1, 2]            # 50% then 80% >= 70%


def test_full_coverage_selects_everything_that_was_ever_asked():
    topics = TOPICS + [topic(5, 1, 60, pyq=0)]
    picked = select_crash_topics(rank_crash_topics(SUBJ, topics), coverage_percent=100)
    assert sorted(r.topic.id for r in picked) == [1, 2, 3, 4]     # topic 5 never asked -> never "important"


def test_time_budget_is_respected():
    picked = select_crash_topics(rank_crash_topics(SUBJ, TOPICS), time_budget_minutes=150)
    assert [r.topic.id for r in picked] == [1, 2]                  # 120 min; a third would be 180 > 150


def test_subject_without_pyq_data_is_skipped_with_a_warning():
    subjects = [subject(1), subject(2)]
    topics = TOPICS + [topic(10, 2, 60, pyq=0), topic(11, 2, 60, pyq=0)]
    r = plan_crash(subjects, topics, every_day(), [], TODAY)
    assert {s.subject_id for s in r.sessions} == {1}
    [w] = [w for w in r.warnings if w.code == "no_priority_data"]
    assert w.subject_id == 2


def test_plan_starts_today_with_the_most_important_topic():
    r = plan_crash(SUBJ, TOPICS, every_day(), [], TODAY, coverage_percent=100)
    first = sorted(r.sessions, key=lambda s: (s.date, s.start))[0]
    assert first.date == TODAY and first.topic_id == 1


def test_number_of_days_is_an_output():
    r = plan_crash(SUBJ, TOPICS, every_day(), [], TODAY, coverage_percent=100)   # 240 min -> one day at 240/day
    assert r.days_needed == 1
    big = [topic(i, 1, 60, pyq=10) for i in range(1, 21)]                          # 1200 min -> 5 days
    assert plan_crash(SUBJ, big, every_day(), [], TODAY, coverage_percent=100).days_needed == 5


def test_not_selected_topics_are_reported_as_uncovered():
    r = plan_crash(SUBJ, TOPICS, every_day(), [], TODAY, coverage_percent=70)
    assert sorted(r.unscheduled_topic_ids) == [3, 4]


def test_running_out_of_slots_reports_overflow():
    big = [topic(i, 1, 60, pyq=10) for i in range(1, 301)]     # 18000 min > 60 days * 240 min
    r = plan_crash(SUBJ, big, every_day(), [], TODAY, coverage_percent=100)
    assert "overflow" in [w.code for w in r.warnings]
    assert max(s.date for s in r.sessions) <= TODAY + timedelta(days=59)
