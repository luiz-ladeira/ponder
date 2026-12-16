"""
NM-07: the catalogue's read-only API and its one write surface.

The routes are driven over a real store with the seed loaded. No application
singleton is imported: the router is built by its factory over a test store,
which is what the factory exists for.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.catalogue_routes import make_catalogue_router
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import wiki_spans as ws
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables


# ── the Methods2AOP seed is a derived file, not source ────────────────────────
#
# ``docs/data/methods2aop/fields.tsv`` and ``examples.tsv`` are converted from
# the Methods2AOP supplementary workbook (doi:10.5281/zenodo.18400991, CC BY
# 4.0) by ``scripts/convert_methods2aop_seed.py``. The workbook is third-party
# and is not in this repository, and the 7F lane's report records the derived
# files by sha256 without quoting their contents, so the merge could not
# reconstruct them. The tests that seed skip rather than being removed: they
# run unchanged the moment the file is committed, and the reason names what is
# missing instead of leaving a silent gap. Every test in these modules that
# does NOT seed still runs.
_SEED_FILE = Path(__file__).resolve().parents[2] / "docs" / "data" / "methods2aop" / "fields.tsv"


def _require_seed() -> None:
    if not _SEED_FILE.exists():
        pytest.skip("docs/data/methods2aop/fields.tsv is derived from the "
                    "Methods2AOP workbook (doi:10.5281/zenodo.18400991) and "
                    "was not quoted in the 7F lane report; regenerate with "
                    "scripts/convert_methods2aop_seed.py")


class _Caller:
    def __init__(self, user_id="u-7", authenticated=True):
        self.id = user_id
        self.is_authenticated = authenticated


@pytest.fixture()
def client(tmp_path: Path):
    _require_seed()
    store = CausalityStore(str(tmp_path / "api.duckdb"))
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    app = FastAPI()
    app.include_router(make_catalogue_router(lambda: store, _Caller()))
    with TestClient(app) as test_client:
        test_client.store = store
        yield test_client
    store.close()


def test_the_field_list_is_served_with_its_licence(client):
    body = client.get("/catalogue/fields").json()
    assert len(body["fields"]) == 57
    assert body["licence"] == "CC-BY-4.0"
    assert body["source"] == "10.5281/zenodo.18400991"
    assert any(f["tier"] == "required" for f in body["fields"])


def test_methods_are_listed_with_their_effective_authority(client):
    body = client.get("/catalogue/methods").json()
    assert len(body["methods"]) == 4
    assert {m["authority"] for m in body["methods"]} == {"ponder_curated"}


def test_one_method_carries_what_a_curator_needs(client):
    listed = client.get("/catalogue/methods").json()["methods"]
    hclat = [m for m in listed if "hCLAT" in m["title"]][0]
    body = client.get(f"/catalogue/methods/{hclat['id']}").json()
    assert body["method"]["study_type"] == "in vitro"
    assert body["key_events"] == ["398"]
    assert body["missing_required"] == []
    assert body["test_systems"][0]["cell_line_label"].startswith("THP-1")
    assert [p["activity"] for p in body["provenance"]][-1] == "seed"


def test_methods_for_a_key_event_filter_on_polarity(client):
    body = client.get("/catalogue/key-events/398/methods").json()
    assert len(body["methods"]) == 1
    assert body["census"]["supports"] == 1
    empty = client.get("/catalogue/key-events/398/methods?polarity=contradicts").json()
    assert empty["methods"] == []


def test_an_unknown_filter_value_is_a_400(client):
    response = client.get("/catalogue/key-events/398/methods?polarity=probably")
    assert response.status_code == 400
    assert "observation_polarity" in response.json()["detail"]


def test_a_model_proposal_is_in_the_queue_and_not_in_the_list(client):
    conn = client.store.conn
    ws.propose_structuring(
        conn, ke_id="398", measurement_text="Read out by flow cytometry at 24 h.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    listed = client.get("/catalogue/methods").json()["methods"]
    assert "A proposed readout" not in [m["title"] for m in listed]
    queue = client.get("/catalogue/proposals").json()["proposals"]
    assert [p["title"] for p in queue] == ["A proposed readout"]


def test_reading_a_proposal_directly_is_refused_at_the_default_floor(client):
    conn = client.store.conn
    row = ws.propose_structuring(
        conn, ke_id="398", measurement_text="Read out by flow cytometry at 24 h.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    assert client.get(f"/catalogue/methods/{row['id']}").status_code == 403
    allowed = client.get(
        f"/catalogue/methods/{row['id']}?authority_floor=ponder_llm_proposed")
    assert allowed.status_code == 200


def test_confirming_a_proposal_is_the_only_write_and_it_names_the_user(client):
    conn = client.store.conn
    row = ws.propose_structuring(
        conn, ke_id="398", measurement_text="Read out by flow cytometry at 24 h.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    body = client.post(f"/catalogue/proposals/{row['id']}/confirm?note=checked").json()
    assert body["method"]["effective_authority"] == "ponder_curated"
    assert body["method"]["curated_by"] == "u-7"
    assert client.get("/catalogue/proposals").json()["proposals"] == []


def test_an_unauthenticated_caller_cannot_confirm(tmp_path):
    _require_seed()
    store = CausalityStore(str(tmp_path / "api2.duckdb"))
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    row = ws.propose_structuring(
        store.conn, ke_id="398", measurement_text="Read out by flow cytometry.",
        proposal={"title": "A proposed readout", "quote": "flow cytometry"},
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    app = FastAPI()
    app.include_router(make_catalogue_router(lambda: store,
                                             _Caller("u-7", authenticated=False)))
    with TestClient(app) as anonymous:
        assert anonymous.post(
            f"/catalogue/proposals/{row['id']}/confirm").status_code == 401
    store.close()


def test_every_route_but_one_is_a_get():
    """Read-only first (NM-07), asserted on the router rather than on the app.

    FastAPI 0.162 includes a router lazily, as a ``_IncludedRouter`` placeholder
    in ``app.routes``, so the routes are not visible there until the app is
    built. The router object carries them from the moment it is made.
    """
    router = make_catalogue_router(lambda: None, _Caller())
    writes = [route for route in router.routes
              if getattr(route, "methods", None) and route.methods - {"GET", "HEAD"}]
    assert [route.path for route in writes] == [
        "/catalogue/proposals/{method_id}/confirm"]
    # Eight routes since NM-05 added the read-only /catalogue/seed-status. The
    # count is pinned deliberately: a new route on this router has to be a
    # conscious act, because the one thing this module must not grow quietly is
    # a second write surface.
    assert len(router.routes) == 8


def test_the_router_never_imports_the_verdict_path():
    import ast
    source = Path(
        __file__).resolve().parents[2] / "backend" / "api" / "catalogue_routes.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module}
    assert not any(name.startswith("backend.assessment") for name in imported)
