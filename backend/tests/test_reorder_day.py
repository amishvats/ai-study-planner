from app.services.reorder_day import merge_intervals, reflow
from tests.conftest import at, seed_student

H = 60


def test_merge_joins_touching_and_overlapping():
    assert merge_intervals([(1080, 1140), (1140, 1200), (1260, 1320)]) == [(1080, 1200), (1260, 1320)]
    assert merge_intervals([]) == []


def test_reflow_packs_back_to_back():
    assert reflow([30, 60, 60], [(1080, 1230)]) == [1080, 1110, 1170]


def test_reflow_jumps_the_gap_and_can_fail():
    free = [(1080, 1140), (1200, 1260)]           # 18:00-19:00 and 20:00-21:00
    assert reflow([60, 60], free) == [1080, 1200]
    assert reflow([30, 30, 60], free) == [1080, 1110, 1200]
    assert reflow([90, 30], free) is None          # a 90-minute session fits in neither window


async def plan_today(client, clock, topics=3):
    h, sid = await seed_student(client, topics=topics)
    clock["now"] = at(4, 8)
    await client.post("/schedule/generate", json={"mode": "normal", "study_until": "2027-01-04"}, headers=h)
    return h, (await client.get("/schedule/today", headers=h)).json()["sessions"]


async def test_reordering_today_swaps_titles_and_times_follow(client, clock):
    h, sessions = await plan_today(client, clock)
    assert len(sessions) >= 3
    ids = [s["id"] for s in sessions]
    titles = [s["topic_title"] for s in sessions]
    new_ids = [ids[-1], *ids[:-1]]                           # last one goes first
    r = await client.put("/schedule/today/order", json={"ids": new_ids}, headers=h)
    assert r.status_code == 200
    after = r.json()["sessions"]
    assert [s["topic_title"] for s in after] == [titles[-1], *titles[:-1]]
    starts = [s["start_time"] for s in after]
    assert starts == sorted(starts) and starts[0] == sessions[0]["start_time"]
    for a, b in zip(after, after[1:]):                       # no overlaps
        assert a["end_time"] <= b["start_time"]


async def test_done_sessions_keep_their_slot_and_cannot_be_moved(client, clock):
    h, sessions = await plan_today(client, clock)
    first = sessions[0]
    await client.patch(f"/sessions/{first['id']}", json={"status": "done"}, headers=h)
    rest = [s["id"] for s in sessions[1:]]
    assert (await client.put("/schedule/today/order", json={"ids": [first["id"], *rest]}, headers=h)).status_code == 422
    r = await client.put("/schedule/today/order", json={"ids": rest[::-1]}, headers=h)
    assert r.status_code == 200
    done = next(s for s in r.json()["sessions"] if s["id"] == first["id"])
    assert done["start_time"] == first["start_time"] and done["status"] == "done"
    others = [s for s in r.json()["sessions"] if s["id"] != first["id"]]
    assert all(s["start_time"] >= first["end_time"] for s in others)


async def test_reorder_today_needs_every_planned_session_and_a_login(client, clock):
    h, sessions = await plan_today(client, clock)
    ids = [s["id"] for s in sessions]
    for bad in (ids[:-1], ids + [ids[0]], ids[:-1] + [99999], []):
        assert (await client.put("/schedule/today/order", json={"ids": bad}, headers=h)).status_code == 422
    assert (await client.put("/schedule/today/order", json={"ids": ids})).status_code == 401


async def test_cannot_reorder_someone_elses_sessions(client, clock):
    h, sessions = await plan_today(client, clock)
    other, _ = await seed_student(client, "b@example.com", topics=1)
    assert (await client.put("/schedule/today/order", json={"ids": [s["id"] for s in sessions]}, headers=other)).status_code == 422
