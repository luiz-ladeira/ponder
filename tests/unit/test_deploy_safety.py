"""
NA-28, the parts that are testable without a host: the start-up safety nets and
the Compose file.

What is NOT exercised here, and could not be in this environment: the upgrade
drill, the rollback drill and the registry publish. All three need a Docker
host with a test instance and a registry, neither of which exists in the test
sandbox. They are declared unexercised in the report rather than approximated.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from backend.store.db import (
    CausalityStore,
    SchemaVersionTooNew,
    code_schema_version,
    schema_version,
)

REPO = Path(__file__).resolve().parents[2]
COMPOSE = REPO / "compose.yaml"


# ── the backend refuses a database newer than itself ──────────────────────────

def test_the_backend_refuses_a_database_written_by_a_newer_image(tmp_path: Path):
    """"A newer schema must never reach an older image" — the old image's half."""
    path = str(tmp_path / "ahead.duckdb")
    store = CausalityStore(path)
    ceiling = code_schema_version()
    store.close()

    conn = duckdb.connect(path)
    conn.execute(
        "INSERT INTO schema_meta (version, applied_at, description) "
        "VALUES (?, now(), 'written by a newer Ponder')", [ceiling + 1])
    conn.close()

    with pytest.raises(SchemaVersionTooNew, match="upgrade the application"):
        CausalityStore(path)


def test_a_refused_open_does_not_hold_the_file_lock(tmp_path: Path):
    """A second process must be able to open it; a held lock makes a rollback fail."""
    path = str(tmp_path / "locked.duckdb")
    store = CausalityStore(path)
    ceiling = code_schema_version()
    store.close()
    conn = duckdb.connect(path)
    conn.execute(
        "INSERT INTO schema_meta (version, applied_at, description) "
        "VALUES (?, now(), 'newer')", [ceiling + 1])
    conn.close()

    with pytest.raises(SchemaVersionTooNew):
        CausalityStore(path)
    # The lock is gone: this would raise IOException if it were not.
    probe = duckdb.connect(path)
    probe.close()


# ── the pre-migration copy ────────────────────────────────────────────────────

def test_a_pre_migration_copy_is_taken_before_pending_migrations_apply(
        tmp_path: Path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")  # a hand-built legacy single file
    path = tmp_path / "data.duckdb"
    # A database at version 0 with rows to lose.
    conn = duckdb.connect(str(path))
    conn.execute("CREATE TABLE evaluations (id VARCHAR, ker_id VARCHAR)")
    conn.execute("INSERT INTO evaluations VALUES ('e1','2039')")
    conn.close()

    store = CausalityStore(str(path))
    try:
        assert schema_version(store.conn) == code_schema_version()
    finally:
        store.close()

    copies = sorted(p.name for p in tmp_path.glob("data.duckdb.pre-migration-v*")
                    if not p.name.endswith(".wal"))
    assert len(copies) == 1, f"expected one pre-migration copy, found {copies}"
    assert copies[0].startswith("data.duckdb.pre-migration-v0-")

    # The copy is openable and still holds the pre-migration rows.
    restored = duckdb.connect(str(tmp_path / copies[0]))
    try:
        assert restored.execute(
            "SELECT COUNT(*) FROM evaluations").fetchone()[0] == 1
    finally:
        restored.close()


def test_a_second_open_takes_no_further_copy(tmp_path: Path):
    """Nothing is pending, so nothing is copied; otherwise every restart copies."""
    path = tmp_path / "data2.duckdb"
    CausalityStore(str(path)).close()
    before = len(list(tmp_path.glob("data2.duckdb.pre-migration-v*")))
    CausalityStore(str(path)).close()
    after = len(list(tmp_path.glob("data2.duckdb.pre-migration-v*")))
    assert after == before


# ── compose.yaml ──────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def compose() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(COMPOSE.read_text())


def test_the_compose_file_exists_and_declares_one_service(compose):
    assert list(compose["services"]) == ["ponder"]


def test_the_image_is_pulled_and_never_built_on_the_host(compose):
    service = compose["services"]["ponder"]
    assert "build" not in service, (
        "a host that builds its own image cannot be told which commit it runs")
    assert service["image"].startswith("ghcr.io/")
    assert "${PONDER_VERSION" in service["image"], "the version must be pinned"


def test_the_port_binds_to_the_loopback_by_default(compose):
    published = compose["services"]["ponder"]["ports"][0]
    assert published.startswith("${PONDER_BIND:-127.0.0.1}"), (
        "publishing on 0.0.0.0 would expose the instance before the §2 gate")
    assert published.endswith(":8010")


def test_the_data_volume_carries_the_database_and_the_snapshot(compose):
    service = compose["services"]["ponder"]
    assert service["environment"]["DB_PATH"].startswith("/data/")
    assert service["environment"]["AOPWIKI_DUMP_PATH"].startswith("/data/")
    assert any(v.startswith("ponder-data:/data") for v in service["volumes"])


def test_the_key_encryption_key_lives_outside_the_data_volume(compose):
    """Owner decision: the KEK is in an environment variable or a file outside data/."""
    service = compose["services"]["ponder"]
    env = service["environment"]
    assert "PONDER_KEK" in env and "PONDER_KEK_FILE" in env
    kek_mounts = [v for v in service["volumes"] if "ponder-kek" in v]
    assert kek_mounts and kek_mounts[0].endswith(":ro")
    assert not any(m.startswith("ponder-data") for m in kek_mounts), (
        "a backup of the data volume would then carry both halves")


def test_anthropic_is_the_only_provider(compose):
    """Owner decision: Anthropic only until after the first release."""
    env = compose["services"]["ponder"]["environment"]
    assert env["LLM_PROVIDER"] == "anthropic"
    assert not any(k.startswith("GEMINI") for k in env)


def test_the_health_check_is_the_endpoint_deploy_waits_on(compose):
    test = compose["services"]["ponder"]["healthcheck"]["test"]
    assert any("/health" in part for part in test)


def test_staging_is_the_same_file_under_a_second_project_name(compose):
    """A second Compose project shares no container, no volume and no port."""
    service = compose["services"]["ponder"]
    assert "${COMPOSE_PROJECT_NAME" in service["container_name"]
    assert "${COMPOSE_PROJECT_NAME" in compose["volumes"]["ponder-data"]["name"]
    assert "${PONDER_PORT" in service["ports"][0]
