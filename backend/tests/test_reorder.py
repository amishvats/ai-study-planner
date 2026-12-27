from tests.conftest import at, make_user, seed_student


async def units_of(client, h, sid):
    return (await client.get(f"/subjects/{sid}/units", headers=h)).json()


async def test_reorder_topics_persists_and_other_units_untouched(client):
    h, sid = await seed_student(client, topics=3)
    await client.post(f"/subjects/{sid}/units", json={"title": "U2", "topics": [{"title": "X"}, {"title": "Y"}]}, headers=h)
    u1, u2 = await units_of(client, h, sid)
    a, b, c = [t["id"] for t in u1["topics"]]
    r = await client.put(f"/units/{u1['id']}/topics/order", json={"ids": [c, a, b]}, headers=h)
    assert r.status_code == 200 and [t["title"] for t in r.json()] == ["Topic 3", "Topic 1", "Topic 2"]
    u1, u2 = await units_of(client, h, sid)
    assert [t["title"] for t in u1["topics"]] == ["Topic 3", "Topic 1", "Topic 2"]
    assert [t["title"] for t in u2["topics"]] == ["X", "Y"]


async def test_reorder_topics_needs_exactly_the_units_topics(client):
    h, sid = await seed_student(client, topics=3)
    unit = (await units_of(client, h, sid))[0]
    ids = [t["id"] for t in unit["topics"]]
    for bad in (ids[:2], ids + [ids[0]], ids[:2] + [99999]):
        assert (await client.put(f"/units/{unit['id']}/topics/order", json={"ids": bad}, headers=h)).status_code == 422
    assert (await client.put(f"/units/{unit['id']}/topics/order", json={"ids": []}, headers=h)).status_code == 422


async def test_reorder_units_renumbers(client):
    h, sid = await seed_student(client, topics=1)
    for name in ("U2", "U3"):
        await client.post(f"/subjects/{sid}/units", json={"title": name}, headers=h)
    u1, u2, u3 = await units_of(client, h, sid)
    r = await client.put(f"/subjects/{sid}/units/order", json={"ids": [u3["id"], u1["id"], u2["id"]]}, headers=h)
    assert r.status_code == 200
    now = await units_of(client, h, sid)
    assert [(u["title"], u["number"]) for u in now] == [("U3", 1), ("Unit 1", 2), ("U2", 3)]
    assert (await client.put(f"/subjects/{sid}/units/order", json={"ids": [u1["id"]]}, headers=h)).status_code == 422


async def test_reordering_belongs_to_the_owner(client):
    h, sid = await seed_student(client, topics=2)
    unit = (await units_of(client, h, sid))[0]
    ids = [t["id"] for t in unit["topics"]][::-1]
    other = await make_user(client, "b@example.com", "B")
    assert (await client.put(f"/units/{unit['id']}/topics/order", json={"ids": ids}, headers=other)).status_code == 404
    assert (await client.put(f"/subjects/{sid}/units/order", json={"ids": [unit["id"]]}, headers=other)).status_code == 404
    assert (await client.put(f"/units/{unit['id']}/topics/order", json={"ids": ids})).status_code == 401


async def test_new_order_drives_the_plan(client, clock):
    """Normal mode studies topics in unit/topic order, so moving a topic first moves it first in the plan."""
    h, sid = await seed_student(client, topics=3)
    unit = (await units_of(client, h, sid))[0]
    a, b, c = [t["id"] for t in unit["topics"]]
    await client.put(f"/units/{unit['id']}/topics/order", json={"ids": [c, a, b]}, headers=h)
    clock["now"] = at(4)
    await client.post("/schedule/generate", json={"mode": "normal", "study_until": "2027-01-10"}, headers=h)
    rows = (await client.get("/schedule?from=2027-01-04&to=2027-01-10", headers=h)).json()
    assert rows[0]["topic_title"] == "Topic 3"
