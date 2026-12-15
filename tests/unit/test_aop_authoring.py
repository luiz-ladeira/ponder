"""
Building an AOP from scratch, and mixing authored with AOP-Wiki material.

Roadmap P-09, resting on P-03. Three things are asserted that the earlier layer
could not do at all:

* a two-key-event, one-relationship AOP is authored end to end offline and the
  authored relationship is assessed through the **custom-KER pipeline**, not
  through ``run_ker_assessment``, which resolves a relationship from the AOP-Wiki
  snapshot and cannot resolve one that is not there;
* a declined AOP-Wiki suggestion leaves ``origin='user'`` **and** a structured
  ``match_offered`` record — the thing P-03's status says was missing — and no
  code path replaces a user's key event without an explicit accept;
* the consequences are declared rather than discovered: the export names the AOP
  as user-authored, the lossy-field manifest records what cannot round-trip, and
  the benchmark eligibility predicate excludes the relationship.

Everything runs offline against the committed snapshot fixture; the KER engine is
a scripted stub and the custom-KER pipeline is an injected callable.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_orchestrator as orch
from backend.benchmark.eligibility import (
    INELIGIBLE_CUSTOM_ENDPOINT,
    INELIGIBLE_USER_AOP,
    benchmark_eligibility_report,
    ker_id_is_benchmark_eligible,
    link_is_benchmark_eligible,
    lossy_field_manifest,
)
from backend.sources.aopwiki import AdjacencyMissing, AopWikiSnapshot
from backend.models.aop import AuthoredOrigin, LinkStatus
from backend.store.aop_db import AopStore
from backend.synthesis.aop_page import (
    build_aop_xml,
    render_aop_report,
    validate_aop_xml,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


def _user_ke(local_id: str, title: str, *, role: str = "KE",
             level: str | None = None, match_offered=None) -> dict:
    return {
        "id": local_id, "title": title, "short_name": title[:30],
        "description": f"A user-authored description of {title}.",
        "role": role, "level": level, "origin": "user",
        "custom_justification": "AOP-Wiki has no key event for this step yet.",
        "match_offered": match_offered or [],
    }


def _user_ker(up: str, dn: str, *, adjacency: str | None = "adjacent") -> dict:
    return {
        "upstream_ke_id": up, "downstream_ke_id": dn,
        "adjacency": adjacency, "origin": "user",
        "custom_justification": "The wiki does not link these two events.",
    }


# ── 3a. author an AOP from scratch ───────────────────────────────────────────

def test_authoring_creates_a_user_origin_record(store):
    record = orch.author_aop("A pathway I am drafting", store=store,
                             authored_by="L. Ladeira")
    assert record.origin is AuthoredOrigin.USER
    # A PA code, no longer ``user:<hex>``; the old form is an alias that
    # resolves to it (see tests/unit/test_custom_identity.py).
    assert record.aop_id.startswith("PA")
    assert not record.aop_id.isdigit()
    assert record.authored_by == "L. Ladeira"
    assert record.key_events == [] and record.ker_links == []
    # It is persisted and reloadable, like any other assembly.
    assert AopStore(store).get(record.id).aop_id == record.aop_id


def test_an_untitled_aop_is_refused(store):
    with pytest.raises(ValueError, match="needs a title"):
        orch.author_aop("   ", store=store)


def test_a_two_ke_one_ker_aop_is_authored_end_to_end(store, snapshot):
    record = orch.author_aop("Mitochondrial route to hepatic steatosis",
                             store=store, authored_by="L. Ladeira")
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Inhibition of complex I", role="MIE", level="Molecular"),
         _user_ke("ke-b", "Hepatic steatosis", role="AO", level="Organ")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot, edited_by="L. Ladeira")

    # The client's placeholders are replaced by minted ids; they still find
    # the event through ``client_ref``.
    assert [ke.client_ref for ke in record.key_events] == ["ke-a", "ke-b"]
    assert all(ke.id.startswith("PK") for ke in record.key_events)
    assert record.ke("ke-a") is record.key_events[0]
    assert [ke.role.value for ke in record.key_events] == ["MIE", "AO"]
    assert all(ke.origin is AuthoredOrigin.USER for ke in record.key_events)
    assert all(ke.aopwiki_ke_id is None for ke in record.key_events)

    link = record.ker_links[0]
    assert link.origin is AuthoredOrigin.USER
    assert link.ker_id.startswith("PR")
    assert (link.upstream_ke_id, link.downstream_ke_id) == (
        record.key_events[0].id, record.key_events[1].id)
    assert link.adjacency.value == "adjacent"
    assert link.level_span == 4 and link.crosses_levels is True
    # The levels the author placed are theirs, and are attributed as such.
    assert all(ke.level_origin.value == "user" for ke in record.key_events)
    assert "placed by" in record.key_events[0].level_annotation()


def test_the_authored_ker_id_is_minted_not_derived_from_the_titles(store, snapshot):
    """The title-derived ``custom:`` id is gone for new relationships (owner decision)."""
    record = orch.author_aop("Identity check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    ker_id = record.ker_links[0].ker_id
    assert ker_id.startswith("PR") and "upstream" not in ker_id.lower()
    # Re-saving the same pair keeps the id instead of minting a duplicate.
    again = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    assert [link.ker_id for link in again.ker_links] == [ker_id]
    assert [ke.id for ke in again.key_events] == [
        ke.id for ke in record.key_events]


# ── 3b. adjacency is authored, never defaulted (A-09) ────────────────────────

def test_a_relationship_without_an_adjacency_is_refused(store, snapshot):
    record = orch.author_aop("Adjacency check", store=store)
    with pytest.raises(AdjacencyMissing):
        orch.apply_structure(
            record,
            [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
            [_user_ker("ke-a", "ke-b", adjacency=None)],
            store=store, snapshot=snapshot)
    # Refused before anything was written: the stored AOP is untouched.
    assert AopStore(store).get(record.id).ker_links == []


def test_an_empty_adjacency_string_is_refused_too(store, snapshot):
    record = orch.author_aop("Adjacency check", store=store)
    with pytest.raises(AdjacencyMissing):
        orch.apply_structure(
            record,
            [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
            [_user_ker("ke-a", "ke-b", adjacency="  ")],
            store=store, snapshot=snapshot)


# ── 3c. reconciliation: offered, never automatic ─────────────────────────────

def test_declining_a_suggestion_keeps_the_user_event_and_records_the_offer(
        store, snapshot):
    offered = [{"ke_id": "100", "title": "Inhibition of CYP17 enzyme activity",
                "score": 0.82, "reason": "shares 3 term(s) with the title"}]
    record = orch.author_aop("Reconciliation check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Inhibition of CYP17 activity", match_offered=offered),
         _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot, edited_by="L. Ladeira")

    ke = record.ke("ke-a")
    assert ke.origin is AuthoredOrigin.USER          # not replaced
    assert ke.aopwiki_ke_id is None
    assert ke.title == "Inhibition of CYP17 activity"   # the author's wording kept
    assert len(ke.match_offered) == 1
    offer = ke.match_offered[0]
    assert [c.ke_id for c in offer.candidates] == ["100"]
    assert offer.declined_by == "L. Ladeira"
    assert offer.declined_at is not None
    assert "declined" in offer.summary()
    # It survives the round trip through the store and reaches the report.
    reloaded = AopStore(store).get(record.id)
    assert reloaded.ke("ke-a").match_offered[0].candidates[0].ke_id == "100"
    assert "reconciliation declined" in render_aop_report(reloaded)


def test_accepting_a_suggestion_swaps_in_the_aopwiki_structure(store, snapshot):
    """Accepting is the only path that replaces the typed event, and it is explicit."""
    record = orch.author_aop("Acceptance check", store=store)
    record = orch.apply_structure(
        record,
        [{"id": "whatever-the-user-typed", "title": "ignored once accepted",
          "role": "MIE", "origin": "aopwiki", "aopwiki_ke_id": "100"},
         _user_ke("ke-b", "Downstream event", role="AO")],
        [{"upstream_ke_id": "100", "downstream_ke_id": "ke-b",
          "adjacency": "adjacent", "origin": "user",
          "custom_justification": "The wiki does not link these two events."}],
        store=store, snapshot=snapshot)
    ke = record.ke("100")
    assert ke is not None
    assert ke.origin is AuthoredOrigin.AOPWIKI
    assert ke.aopwiki_ke_id == "100"
    assert ke.title == "Inhibition of CYP17 enzyme activity"   # the wiki's wording
    assert record.ke("whatever-the-user-typed") is None


def test_an_aopwiki_event_without_an_id_is_refused(store, snapshot):
    record = orch.author_aop("Reconciliation check", store=store)
    with pytest.raises(ValueError, match="no AOP-Wiki identifier"):
        orch.apply_structure(
            record,
            [{"id": "x", "title": "Something", "origin": "aopwiki"}],
            [], store=store, snapshot=snapshot)


def test_a_user_event_without_a_justification_is_refused(store, snapshot):
    record = orch.author_aop("Justification check", store=store)
    bad = _user_ke("ke-a", "Some event")
    bad["custom_justification"] = ""
    with pytest.raises(ValueError, match="why an existing AOP-Wiki key event"):
        orch.apply_structure(record, [bad], [], store=store, snapshot=snapshot)


def test_the_reconciliation_search_offers_candidates_without_replacing(snapshot):
    candidates = orch.ke_match_candidates(
        "Inhibition of CYP17 enzyme activity", snapshot, limit=5)
    assert candidates, "the snapshot's own key event should be offered"
    assert candidates[0].ke_id == "100"
    assert candidates[0].score > 0
    assert orch.ke_match_candidates("anything", None) == []


# ── 3d. the authored relationship runs through the custom-KER pipeline ───────

def test_the_authored_relationship_is_assessed_through_the_custom_pipeline(
        store, snapshot):
    record = orch.author_aop("Pipeline check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event", role="MIE"),
         _user_ke("ke-b", "Downstream event", role="AO")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    link = record.ker_links[0]

    spec = orch.custom_ker_spec(record, link)
    assert spec["upstream"]["origin"] == "custom"
    assert spec["upstream"]["aop_wiki_id"] is None
    assert spec["upstream"]["custom_justification"]
    assert spec["downstream"]["origin"] == "custom"
    # The spec is exactly what the API's CustomKerSpec accepts.
    from backend.api.app import CustomKerSpec
    assert CustomKerSpec.model_validate(spec).upstream.title == "Upstream event"

    # ...and run_ker_assessment is never reached for it.
    with pytest.raises(ValueError, match="custom-KER pipeline"):
        orch.run_ker_in_aop(record.id, link.ker_id, store=store,
                            runner=lambda *a, **k: None)


def test_attaching_a_custom_evaluation_marks_the_link_done(store, snapshot):
    from tests.unit.test_aop_layer import _child_record

    record = orch.author_aop("Attachment check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    link = record.ker_links[0]
    child = _child_record(link.ker_id, record.ke("ke-a"), record.ke("ke-b"))
    store.save_evaluation(child)

    record = orch.attach_ker_evaluation(record.id, link.ker_id, child.id, store=store)
    link = record.link(link.ker_id)
    assert link.status is LinkStatus.DONE
    assert link.evaluation_id == child.id
    assert link.ratings["empirical_support"] == "Moderate"
    assert record.n_done() == 1
    # A KER assessed inside an authored AOP is still an ordinary evaluation row.
    assert [e.id for e in store.list_evaluations_for_ker(link.ker_id)] == [child.id]


def test_attaching_nothing_leaves_the_link_cancelled_or_failed(store, snapshot):
    record = orch.author_aop("Attachment check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    ker_id = record.ker_links[0].ker_id

    record = orch.attach_ker_evaluation(record.id, ker_id, None, store=store,
                                        cancelled=True)
    assert record.link(ker_id).status is LinkStatus.CANCELLED
    record = orch.attach_ker_evaluation(record.id, ker_id, None, store=store,
                                        error="Europe PMC was unreachable")
    assert record.link(ker_id).status is LinkStatus.FAILED
    assert "unreachable" in record.link(ker_id).error


# ── 3e. one AOP, both paths ──────────────────────────────────────────────────

def test_a_mixed_aop_runs_both_paths_and_the_record_says_which(store, snapshot):
    """One AOP-Wiki relationship and one authored relationship, side by side."""
    from tests.unit.test_aop_layer import _child_record

    record = orch.author_aop("A mixed pathway", store=store)
    record = orch.apply_structure(
        record,
        [{"id": "100", "origin": "aopwiki", "aopwiki_ke_id": "100", "role": "MIE"},
         {"id": "200", "origin": "aopwiki", "aopwiki_ke_id": "200", "role": "KE"},
         _user_ke("ke-new", "A step AOP-Wiki has not entered yet", role="AO")],
        [{"ker_id": "1688", "upstream_ke_id": "100", "downstream_ke_id": "200",
          "adjacency": "adjacent", "origin": "aopwiki"},
         _user_ker("200", "ke-new")],
        store=store, snapshot=snapshot)

    wiki_link, authored_link = record.ker_links
    assert wiki_link.origin is AuthoredOrigin.AOPWIKI and wiki_link.ker_id == "1688"
    assert authored_link.origin is AuthoredOrigin.USER
    assert record.authored_links() == [authored_link]
    assert len(record.authored_key_events()) == 1

    # The AOP-Wiki relationship takes the engine path...
    def runner(ker_id, progress_cb=None, cancel_check=None, **kwargs):
        child = _child_record(ker_id, record.ke("100"), record.ke("200"))
        store.save_evaluation(child)
        return child

    record = orch.run_ker_in_aop(record.id, "1688", store=store, runner=runner)
    assert record.link("1688").status is LinkStatus.DONE

    # ...and the authored one takes the custom path.
    child = _child_record(authored_link.ker_id, record.ke("200"), record.ke("ke-new"))
    store.save_evaluation(child)
    record = orch.attach_ker_evaluation(record.id, authored_link.ker_id, child.id,
                                        store=store)
    assert record.n_done() == 2

    # The record distinguishes them everywhere a reader looks.
    payload = record.api_payload()
    origins = {row["ker_id"]: row["origin"] for row in payload["ker_links"]}
    assert origins == {"1688": "aopwiki", authored_link.ker_id: "user"}
    report = render_aop_report(record)
    assert "AOP-Wiki relationship" in report and "user-authored" in report


# ── 3f. the consequences, declared ───────────────────────────────────────────

def test_the_benchmark_predicate_excludes_an_authored_relationship(store, snapshot):
    record = orch.author_aop("Eligibility check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    link = record.ker_links[0]

    assert link_is_benchmark_eligible(record, link) is False
    reasons = benchmark_eligibility_report(record)["relationships"][0]["reasons"]
    assert INELIGIBLE_USER_AOP in reasons
    assert INELIGIBLE_CUSTOM_ENDPOINT in reasons
    assert benchmark_eligibility_report(record)["n_eligible"] == 0
    # And the cheapest form of the check, for a standalone custom relationship.
    assert ker_id_is_benchmark_eligible("1688") is True
    assert ker_id_is_benchmark_eligible(link.ker_id) is False


def test_an_aopwiki_relationship_between_aopwiki_events_stays_eligible(store, snapshot):
    from backend.models.aop import AuthoredOrigin as AO

    record = orch.author_aop("Eligibility check", store=store)
    record = orch.apply_structure(
        record,
        [{"id": "100", "origin": "aopwiki", "aopwiki_ke_id": "100", "role": "MIE"},
         {"id": "200", "origin": "aopwiki", "aopwiki_ke_id": "200", "role": "AO"}],
        [{"ker_id": "1688", "upstream_ke_id": "100", "downstream_ke_id": "200",
          "adjacency": "adjacent", "origin": "aopwiki"}],
        store=store, snapshot=snapshot)
    # Only the AOP's own origin disqualifies it; the relationship and both of its
    # endpoints are AOP-Wiki entities.
    reasons = benchmark_eligibility_report(record)["relationships"][0]["reasons"]
    assert reasons == [INELIGIBLE_USER_AOP]
    record.origin = AO.AOPWIKI
    assert link_is_benchmark_eligible(record, record.ker_links[0]) is True


def test_the_lossy_manifest_declares_what_cannot_round_trip(store, snapshot):
    record = orch.author_aop("Manifest check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    manifest = lossy_field_manifest(record)
    fields = {row["field"] for row in manifest}
    assert "aop/key-events/key-event/@key-event-id" in fields
    assert "aop/key-event-relationships/relationship/@id" in fields
    assert "aops_referencing" in fields
    assert "benchmark eligibility" in fields
    assert any("not applicable" in row["detail"] for row in manifest)
    # And it reaches the report and the API payload rather than only the model.
    assert "What this export cannot carry back" in render_aop_report(record)
    assert record.api_payload()["lossy_fields"] == manifest


def test_aops_referencing_says_not_applicable_for_a_custom_endpoint():
    """P-03 part 4: inapplicable is not the same claim as empty."""
    from backend.assessment.topic_engine import _aops_referencing_topic
    from backend.models.evaluation import EvaluationRecord
    from backend.models.xsd_types import KeyEventStructure, KERStructure

    custom = KeyEventStructure(id="custom-ke:x", aop_wiki_id=None, title="A new step",
                               short_name="x", description="", origin="custom",
                               custom_justification="not in the wiki")
    wiki = KeyEventStructure(id="200", aop_wiki_id="200", title="Known step",
                             short_name="k", description="")
    record = EvaluationRecord(
        id="e1", ker_id="custom:x--ke200", version=1,
        aop_wiki_snapshot_version="fixture",
        ker_structure=KERStructure(id="custom:x--ke200", aop_wiki_id=None,
                                   upstream_ke_id="custom-ke:x",
                                   downstream_ke_id="200"),
        upstream_ke=custom, downstream_ke=wiki)
    topic = _aops_referencing_topic(record, lambda msg: None)
    assert "Not applicable" in topic.narrative
    assert "user-defined key event" in topic.narrative
    assert topic.table_rows == []
    assert topic.no_evidence is True


def test_an_authored_aop_exports_and_names_itself_user_authored(store, snapshot):
    record = orch.author_aop("An authored pathway", store=store,
                             authored_by="L. Ladeira")
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event", role="MIE", level="Molecular"),
         _user_ke("ke-b", "Downstream event", role="AO", level="Organ")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)

    root = build_aop_xml(record)
    assert validate_aop_xml(root) == []
    ns = {"a": "http://www.aopkb.org/aop-xml"}
    authors = root.find(".//a:aop/a:authors", ns).text
    assert "Authored in Ponder by L. Ladeira" in authors
    assert "NOT an AOP-Wiki record" in authors
    meta = root.find(".//aop-evaluation-metadata")
    assert meta.get("origin") == "user"
    assert meta.get("authored-by") == "L. Ladeira"
    # The declared manifest travels in the document itself.
    assert root.find(".//lossy-fields") is not None
    assert root.find(".//benchmark-eligibility").get("eligible") == "0"


# ── 3g. removing authored material ───────────────────────────────────────────

def test_removing_a_relationship_and_then_its_key_event(store, snapshot):
    record = orch.author_aop("Deletion check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    ker_id = record.ker_links[0].ker_id
    kept_id = record.ke("ke-b").id

    # A key event a relationship still uses is refused, not cascaded.
    with pytest.raises(ValueError, match="still used by relationship"):
        orch.remove_ke(record, "ke-a", store=store)

    record = orch.remove_ker(record, ker_id, store=store)
    assert record.ker_links == []
    record = orch.remove_ke(record, "ke-a", store=store)
    assert [ke.id for ke in record.key_events] == [kept_id]
    assert AopStore(store).get(record.id).key_events[0].id == kept_id

    with pytest.raises(LookupError):
        orch.remove_ker(record, "no-such-ker", store=store)
    with pytest.raises(LookupError):
        orch.remove_ke(record, "no-such-ke", store=store)


def test_a_structure_edit_keeps_an_assessment_already_made(store, snapshot):
    from tests.unit.test_aop_layer import _child_record

    record = orch.author_aop("Edit check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    ker_id = record.ker_links[0].ker_id
    child = _child_record(ker_id, record.ke("ke-a"), record.ke("ke-b"))
    store.save_evaluation(child)
    record = orch.attach_ker_evaluation(record.id, ker_id, child.id, store=store)

    # Re-submitting the same structure with a third event must not discard it.
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event"),
         _user_ke("ke-c", "A later step", role="AO")],
        [{"ker_id": ker_id, "upstream_ke_id": "ke-a", "downstream_ke_id": "ke-b",
          "adjacency": "adjacent", "origin": "user",
          "custom_justification": "The wiki does not link these two events."}],
        store=store, snapshot=snapshot)
    assert record.link(ker_id).status is LinkStatus.DONE
    assert record.link(ker_id).evaluation_id == child.id


def test_duplicate_events_and_dangling_endpoints_are_refused(store, snapshot):
    record = orch.author_aop("Validation check", store=store)
    with pytest.raises(ValueError, match="listed twice"):
        orch.apply_structure(
            record,
            [_user_ke("ke-a", "Upstream event"), _user_ke("ke-a", "Again")],
            [], store=store, snapshot=snapshot)
    with pytest.raises(ValueError, match="not one of this AOP's key events"):
        orch.apply_structure(
            record, [_user_ke("ke-a", "Upstream event")],
            [_user_ker("ke-a", "ke-missing")], store=store, snapshot=snapshot)
    with pytest.raises(ValueError, match="both ends"):
        orch.apply_structure(
            record, [_user_ke("ke-a", "Upstream event")],
            [_user_ker("ke-a", "ke-a")], store=store, snapshot=snapshot)


# ── 3h. the routes themselves ────────────────────────────────────────────────

def _router(store, snapshot, jobs, run_custom_ker=None):
    from backend.api.aop_routes import make_aop_router

    return make_aop_router(lambda: store, lambda: snapshot, jobs,
                           run_custom_ker=run_custom_ker)


def _job_fn(router, name: str):
    """The route module builds its jobs as closures; reach them by name."""
    for route in router.routes:
        closure = getattr(route.endpoint, "__closure__", None) or ()
        for cell in closure:
            fn = cell.cell_contents
            if getattr(fn, "__name__", "") == name:
                return fn
    raise AssertionError(f"{name} not found on the router")


def test_every_authoring_route_is_registered_and_classified(store, snapshot):
    from backend.api.aop_policy import AOP_ROUTE_POLICY
    from backend.api.policy import ROUTE_POLICY

    router = _router(store, snapshot, {})
    registered = {(method, route.path)
                  for route in router.routes
                  for method in (route.methods or set())}
    for key in (("POST", "/aop/author"),
                ("PUT", "/aop/{aop_eval_id}/structure"),
                ("DELETE", "/aop/{aop_eval_id}/ker/{ker_id}"),
                ("DELETE", "/aop/{aop_eval_id}/ke/{ke_id}"),
                ("GET", "/aop/ke/reconcile")):
        assert key in registered, key
        # Default-deny: an AOP route with no policy entry must not exist.
        assert key in AOP_ROUTE_POLICY, key
        assert ROUTE_POLICY.get(key) == AOP_ROUTE_POLICY[key], key


def test_the_reconcile_route_precedes_the_record_route(store, snapshot):
    """``/aop/ke/reconcile`` must be matched before ``/aop/{aop_eval_id}``."""
    router = _router(store, snapshot, {})
    paths = [route.path for route in router.routes]
    assert paths.index("/aop/ke/reconcile") < paths.index("/aop/{aop_eval_id}")


async def test_the_ker_job_routes_an_authored_relationship_to_the_custom_pipeline(
        store, snapshot):
    """The application path, not just the orchestrator: one job, two pipelines."""
    from tests.unit.test_aop_layer import _child_record

    record = orch.author_aop("Route check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event", role="MIE"),
         _user_ke("ke-b", "Downstream event", role="AO")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    ker_id = record.ker_links[0].ker_id

    seen: dict = {}

    async def run_custom_ker(job_id, spec):
        seen["job_id"] = job_id
        seen["spec"] = spec
        child = _child_record(ker_id, record.ke("ke-a"), record.ke("ke-b"))
        store.save_evaluation(child)
        return child.id

    jobs = {"j3": {"status": "queued", "progress": [], "evaluation_id": None,
                   "aop_eval_id": record.id, "ker_id": ker_id,
                   "error": None, "cancelled": False}}
    router = _router(store, snapshot, jobs, run_custom_ker=run_custom_ker)
    await _job_fn(router, "_run_ker_job")("j3", record.id, ker_id)

    assert seen["job_id"] == "j3"
    assert seen["spec"]["upstream"]["origin"] == "custom"
    assert jobs["j3"]["status"] == "done"
    link = AopStore(store).get(record.id).link(ker_id)
    assert link.status is LinkStatus.DONE and link.evaluation_id


async def test_cancelling_an_authored_relationship_leaves_it_cancelled(
        store, snapshot):
    record = orch.author_aop("Route cancel check", store=store)
    record = orch.apply_structure(
        record,
        [_user_ke("ke-a", "Upstream event"), _user_ke("ke-b", "Downstream event")],
        [_user_ker("ke-a", "ke-b")],
        store=store, snapshot=snapshot)
    ker_id = record.ker_links[0].ker_id

    async def run_custom_ker(job_id, spec):
        # What the API pipeline does on cancellation: it handles JobCancelled
        # itself, sets the job to cancelled and produces no evaluation.
        jobs[job_id]["status"] = "cancelled"
        return None

    jobs = {"j4": {"status": "queued", "progress": [], "evaluation_id": None,
                   "aop_eval_id": record.id, "ker_id": ker_id,
                   "error": None, "cancelled": True}}
    router = _router(store, snapshot, jobs, run_custom_ker=run_custom_ker)
    await _job_fn(router, "_run_ker_job")("j4", record.id, ker_id)

    assert jobs["j4"]["status"] == "cancelled"
    assert any(line.startswith("[CANCELLED]") for line in jobs["j4"]["progress"])
    assert AopStore(store).get(record.id).link(ker_id).status is LinkStatus.CANCELLED
