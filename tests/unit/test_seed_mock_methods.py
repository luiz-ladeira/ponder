"""The mock-methods seed: applies to a fresh store, shows in the API, and removes cleanly."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.api.catalogue_routes import make_catalogue_router
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "seed_mock_methods.py"
_spec = importlib.util.spec_from_file_location("seed_mock_methods", _SCRIPT)
mock = importlib.util.module_from_spec(_spec)
sys.modules["seed_mock_methods"] = mock
_spec.loader.exec_module(mock)


class _Admin:
    user_id = "admin"
    is_admin = True


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "assessments.duckdb"))
    ensure_methods_tables(s.conn)
    yield s
    s.close()


def _client(store):
    app = FastAPI()

    @app.middleware("http")
    async def _who(request: Request, call_next):
        request.state.caller = _Admin()
        return await call_next(request)

    app.include_router(make_catalogue_router(lambda: store))
    return TestClient(app)


def test_apply_writes_three_levels_with_two_or_three_methods_each(store):
    mock.apply_mock(store.conn)
    body = _client(store).get("/catalogue/explore").json()
    by_ke: dict[str, list[dict]] = {}
    levels: dict[str, str] = {}
    for row in body["methods"]:
        assert "MOCK" in row["title"] and "MOCK DATA" in row["description"]
        for link in row["links"]:
            by_ke.setdefault(link["ke_id"], []).append(row)
            levels[link["ke_id"]] = link["ke_level"]
    assert sorted(by_ke) == ["9900001", "9900002", "9900003"]
    assert len(set(levels.values())) == 3
    assert all(2 <= len(rows) <= 3 for rows in by_ke.values())
    assert len(body["methods"]) == 8
    # variety: validated and research-grade, with and without a guideline, several link states
    assert {r["classification"] for r in body["methods"]} == {
        "validated by test guideline", "research-grade"}
    assert {r["authority"] for r in body["methods"]} >= {"ponder_curated", "ponder_proposed"}
    assert {l["status"] for r in body["methods"] for l in r["links"]} == {"proposed", "confirmed"}
    assert {l["polarity"] for r in body["methods"] for l in r["links"]} == {
        "supports", "null", "contradicts"}


def test_the_detail_view_opens_a_mock_method(store):
    mock.apply_mock(store.conn)
    client = _client(store)
    first = client.get("/catalogue/explore").json()["methods"][0]
    detail = client.get(f"/catalogue/methods/{first['public_id']}").json()
    assert detail["references"] and detail["test_systems"]
    assert detail["links"][0]["ke_title"].startswith("MOCK")
    # the performance facts are fields, not prose
    for r in client.get("/catalogue/explore").json()["methods"]:
        assert r["limit_of_detection"] and r["limit_of_quantification"]
        assert r["controls"] and r["validation_state"]
        assert "Limit of detection" not in r["description"]
    assert detail["method"]["limit_of_detection"]


def test_apply_twice_does_not_double_and_remove_leaves_nothing(store):
    mock.apply_mock(store.conn)
    again = mock.apply_mock(store.conn)
    assert again["catalogue_method"] == 8
    left = mock.remove_mock(store.conn)
    assert all(v == 0 for v in left.values()), left
    assert mock.remove_mock(store.conn) == left          # idempotent
    assert _client(store).get("/catalogue/explore").json()["methods"] == []


def test_remove_keeps_real_rows(store):
    from backend.catalogue.store import add_method, link_method_to_ke
    real = add_method(store.conn, {"title": "Real method", "quote": "q", "paragraph_id": "p",
                                   "source_pmcid": "PMC1"})
    link_method_to_ke(store.conn, real["id"], "1")
    mock.apply_mock(store.conn)
    mock.remove_mock(store.conn)
    assert store.conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0] == 1
    assert store.conn.execute("SELECT COUNT(*) FROM method_ke_link").fetchone()[0] == 1


def test_dry_run_writes_nothing(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "assessments.duckdb"))
    ensure_methods_tables(s.conn)
    s.close()
    assert mock.main(["apply", "--db-dir", str(tmp_path)]) == 0
    assert mock.main(["remove", "--db-dir", str(tmp_path)]) == 0
    s = CausalityStore(str(tmp_path / "assessments.duckdb"))
    assert s.conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0] == 0
    s.close()
