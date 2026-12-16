"""AOP-Wiki ingestion tests using a minimal in-memory XML fixture."""

from io import BytesIO
from pathlib import Path
from lxml import etree
import tempfile

from backend.sources.aopwiki.snapshot import AopWikiSnapshot, _parse_ker, _parse_ke
from backend.sources.aopwiki import fetch_ker, fetch_ke

NS = "http://www.aopkb.org/aop-xml"

_MINIMAL_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<data xmlns="{NS}" xmlns:vc="http://www.w3.org/2007/XMLSchema-versioning" vc:minVersion="1.1">
  <key-event id="ke-100">
    <title>Inhibition of CYP17</title>
    <short-name>CYP17 inhibited</short-name>
    <biological-organization-level>Molecular</biological-organization-level>
    <description>The inhibition of CYP17 enzyme activity.</description>
  </key-event>
  <key-event id="ke-200">
    <title>Decreased testosterone</title>
    <short-name>Testosterone decrease</short-name>
    <description>Decreased synthesis of testosterone.</description>
  </key-event>
  <key-event-relationship id="ker-500">
    <title>
      <upstream-id>ke-100</upstream-id>
      <downstream-id>ke-200</downstream-id>
      <detail-level>One to One</detail-level>
    </title>
    <description>CYP17 inhibition leads to decreased testosterone synthesis.</description>
  </key-event-relationship>
</data>
"""


def _write_snapshot(tmp_path: Path) -> Path:
    xml_path = tmp_path / "snapshot.xml"
    xml_path.write_bytes(_MINIMAL_XML.encode())
    return xml_path


def test_snapshot_loads(tmp_path):
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    assert snap.version  # non-empty SHA prefix


def test_find_ker(tmp_path):
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    el = snap.find_ker("ker-500")
    assert el is not None


def test_find_ke(tmp_path):
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    el = snap.find_ke("ke-100")
    assert el is not None


def test_parse_ker(tmp_path):
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    from backend.sources.aopwiki import fetch_ker
    ker = fetch_ker("ker-500", snap)
    assert ker.id == "ker-500"
    assert ker.upstream_ke_id == "ke-100"
    assert ker.downstream_ke_id == "ke-200"
    assert ker.detail_level.value == "One to One"
    assert not ker.description        # AOP-Wiki serves as structure only


def test_parse_ke(tmp_path):
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    from backend.sources.aopwiki import fetch_ke
    ke = fetch_ke("ke-100", snap)
    assert ke.id == "ke-100"
    assert ke.title == "Inhibition of CYP17"
    assert ke.biological_organization_level.value == "Molecular"


def test_find_missing_ker_returns_none(tmp_path):
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    assert snap.find_ker("nonexistent-999") is None


def test_fetch_ker_returns_stub_when_not_in_snapshot_and_rest_unavailable(tmp_path, monkeypatch):
    """fetch_ker must not raise even when REST is unreachable — returns a stub instead."""
    import backend.sources.aopwiki.snapshot as aw
    def _down(*a, **k):
        raise RuntimeError("REST unavailable")
    monkeypatch.setattr(aw, "_fetch_ker_rest", _down)  # simulate REST down (network-independent)
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    ker = fetch_ker("nonexistent-999", snap)
    # Must return a stub, not raise
    assert ker.id == "nonexistent-999"
    assert ker.aop_wiki_snapshot_version == "stub"
    assert "UNAVAILABLE" in ker.description


def test_fetch_ke_returns_stub_when_unavailable(tmp_path, monkeypatch):
    import backend.sources.aopwiki.snapshot as aw
    def _down(*a, **k):
        raise RuntimeError("REST unavailable")
    monkeypatch.setattr(aw, "_fetch_ke_rest", _down)
    p = _write_snapshot(tmp_path)
    snap = AopWikiSnapshot(p)
    ke = fetch_ke("nonexistent-ke-999", snap)
    assert ke.id == "nonexistent-ke-999"
    assert ke.aop_wiki_snapshot_version == "stub"


# ── AOPs-referencing-relationship reverse lookup (structural) ────────────────

_AOP_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<data xmlns="{NS}">
  <aop id="aop-guid-1">
    <title>Test AOP One</title>
    <short-name>AOP1</short-name>
    <status><wiki-license>BY-SA</wiki-license><oecd-status>Under Development</oecd-status></status>
    <key-event-relationships>
      <relationship id="ker-guid-500"><adjacency>adjacent</adjacency></relationship>
    </key-event-relationships>
  </aop>
  <aop id="aop-guid-2">
    <title>Test AOP Two</title>
    <status><wiki-license>Open for adoption</wiki-license></status>
    <key-event-relationships>
      <relationship id="ker-guid-500"><adjacency>non-adjacent</adjacency></relationship>
      <relationship id="ker-guid-999"><adjacency>adjacent</adjacency></relationship>
    </key-event-relationships>
  </aop>
  <key-event-relationship-reference id="ker-guid-500" aop-wiki-id="500"/>
  <key-event-relationship-reference id="ker-guid-999" aop-wiki-id="999"/>
  <aop-reference id="aop-guid-1" aop-wiki-id="42"/>
  <aop-reference id="aop-guid-2" aop-wiki-id="7"/>
</data>"""


def _write_aop_snapshot(tmp_path: Path) -> Path:
    p = tmp_path / "aop.xml"
    p.write_bytes(_AOP_XML.encode())
    return p


def test_aops_referencing_ker_multiple(tmp_path):
    snap = AopWikiSnapshot(_write_aop_snapshot(tmp_path))
    rows = snap.aops_referencing_ker("500")
    assert [r["aop_id"] for r in rows] == ["7", "42"]  # sorted ascending numeric
    by = {r["aop_id"]: r for r in rows}
    assert by["42"]["title"] == "Test AOP One"
    assert by["42"]["adjacency"] == "adjacent"
    assert by["7"]["adjacency"] == "non-adjacent"   # per-AOP adjacency of this KER
    assert by["42"]["author_status"] == "BY-SA"
    assert by["42"]["oecd_status"] == "Under Development"
    assert by["7"]["oecd_status"] == "—"            # missing → dash
    assert by["42"]["url"].endswith("/aops/42")


def test_aops_referencing_ker_single_and_missing(tmp_path):
    snap = AopWikiSnapshot(_write_aop_snapshot(tmp_path))
    assert {r["aop_id"] for r in snap.aops_referencing_ker("999")} == {"7"}
    assert snap.aops_referencing_ker("123456") == []  # KER not in snapshot
