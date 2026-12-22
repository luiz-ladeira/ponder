"""Backup history, retention, the erasure ledger inside the set, the KEK check
on restore, and the admin routes (backup, zip download, KEK download)."""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc
from backend.store import backup_log, erasure
from backend.store import backup_set as bs
from backend.store.db import CausalityStore


@pytest.fixture(autouse=True)
def _free_the_temp_dir(tmp_path):
    yield
    shutil.rmtree(tmp_path, ignore_errors=True)


@pytest.fixture(params=["split", "single"])
def store(request, tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "1" if request.param == "split" else "0")
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path / "live"))
    s = CausalityStore(str(tmp_path / "live" / "causality.duckdb"))
    yield s
    try:
        s.close()
    except Exception:
        pass


def _dest(store):
    return bs.backups_dir(store)


# ── the ledger is in the set and is merged on restore ────────────────────────

def test_ledger_is_in_the_set_and_restore_after_ledger_loss_replays_it(store, tmp_path):
    u = store.create_user(name="Gone Person", email="gone@example.test",
                          password="longenoughpassword")
    main = erasure._main_path(store)
    erasure._append_ledger(main, u["id"])          # erased, but the rows survive here
    res = bs.backup_set(store, str(tmp_path / "bk"))
    roles = {e["role"]: e for e in res.manifest["files"]}
    assert roles["erasures"]["name"] == os.path.basename(main) + ".erasures"
    assert res.manifest["kek_id"] == acc.kek_id()
    live = os.path.dirname(main)
    store.close()
    os.remove(main + ".erasures")                  # the volume (and its ledger) is lost
    out = bs.restore_set(res.directory, live, force=True, check=False)
    assert os.path.exists(main + ".erasures")
    assert any("ledger was merged" in n for n in out.notes)
    users = out.restored.get("users") or out.restored["assessments"]
    import duckdb
    con = duckdb.connect(users, read_only=True)
    try:
        name, deleted = con.execute(
            "SELECT name, deleted_at IS NOT NULL FROM users WHERE id=?", [u["id"]]).fetchone()
    finally:
        con.close()
    assert deleted and name == "a deleted user"


def test_restore_merges_with_a_ledger_already_at_the_target(store, tmp_path):
    main = erasure._main_path(store)
    erasure._append_ledger(main, "u-in-backup")
    res = bs.backup_set(store, str(tmp_path / "bk"))
    erasure._append_ledger(main, "u-after-backup")
    erasure._append_ledger(main, "u-in-backup")    # a duplicate line
    live = os.path.dirname(main)
    store.close()
    bs.restore_set(res.directory, live, force=True, check=False)
    ids = [json.loads(x)["user_id"] for x in open(main + ".erasures")]
    assert sorted(ids) == ["u-after-backup", "u-in-backup"]


# ── history, failure, retention ──────────────────────────────────────────────

def test_a_successful_backup_is_recorded_and_history_holds_no_names(store):
    admin = store.get_user_by_email("admin@ponder.test")
    out = backup_log.take_backup(store, admin["id"])
    assert out["ok"] and out["pruned"] == [] and out["size_bytes"] > 0
    raw = open(os.path.join(_dest(store), "history.jsonl"), encoding="utf-8").read()
    assert admin["id"] in raw
    assert admin["name"] not in raw and admin["email"] not in raw
    assert not os.path.exists(os.path.join(_dest(store), out["directory"], "history.jsonl"))
    ev = backup_log.read(_dest(store))
    assert [e["event"] for e in ev] == ["backup"]


def test_a_failed_backup_is_recorded_and_the_level_becomes_bad(store, monkeypatch):
    from backend import perf_report, platform_report
    admin = store.get_user_by_email("admin@ponder.test")
    backup_log.take_backup(store, admin["id"])
    monkeypatch.setattr(bs, "verify_backup",
                        lambda d: (_ for _ in ()).throw(bs.BackupError("hash mismatch")))
    with pytest.raises(bs.BackupError):
        backup_log.take_backup(store, admin["id"])
    # the bad directory was removed; the earlier good one is still there
    assert len(bs.list_backup_dirs(_dest(store))) == 1
    b = platform_report._backups(store, datetime.now(timezone.utc).timestamp())
    assert b["level"] == "bad"
    assert b["last_attempt"]["ok"] is False and "hash mismatch" in b["last_attempt"]["error"]
    assert b["last_attempt"]["actor"]["name"] == admin["name"]
    assert b["history"][0]["event"] == "backup_failed"
    assert b["retention_days"] == 90 and len(b["items"]) == 1
    # the platform status shows it as a critical item
    items, _ = perf_report.attention_items(
        sources=None, live=[], finished_by_kind={}, daily_usd={}, today="2026-01-01",
        last_24h={"failed": 0, "interrupted": 0, "done": 0}, latency={"ratio": None},
        metering={}, price_table={"stale": False}, now=datetime.now(timezone.utc),
        backup_failed_at=b["last_attempt"]["at"])
    assert [i["code"] for i in items if i["severity"] == "critical"] == ["backup_failed"]
    monkeypatch.undo()
    backup_log.take_backup(store, admin["id"])
    assert platform_report._backups(store, datetime.now(timezone.utc).timestamp())["level"] == "ok"


def _age(dest, name, days):
    p = os.path.join(dest, name, "manifest.json")
    m = json.load(open(p))
    m["created_at"] = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    json.dump(m, open(p, "w"))


