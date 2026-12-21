"""Free placement of key event cards on the lane grid.

A card moved inside its lane changes its grid position and nothing else: the
level, and the record that the level came from AOP-Wiki, stay exactly as they
were. Only a drop in another lane is a placement, and that goes through
``/levels``, which keeps the grid position.

Offline: the AOP comes from the committed fixture snapshot.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.agent import aop_orchestrator as orch
from backend.api.aop_routes import make_aop_router
from backend.models.aop import LevelOrigin
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from backend.store.aop_db import AopStore

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def record(snapshot):
    return orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


@pytest.fixture()
def client(store, snapshot, record):
    AopStore(store).save(record)
    app = FastAPI()
    app.include_router(make_aop_router(lambda: store, lambda: snapshot, {}))
    return TestClient(app)


def test_key_events_have_no_position_until_moved(record):
    assert all(ke.grid_col is None and ke.grid_row is None for ke in record.key_events)


def test_a_move_inside_a_lane_is_not_a_level_placement(record):
    ke = record.key_events[1]
    before = (ke.level, ke.level_origin, ke.level_placed_by, ke.level_placed_at)
    orch.apply_layout(record, [{"ke_id": ke.id, "col": 3, "row": 2}], persist=False)
    assert (ke.grid_col, ke.grid_row) == (3, 2)
    assert (ke.level, ke.level_origin, ke.level_placed_by, ke.level_placed_at) == before
    assert ke.level_origin is not LevelOrigin.USER


def test_a_level_placement_keeps_the_grid_position(record):
    ke = record.key_events[1]
    orch.apply_layout(record, [{"ke_id": ke.id, "col": 1, "row": 4}], persist=False)
    orch.apply_level_placements(record, [{"ke_id": ke.id, "level": "Tissue"}],
                                placed_by="u1", persist=False)
    assert ke.level_origin is LevelOrigin.USER
    assert (ke.grid_col, ke.grid_row) == (1, 4)


def test_a_refused_layout_changes_nothing(record):
    first, second = record.key_events[0], record.key_events[1]
    with pytest.raises(ValueError):
        orch.apply_layout(record, [{"ke_id": first.id, "col": 2, "row": 2},
                                   {"ke_id": second.id, "col": -1, "row": 0}],
                          persist=False)
    assert first.grid_col is None
    with pytest.raises(LookupError):
        orch.apply_layout(record, [{"ke_id": "no-such-ke", "col": 0, "row": 0}],
                          persist=False)


def test_the_position_travels_in_the_model_dump(record):
    ke = record.key_events[0]
    orch.apply_layout(record, [{"ke_id": ke.id, "col": 5, "row": 1}], persist=False)
    dumped = record.model_dump(mode="json")["key_events"][0]
    assert (dumped["grid_col"], dumped["grid_row"]) == (5, 1)
    assert record.api_payload()["key_events"][0]["grid_col"] == 5


def test_the_layout_route_saves_and_returns_the_record(client, record, store):
    ke = record.key_events[0]
    r = client.put(f"/aop/{record.id}/layout",
                   json={"positions": [{"ke_id": ke.id, "col": 2, "row": 3}]})
    assert r.status_code == 200, r.text
    assert r.json()["key_events"][0]["grid_col"] == 2
    again = AopStore(store).get(record.id)
    assert (again.key_events[0].grid_col, again.key_events[0].grid_row) == (2, 3)
    assert again.key_events[0].level_origin is record.key_events[0].level_origin


def test_the_layout_route_refuses_bad_input(client, record):
    unknown = client.put(f"/aop/{record.id}/layout",
                         json={"positions": [{"ke_id": "nope", "col": 0, "row": 0}]})
    assert unknown.status_code == 404
    negative = client.put(f"/aop/{record.id}/layout",
                          json={"positions": [{"ke_id": record.key_events[0].id,
                                               "col": -2, "row": 0}]})
    assert negative.status_code == 422


def test_the_levels_route_does_not_clear_the_position(client, record):
    ke = record.key_events[1]
    client.put(f"/aop/{record.id}/layout",
               json={"positions": [{"ke_id": ke.id, "col": 4, "row": 1}]})
    r = client.put(f"/aop/{record.id}/levels",
                   json={"placements": [{"ke_id": ke.id, "level": "Tissue"}]})
    assert r.status_code == 200, r.text
    moved = next(k for k in r.json()["key_events"] if k["id"] == ke.id)
    assert moved["level_origin"] == "user" and moved["grid_col"] == 4
