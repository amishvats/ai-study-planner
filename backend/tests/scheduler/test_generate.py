from datetime import timedelta

from app.models.enums import Mode
from app.services.scheduler import generate_plan
from tests.scheduler.helpers import TODAY, every_day, subject, topic


def test_generate_plan_dispatches_on_mode():
    subjects = [subject(1)]
    topics = [topic(1, 1, 60, pyq=5), topic(2, 1, 60, pyq=0)]
    normal = generate_plan(Mode.normal, subjects, topics, every_day(), [], TODAY, study_until=TODAY + timedelta(days=3))
    crash = generate_plan(Mode.crash, subjects, topics, every_day(), [], TODAY, coverage_percent=100)
    assert {s.topic_id for s in normal.sessions} == {1, 2}
    assert {s.topic_id for s in crash.sessions} == {1}
