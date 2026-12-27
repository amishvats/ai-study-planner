from tests.conftest import make_user

GOOD = {
    "availability": [{"day": 0, "start": "18:00", "end": "22:00"}, {"day": 5, "start": "09:00", "end": "13:00"}],
    "college_hours": [{"day": 0, "start": "09:00", "end": "16:00"}],
}


async def test_availability_roundtrip(client):
    h = await make_user(client)
    r = await client.put("/me/availability", json=GOOD, headers=h)
    assert r.status_code == 200
    got = (await client.get("/me/availability", headers=h)).json()
    assert len(got["availability"]) == 2
    assert got["college_hours"][0]["start"] == "09:00:00"


async def test_availability_rejects_end_before_start(client):
    h = await make_user(client)
    bad = {"availability": [{"day": 1, "start": "22:00", "end": "18:00"}]}
    assert (await client.put("/me/availability", json=bad, headers=h)).status_code == 422


async def test_availability_rejects_overlap_but_allows_touching(client):
    h = await make_user(client)
    overlap = {"availability": [{"day": 0, "start": "18:00", "end": "22:00"}, {"day": 0, "start": "20:00", "end": "23:00"}]}
    assert (await client.put("/me/availability", json=overlap, headers=h)).status_code == 422
    touching = {"availability": [{"day": 0, "start": "18:00", "end": "20:00"}, {"day": 0, "start": "20:00", "end": "22:00"}]}
    assert (await client.put("/me/availability", json=touching, headers=h)).status_code == 200


async def test_availability_rejects_invalid_day(client):
    h = await make_user(client)
    bad = {"availability": [{"day": 7, "start": "18:00", "end": "19:00"}]}
    assert (await client.put("/me/availability", json=bad, headers=h)).status_code == 422


async def test_availability_is_per_user(client):
    a = await make_user(client, "a@example.com", "A")
    b = await make_user(client, "b@example.com", "B")
    await client.put("/me/availability", json=GOOD, headers=a)
    assert (await client.get("/me/availability", headers=b)).json()["availability"] == []
