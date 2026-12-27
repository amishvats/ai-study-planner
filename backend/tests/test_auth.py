from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings
from tests.conftest import make_user

SIGNUP = {"email": "a@example.com", "name": "A", "password": "supersecret1"}


async def test_signup_returns_user_without_password(client):
    r = await client.post("/auth/signup", json=SIGNUP)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "a@example.com"
    assert "password" not in body and "password_hash" not in body


async def test_signup_duplicate_email_is_rejected_case_insensitively(client):
    await client.post("/auth/signup", json=SIGNUP)
    r = await client.post("/auth/signup", json={**SIGNUP, "email": "A@Example.com"})
    assert r.status_code == 409


async def test_signup_rejects_short_password_and_bad_email(client):
    assert (await client.post("/auth/signup", json={**SIGNUP, "password": "short"})).status_code == 422
    assert (await client.post("/auth/signup", json={**SIGNUP, "email": "nope"})).status_code == 422


async def test_login_wrong_password_and_unknown_user_look_identical(client):
    await client.post("/auth/signup", json=SIGNUP)
    wrong = await client.post("/auth/login", data={"username": "a@example.com", "password": "wrongpass1"})
    unknown = await client.post("/auth/login", data={"username": "x@example.com", "password": "wrongpass1"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


async def test_me_with_valid_token(client):
    headers = await make_user(client)
    r = await client.get("/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["email"] == "a@example.com"


async def test_me_without_token_is_401(client):
    assert (await client.get("/me")).status_code == 401


async def test_me_with_garbage_token_is_401(client):
    r = await client.get("/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


async def test_me_with_expired_token_is_401(client):
    await make_user(client)
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)}, settings.secret_key, algorithm="HS256"
    )
    r = await client.get("/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401


async def test_me_with_token_signed_by_wrong_key_is_401(client):
    await make_user(client)
    forged = jwt.encode({"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, "a-different-secret-key-that-is-32-bytes-long", algorithm="HS256")
    r = await client.get("/me", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


async def test_valid_token_for_deleted_user_is_401(client):
    ghost = jwt.encode({"sub": "999", "exp": datetime.now(UTC) + timedelta(hours=1)}, settings.secret_key, algorithm="HS256")
    r = await client.get("/me", headers={"Authorization": f"Bearer {ghost}"})
    assert r.status_code == 401


def _lifetime(token: str) -> timedelta:
    exp = jwt.decode(token, settings.secret_key, algorithms=["HS256"])["exp"]
    return datetime.fromtimestamp(exp, UTC) - datetime.now(UTC)


async def test_login_lasts_fifteen_days(client):
    await make_user(client)
    r = await client.post("/auth/login", data={"username": "a@example.com", "password": "supersecret1"})
    assert timedelta(days=14, hours=23) < _lifetime(r.json()["access_token"]) <= timedelta(days=15)


async def test_refresh_gives_a_new_fifteen_day_token_that_works(client):
    await make_user(client)
    nearly_expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, settings.secret_key, algorithm="HS256"
    )
    r = await client.post("/auth/refresh", headers={"Authorization": f"Bearer {nearly_expired}"})
    assert r.status_code == 200
    fresh = r.json()["access_token"]
    assert timedelta(days=14, hours=23) < _lifetime(fresh) <= timedelta(days=15)    # the clock restarted
    assert (await client.get("/me", headers={"Authorization": f"Bearer {fresh}"})).status_code == 200


async def test_an_expired_token_cannot_be_refreshed(client):
    await make_user(client)
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)}, settings.secret_key, algorithm="HS256"
    )
    assert (await client.post("/auth/refresh", headers={"Authorization": f"Bearer {expired}"})).status_code == 401
    assert (await client.post("/auth/refresh")).status_code == 401
