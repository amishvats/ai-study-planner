from tests.conftest import at, make_user, seed_student

NORMAL = {"mode": "normal", "study_until": "2027-01-10"}


async def sessions(client, h, frm="2027-01-04", to="2027-01-31"):
    return (await client.get(f"/schedule?from={frm}&to={to}", headers=h)).json()


async def test_generate_normal_saves_every_minute_of_every_topic(client):
    h, _ = await seed_student(client, topics=6, minutes=60)            # 360 min
    r = await client.post("/schedule/generate", json=NORMAL, headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["warnings"] == [] and body["unscheduled_topics"] == []
    assert sum(s["minutes"] for s in await sessions(client, h)) == 360
    assert body["days_needed"] == 2                                     # 240 min/day available


async def test_generate_twice_replaces_instead_of_duplicating(client):
    h, _ = await seed_student(client)
    first = (await client.post("/schedule/generate", json=NORMAL, headers=h)).json()
    second = (await client.post("/schedule/generate", json=NORMAL, headers=h)).json()
    assert sum(s["minutes"] for s in await sessions(client, h)) == 360
    assert second["plan_version"] == first["plan_version"] + 1


async def test_generate_without_topics_is_a_clear_400(client):
    h = await make_user(client)
    await client.put("/me/availability", json={"availability": [{"day": 0, "start": "18:00", "end": "22:00"}]}, headers=h)
    r = await client.post("/schedule/generate", json=NORMAL, headers=h)
    assert r.status_code == 400 and "topics" in r.json()["detail"].lower()


async def test_study_until_in_the_past_is_rejected(client):
    h, _ = await seed_student(client)
    r = await client.post("/schedule/generate", json={"mode": "normal", "study_until": "2027-01-03"}, headers=h)
    assert r.status_code == 422


async def test_overflow_is_reported_to_the_client(client):
    h, _ = await seed_student(client, topics=20, minutes=60)           # 1200 min
    r = await client.post("/schedule/generate", json={"mode": "normal", "study_until": "2027-01-05"}, headers=h)
    body = r.json()
    assert [w["code"] for w in body["warnings"]] == ["overflow"]
    assert body["warnings"][0]["minutes_short"] == 1200 - 480
    assert len(body["unscheduled_topics"]) == 12


async def test_todays_sessions_never_start_in_the_past(client, clock):
    h, _ = await seed_student(client)
    clock["now"] = at(4, hour=20)                                       # 8 PM: only 20:00-22:00 is left today
    await client.post("/schedule/generate", json=NORMAL, headers=h)
    today = [s for s in await sessions(client, h) if s["date"] == "2027-01-04"]
    assert today and min(s["start_time"] for s in today) >= "20:00:00"


async def test_schedule_and_today_endpoints(client):
    h, _ = await seed_student(client)
    await client.post("/schedule/generate", json=NORMAL, headers=h)
    t = (await client.get("/schedule/today", headers=h)).json()
    assert t["date"] == "2027-01-04" and t["total_today"] == len(t["sessions"]) > 0
    assert t["sessions"][0]["subject_name"] == "DS" and t["sessions"][0]["topic_title"].startswith("Topic")
    assert (await client.get("/schedule?from=2027-02-01&to=2027-02-07", headers=h)).json() == []


async def test_sessions_are_private_to_their_owner(client):
    a, _ = await seed_student(client, "a@example.com")
    b = await make_user(client, "b@example.com", "B")
    await client.post("/schedule/generate", json=NORMAL, headers=a)
    assert await sessions(client, b) == []
    sid = (await sessions(client, a))[0]["id"]
    assert (await client.patch(f"/sessions/{sid}", json={"status": "done"}, headers=b)).status_code == 404


async def test_rebalance_needs_an_existing_plan(client):
    h, _ = await seed_student(client)
    assert (await client.post("/schedule/rebalance", headers=h)).status_code == 409


async def test_missed_sessions_are_marked_and_replanned_by_rebalance(client, clock):
    h, _ = await seed_student(client, topics=2, minutes=60)             # 120 min, all planned for Mon 4 Jan
    await client.post("/schedule/generate", json=NORMAL, headers=h)

    clock["now"] = at(6)                                                # two days later, nothing was done
    today = (await client.get("/schedule/today", headers=h)).json()
    assert today["total_today"] == 0
    old = await sessions(client, h, "2027-01-04", "2027-01-04")
    assert {s["status"] for s in old} == {"missed"}

    r = await client.post("/schedule/rebalance", headers=h)             # same settings, no parameters
    assert r.status_code == 200 and r.json()["warnings"] == []
    new = await sessions(client, h, "2027-01-06", "2027-01-10")
    assert sum(s["minutes"] for s in new) == 120 and all(s["status"] == "planned" for s in new)


async def test_completed_work_is_kept_and_not_planned_again(client):
    h, _ = await seed_student(client, topics=6, minutes=60)
    await client.post("/schedule/generate", json=NORMAL, headers=h)
    first = (await sessions(client, h))[0]
    await client.patch(f"/sessions/{first['id']}", json={"status": "done"}, headers=h)

    await client.post("/schedule/generate", json=NORMAL, headers=h)    # re-plan
    all_sessions = await sessions(client, h)
    assert sum(s["minutes"] for s in all_sessions) == 360              # done + planned == what the topics need
    assert [s["status"] for s in all_sessions].count("done") == 1


async def test_crash_mode_picks_important_topics_only(client):
    h, sid = await seed_student(client, topics=4, minutes=60)
    topics = (await client.get(f"/subjects/{sid}/units", headers=h)).json()[0]["topics"]
    for t, score in zip(topics, [50, 30, 10, 10]):
        await client.patch(f"/topics/{t['id']}", json={"pyq_score": score}, headers=h)

    preview = (await client.get("/schedule/crash-preview?coverage_percent=70", headers=h)).json()
    assert [t["selected"] for t in preview["topics"]] == [True, True, False, False]
    assert preview["selected_minutes"] == 120 and preview["subjects_without_data"] == []

    plan = (await client.post("/schedule/generate", json={"mode": "crash", "coverage_percent": 70}, headers=h)).json()
    assert plan["days_needed"] == 1 and len(plan["unscheduled_topics"]) == 2
    assert {s["topic_id"] for s in await sessions(client, h)} == {topics[0]["id"], topics[1]["id"]}


async def test_crash_mode_without_pyq_data_is_flagged(client):
    h, sid = await seed_student(client, topics=2)
    preview = (await client.get("/schedule/crash-preview", headers=h)).json()
    assert preview["topics"] == [] and preview["subjects_without_data"] == [sid]
    plan = (await client.post("/schedule/generate", json={"mode": "crash"}, headers=h)).json()
    assert [w["code"] for w in plan["warnings"]] == ["no_priority_data"] and plan["sessions_created"] == 0


async def test_a_plan_that_schedules_nothing_does_not_wipe_the_existing_plan(client):
    h, _ = await seed_student(client, topics=2, minutes=60)               # no past-paper weights set
    await client.post("/schedule/generate", json=NORMAL, headers=h)
    before = await sessions(client, h)

    crash = (await client.post("/schedule/generate", json={"mode": "crash"}, headers=h)).json()
    assert crash["sessions_created"] == 0 and crash["warnings"]

    after = await sessions(client, h)
    assert [s["id"] for s in after] == [s["id"] for s in before]           # untouched
    assert (await client.post("/schedule/rebalance", headers=h)).json()["sessions_created"] > 0   # old settings kept too


async def _crash_student(client):
    h, sid = await seed_student(client, topics=6, minutes=120)
    topics = (await client.get(f"/subjects/{sid}/units", headers=h)).json()[0]["topics"]
    for t, score in zip(topics, [50, 30, 10, 5, 3, 2]):
        await client.patch(f"/topics/{t['id']}", json={"pyq_score": score}, headers=h)
    return h, [t["id"] for t in topics]


async def test_crash_two_hours_starts_now_and_fits_the_window(client, clock):
    clock["now"] = at(4, 15)                                   # Monday 15:00, student is normally free from 18:00
    h, ids = await _crash_student(client)
    preview = (await client.get("/schedule/crash-preview?limit_unit=hours&limit_amount=2", headers=h)).json()
    assert preview["available_minutes"] == 120 and preview["selected_minutes"] == 120
    assert [t["selected"] for t in preview["topics"]][:2] == [True, False]

    plan = (await client.post("/schedule/generate", json={"mode": "crash", "crash_limit_unit": "hours", "crash_limit_amount": 2}, headers=h)).json()
    assert plan["sessions_created"] >= 1 and plan["warnings"] == []
    rows = await sessions(client, h)
    assert {s["topic_id"] for s in rows} == {ids[0]} and sum(s["minutes"] for s in rows) == 120
    assert rows[0]["start_time"].startswith("15:00")


async def test_crash_two_days_stays_inside_two_days(client, clock):
    clock["now"] = at(4, 9)
    h, ids = await _crash_student(client)
    plan = (await client.post("/schedule/generate", json={"mode": "crash", "crash_limit_unit": "days", "crash_limit_amount": 2}, headers=h)).json()
    rows = await sessions(client, h)
    assert len({s["date"] for s in rows}) == 2 and sum(s["minutes"] for s in rows) == 480
    assert plan["days_needed"] == 2 and len(plan["unscheduled_topics"]) == 2


async def test_rebalance_remembers_the_time_limit(client, clock):
    clock["now"] = at(4, 9)
    h, _ = await _crash_student(client)
    await client.post("/schedule/generate", json={"mode": "crash", "crash_limit_unit": "days", "crash_limit_amount": 2}, headers=h)
    again = (await client.post("/schedule/rebalance", headers=h)).json()
    assert again["mode"] == "crash" and again["days_needed"] == 2


async def test_time_limit_validation(client):
    h, _ = await _crash_student(client)
    for body in (
        {"mode": "crash", "crash_limit_unit": "hours"},                                   # amount missing
        {"mode": "crash", "crash_limit_amount": 2},                                       # unit missing
        {"mode": "crash", "crash_limit_unit": "days", "crash_limit_amount": 31},          # too many days
        {"mode": "crash", "crash_limit_unit": "hours", "crash_limit_amount": 0},
        {"mode": "crash", "crash_limit_unit": "weeks", "crash_limit_amount": 2},
    ):
        assert (await client.post("/schedule/generate", json=body, headers=h)).status_code == 422, body
    assert (await client.get("/schedule/crash-preview?limit_unit=days", headers=h)).status_code == 422
