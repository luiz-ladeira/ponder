"""Installation administration: users, projects, membership, placement.

Separate from ``auth.py`` because the two answer different questions. Auth is
about the caller proving who they are; this module is about an administrator
acting on *other* people's accounts and on where work lives. Mixing them put
"change my own password" next to "disable someone else's account", which is
the kind of neighbourhood where a missing guard goes unnoticed.

Two rules hold throughout:

* **No endpoint here returns an API key.** Not the ciphertext, not a prefix,
  not a masked form. Only the boolean ``has_saved_api_key``. The exclusion is
  at the serialiser in ``auth._public_user`` so a field added to the users
  table later cannot leak through a ``SELECT *``.
* **An administrator cannot lock themselves out.** Demoting or disabling your
  own account is refused. Recovering from it would mean editing DuckDB by
  hand, and the person who would have to do that is the one person who just
  lost access.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.store import accounts as acc

log = logging.getLogger("ponder.admin")


def make_admin(store, current_caller, require_admin, public_user):
    """Build the admin router plus the signed-in project listing."""
    router = APIRouter(prefix="/admin", tags=["admin"],
                       dependencies=[Depends(require_admin)])

    def _memberships(user_id: str) -> list[dict]:
        return [{"project_id": p["id"], "name": p["name"], "rights": p["rights"]}
                for p in store.list_projects(user_id)]

    def _user_out(row: dict) -> dict:
        out = public_user(row)
        out["memberships"] = _memberships(row["id"])
        return out

    # ── reading the installation ──────────────────────────────────────────

    @router.get("/overview")
    async def overview():
        """Everything the console draws, in one call.

        One round trip rather than four: the console shows users, projects and
        the placement of every assessment together, and fetching them
        separately would let the three disagree on screen while a membership
        was being granted.
        """
        users = [_user_out(u) for u in store.list_users()]
        rows = store.conn.execute(
            "SELECT id, ker_id, version, project_id, CAST(created_at AS VARCHAR) "
            "FROM evaluations ORDER BY created_at DESC").fetchall()
        evaluations = [{"id": r[0], "ker_id": r[1], "version": r[2],
                        "project_id": r[3], "created_at": r[4]} for r in rows]
        counts: dict[str, int] = {}
        for e in evaluations:
            counts[e["project_id"]] = counts.get(e["project_id"], 0) + 1
        projects = []
        for p in store.list_projects(None):
            projects.append({**p, "members": store.list_members(p["id"]),
                             "evaluation_count": counts.get(p["id"], 0)})
        return {"users": users, "projects": projects,
                "evaluations": evaluations,
                "api_keys_shown": False,
                "note": ("API keys are never shown here, including to an "
                         "administrator. Only whether one is saved.")}

    # ── users ─────────────────────────────────────────────────────────────

    @router.post("/users")
    async def create_user(payload: dict, caller: acc.Caller = Depends(current_caller)):
        """Create an account by invitation, optionally as a second admin."""
        role = str(payload.get("role") or "user").strip().lower()
        if role not in ("user", "admin"):
            raise HTTPException(400, "role must be 'user' or 'admin'")
        password = str(payload.get("password") or "")
        if len(password) < 10:
            raise HTTPException(400, "Choose a password of at least 10 characters.")
        try:
            user = store.create_user(
                name=str(payload.get("name") or ""),
                email=str(payload.get("email") or ""),
                password=password,
                affiliation=str(payload.get("affiliation") or ""),
                role=role,
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        # The admin set this password, so it is a credential two people know.
        store.conn.execute(
            "UPDATE users SET must_change_password=TRUE WHERE id=?", [user["id"]])
        log.info("admin %s created %s (%s)", caller.email, user["email"], role)
        return _user_out(store.get_user(user["id"]))

    @router.patch("/users/{user_id}")
    async def update_user(user_id: str, payload: dict,
                          caller: acc.Caller = Depends(current_caller)):
        user = store.get_user(user_id)
        if not user:
            raise HTTPException(404, "No such user")
        own = user_id == caller.user_id

        if "role" in payload:
            role = str(payload["role"] or "").strip().lower()
            if role not in ("user", "admin"):
                raise HTTPException(400, "role must be 'user' or 'admin'")
            if own and role != "admin":
                raise HTTPException(
                    400, "You cannot remove your own administrator role. Promote "
                         "another account first, then have them demote this one.")
            store.conn.execute("UPDATE users SET role=? WHERE id=?", [role, user_id])

        if "disabled" in payload:
            disabled = bool(payload["disabled"])
            if own and disabled:
                raise HTTPException(400, "You cannot disable your own account.")
            store.conn.execute("UPDATE users SET disabled=? WHERE id=?",
                               [disabled, user_id])
            if disabled:
                # Revoke live sessions too. Leaving them open means a disabled
                # account keeps working until its token happens to expire.
                store.conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])

        for field in ("name", "affiliation"):
            if field in payload:
                store.conn.execute(f"UPDATE users SET {field}=? WHERE id=?",
                                   [str(payload[field] or "").strip(), user_id])

        if "email" in payload:
            try:
                store.set_email(user_id, str(payload["email"] or ""))
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc

        if payload.get("password"):
            if len(str(payload["password"])) < 10:
                raise HTTPException(
                    400, "Choose a password of at least 10 characters.")
            store.set_password(user_id, str(payload["password"]))
            if not own:
                # Someone else chose it, so it must not stay.
                store.conn.execute(
                    "UPDATE users SET must_change_password=TRUE WHERE id=?",
                    [user_id])
                store.conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])

        log.info("admin %s updated account %s", caller.email, user["email"])
        return _user_out(store.get_user(user_id))

    # ── projects and membership ───────────────────────────────────────────

    @router.post("/projects")
    async def create_project(payload: dict,
                             caller: acc.Caller = Depends(current_caller)):
        name = str(payload.get("name") or "").strip()
        if not name:
            raise HTTPException(400, "A project needs a name.")
        owner = str(payload.get("owner_id") or caller.user_id)
        if not store.get_user(owner):
            raise HTTPException(400, "No such owner")
        p = store.create_project(name=name, owner_id=owner,
                                 description=str(payload.get("description") or ""))
        return {**p, "members": store.list_members(p["id"]), "evaluation_count": 0}

    @router.patch("/projects/{project_id}")
    async def update_project(project_id: str, payload: dict):
        if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                  [project_id]).fetchone():
            raise HTTPException(404, "No such project")
        for field in ("name", "description"):
            if field in payload:
                store.conn.execute(f"UPDATE projects SET {field}=? WHERE id=?",
                                   [str(payload[field] or "").strip(), project_id])
        return {"ok": True}

    @router.post("/projects/{project_id}/members")
    async def grant(project_id: str, payload: dict,
                    caller: acc.Caller = Depends(current_caller)):
        """Grant or change one person's rights on one project."""
        if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                  [project_id]).fetchone():
            raise HTTPException(404, "No such project")
        user_id = str(payload.get("user_id") or "")
        if not store.get_user(user_id):
            raise HTTPException(404, "No such user")
        try:
            store.set_membership(project_id=project_id, user_id=user_id,
                                 rights=str(payload.get("rights") or ""),
                                 granted_by=caller.user_id)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"members": store.list_members(project_id)}

    @router.delete("/projects/{project_id}/members/{user_id}")
    async def revoke(project_id: str, user_id: str):
        row = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
                                 [project_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such project")
        if row[0] == user_id:
            raise HTTPException(
                400, "The owner's access cannot be revoked. Transfer ownership "
                     "first, otherwise the project has no one responsible for it.")
        store.revoke_membership(project_id, user_id)
        return {"members": store.list_members(project_id)}

    @router.delete("/users/{user_id}")
    async def delete_user(user_id: str,
                          caller: acc.Caller = Depends(current_caller)):
        """Remove an account permanently.

        Refused in two cases, both because the alternative loses something
        that is not the account's to lose:

        * your own account — there would be no way back in;
        * an account that owns a project — the project would be left with
          nobody responsible for it, so transfer or delete those first.

        Disabling is the reversible option and is usually the right one: it
        ends every live session and blocks sign-in while keeping the record
        of who did what. What this does NOT delete is the audit trail —
        user_validations rows survive, because an assessment's history of
        accepted and rejected evidence is a property of the assessment, not
        of whether the reviewer still has an account.
        """
        user = store.get_user(user_id)
        if not user:
            raise HTTPException(404, "No such user")
        if user_id == caller.user_id:
            raise HTTPException(
                400, "You cannot delete your own account. Another "
                     "administrator has to do it.")
        owned = store.conn.execute(
            "SELECT name FROM projects WHERE owner_id=?", [user_id]).fetchall()
        if owned:
            names = ", ".join(r[0] for r in owned)
            raise HTTPException(
                400, f"{user['name']} owns {len(owned)} project(s): {names}. "
                     f"Delete them or transfer ownership before deleting the "
                     f"account \u2014 a project with no owner has nobody "
                     f"responsible for it.")
        store.conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])
        store.conn.execute("DELETE FROM project_members WHERE user_id=?", [user_id])
        store.conn.execute("DELETE FROM users WHERE id=?", [user_id])
        log.info("admin %s DELETED account %s", caller.email, user["email"])
        return {"ok": True, "deleted": user["email"],
                "note": ("The account is gone. Its review history on existing "
                         "assessments is kept, because that is part of the "
                         "assessment record.")}

    @router.delete("/projects/{project_id}")
    async def delete_project(project_id: str,
                             caller: acc.Caller = Depends(current_caller)):
        """Remove a project. Refused while it still holds assessments.

        Deleting a project that holds work would orphan the assessments
        inside it — they would belong to no project and appear in nobody's
        list, which is indistinguishable from having been destroyed. Move
        them first, in the Assessments tab; then the project is empty and
        deleting it costs nothing.

        The Legacy project cannot be deleted at all: it is where an
        assessment with no project of its own lands.
        """
        row = store.conn.execute(
            "SELECT name FROM projects WHERE id=?", [project_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such project")
        if row[0] == "Legacy":
            raise HTTPException(
                400, "The Legacy project cannot be deleted. It is where an "
                     "assessment with no project of its own is kept.")
        held = store.conn.execute(
            "SELECT COUNT(*) FROM evaluations WHERE project_id=?",
            [project_id]).fetchone()[0]
        if held:
            raise HTTPException(
                400, f"'{row[0]}' still holds {held} assessment(s). Move them "
                     f"to another project first — deleting the project would "
                     f"leave them in none, which is the same as losing them.")
        store.conn.execute("DELETE FROM project_members WHERE project_id=?",
                           [project_id])
        store.conn.execute("DELETE FROM projects WHERE id=?", [project_id])
        log.info("admin %s DELETED project %s", caller.email, row[0])
        return {"ok": True, "deleted": row[0]}

    def _check_projects(ids: list[str]) -> list[str]:
        wanted = [str(p) for p in dict.fromkeys(ids) if p]
        if not wanted:
            raise HTTPException(
                400, "An assessment must be available in at least one project.")
        for pid in wanted:
            if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                      [pid]).fetchone():
                raise HTTPException(404, f"No such project: {pid}")
        return wanted

    @router.patch("/evaluations/{eval_id}/project")
    async def set_evaluation_projects(eval_id: str, payload: dict,
                                      caller: acc.Caller = Depends(current_caller)):
        """Which projects this assessment is available in.

        Takes ``project_ids`` (a set) or ``project_id`` (one), the second
        being the older shape kept so existing callers keep working. An
        assessment shared into several projects is ONE assessment: the same
        record, the same statements, the same review history, visible from
        each. Copying it per project would give each a drifting version of
        the same evidence.
        """
        ids = payload.get("project_ids")
        if ids is None:
            ids = [payload.get("project_id")]
        wanted = _check_projects(list(ids))
        if not store.conn.execute("SELECT 1 FROM evaluations WHERE id=?",
                                  [eval_id]).fetchone():
            raise HTTPException(404, "No such assessment")
        store.set_evaluation_projects(eval_id, wanted, added_by=caller.user_id)
        return {"ok": True, "project_ids": wanted}

    @router.patch("/kers/{ker_id}/projects")
    async def set_ker_projects(ker_id: str, payload: dict,
                               caller: acc.Caller = Depends(current_caller)):
        """Apply one set of projects to EVERY version of a relationship.

        The card in PonderDB is a relationship, not a run, and sharing is
        almost always meant at that level: a project that should see KER 302
        should see its versions, not whichever one happened to be edited.
        """
        wanted = _check_projects(list(payload.get("project_ids") or []))
        rows = store.conn.execute(
            "SELECT id FROM evaluations WHERE ker_id=?", [ker_id]).fetchall()
        if not rows:
            raise HTTPException(404, "No assessments for that relationship")
        for (eid,) in rows:
            store.set_evaluation_projects(eid, wanted, added_by=caller.user_id)
        return {"ok": True, "ker_id": ker_id, "versions": len(rows),
                "project_ids": wanted}

    @router.delete("/kers/{ker_id}")
    async def delete_ker(ker_id: str, caller: acc.Caller = Depends(current_caller)):
        """Delete EVERY version of one relationship. Statements are kept.

        Same rule as deleting a single assessment: the records go, the bank
        statements and the accept/reject history stay. Offered because a
        relationship assessed eleven times is eleven rows to remove one at a
        time, and a reader who wants it gone wants all of it gone.
        """
        rows = store.conn.execute(
            "SELECT id FROM evaluations WHERE ker_id=?", [ker_id]).fetchall()
        if not rows:
            raise HTTPException(404, "No assessments for that relationship")
        for (eid,) in rows:
            store.conn.execute(
                "DELETE FROM evaluation_projects WHERE evaluation_id=?", [eid])
            store.conn.execute(
                "DELETE FROM grounded_statements WHERE evaluation_id=?", [eid])
            store.conn.execute("DELETE FROM evaluations WHERE id=?", [eid])
        log.info("admin %s DELETED all %d versions of KER %s",
                 caller.email, len(rows), ker_id)
        return {"ok": True, "ker_id": ker_id, "deleted_versions": len(rows),
                "note": ("Every version is gone. The statements extracted for "
                         "them remain in the bank.")}

    @router.delete("/evaluations/{eval_id}")
    async def delete_evaluation(eval_id: str,
                                caller: acc.Caller = Depends(current_caller)):
        """Remove a stored assessment. STATEMENTS ARE NEVER DELETED.

        What goes: the evaluation record, and the per-run copy of its
        statements in ``grounded_statements`` — that table carries a foreign
        key to the evaluation and is part of the record rather than a thing of
        its own.

        What stays, deliberately: every ``statement_bank`` entry cut from this
        run, and every accept or reject recorded against it. A bank statement
        is evidence read out of a published paper — a verbatim span with its
        PMCID — and the paper does not stop existing because an assessment of
        it was deleted. Removing them would silently shrink the evidence
        available to every future assessment, and would destroy review work
        done by people other than whoever pressed delete.

        The consequence, stated rather than hidden: a surviving bank entry
        names an ``evaluation_id`` that no longer resolves. Its provenance as
        evidence — the paper, the span, the quote — is intact; its provenance
        as "extracted during run X" is not.
        """
        row = store.conn.execute(
            "SELECT ker_id, version FROM evaluations WHERE id=?",
            [eval_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such assessment")
        kept = {
            "bank_statements": store.conn.execute(
                "SELECT COUNT(*) FROM statement_bank WHERE evaluation_id=?",
                [eval_id]).fetchone()[0],
            "validations": store.conn.execute(
                "SELECT COUNT(*) FROM user_validations WHERE evaluation_id=?",
                [eval_id]).fetchone()[0],
        }
        store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id=?",
                           [eval_id])
        store.conn.execute("DELETE FROM grounded_statements WHERE evaluation_id=?",
                           [eval_id])
        store.conn.execute("DELETE FROM evaluations WHERE id=?", [eval_id])
        log.info("admin %s DELETED assessment %s (KER %s v%s); kept %d bank "
                 "statements and %d validations",
                 caller.email, eval_id, row[0], row[1],
                 kept["bank_statements"], kept["validations"])
        return {"ok": True, "deleted": eval_id, "ker_id": row[0],
                "version": row[1], "kept": kept,
                "note": ("The assessment is gone. Its statements stay in the "
                         "bank and remain available to other assessments, and "
                         "the accept/reject history is kept.")}

    @router.delete("/statements/{statement_id}")
    async def delete_statement(statement_id: str,
                               caller: acc.Caller = Depends(current_caller)):
        """Remove one statement from the bank.

        This removes it from REUSE, not from the assessment it was extracted
        for: the stored record keeps its own copy, because deleting evidence
        out of a finished assessment would change what was concluded without
        changing the conclusion.
        """
        row = store.conn.execute(
            "SELECT evaluation_id FROM statement_bank WHERE statement_id=?",
            [statement_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such statement in the bank")
        store.conn.execute("DELETE FROM statement_bank WHERE statement_id=?",
                           [statement_id])
        log.info("admin %s removed bank statement %s", caller.email, statement_id)
        return {"ok": True, "deleted": statement_id,
                "note": ("Removed from the bank, so it will not be reused. The "
                         "assessment it was extracted for is unchanged.")}

    @router.patch("/statements/{statement_id}")
    async def update_statement(statement_id: str, payload: dict):
        """Set a bank statement's validation status.

        Status only. The claim and the quote are not editable here and will
        not be: the quote is a verbatim span from a paper, checked against the
        indexed text when it was stored, and an edited quote is no longer
        evidence of anything.
        """
        allowed = {"accepted", "rejected", "pending", "unresolved"}
        status = str(payload.get("validation_status") or "").strip().lower()
        if status not in allowed:
            raise HTTPException(
                400, f"validation_status must be one of {sorted(allowed)}")
        if not store.conn.execute(
                "SELECT 1 FROM statement_bank WHERE statement_id=?",
                [statement_id]).fetchone():
            raise HTTPException(404, "No such statement in the bank")
        store.conn.execute(
            "UPDATE statement_bank SET validation_status=? WHERE statement_id=?",
            [status, statement_id])
        return {"ok": True, "statement_id": statement_id,
                "validation_status": status}

    @router.get("/rights")
    async def get_rights():
        """The capability matrix, with everything the editor needs to draw it."""
        matrix = store.capability_matrix()
        return {
            "rights": list(acc.RIGHTS),
            "capabilities": [{"key": k, "label": label}
                             for k, label in acc.CAPABILITIES],
            "matrix": {k: sorted(v) for k, v in matrix.items()},
            "defaults": {k: sorted(v) for k, v in acc.DEFAULT_CAN.items()},
            "rights_labels": acc.RIGHTS_LABEL,
            #: No cell is locked; these describe consequences instead.
            "warnings": acc.matrix_warnings(matrix),
            "note": ("A project's creator holds full access on it and is its "
                     "project administrator. That is a rights level inside one "
                     "project, not a system role: it carries no access to "
                     "other projects and no access to user accounts."),
        }

    @router.put("/rights")
    async def put_rights(payload: dict,
                         caller: acc.Caller = Depends(current_caller)):
        """Replace the matrix. Takes effect on the next request, everywhere.

        There is no second copy to update: the policy middleware reads this
        table on each request and the interface asks the same endpoint for
        what to show, so an edit here changes enforcement and appearance
        together.

        With ``"dry_run": true`` nothing is saved: the draft is checked and
        its warnings returned. The editor calls this on every tick, so the
        consequences it shows are the server's own reading of the draft, not
        a second set of rules kept in the browser.
        """
        draft = payload.get("matrix") or {}
        try:
            checked = acc.validate_matrix(draft)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        warnings = acc.matrix_warnings(checked)
        if payload.get("dry_run"):
            return {"ok": True, "saved": False, "warnings": warnings}
        saved = store.set_capability_matrix(draft, updated_by=caller.user_id)
        log.info("admin %s changed the capability matrix", caller.email)
        return {"ok": True, "saved": True, "matrix": saved, "warnings": warnings}

    # ── the signed-in view of the same data ───────────────────────────────

    plain = APIRouter(tags=["projects"])

    @plain.get("/projects")
    async def my_projects(caller: acc.Caller = Depends(current_caller)):
        """The projects the caller may open, with the rights they hold.

        The picker reads this. An admin sees every project, at full rights,
        because that is what the policy already grants them — showing a
        shorter list here than the backend will honour would be a lie that
        only becomes visible when something unexpectedly works.
        """
        rows = (store.list_projects(None) if caller.is_admin
                else store.list_projects(caller.user_id))
        return {"projects": rows, "is_admin": caller.is_admin}

    @plain.get("/capabilities")
    async def capabilities(caller: acc.Caller = Depends(current_caller)):
        """The matrix, for the interface to hide what it should not offer.

        Served to any signed-in caller because it is the rule, not a secret,
        and because the alternative is the frontend keeping its own copy —
        which is how a button appears for someone the server will refuse.
        """
        matrix = store.capability_matrix()
        return {
            "matrix": {k: sorted(v) for k, v in matrix.items()},
            "capabilities": [{"key": k, "label": label}
                             for k, label in acc.CAPABILITIES],
            "is_admin": caller.is_admin,
        }

    @plain.post("/projects")
    async def create_own_project(payload: dict,
                                 caller: acc.Caller = Depends(current_caller)):
        """Any signed-in user may start a project and administers it.

        The creator becomes the owner with full rights — the PROJECT
        administrator. That is a rights level inside one project and nothing
        more: it carries no access to other projects, and none at all to user
        accounts, which remain the system administrator's.
        """
        name = str(payload.get("name") or "").strip()
        if not name:
            raise HTTPException(400, "A project needs a name.")
        p = store.create_project(name=name, owner_id=caller.user_id,
                                 description=str(payload.get("description") or ""))
        log.info("%s created project %s", caller.email, name)
        return {**p, "rights": acc.FULL,
                "members": store.list_members(p["id"]), "evaluation_count": 0}

    @plain.post("/projects/{project_id}/members")
    async def grant_on_own_project(project_id: str, payload: dict,
                                   caller: acc.Caller = Depends(current_caller)):
        """Give someone access to a project you administer.

        By EMAIL rather than from a list of accounts: a project administrator
        is an ordinary user and has no business browsing the installation's
        user register. The middleware has already checked they hold
        ``administer`` on this project.

        The owner's own rights cannot be changed here — that would let a
        project administrator demote themselves out of their own project, and
        only the system administrator could put it back.
        """
        rights = str(payload.get("rights") or "")
        email = str(payload.get("email") or "").strip().lower()
        user = (store.get_user_by_email(email) if email
                else store.get_user(str(payload.get("user_id") or "")))
        if not user:
            raise HTTPException(
                404, "No account with that address. Accounts are created by "
                     "the system administrator.")
        if user.get("disabled"):
            raise HTTPException(400, "That account is disabled.")
        owner = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
                                   [project_id]).fetchone()
        if owner and owner[0] == user["id"]:
            raise HTTPException(
                400, "The project's owner holds full access on it and that "
                     "cannot be changed here.")
        try:
            store.set_membership(project_id=project_id, user_id=user["id"],
                                 rights=rights, granted_by=caller.user_id)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"members": store.list_members(project_id)}

    @plain.delete("/projects/{project_id}/members/{user_id}")
    async def revoke_on_own_project(project_id: str, user_id: str):
        """Remove someone from a project you administer. Not the owner."""
        owner = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
                                   [project_id]).fetchone()
        if not owner:
            raise HTTPException(404, "No such project")
        if owner[0] == user_id:
            raise HTTPException(
                400, "The owner's access cannot be revoked. Transfer "
                     "ownership first, otherwise the project has no one "
                     "responsible for it.")
        store.revoke_membership(project_id, user_id)
        return {"members": store.list_members(project_id)}

    @plain.get("/projects/{project_id}/members")
    async def project_members(project_id: str):
        """Who else is on this project, and at what rights.

        Readable by any member, not just an administrator: people sharing a
        project need to know who they are sharing it with, and the list
        carries no credential — name, email, affiliation and rights level.
        The policy middleware has already established membership from the
        project_id in the path.
        """
        if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                  [project_id]).fetchone():
            raise HTTPException(404, "No such project")
        return {"members": store.list_members(project_id)}

    return router, plain
