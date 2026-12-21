"""``GET /projects/{id}/export.zip`` and the AOP and KE session logs."""
from __future__ import annotations

import io
import zipfile

from backend.models.aop import AopEvaluationRecord
from backend.store import entities_db
from backend.store.aop_db import AopStore
from tests.unit.test_project_privacy import _create_authored_ke
from tests.unit.test_project_summary import _ker, world  # noqa: F401  (fixture)


def _aop_record(world):
    record = AopEvaluationRecord(id="AE-9", aop_id="42", title="Liver fibrosis",
                                 progress_log=["step one", "step two"])
    AopStore(world["store"]).save(record)
    entities_db.add_item_to_project(world["store"].conn, project_id=world["pid"],
                                    kind="aop_eval", item_id="AE-9", allow_share=True)


def _zip(world, who="owner"):
    r = world["c"].get(f"/projects/{world['pid']}/export.zip", headers=world[who])
    return r, (zipfile.ZipFile(io.BytesIO(r.content)) if r.status_code == 200 else None)


def test_zip_has_the_three_folders_and_a_readme_listing_skips(world):
    _aop_record(world)
    _ker(world, 1, "1688")
    r, z = _zip(world)
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    names = z.namelist()
    # Each item folder holds the single-item workspace files.
    for name in ("report.txt", "report.pdf", "log.txt", "README.txt"):
        assert f"AOPs/42_Liver_fibrosis/{name}" in names, name
    ker_folder = next(n for n in names if n.startswith("KERs/1688_")).rsplit("/", 1)[0]
    assert {f"{ker_folder}/{n}" for n in ("report.txt", "report.pdf", "log.txt", "README.txt")} <= set(names)
    assert z.read("AOPs/42_Liver_fibrosis/report.pdf")[:5] == b"%PDF-"
    assert "Submission proposal" not in z.read("AOPs/42_Liver_fibrosis/report.txt").decode()
    readme = z.read("README.txt").decode()
    # The two KEs only appear as ends of the KER: each gets a summary report
    # and the README says so.
    assert readme.count("summary only (no assessment of its own") == 2
    ke_reports = [n for n in names if n.startswith("KEs/") and n.endswith("report.txt")]
    assert len(ke_reports) == 2
    assert "Belongs to KER(s): 1688" in z.read(ke_reports[0]).decode()


def test_incomplete_ke_and_unassessed_items_are_exported(world):
    from backend.models.ke import KeEvaluationRecord
    from backend.models.xsd_types import KeyEventStructure
    from backend.store.ke_db import KeStore
    store = world["store"]
    KeStore(store).save(KeEvaluationRecord(
        id="KE-9", ke_id="77", structure=KeyEventStructure(
            id="77", title="Partial event", short_name="PE", description="d")))
    entities_db.add_item_to_project(store.conn, project_id=world["pid"],
                                    kind="ke_eval", item_id="KE-9", allow_share=True)
    authored = _create_authored_ke(world)
    r, z = _zip(world)
    assert r.status_code == 200
    readme = z.read("README.txt").decode()
    partial = [n for n in z.namelist()
               if n.startswith("KEs/77_") and n.endswith("report.txt")]
    assert partial and z.read(partial[0]).decode().startswith("PARTIAL RUN")
    assert "partial run, exported as it stands" in readme
    assert any(authored in n or "Reduced_testosterone" in n
               for n in z.namelist() if n.endswith("report.txt"))
    assert "Not assessed in this project" in "".join(
        z.read(n).decode() for n in z.namelist() if n.endswith("report.txt"))


def test_non_member_is_refused(world):
    _ker(world, 1)
    assert _zip(world, "outsider")[0].status_code == 404


def test_read_only_member_may_export(world):
    _ker(world, 1)
    assert _zip(world, "reader")[0].status_code == 200


def test_session_log_of_an_aop(world):
    _aop_record(world)
    r = world["c"].get("/aop/AE-9/session-log", headers=world["owner"])
    assert r.status_code == 200 and "step two" in r.text
    assert world["c"].get("/aop/AE-9/session-log",
                          headers=world["outsider"]).status_code == 404


def test_admin_moves_an_aop_between_projects(world):
    _aop_record(world)
    c, admin = world["c"], world["admin"]
    other = c.post("/admin/projects", headers=admin, json={"name": "Other"}).json()["id"]
    r = c.patch("/admin/items/aop_eval/AE-9/projects", headers=admin,
                json={"project_ids": [other]})
    assert r.status_code == 200
    assert entities_db.projects_of_item(world["store"].conn, "aop_eval", "AE-9") == [other]
    assert c.patch("/admin/items/aop_eval/AE-9/projects", headers=admin,
                   json={"project_ids": []}).status_code == 400
    assert c.patch("/admin/items/aop_eval/AE-9/projects",
                   headers=world["owner"], json={"project_ids": [other]}).status_code == 403
