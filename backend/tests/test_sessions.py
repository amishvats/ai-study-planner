from tests.conftest import at, seed_student

PLAN = {"mode": "normal", "study_until": "2027-01-10"}


async def plan_and_list(client, h):
    await client.post("/schedule/generate", json=PLAN, headers=h)
    return (await client.get("/schedule?from=2027-01-04&to=2027-01-10", headers=h)).json()


async def streak(client, h):
    me = (await client.get("/me", headers=h)).json()
    return me["current_streak"], me["longest_streak"]


async def test_marking_done_starts_a_streak(client):
    h, _ = await seed_student(client)
    first = (await plan_and_list(client, h))[0]
    r = await client.patch(f"/sessions/{first['id']}", json={"status": "done"}, headers=h)
    assert r.json()["status"] == "done" and r.json()["completed_at"] is not None
    assert await streak(client, h) == (1, 1)


async def test_two_sessions_on_one_day_count_once(client):
    h, _ = await seed_student(client)
    day1 = [s for s in await plan_and_list(client, h) if s["date"] == "2027-01-04"]
    for s in day1[:2]:
        await client.patch(f"/sessions/{s['id']}", json={"status": "done"}, headers=h)
    assert await streak(client, h) == (1, 1)


async def test_undo_removes_the_streak_again(client):
    h, _ = await seed_student(client)
    first = (await plan_and_list(client, h))[0]
    await client.patch(f"/sessions/{first['id']}", json={"status": "done"}, headers=h)
    r = await client.patch(f"/sessions/{first['id']}", json={"status": "planned"}, headers=h)
    assert r.json()["completed_at"] is None
    assert await streak(client, h) == (0, 0)


async def test_streak_grows_across_days_then_resets_after_a_gap(client, clock):
    h, _ = await seed_student(client, topics=6, minutes=60)             # 360 min: Mon 240 + Tue 120
    sessions = await plan_and_list(client, h)
    mon = next(s for s in sessions if s["date"] == "2027-01-04")
    tue = next(s for s in sessions if s["date"] == "2027-01-05")

    await client.patch(f"/sessions/{mon['id']}", json={"status": "done"}, headers=h)
    clock["now"] = at(5)
    assert await streak(client, h) == (1, 1)                            # still alive on Tuesday morning
    await client.patch(f"/sessions/{tue['id']}", json={"status": "done"}, headers=h)
    assert await streak(client, h) == (2, 2)

    clock["now"] = at(8)                                                # skipped Wed and Thu
    assert await streak(client, h) == (0, 2)                            # current resets, longest remembered


async def test_a_late_completion_counts_for_the_day_it_was_done(client, clock):
    h, _ = await seed_student(client)
    mon = (await plan_and_list(client, h))[0]                           # planned for Monday...
    clock["now"] = at(6)                                                # ...finished on Wednesday
    await client.patch(f"/sessions/{mon['id']}", json={"status": "done"}, headers=h)
    assert await streak(client, h) == (1, 1)
    done = (await client.get("/schedule?from=2027-01-04&to=2027-01-04", headers=h)).json()
    assert [s["status"] for s in done if s["id"] == mon["id"]] == ["done"]


async def test_client_cannot_set_missed_and_status_must_be_valid(client):
    h, _ = await seed_student(client)
    first = (await plan_and_list(client, h))[0]
    assert (await client.patch(f"/sessions/{first['id']}", json={"status": "missed"}, headers=h)).status_code == 422
    assert (await client.patch(f"/sessions/{first['id']}", json={"status": "banana"}, headers=h)).status_code == 422
    assert (await client.patch("/sessions/9999", json={"status": "done"}, headers=h)).status_code == 404


async def test_skipping_does_not_build_a_streak(client):
    h, _ = await seed_student(client)
    first = (await plan_and_list(client, h))[0]
    await client.patch(f"/sessions/{first['id']}", json={"status": "skipped"}, headers=h)
    assert await streak(client, h) == (0, 0)
