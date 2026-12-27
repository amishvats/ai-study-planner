from datetime import date, timedelta

from tests.conftest import make_user

FUTURE = (date.today() + timedelta(days=60)).isoformat()


async def test_create_list_update_delete_subject(client):
    h = await make_user(client)
    r = await client.post("/subjects", json={"name": "DS", "credits": 4, "exam_date": FUTURE}, headers=h)
    assert r.status_code == 201
    sid = r.json()["id"]

    assert [s["name"] for s in (await client.get("/subjects", headers=h)).json()] == ["DS"]

    r = await client.patch(f"/subjects/{sid}", json={"credits": 2}, headers=h)
    assert r.json()["credits"] == 2 and r.json()["name"] == "DS"  # untouched field kept

    assert (await client.delete(f"/subjects/{sid}", headers=h)).status_code == 204
    assert (await client.get(f"/subjects/{sid}", headers=h)).status_code == 404


async def test_exam_date_is_optional_and_can_be_cleared(client):
    h = await make_user(client)
    sid = (await client.post("/subjects", json={"name": "DS"}, headers=h)).json()["id"]
    assert (await client.get(f"/subjects/{sid}", headers=h)).json()["exam_date"] is None
    await client.patch(f"/subjects/{sid}", json={"exam_date": FUTURE}, headers=h)
    r = await client.patch(f"/subjects/{sid}", json={"exam_date": None}, headers=h)
    assert r.json()["exam_date"] is None


async def test_credits_must_be_1_to_4(client):
    h = await make_user(client)
    for bad in (0, 5):
        r = await client.post("/subjects", json={"name": "X", "credits": bad}, headers=h)
        assert r.status_code == 422
    for ok in (1, 4):
        assert (await client.post("/subjects", json={"name": "X", "credits": ok}, headers=h)).status_code == 201


async def test_past_exam_date_rejected(client):
    h = await make_user(client)
    r = await client.post("/subjects", json={"name": "X", "exam_date": "2020-01-01"}, headers=h)
    assert r.status_code == 422


async def test_subjects_require_login(client):
    assert (await client.get("/subjects")).status_code == 401
    assert (await client.post("/subjects", json={"name": "X"})).status_code == 401


# --- the most important tests: one student must never touch another's data ---


async def test_user_cannot_see_or_change_another_users_subject(client):
    a = await make_user(client, "a@example.com", "A")
    b = await make_user(client, "b@example.com", "B")
    sid = (await client.post("/subjects", json={"name": "Secret"}, headers=a)).json()["id"]

    assert (await client.get("/subjects", headers=b)).json() == []
    assert (await client.get(f"/subjects/{sid}", headers=b)).status_code == 404
    assert (await client.patch(f"/subjects/{sid}", json={"name": "Hacked"}, headers=b)).status_code == 404
    assert (await client.delete(f"/subjects/{sid}", headers=b)).status_code == 404

    # ...and A's subject is untouched.
    assert (await client.get(f"/subjects/{sid}", headers=a)).json()["name"] == "Secret"


async def test_cannot_create_subject_for_another_user_via_body(client):
    a = await make_user(client, "a@example.com", "A")
    b = await make_user(client, "b@example.com", "B")
    # user_id in the body must be ignored: the owner always comes from the token.
    r = await client.post("/subjects", json={"name": "X", "user_id": 1}, headers=b)
    assert r.status_code == 201
    assert (await client.get("/subjects", headers=a)).json() == []
