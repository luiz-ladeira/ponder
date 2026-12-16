"""NS-10: GET /admin/users/{id}, its ETag, and If-Match on PATCH."""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            r = c.post("/admin/users", headers=admin,
                       json={"name": "Una", "email": "una@example.test",
                             "password": "unapassword12", "role": "user"})
            assert r.status_code == 200, r.text
            yield {"c": c, "admin": admin, "uid": r.json()["id"]}


def _login(c, email, password):
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_get_returns_record_and_etag_without_secrets(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    r = c.get(f"/admin/users/{uid}", headers=admin)
    assert r.status_code == 200, r.text
    body = r.json()
    assert r.headers["etag"]
    assert body["email"] == "una@example.test"
    assert "has_saved_api_key" in body and "memberships" in body
    text = r.text.lower()
    for k in ("password_hash", "password_salt", "api_key_encrypted"):
        assert k not in text


def test_get_unknown_is_404_and_non_admin_is_refused(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    assert c.get("/admin/users/nope", headers=admin).status_code == 404
    user = _login(c, "una@example.test", "unapassword12")
    assert c.get(f"/admin/users/{uid}", headers=user).status_code in (401, 403)
    assert c.get(f"/admin/users/{uid}").status_code in (401, 403)


def test_patch_with_stale_if_match_is_409_and_writes_nothing(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    tag = c.get(f"/admin/users/{uid}", headers=admin).headers["etag"]
    ok = c.patch(f"/admin/users/{uid}", headers={**admin, "If-Match": tag},
                 json={"affiliation": "First"})
    assert ok.status_code == 200 and ok.headers["etag"] != tag
    stale = c.patch(f"/admin/users/{uid}", headers={**admin, "If-Match": tag},
                    json={"affiliation": "Second"})
    assert stale.status_code == 409
    assert "changed by someone else" in stale.json()["detail"]
    assert c.get(f"/admin/users/{uid}", headers=admin).json()["affiliation"] == "First"


def test_patch_without_if_match_still_works(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    r = c.patch(f"/admin/users/{uid}", headers=admin, json={"affiliation": "X"})
    assert r.status_code == 200
