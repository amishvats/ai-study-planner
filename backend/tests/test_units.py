from tests.conftest import make_user, seed_student


async def test_create_unit_with_topics_and_list_in_order(client):
    h, sid = await seed_student(client, topics=3)
    await client.post(f"/subjects/{sid}/units", json={"title": "Unit 2", "topics": [{"title": "Graphs"}]}, headers=h)
    units = (await client.get(f"/subjects/{sid}/units", headers=h)).json()
    assert [u["number"] for u in units] == [1, 2]
    assert [t["title"] for t in units[0]["topics"]] == ["Topic 1", "Topic 2", "Topic 3"]
    assert units[1]["topics"][0]["estimated_minutes"] == 45          # default


async def test_add_edit_and_delete_topics(client):
    h, sid = await seed_student(client, topics=1)
    unit = (await client.get(f"/subjects/{sid}/units", headers=h)).json()[0]
    new = (await client.post(f"/units/{unit['id']}/topics", json={"title": "Extra"}, headers=h)).json()
    assert new["order"] == 1

    r = await client.patch(f"/topics/{new['id']}", json={"estimated_minutes": 90, "pyq_score": 12.5}, headers=h)
    assert r.json()["estimated_minutes"] == 90 and r.json()["pyq_score"] == 12.5

    assert (await client.delete(f"/topics/{new['id']}", headers=h)).status_code == 204
    assert len((await client.get(f"/subjects/{sid}/units", headers=h)).json()[0]["topics"]) == 1


async def test_topic_validation(client):
    h, sid = await seed_student(client, topics=1)
    unit_id = (await client.get(f"/subjects/{sid}/units", headers=h)).json()[0]["id"]
    for bad in ({"title": "x", "estimated_minutes": 5}, {"title": "x", "difficulty": 4}, {"title": ""}):
        assert (await client.post(f"/units/{unit_id}/topics", json=bad, headers=h)).status_code == 422


async def test_deleting_a_unit_removes_its_topics(client):
    h, sid = await seed_student(client, topics=3)
    unit_id = (await client.get(f"/subjects/{sid}/units", headers=h)).json()[0]["id"]
    assert (await client.delete(f"/units/{unit_id}", headers=h)).status_code == 204
    assert (await client.get(f"/subjects/{sid}/units", headers=h)).json() == []


async def test_other_users_cannot_touch_my_units_or_topics(client):
    a, sid = await seed_student(client, topics=2)
    b = await make_user(client, "b@example.com", "B")
    unit = (await client.get(f"/subjects/{sid}/units", headers=a)).json()[0]
    topic_id = unit["topics"][0]["id"]

    assert (await client.get(f"/subjects/{sid}/units", headers=b)).status_code == 404
    assert (await client.post(f"/subjects/{sid}/units", json={"title": "x"}, headers=b)).status_code == 404
    assert (await client.patch(f"/units/{unit['id']}", json={"title": "x"}, headers=b)).status_code == 404
    assert (await client.delete(f"/units/{unit['id']}", headers=b)).status_code == 404
    assert (await client.post(f"/units/{unit['id']}/topics", json={"title": "x"}, headers=b)).status_code == 404
    assert (await client.patch(f"/topics/{topic_id}", json={"title": "x"}, headers=b)).status_code == 404
    assert (await client.delete(f"/topics/{topic_id}", headers=b)).status_code == 404
    assert len((await client.get(f"/subjects/{sid}/units", headers=a)).json()[0]["topics"]) == 2


async def test_deleting_a_unit_renumbers_the_rest(client):
    h, sid = await seed_student(client, topics=1)                     # unit 1
    for title in ("Two", "Three", "Four"):
        await client.post(f"/subjects/{sid}/units", json={"title": title, "topics": []}, headers=h)

    async def numbers():
        return [(u["number"], u["title"]) for u in (await client.get(f"/subjects/{sid}/units", headers=h)).json()]

    assert await numbers() == [(1, "Unit 1"), (2, "Two"), (3, "Three"), (4, "Four")]
    units = (await client.get(f"/subjects/{sid}/units", headers=h)).json()

    await client.delete(f"/units/{units[1]['id']}", headers=h)        # delete "Two"
    assert await numbers() == [(1, "Unit 1"), (2, "Three"), (3, "Four")]

    await client.delete(f"/units/{units[0]['id']}", headers=h)        # delete the first
    assert await numbers() == [(1, "Three"), (2, "Four")]

    new = (await client.post(f"/subjects/{sid}/units", json={"title": "Five", "topics": []}, headers=h)).json()
    assert new["number"] == 3                                         # the next unit continues from the renumbered list
