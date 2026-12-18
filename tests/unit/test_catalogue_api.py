"""
NM-07: the catalogue's read-only API.

The routes are driven over a real store with the seed loaded. No application
singleton is imported: the router is built by its factory over a test store,
which is what the factory exists for.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.api.catalogue_routes import make_catalogue_router
from backend.catalogue import seed_methods2aop as seed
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
    """An administrator: the routes show a member only the key events of that member's projects."""
    def __init__(self, user_id="u-7", authenticated=True):
        self.id = self.user_id = user_id
        self.is_authenticated = authenticated
        self.is_admin = True


@pytest.fixture()
def client(tmp_path: Path):
    _require_seed()
    store = CausalityStore(str(tmp_path / "api.duckdb"))
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    owner = store.create_user(name="Owner", email="o@example.test", password="pw-12345678")
    project = store.create_project(name="Mine", owner_id=owner["id"])
    payload = json.dumps({"structure": {"title": "Cell activation",
                                        "biological_organization_level": "Cellular"}})
    store.conn.execute(
        "INSERT INTO ke_evaluations (id, ke_id, version, snapshot_ver, complete, payload, "
        "created_at) VALUES (?,?,?,?,?,?,?)",
        ["ke-398", "398", 1, "s", True, payload, datetime.now(timezone.utc)])
    store.conn.execute(
        "INSERT INTO project_items (project_id, item_kind, item_id, added_at, added_by) "
        "VALUES (?,?,?,?,?)", [project["id"], "ke_eval", "ke-398", datetime.now(timezone.utc), "x"])
    app = FastAPI()

    @app.middleware("http")
    async def _who(request: Request, call_next):
        request.state.caller = _Caller()
        return await call_next(request)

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
    # Only the seeded row linked to the assessed key event (398) is listed.
    assert len(body["methods"]) == 1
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


def test_only_the_named_routes_write():
    """Every route is a GET except the writes a person starts: propose, decide and the
    custom-method routes.

    FastAPI 0.162 includes a router lazily, as a ``_IncludedRouter`` placeholder
    in ``app.routes``, so the routes are not visible there until the app is
    built. The router object carries them from the moment it is made.
    """
    router = make_catalogue_router(lambda: None, _Caller())
    writes = sorted((sorted(route.methods - {"HEAD"})[0], route.path) for route in router.routes
                    if getattr(route, "methods", None) and route.methods - {"GET", "HEAD"})
    assert writes == [
        ("DELETE", "/catalogue/custom-methods/{method_id}"),
        ("PATCH", "/catalogue/custom-methods/{method_id}"),
        ("POST", "/catalogue/custom-methods"),
        ("POST", "/catalogue/custom-methods/{method_id}/visibility"),
        ("POST", "/catalogue/evaluations/{eval_id}/extract"),
        ("POST", "/catalogue/projects/{project_id}/methods/{method_id}/decision")]
    # Twenty routes. The count is pinned deliberately: a new route on this router
    # has to be a conscious act. The Methods tab added the explorer and the project
    # view; phases 3 to 5 added extract, proposals, decision, coverage and export, and the
    # custom methods added create, edit, visibility and delete, and the
        # key-event check added one read-only administrator report.
    assert len(router.routes) == 20


def test_the_router_never_imports_the_verdict_path():
    import ast
    source = Path(
        __file__).resolve().parents[2] / "backend" / "api" / "catalogue_routes.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module}
    assert not any(name.startswith("backend.assessment") for name in imported)