def test_prune_removes_old_backups_but_keeps_the_newest_valid_one(store):
    dest = _dest(store)
    a = bs.backup_set(store, dest).directory
    b = bs.backup_set(store, dest).directory
    _age(dest, os.path.basename(a), 200)
    _age(dest, os.path.basename(b), 100)       # both older than 90 days
    assert backup_log.prune(dest, 90) == [os.path.basename(a)]
    assert os.path.isdir(b) and not os.path.exists(a)
    assert backup_log.prune(dest, 90) == []     # the only one left stays
    out = backup_log.take_backup(store, None)   # a fresh one prunes the 100-day-old
    assert out["pruned"] == [os.path.basename(b)]
    assert [e["event"] for e in backup_log.read(dest)] == ["prune", "backup", "prune"]


# ── the KEK on restore ───────────────────────────────────────────────────────

def test_restore_refuses_a_kek_that_is_not_the_backups(store, tmp_path):
    res = bs.backup_set(store, str(tmp_path / "bk"))
    live = os.path.dirname(erasure._main_path(store))
    store.close()
    wrong = tmp_path / "wrong.key"
    wrong.write_bytes(b"some other key")
    with pytest.raises(bs.BackupError) as exc:
        bs.restore_set(res.directory, str(tmp_path / "t"), kek_file=str(wrong))
    assert "not the key of the backup" in str(exc.value)
    assert not (tmp_path / "t").exists()           # nothing copied
    good = tmp_path / "good.key"
    good.write_bytes(acc.export_kek())
    out = bs.restore_set(res.directory, str(tmp_path / "t"), kek_file=str(good),
                         install_kek=str(tmp_path / "keys" / "kek"), check=False)
    assert out.kek_installed and open(out.kek_installed, "rb").read() == acc.export_kek()
    with pytest.raises(bs.BackupError) as exc:
        bs.restore_set(res.directory, str(tmp_path / "t2"), kek_file=str(good),
                       install_kek=os.path.join(live, "kek"))
    assert "inside PONDER_DATA_DIR" in str(exc.value)


# ── the routes ───────────────────────────────────────────────────────────────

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
            r = c.post("/auth/login", json={"email": "root@example.test",
                                            "password": "seededadminpassword"})
            assert r.status_code == 200, r.text
            yield {"c": c, "h": {"Authorization": f"Bearer {r.json()['token']}"},
                   "store": app_mod._store}


def _events(world):
    return backup_log.read(bs.backups_dir(world["store"]))


def test_backup_route_then_zip_download_verifies(world):
    c, h = world["c"], world["h"]
    r = c.post("/admin/backup", headers=h, json={})
    assert r.status_code == 200, r.text
    name = r.json()["directory"]
    z = c.post(f"/admin/backups/{name}/download", headers=h,
               json={"password": "seededadminpassword"})
    assert z.status_code == 200 and z.headers["content-type"] == "application/zip"
    assert name in z.headers["content-disposition"]
    zf = zipfile.ZipFile(io.BytesIO(z.content))
    assert zf.testzip() is None
    m = json.loads(zf.read(f"{name}/manifest.json"))
    for e in m["files"]:
        import hashlib
        assert hashlib.sha256(zf.read(f"{name}/{e['name']}")).hexdigest() == e["sha256"]
    ev = _events(world)
    assert [e["event"] for e in ev] == ["backup", "download"]
    assert ev[-1]["backup"] == name and ev[-1]["actor_id"]
    part = c.get("/admin/performance?part=maintenance", headers=h).json()
    item = part["backup"]["items"][0]
    assert item["download_count"] == 1 and item["last_downloaded_by"]["name"]


def test_download_needs_the_right_password_and_a_listed_name(world):
    c, h = world["c"], world["h"]
    name = c.post("/admin/backup", headers=h, json={}).json()["directory"]
    bad = c.post(f"/admin/backups/{name}/download", headers=h, json={"password": "nope"})
    assert bad.status_code == 403 and bad.json()["detail"]["code"] == "reauth_failed"
    none = c.post(f"/admin/backups/{name}/download", headers=h, json={})
    assert none.status_code == 403
    assert [e["event"] for e in _events(world)].count("reauth_failed") == 2
    ok = {"password": "seededadminpassword"}
    for evil in ("..", "..%2F..%2Fetc", "history.jsonl", "nope"):
        assert c.post(f"/admin/backups/{evil}/download", headers=h, json=ok).status_code == 404


def test_an_orcid_only_admin_cannot_reauthenticate_by_password(world):
    c, h, store = world["c"], world["h"], world["store"]
    store.conn.execute("UPDATE users SET password_hash=? WHERE email='root@example.test'",
                       [acc.NO_PASSWORD])
    r = c.post("/admin/kek/download", headers=h, json={"password": "anything"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "reauth_unavailable"


def test_kek_download_returns_the_key_file_and_is_recorded(world):
    c, h = world["c"], world["h"]
    r = c.post("/admin/kek/download", headers=h, json={"password": "seededadminpassword"})
    assert r.status_code == 200
    assert r.content == acc.export_kek() and r.headers["cache-control"] == "no-store"
    assert f"ponder-kek-{acc.kek_id()}.key" in r.headers["content-disposition"]
    assert [e["event"] for e in _events(world)] == ["kek_download"]
