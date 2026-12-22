"""Downloads served: the migration, the middleware that records them, the route list."""
from __future__ import annotations

import logging

import pytest

from backend import platform_report as pr
from backend.api.policy import EXPORT_ROUTES, ROUTE_POLICY
from backend.store import export_events
from tests.unit.test_project_summary import _ker, world  # noqa: F401  (fixture)


def _rows(world):
    return world["store"].conn.execute("SELECT route FROM export_event").fetchall()


def test_every_export_route_is_classified():
    missing = [k for k in EXPORT_ROUTES if k not in ROUTE_POLICY]
    assert not missing, f"renamed or removed routes: {missing}"


def test_the_route_list_leaves_page_views_and_checks_out():
    templates = {t for _m, t in EXPORT_ROUTES}
    assert not any(t.endswith(("report.html", "completeness", "export-fitness",
                               "prompts", "graph", "review", "session-log")) for t in templates)


def test_after_the_migration_with_no_downloads_the_count_is_a_true_zero(world):
    ex = pr.build_indicators(world["store"])["exports"]
    assert ex["total"] == 0 and ex["counting_since"] is not None and ex["by_format"] == []


def test_a_served_download_records_only_the_template(world):
    _ker(world, 1, "1688")
    r = world["c"].get("/evaluation/EV-1/report", headers=world["reader"])
    assert r.status_code == 200, r.text
    assert _rows(world) == [("/evaluation/{eval_id}/report",)]
    cols = world["store"].conn.execute(
        "SELECT column_name FROM duckdb_columns() WHERE table_name = 'export_event'").fetchall()
    assert sorted(c for (c,) in cols) == ["occurred_at", "route"]       # no user, no item id


def test_pages_refusals_and_misses_record_nothing(world):
    _ker(world, 1, "1688")
    c = world["c"]
    c.get("/evaluation/EV-1/report.html", headers=world["reader"])        # a page view
    assert c.get("/evaluation/EV-1/report").status_code == 401            # no sign-in
    assert c.get("/evaluation/EV-1/report", headers=world["outsider"]).status_code in (403, 404)
    assert c.get("/evaluation/EV-404/report", headers=world["reader"]).status_code == 404
    assert _rows(world) == []


def test_a_failed_count_still_serves_the_download_and_logs(world, monkeypatch, caplog):
    _ker(world, 1, "1688")

    def boom(*_a, **_k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(export_events, "record", boom)
    with caplog.at_level(logging.WARNING):
        r = world["c"].get("/evaluation/EV-1/report", headers=world["reader"])
    assert r.status_code == 200
    assert "could not be counted" in caplog.text
    assert _rows(world) == []
