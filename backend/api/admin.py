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

import asyncio
import hashlib
import logging
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from backend.api import throttle
from backend.store import accounts as acc

log = logging.getLogger("ponder.admin")

#: Members a creator may add when starting a project, and the rights they may
#: give. "full" includes administer, which stays with administrators.
MAX_NEW_MEMBERS = 20
CREATION_RIGHTS = (acc.READ_ONLY, acc.CURATOR)
#: One text for every refused person, so it cannot tell a missing account from
#: one the creator does not share a project with.
NOT_SHARED = "Choose from people you share a project with."


class _Sink:
    """A write-only buffer the zip writer fills and the stream drains, so the
    archive is produced chunk by chunk and never held whole."""

    def __init__(self) -> None:
        self._chunks: list[bytes] = []

    def write(self, data: bytes) -> int:
        self._chunks.append(bytes(data))
        return len(data)

    def flush(self) -> None:
        pass

    def drain(self) -> bytes:
        out, self._chunks = b"".join(self._chunks), []
        return out


def _zip_stream(directory: str, top: str, names: list[str]):
    """A zip of ``names`` from ``directory`` (entries under ``top/``), as an
    iterator of chunks. Every file is checked (a plain name, a regular file, no
    symlink) and OPENED here, before the response starts: a backup pruned
    meanwhile fails as an error, not as a truncated 200. Raises ValueError."""
    import stat
    import zipfile
    files = []
    try:
        for fname in names:
            path = os.path.join(directory, fname)
            if (fname != os.path.basename(fname) or os.path.islink(path)
                    or not stat.S_ISREG(os.lstat(path).st_mode)):
                raise ValueError(f"{fname} is not a plain backup file")
            files.append((fname, open(path, "rb")))
    except (OSError, ValueError):
        for _n, fh in files:
            fh.close()
        raise

    def chunks():
        sink = _Sink()
        try:
            with zipfile.ZipFile(sink, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
                for fname, src in files:
                    info = zipfile.ZipInfo(f"{top}/{fname}")
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o600 << 16
                    with zf.open(info, "w", force_zip64=True) as out:
                        for chunk in iter(lambda: src.read(1 << 20), b""):
                            out.write(chunk)
                            yield sink.drain()
            yield sink.drain()
        finally:
            for _n, fh in files:
                fh.close()
    return chunks()


def make_admin(store, current_caller, require_admin, public_user, jobs=None):
    """Build the admin router plus the signed-in project listing."""
    router = APIRouter(prefix="/admin", tags=["admin"],
                       dependencies=[Depends(require_admin)])

    def _memberships(user_id: str) -> list[dict]:
        return [{"project_id": p["id"], "name": p["name"], "rights": p["rights"]}
                for p in store.list_projects(user_id)]

    def _user_out(row: dict) -> dict:
        out = public_user(row, for_admin=True)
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
        # NS-09. An account created by an ORCID sign-in appears without
        # anybody being told, so the console says how many are waiting. A
        # queue nobody is shown is a queue that is never worked.
        waiting = [u for u in users if u.get("role") == acc.PENDING]
        return {"users": users, "projects": projects,
                "evaluations": evaluations,
                "pending_accounts": len(waiting),
                "pending_notice": (
                    f"{len(waiting)} account(s) are waiting for approval."
                    if waiting else ""),
                "api_keys_shown": False,
                "note": ("API keys are never shown here, including to an "
                         "administrator. Only whether one is saved.")}

    @router.get("/performance")
    async def performance(part: str = Query("period", pattern="^(status|period|indicators|usage|maintenance)$"),
                          range: str = Query("7d", pattern="^(24h|7d|30d|all)$")):
        """Platform health. ``part=status`` is the live part (sources, capacity,
        queue, last 24 h, spend today, alerts); ``part=period`` is the aggregates
        for ``range``; ``indicators`` (stored work, evidence, downloads), ``usage``
        (accounts, sign-ins, runs, votes, projects) and ``maintenance`` (backups,
        database size, reference data) are counts that ignore ``range``.

        Administrators only, by the router dependency and the policy table.
        Users appear by display name, never by address; no key or paper text
        is in the payload. Dollars are estimates from token counts.
        """
        from backend import platform_report
        from backend.perf_report import build_period, build_status
        if part == "status":
            return await asyncio.to_thread(build_status, store, jobs or {})
        if part in ("indicators", "usage", "maintenance"):
            return await asyncio.to_thread(getattr(platform_report, f"build_{part}"), store)
        return await asyncio.to_thread(build_period, store, range)

    # ── users ─────────────────────────────────────────────────────────────

    def _etag(row: dict) -> str:
        """A weak validator for one account (NS-10, owner decision 7A-04).

        Assumption: 7A-04 is unanswered, so this takes option (a), an ETag in
        the header rather than a ``version`` field in the body.
        Derived from everything an administrator can change, credential
        columns included, so a password reset moves it; only the digest
        leaves the server, never the hash that went into it.
        """
        parts = [row.get(k) for k in (
            "name", "email", "affiliation", "role", "disabled",
            "must_change_password", "password_hash", "password_salt",
            "api_key_encrypted")]
        parts.append(sorted((m["project_id"], m["rights"])
                            for m in _memberships(row["id"])))
        digest = hashlib.sha256(repr(parts).encode("utf-8")).hexdigest()[:24]
        return f'W/"{digest}"'

    @router.get("/users/{user_id}")
    async def get_user(user_id: str, response: Response):
        """One account, as the edit drawer reads it, with its ETag (NS-10).

        Same ``admin`` tier as the other /admin/users routes, enforced by the
        router dependency and the policy table. Goes through ``_user_out``, so
        there is no password hash, salt or API key here, only
        ``has_saved_api_key``.
        """
        user = store.get_user(user_id)
        if not user:
            raise HTTPException(404, "No such user")
        response.headers["ETag"] = _etag(user)
        return _user_out(user)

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
        log.info("admin %s created user %s (%s)", caller.user_id, user["id"], role)
        return _user_out(store.get_user(user["id"]))

    def _audit(caller, action, kind, subject_id, **kw):
        return acc.record_audit(store.conn, actor=caller, action=action,
                                subject_kind=kind, subject_id=subject_id, **kw)

    def _revoke_all_memberships(user_id: str, caller, why: str) -> int:
        """End every project membership an account holds, at once.

        Called on disable, rejection and demotion (NS-05). Leaving the rows in
        place meant a disabled account that was re-enabled silently regained
        access it had been removed from, and a rejected account kept whatever
        it had been granted while it was pending.
        """
        rows = store.conn.execute(
            "SELECT project_id, rights FROM project_members WHERE user_id=?",
            [user_id]).fetchall()
        for project_id, rights in rows:
            _audit(caller, "membership.revoke", "membership",
                   f"{project_id}:{user_id}", field="rights",
                   before=rights, after=None, note=why)
        store.conn.execute("DELETE FROM project_members WHERE user_id=?",
                           [user_id])
        return len(rows)

    @router.patch("/users/{user_id}")
    async def update_user(user_id: str, payload: dict, request: Request,
                          response: Response,
                          caller: acc.Caller = Depends(current_caller)):
        """Change one account. All of it, or none of it.

        Three properties, each of which the previous version did not have.

        **Transactional.** The old handler ran one UPDATE per field as it went,
        so a request that set a role and then failed validating an email left
        the role changed and reported an error. A caller cannot tell which half
        happened, and neither can the trail.

        **Audited.** Every mutation writes a row naming the field, the value
        before and the value after. Not the password: the trail says
        "changed", because an audit trail holding old passwords is a
        credential store under another name.

        **Guarded against emptying the installation.** The last enabled
        administrator cannot be demoted, disabled or (below) deleted. The old
        guard refused only your OWN demotion, which stopped nothing: two
        administrators could demote each other in either order, and one
        administrator could disable the only other one and then themselves.
        """
        user = store.get_user(user_id)
        if not user:
            raise HTTPException(404, "No such user")
        # NS-10. Optional on purpose: the console's role select and disable
        # toggle send none. A client that sends one gets the stale check.
        sent = request.headers.get("if-match")
        if sent and sent.strip() != "*" and sent.strip() != _etag(user):
            raise HTTPException(
                409, "This account was changed by someone else since you "
                     "opened it. Reload to see the current values.")
        own = user_id == caller.user_id
        changes: list[tuple[str, str, object, object]] = []

        role = None
        if "role" in payload:
            role = str(payload["role"] or "").strip().lower()
            if role not in acc.ROLES:
                raise HTTPException(
                    400, f"role must be one of {', '.join(acc.ROLES)}")
            if own and role != acc.ADMIN:
                raise HTTPException(
                    400, "You cannot remove your own administrator role. "
                         "Promote another account first, then have them "
                         "demote this one.")
            if (user["role"] == acc.ADMIN and role != acc.ADMIN
                    and acc.count_admins(store.conn, excluding=user_id) == 0):
                raise HTTPException(
                    400, "This is the last enabled administrator. Promote "
                         "another account before demoting this one, otherwise "
                         "nobody can approve accounts or change settings.")

        disabled = None
        if "disabled" in payload:
            disabled = bool(payload["disabled"])
            if own and disabled:
                raise HTTPException(400, "You cannot disable your own account.")
            if (disabled and user["role"] == acc.ADMIN
                    and acc.count_admins(store.conn, excluding=user_id) == 0):
                raise HTTPException(
                    400, "This is the last enabled administrator. Disabling "
                         "it would leave the installation with no way in.")

        new_email = None
        if "email" in payload:
            # Validated BEFORE anything is written, because the change itself
            # cannot be made inside a transaction (see below) and a refusal
            # discovered afterwards would be a refusal that had already taken
            # effect in part.
            new_email = str(payload["email"] or "").strip().lower()
            if not new_email or "@" not in new_email:
                raise HTTPException(400, "That is not an email address.")
            clash = store.get_user_by_email(new_email)
            if clash and clash["id"] != user_id:
                raise HTTPException(
                    400, "An account with that email already exists")

        if payload.get("password"):
            throttle.guard("admin_password_reset", request=request,
                           account=user["email"])
            if len(str(payload["password"])) < 10:
                raise HTTPException(
                    400, "Choose a password of at least 10 characters.")

        # ── one transaction from here ────────────────────────────────────
        store.conn.begin()
        try:
            if role is not None and role != user["role"]:
                store.conn.execute("UPDATE users SET role=? WHERE id=?",
                                   [role, user_id])
                changes.append(("user.role", "role", user["role"], role))
                if role in (acc.USER, acc.ADMIN) and not acc.is_approved(
                        user["role"]):
                    store.conn.execute(
                        "UPDATE users SET approved_at=?, approved_by=? "
                        "WHERE id=?",
                        [datetime.now(timezone.utc), caller.user_id, user_id])
                    changes.append(("user.approve", "role", user["role"], role))
                if role == acc.REJECTED:
                    # A refused account keeps nothing it was granted while it
                    # was pending, and its live sessions end now.
                    _revoke_all_memberships(user_id, caller, "account rejected")
                    store.revoke_user_sessions(user_id)
                    changes.append(("user.reject", "role", user["role"], role))
                if user["role"] == acc.ADMIN and role != acc.ADMIN:
                    changes.append(("user.role", "admin", True, False))

            if disabled is not None and bool(user.get("disabled")) != disabled:
                store.conn.execute("UPDATE users SET disabled=? WHERE id=?",
                                   [disabled, user_id])
                changes.append(("user.disable" if disabled else "user.enable",
                                "disabled", bool(user.get("disabled")),
                                disabled))
                if disabled:
                    # Revoke live sessions AND memberships. Leaving either
                    # means a disabled account keeps working until its token
                    # expires, and regains its projects when re-enabled.
                    store.revoke_user_sessions(user_id)
                    _revoke_all_memberships(user_id, caller,
                                            "account disabled")

            for field in ("name", "affiliation"):
                if field in payload:
                    value = str(payload[field] or "").strip()
                    if value != (user.get(field) or ""):
                        store.conn.execute(
                            f"UPDATE users SET {field}=? WHERE id=?",
                            [value, user_id])
                        changes.append(("user.profile", field,
                                        user.get(field), value))

            if payload.get("password"):
                store.set_password(user_id, str(payload["password"]))
                # The VALUES are never recorded, only that it happened.
                changes.append(("user.password", "password_hash",
                                "(not recorded)", "changed"))
                if not own:
                    store.conn.execute(
                        "UPDATE users SET must_change_password=TRUE WHERE id=?",
                        [user_id])
                    store.revoke_user_sessions(user_id)

            for action, field, before, after in changes:
                _audit(caller, action, "user", user_id, field=field,
                       before=before, after=after)
            store.conn.commit()
        except Exception:
            # Including the HTTPExceptions raised above: a refused PATCH must
            # leave the account exactly as it was, not half-applied.
            store.conn.rollback()
            raise

        if new_email and new_email != user["email"]:
            # Deliberately outside the transaction, and last. ``email`` is
            # UNIQUE and both sessions and project_members reference the user,
            # and DuckDB validates a foreign key against the state at
            # TRANSACTION START — so lifting the references and updating the
            # row in one transaction fails however it is ordered. The store's
            # set_email therefore needs autocommit, which means this one field
            # cannot join the transaction above.
            #
            # It runs last so that the atomicity that can be had is had: a
            # refusal anywhere leaves the account untouched, and the only
            # failure that could now split the change is an infrastructure one,
            # the address having been checked for a clash before a single write.
            try:
                store.set_email(user_id, new_email)
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
            _audit(caller, "user.email", "user", user_id, field="email",
                   before=user["email"], after=new_email,
                   note="applied outside the transaction; see the comment in "
                        "update_user")
            changes.append(("user.email", "email", user["email"], new_email))

        log.info("admin %s updated account %s (%d change(s))",
                 caller.user_id, user_id, len(changes))
        fresh = store.get_user(user_id)
        response.headers["ETag"] = _etag(fresh)
        return _user_out(fresh)

    @router.post("/users/{user_id}/approve")
    async def approve_user(user_id: str,
                           caller: acc.Caller = Depends(current_caller)):
        """Admit a pending account to the installation (NS-01, NS-04).

        A route of its own rather than a role PATCH, because approval is the
        act an administrator is asked to perform and the console should not
        have to know that it is spelled ``role=user``.
        """
        return await _set_role(user_id, acc.USER, caller, "user.approve")

    @router.post("/users/{user_id}/reject")
    async def reject_user(user_id: str,
                          caller: acc.Caller = Depends(current_caller)):
        """Refuse a pending account. The row is kept, not deleted.

        Deleting it would let the same person sign in again and arrive as a
        fresh pending account, which is a refusal that refuses nothing.
        """
        return await _set_role(user_id, acc.REJECTED, caller, "user.reject")

    async def _set_role(user_id: str, role: str, caller, action: str):
        user = store.get_user(user_id)
        if not user:
            raise HTTPException(404, "No such user")
        if user["role"] == role:
            return _user_out(user)
        if (user["role"] == acc.ADMIN
                and acc.count_admins(store.conn, excluding=user_id) == 0):
            raise HTTPException(
                400, "This is the last enabled administrator.")
        store.conn.begin()
        try:
            store.conn.execute("UPDATE users SET role=? WHERE id=?",
                               [role, user_id])
            if acc.is_approved(role):
                store.conn.execute(
                    "UPDATE users SET approved_at=?, approved_by=? WHERE id=?",
                    [datetime.now(timezone.utc), caller.user_id, user_id])
            else:
                _revoke_all_memberships(user_id, caller, f"role set to {role}")
                store.revoke_user_sessions(user_id)
            _audit(caller, action, "user", user_id, field="role",
                   before=user["role"], after=role)
            store.conn.commit()
        except Exception:
            store.conn.rollback()
            raise
        return _user_out(store.get_user(user_id))

    @router.get("/membership-requests")
    async def list_membership_requests(status: str = "pending"):
        rows = store.conn.execute(
            "SELECT r.id, r.project_id, p.name, r.user_id, u.name, u.email, "
            "r.rights_asked, r.reason, r.status, "
            "CAST(r.requested_at AS VARCHAR) "
            "FROM membership_requests r "
            "LEFT JOIN projects p ON p.id = r.project_id "
            "LEFT JOIN users u ON u.id = r.user_id "
            "WHERE r.status = ? ORDER BY r.requested_at DESC", [status]
        ).fetchall()
        cols = ("id", "project_id", "project_name", "user_id", "user_name",
                "user_email", "rights_asked", "reason", "status",
                "requested_at")
        return {"requests": [dict(zip(cols, r)) for r in rows]}

    @router.post("/membership-requests/{request_id}")
    async def decide_membership_request(
            request_id: str, payload: dict,
            caller: acc.Caller = Depends(current_caller)):
        """Grant or refuse one request. The only way a membership is created
        other than an administrator granting one directly."""
        row = store.conn.execute(
            "SELECT project_id, user_id, rights_asked, status "
            "FROM membership_requests WHERE id=?", [request_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such request")
        project_id, user_id, asked, status = row
        if status != "pending":
            raise HTTPException(409, f"That request was already {status}.")
        grant = bool(payload.get("grant"))
        rights = str(payload.get("rights") or asked)
        store.conn.begin()
        try:
            if grant:
                store.set_membership(project_id=project_id, user_id=user_id,
                                     rights=rights, granted_by=caller.user_id)
                acc.record_audit(
                    store.conn, actor=caller, action="membership.grant",
                    subject_kind="membership",
                    subject_id=f"{project_id}:{user_id}", field="rights",
                    before=None, after=rights, note="request " + request_id)
            store.conn.execute(
                "UPDATE membership_requests SET status=?, decided_at=?, "
                "decided_by=? WHERE id=?",
                ["granted" if grant else "refused",
                 datetime.now(timezone.utc), caller.user_id, request_id])
            store.conn.commit()
        except Exception:
            store.conn.rollback()
            raise
        return {"ok": True, "granted": grant}

    @router.get("/audit")
    async def read_audit(limit: int = 200, subject_id: str | None = None):
        """The trail, newest first. Read only — there is no route that writes,
        updates or deletes a row here from outside this module.

        Paginated by a cap rather than by offset: the console shows the recent
        end, and an unbounded read of an append-only table grows without limit.
        """
        limit = max(1, min(int(limit), 1000))
        sql = ("SELECT id, CAST(occurred_at AS VARCHAR), actor_id, actor_name, "
               "actor_email, actor_orcid, action, subject_kind, subject_id, "
               "field, before_value, after_value, note FROM admin_audit ")
        params: list = []
        if subject_id:
            sql += "WHERE subject_id=? "
            params.append(subject_id)
        sql += "ORDER BY occurred_at DESC LIMIT ?"
        params.append(limit)
        cols = ("id", "at", "actor_id", "actor_name", "actor_email",
                "actor_orcid", "action", "subject_kind", "subject_id", "field",
                "before", "after", "note")
        rows = [dict(zip(cols, r))
                for r in store.conn.execute(sql, params).fetchall()]
        return {"entries": rows, "count": len(rows),
                "note": ("Append-only. Entries are never edited or removed, "
                         "including when the account they name is deleted.")}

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
        acc.record_audit(store.conn, actor=caller, action="project.create",
                         subject_kind="project", subject_id=p["id"],
                         field="name", after=name)
        return {**p, "members": store.list_members(p["id"]),
                "evaluation_count": 0}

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
        before = store.rights_for(user_id, project_id)
        try:
            store.set_membership(project_id=project_id, user_id=user_id,
                                 rights=str(payload.get("rights") or ""),
                                 granted_by=caller.user_id)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        acc.record_audit(store.conn, actor=caller, action="membership.grant",
                         subject_kind="membership",
                         subject_id=f"{project_id}:{user_id}", field="rights",
                         before=before, after=str(payload.get("rights") or ""))
        return {"members": store.list_members(project_id)}

    @router.delete("/projects/{project_id}/members/{user_id}")
    async def revoke(project_id: str, user_id: str,
                     caller: acc.Caller = Depends(current_caller)):
        row = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
                                 [project_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such project")
        if row[0] == user_id:
            raise HTTPException(
                400, "The owner's access cannot be revoked. Transfer ownership "
                     "first, otherwise the project has no one responsible for it.")
        before = store.rights_for(user_id, project_id)
        store.revoke_membership(project_id, user_id)
        acc.record_audit(store.conn, actor=caller, action="membership.revoke",
                         subject_kind="membership",
                         subject_id=f"{project_id}:{user_id}", field="rights",
                         before=before, after=None)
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
        if (user["role"] == acc.ADMIN
                and acc.count_admins(store.conn, excluding=user_id) == 0):
            raise HTTPException(
                400, "This is the last enabled administrator. Promote another "
                     "account first.")
        owned = store.conn.execute(
            "SELECT name FROM projects WHERE owner_id=?", [user_id]).fetchall()
        if owned:
            names = ", ".join(r[0] for r in owned)
            raise HTTPException(
                400, f"{user['name']} owns {len(owned)} project(s): {names}. "
                     f"Delete them or transfer ownership before deleting the "
                     f"account \u2014 a project with no owner has nobody "
                     f"responsible for it.")
        # Rollout step 5: a tombstone, not a hard delete. The row stays with
        # its id and deleted_at; the person is cleared (see store/erasure.py).
        from backend.store import erasure
        erasure.tombstone_user(store, user_id)
        # No personal data in the trail: the e-mail, name and ORCID that used
        # to be written here are exactly what erasure removes.
        acc.record_audit(store.conn, actor=caller, action="user.delete",
                         subject_kind="user", subject_id=user_id,
                         field=None, before=None, after=None,
                         note="account erased (tombstone)")
        log.info("admin %s ERASED account %s", caller.user_id, user_id)
        return {"ok": True, "deleted": user_id,
                "note": ("The account is erased: name, e-mail, ORCID, password "
                         "and sessions are gone and the id now reads as 'a "
                         "deleted user'. Its review history on existing "
                         "assessments is kept, because that is part of the "
                         "assessment record.")}

    @router.delete("/projects/{project_id}")
    async def delete_project(project_id: str,
                             caller: acc.Caller = Depends(current_caller)):
        """Remove a project, and only the private items that belong to it alone.

        An assessment, key event or AOP held by another project too only loses
        this project's link. One held by this project alone is deleted when it
        is private, and kept (moved to the Legacy project, so it stays
        reachable) when it is shared or follows the project. The levels are
        independent: a deleted KER leaves the AOPs that listed it.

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
        from backend.store import item_removal
        counts = item_removal.delete_project_entries(store, project_id)
        # The project's notes and term annotations go with it (assessments file,
        # autocommit, before the project row so a crash leaves the project).
        from backend.store import annotations_db as adb
        store.conn.execute("DELETE FROM item_notes WHERE project_id=?", [project_id])
        store.conn.execute("DELETE FROM entity_term WHERE field=?",
                           [adb.term_field(project_id)])
        # Users-file rows, one autocommit statement each, then the project.
        for table in ("membership_requests", "evaluation_projects",
                      "project_items", "project_members"):
            store.conn.execute(f"DELETE FROM {table} WHERE project_id=?",
                               [project_id])
        store.conn.execute("DELETE FROM projects WHERE id=?", [project_id])
        log.info("admin %s DELETED project %s (%s)", caller.user_id, row[0], counts)
        return {"ok": True, "deleted": row[0], "items": counts}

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
        try:
            store.set_evaluation_projects(
                eval_id, wanted, added_by=caller.user_id,
                allow_share=bool(payload.get("allow_share")))
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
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
            try:
                store.set_evaluation_projects(
                    eid, wanted, added_by=caller.user_id,
                    allow_share=bool(payload.get("allow_share")))
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        return {"ok": True, "ker_id": ker_id, "versions": len(rows),
                "project_ids": wanted}

    @router.patch("/items/{kind}/{item_id}/projects")
    async def set_item_projects(kind: str, item_id: str, payload: dict,
                                caller: acc.Caller = Depends(current_caller)):
        """Which projects an AOP or key-event assessment is available in.

        ``kind`` is ``aop_eval`` or ``ke_eval``. Like an assessment of a KER it
        stays ONE record seen from each project; only the placements change.
        """
        from backend.store import entities_db
        if kind not in ("aop_eval", "ke_eval"):
            raise HTTPException(404, "Not found")
        wanted = _check_projects(list(payload.get("project_ids") or []))
        if item_id not in {r[0] for r in store.conn.execute(
                "SELECT id FROM aop_evaluations" if kind == "aop_eval"
                else "SELECT id FROM ke_evaluations").fetchall()}:
            raise HTTPException(404, "No such assessment")
        for pid in entities_db.projects_of_item(store.conn, kind, item_id):
            if pid not in wanted:
                entities_db.remove_item_from_project(
                    store.conn, project_id=pid, kind=kind, item_id=item_id)
        for pid in wanted:
            entities_db.add_item_to_project(
                store.conn, project_id=pid, kind=kind, item_id=item_id,
                added_by=caller.user_id, allow_share=True)
        return {"ok": True, "project_ids": wanted}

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
            # CHILD FIRST (database separation, step 4): the users-file link,
            # then the statements-file copies, then the assessment itself, so a
            # crash part-way leaves an assessment missing some children (which
            # reconcile reports) and never a child of nothing.
            store.conn.execute(
                "DELETE FROM evaluation_projects WHERE evaluation_id=?", [eid])
            store.conn.execute(
                "DELETE FROM statement_use WHERE evaluation_id=? AND origin='bank'",
                [eid])
            store.conn.execute(
                "DELETE FROM corpus_manifest WHERE evaluation_id=?", [eid])
            store.conn.execute("DELETE FROM evaluations WHERE id=?", [eid])
        log.info("admin %s DELETED all %d versions of KER %s",
                 caller.user_id, len(rows), ker_id)
        return {"ok": True, "ker_id": ker_id, "deleted_versions": len(rows),
                "note": ("Every version is gone. The statements extracted for "
                         "them remain in the bank.")}

    @router.delete("/evaluations/{eval_id}")
    async def delete_evaluation(eval_id: str,
                                caller: acc.Caller = Depends(current_caller)):
        """Remove a stored assessment. STATEMENTS ARE NEVER DELETED.

        What goes: the evaluation record, and the uses it imported from the
        bank (a reused copy belongs to the assessment that reused it).

        What stays, deliberately: every statement this run grounded, with its
        ``statement_use`` and its ``statement_bank`` index row, and every accept
        or reject recorded against it. A bank statement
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
        # CHILD FIRST (database separation, step 4): link (users file), then
        # statements (statements file), then the assessment (assessments file).
        store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id=?",
                           [eval_id])
        store.conn.execute(
            "DELETE FROM statement_use WHERE evaluation_id=? AND origin='bank'",
            [eval_id])
        store.conn.execute("DELETE FROM corpus_manifest WHERE evaluation_id=?",
                           [eval_id])
        store.conn.execute("DELETE FROM evaluations WHERE id=?", [eval_id])
        log.info("admin %s DELETED assessment %s (KER %s v%s); kept %d bank "
                 "statements and %d validations",
                 caller.user_id, eval_id, row[0], row[1],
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
        log.info("admin %s removed bank statement %s", caller.user_id, statement_id)
        return {"ok": True, "deleted": statement_id,
                "note": ("Removed from the bank, so it will not be reused. The "
                         "assessment it was extracted for is unchanged.")}

    @router.patch("/statements/{statement_id}")
    async def update_statement(statement_id: str, payload: dict,
                               caller: acc.Caller = Depends(current_caller)):
        """Rule on a bank statement: ``accepted`` or ``rejected`` sets an
        override that wins over the votes, and ``pending`` or ``unresolved``
        clears it so the votes decide again. Every change is audited.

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
        row = store.conn.execute(
            "SELECT validation_status FROM statement_bank WHERE statement_id=?",
            [statement_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such statement in the bank")
        before = store.bank_override(statement_id)
        override = status if status in ("accepted", "rejected") else None
        now = store.set_bank_override(statement_id, override)
        acc.record_audit(store.conn, actor=caller, action="statement.update",
                         subject_kind="statement", subject_id=statement_id,
                         field="admin_override", before=before or row[0],
                         after=override or "cleared",
                         note=f"status is now {now}")
        return {"ok": True, "statement_id": statement_id,
                "validation_status": now}

    @router.get("/statements")
    async def list_whole_bank(status: str | None = None,
                              search: str | None = None):
        """The complete statement bank. Administrators only.

        The owner's rule of 2026-12-11 scoped ``GET /statements`` to the
        caller's project and said the complete bank "stays private to the tool
        administrators". This is where it stays.

        The unscoped listing moved here rather than growing a widening
        parameter on the public route, so a client that was not updated gets
        the scoped answer and fails closed. Rows are returned whole, including
        validator names: an administrator passes every other privacy surface
        in this installation (OD-P2-06), and an administrator who cannot see
        who validated what cannot untie a disagreement under NP-09.
        """
        from backend.api import app as app_mod

        rows = store.list_bank_statements(status=status, search=search,
                                          project_ids=None)
        return [app_mod._bank_projection(r, member=True) for r in rows]

    @router.post("/statements/{statement_id}/resolve-split")
    async def resolve_split(statement_id: str, payload: dict,
                            caller: acc.Caller = Depends(current_caller)):
        """Settle a statement two readers disagreed about (NP-09).

        Only an administrator, and only explicitly. Both votes stay on the
        record: untying says which reading the installation will act on, not
        which reader was wrong, and a route that deleted the losing vote would
        destroy the only evidence that the question was ever contested.
        """
        status = str(payload.get("validation_status") or "").strip().lower()
        if status not in ("accepted", "rejected"):
            raise HTTPException(
                400, "validation_status must be 'accepted' or 'rejected': a "
                     "split is settled one way or the other.")
        row = store.conn.execute(
            "SELECT validation_status FROM statement_bank WHERE statement_id=?",
            [statement_id]).fetchone()
        if not row:
            raise HTTPException(404, "No such statement in the bank")
        votes = store.conn.execute(
            "SELECT action, COUNT(*) FROM user_validations "
            "WHERE statement_id=? GROUP BY action", [statement_id]).fetchall()
        kinds = {r[0] for r in votes}
        if not ({"accepted", "rejected"} <= kinds):
            raise HTTPException(
                409, "That statement is not split: there are no votes on both "
                     "sides to settle.")
        store.set_bank_override(statement_id, status)
        acc.record_audit(store.conn, actor=caller, action="statement.update",
                         subject_kind="statement", subject_id=statement_id,
                         field="admin_override", before="split",
                         after=status,
                         note="split untied by an administrator; both votes "
                              "are kept")
        return {"ok": True, "statement_id": statement_id,
                "validation_status": status,
                "note": ("Both votes remain on the record. This says which "
                         "reading the installation acts on.")}

    # ── study design of papers (statement engine P4) ──────────────────────

    @router.get("/papers/review")
    async def papers_for_review():
        """Papers whose study design is disputed or unverified, with the sentence
        that justified it and the closed choices for the three fields."""
        from backend.store import paper_db
        from backend.vocab import scheme
        options = {f: [{"code": c.notation, "label": c.label}
                       for c in scheme(paper_db._VOCAB[f]).concepts]
                   for f in paper_db.FIELDS}
        return {"papers": paper_db.list_for_review(store.conn), "options": options}

    @router.post("/papers/{pmcid}/confirm")
    async def confirm_paper_design(pmcid: str, payload: dict,
                                   caller: acc.Caller = Depends(current_caller)):
        """One click: mark the design ``confirmed`` by the caller, optionally with
        corrected codes. It persists across projects, because it belongs to the paper."""
        from backend.store import paper_db
        changed = frozenset(f for f in paper_db.FIELDS if f in payload)
        try:
            row = paper_db.confirm_paper(
                store.conn, pmcid, caller.user_id, change=changed,
                **{f: payload.get(f) for f in changed})
        except LookupError:
            raise HTTPException(404, "No such paper") from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        acc.record_audit(store.conn, actor=caller, action="paper.confirm",
                         subject_kind="paper", subject_id=pmcid,
                         field="design_status", before="reviewed", after="confirmed",
                         note=f"{row['record_type']}/{row['system']}/{row['design']}")
        return {"ok": True, "paper": row}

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
        log.info("admin %s changed the capability matrix", caller.user_id)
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
        for r in rows:
            r["is_owner"] = r["owner_id"] == caller.user_id
        return {"projects": rows, "is_admin": caller.is_admin}

    @plain.post("/projects")
    async def create_own_project(payload: dict,
                                 caller: acc.Caller = Depends(current_caller)):
        """Any approved user starts a project and owns it (full member).

        Optionally sets the visibility and adds members. A creator may add only
        people they already share a project with, at read_only or curator, so
        this is not a way to find or reach other accounts. Everything is
        checked before anything is written.
        """
        from backend.api import visibility as vis
        name = str(payload.get("name") or "").strip()
        if not name:
            raise HTTPException(400, "A project needs a name.")
        level = str(payload.get("visibility") or vis.PRIVATE).strip().lower()
        try:
            vis.check_change(store.conn, caller=caller, project_ids=[],
                             new_level=level, confirmed=True, kind="project")
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        raw = payload.get("members") or []
        if not isinstance(raw, list) or len(raw) > MAX_NEW_MEMBERS:
            raise HTTPException(
                400, f"Add at most {MAX_NEW_MEMBERS} members at creation.")
        known = {p["id"]: p for p in _known_people(caller)}
        members: dict[str, str] = {}
        for entry in raw:
            uid = str(entry.get("user_id") or "") if isinstance(entry, dict) else ""
            rights = entry.get("rights") if isinstance(entry, dict) else None
            if rights not in CREATION_RIGHTS:
                raise HTTPException(
                    400, "Members start as read_only or curator.")
            if uid not in known:
                raise HTTPException(400, NOT_SHARED)
            members[uid] = rights
        p = store.create_project(
            name=name, owner_id=caller.user_id,
            description=str(payload.get("description") or "").strip())
        acc.record_audit(store.conn, actor=caller, action="project.create",
                         subject_kind="project", subject_id=p["id"],
                         field="name", after=name)
        for uid, rights in members.items():
            store.set_membership(project_id=p["id"], user_id=uid,
                                 rights=rights, granted_by=caller.user_id)
            acc.record_audit(store.conn, actor=caller, action="membership.grant",
                             subject_kind="membership",
                             subject_id=f"{p['id']}:{uid}", field="rights",
                             after=rights, note="at creation by owner")
        if level != vis.PRIVATE:
            store.conn.execute("UPDATE projects SET visibility=? WHERE id=?",
                               [level, p["id"]])
            acc.record_audit(store.conn, actor=caller,
                             action="visibility.change", subject_kind="project",
                             subject_id=p["id"], field="visibility",
                             before=vis.PRIVATE, after=level)
        return {**p, "rights": acc.FULL, "is_owner": True, "visibility": level,
                "members": [{"user_id": caller.user_id, "name": caller.name,
                             "rights": acc.FULL}]
                + [{"user_id": u, "name": known[u]["name"], "rights": r}
                   for u, r in members.items()]}

    def _known_people(caller: acc.Caller) -> list[dict]:
        """Approved, enabled people who hold a real membership row on a project
        the caller is a member of. Platform-visible reading does not count."""
        rows = store.conn.execute(
            "SELECT DISTINCT u.id, u.name, u.affiliation FROM project_members me "
            "JOIN project_members m ON m.project_id=me.project_id "
            "JOIN users u ON u.id=m.user_id "
            "WHERE me.user_id=? AND u.id<>? AND u.deleted_at IS NULL "
            "AND NOT u.disabled AND u.role IN (?,?) ORDER BY u.name, u.id",
            [caller.user_id, caller.user_id, *sorted(acc.APPROVED_ROLES)]
        ).fetchall()
        return [{"id": r[0], "name": r[1], "affiliation": r[2] or ""}
                for r in rows]

    @plain.get("/people/known")
    async def people_known(caller: acc.Caller = Depends(current_caller)):
        """Who the caller may add to a new project: no addresses."""
        return {"people": _known_people(caller)}

    def _owned(project_id: str, caller: acc.Caller) -> str:
        """The project's owner id; 404 if absent, 403 unless caller owns it
        or is a tool admin. Policy has already refused non-members."""
        row = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
                                 [project_id]).fetchone()
        if not row:
            raise HTTPException(404, "Not found")
        if row[0] != caller.user_id and not caller.is_admin:
            raise HTTPException(403, "Only the project owner may do this.")
        return row[0]

    @plain.patch("/projects/{project_id}")
    async def edit_own_project(project_id: str, payload: dict,
                               caller: acc.Caller = Depends(current_caller)):
        """Rename, describe or re-label a project: owner or tool admin."""
        _owned(project_id, caller)
        changes: dict[str, str | None] = {}
        if "name" in payload:
            changes["name"] = str(payload["name"] or "").strip()
            if not changes["name"]:
                raise HTTPException(400, "A project needs a name.")
        if "description" in payload:
            changes["description"] = str(payload["description"] or "").strip()
        for field, value in changes.items():      # field names are fixed above
            before = store.conn.execute(
                f"SELECT {field} FROM projects WHERE id=?", [project_id]).fetchone()[0]
            store.conn.execute(f"UPDATE projects SET {field}=? WHERE id=?",
                               [value, project_id])
            acc.record_audit(store.conn, actor=caller, action="project.update",
                             subject_kind="project", subject_id=project_id,
                             field=field, before=before, after=value)
        return {"ok": True}

    @plain.post("/projects/{project_id}/transfer-owner")
    async def transfer_owner(project_id: str, payload: dict,
                             caller: acc.Caller = Depends(current_caller)):
        """Hand the project to an existing full member."""
        old = _owned(project_id, caller)
        target = str(payload.get("user_id") or "")
        if store.rights_for(target, project_id) != acc.FULL:
            raise HTTPException(
                400, "The new owner must already be a full-access member.")
        store.set_project_owner(project_id, target)
        acc.record_audit(store.conn, actor=caller, action="project.transfer",
                         subject_kind="project", subject_id=project_id,
                         field="owner_id", before=old, after=target)
        return {"ok": True, "owner_id": target}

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

    @plain.post("/projects/request-membership")
    async def request_membership(payload: dict,
                                 caller: acc.Caller = Depends(current_caller)):
        """Ask an administrator for access to a project (NS-05, OD-02).

        What replaced ``grant_on_own_project``. A project creator used to be
        able to add anyone by email address, which made every project
        administrator an account-enumeration oracle — "no account with that
        address" is an answer about the installation, not about the project —
        and it put the decision to share unpublished assessments with a new
        person in the hands of whoever created the folder.

        The request is a row. An administrator sees it, grants or refuses it,
        and either way the trail records who decided.
        """
        project_id = str(payload.get("project_id") or "").strip()
        rights = str(payload.get("rights") or acc.READ_ONLY).strip()
        if rights not in acc.RIGHTS:
            raise HTTPException(400, f"rights must be one of "
                                     f"{', '.join(acc.RIGHTS)}")
        row = store.conn.execute("SELECT name FROM projects WHERE id=?",
                                 [project_id]).fetchone()
        if not row:
            # Same body as a project that exists but is not theirs: asking for
            # access must not be a way to discover which ids are real.
            raise HTTPException(404, "Not found")
        existing = store.conn.execute(
            "SELECT id FROM membership_requests WHERE project_id=? AND "
            "user_id=? AND status='pending'", [project_id, caller.user_id]
        ).fetchone()
        if existing:
            return {"ok": True, "status": "pending", "request_id": existing[0],
                    "note": "You have already asked for access to this project."}
        req_id = acc.new_id()
        store.conn.execute(
            "INSERT INTO membership_requests (id,project_id,user_id,"
            "rights_asked,reason,status,requested_at) "
            "VALUES (?,?,?,?,?,'pending',?)",
            [req_id, project_id, caller.user_id, rights,
             str(payload.get("reason") or "")[:500],
             datetime.now(timezone.utc)])
        acc.record_audit(store.conn, actor=caller, action="membership.request",
                         subject_kind="membership",
                         subject_id=f"{project_id}:{caller.user_id}",
                         field="rights", after=rights)
        return {"ok": True, "status": "pending", "request_id": req_id,
                "note": ("An administrator has been asked to grant you access "
                         "to this project.")}

    @plain.patch("/projects/{project_id}/visibility")
    async def set_project_visibility(
            project_id: str, payload: dict,
            caller: acc.Caller = Depends(current_caller)):
        """Set a project's privacy level (NP-01).

        The control belongs to whoever holds ``administer`` on the project; the
        policy middleware has already established that. A system administrator
        passes the same check, which is the override the plan asks for.
        """
        from backend.api import visibility as vis
        level = str(payload.get("visibility") or "").strip().lower()
        row = store.conn.execute(
            "SELECT visibility FROM projects WHERE id=?",
            [project_id]).fetchone()
        if not row:
            raise HTTPException(404, "Not found")
        before = row[0] or vis.PRIVATE
        try:
            vis.check_change(store.conn, caller=caller,
                             project_ids=[project_id], new_level=level,
                             confirmed=True, kind="project")
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        store.conn.execute("UPDATE projects SET visibility=? WHERE id=?",
                           [level, project_id])
        acc.record_audit(store.conn, actor=caller, action="visibility.change",
                         subject_kind="project", subject_id=project_id,
                         field="visibility", before=before, after=level)
        return {"ok": True, "visibility": level,
                "label": vis.LEVEL_LABEL[level],
                "note": ("Statements extracted and validated in this project "
                         "are shared in Evidence whatever this is set to.")}

    def _members_only(request: Request) -> None:
        """404 (the middleware's own body) unless the caller is a real member
        of this project or an administrator. A project that is public or
        platform-visible lets any signed-in user READ it, but people are not
        part of what visibility shares: names go to members only."""
        if (getattr(request.state, "via_visibility", False)
                or (getattr(request.state, "rights", None) is None
                    and not request.state.caller.is_admin)):
            raise HTTPException(404, "Not found")

    @plain.get("/projects/{project_id}/members")
    async def project_members(project_id: str, request: Request):
        """Who else is on this project, and at what rights.

        Readable by any member, not just an administrator: people sharing a
        project need to know who they are sharing it with, and the list
        carries no credential — name, email, affiliation and rights level.
        The policy middleware has already established membership from the
        project_id in the path; ``_members_only`` closes the visibility route
        through which a non-member could otherwise reach it (step 5).
        """
        _members_only(request)
        if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                  [project_id]).fetchone():
            raise HTTPException(404, "No such project")
        return {"members": store.list_members(project_id)}

    @plain.get("/projects/{project_id}/people")
    async def project_people(project_id: str, request: Request,
                             ids: list[str] = Query(default=[])):
        """Names for user ids, for members of this project only.

        Names are shown to members of the project only. Every requested id
        gets the same shape; an id that is unknown, not a current member of
        THIS project, former or erased answers ``name: null``, so the lookup
        is no directory and no oracle for who has an account. A non-member
        gets the middleware's uniform 404 (see ``_members_only``).
        """
        _members_only(request)
        wanted = list(dict.fromkeys((ids or [])[:50]))
        known: dict[str, str] = {}
        if wanted:
            rows = store.conn.execute(
                "SELECT user_id FROM project_members WHERE project_id=? "
                "AND user_id IN (%s)" % ",".join("?" * len(wanted)),
                [project_id, *wanted]).fetchall()
            members = {r[0] for r in rows}
            names = store.display_names(list(members))
            known = {i: n["name"] for i, n in names.items()
                     if n["name"] and n["name"] != "a deleted user"}
        return {"people": [{"id": i, "name": known.get(i)} for i in wanted]}

    # ── cross-file consistency (database separation, step 4) ──────────────

    @router.get("/reconcile")
    async def reconcile_report(min_age_s: int = 300):
        """Report only: what the files disagree about. Changes nothing.

        Gated by the ``integrity`` tier in the route policy (administrators
        only, with a named refusal); see backend/store/reconcile.py for each
        kind of finding.
        """
        from backend.store import reconcile as rec
        return rec.reconcile(store, min_age_s=max(0, int(min_age_s))).as_dict()

    @router.post("/reconcile/repair")
    async def reconcile_repair(payload: dict | None = None,
                               caller: acc.Caller = Depends(current_caller)):
        """Explicit repair. Each rule is opt-in; assessments and bank rows are
        never deleted. Written to the audit trail once per run."""
        from backend.store import reconcile as rec
        body = payload or {}
        rules = set(body.get("repair") or ["dangling_links"])
        try:
            out = rec.reconcile(
                store, min_age_s=max(0, int(body.get("min_age_s", 300))),
                mode="repair", repair=rules,
                move_orphans=bool(body.get("move_orphans", False)),
                actor=caller)
        except (ValueError, rec.ReconcileError) as exc:
            raise HTTPException(400, str(exc)) from exc
        log.info("admin %s ran a reconcile repair: %d change(s)",
                 caller.user_id, out.repaired)
        return out.as_dict()

    @router.post("/backup")
    def backup_now(payload: dict | None = None,
                   caller: acc.Caller = Depends(current_caller)):
        """Take a backup of the whole database set (all files, any .wal, the
        secrets file and the erasure ledger) as one hashed set under one
        timestamp, with writers blocked meanwhile, verify it, prune backups
        older than the retention and record the outcome (``backup_log``). Gated
        by the ``integrity`` tier. A plain ``def``: the wait for the write gate
        must not block the event loop. 409 when writers do not drain in time;
        every failure has been recorded before it is returned."""
        from backend.store import backup_log
        from backend.store import backup_set as bs
        body = payload or {}
        try:
            out = backup_log.take_backup(
                store, caller.user_id, gate_timeout=float(body.get("timeout_s", 60)))
        except bs.BackupBusy as exc:
            raise HTTPException(409, str(exc)) from exc
        except bs.BackupError as exc:
            raise HTTPException(400, str(exc)) from exc
        except Exception as exc:    # noqa: BLE001 - already recorded as backup_failed
            log.exception("admin %s: the backup failed", caller.user_id)
            raise HTTPException(500, f"The backup failed: {type(exc).__name__}") from exc
        log.info("admin %s took a database backup (%d files)", caller.user_id,
                 len(out["files"]))
        return out

    def _reauth(request: Request, caller: acc.Caller, payload: dict | None,
                dest: str | None) -> None:
        """The admin's own password, asked again before a download that carries
        the whole database or the key. 403 with a code otherwise."""
        from backend.store import backup_log
        throttle.guard("reauth", request=request, account=caller.email)
        user = store.get_user(caller.user_id)
        if not user or user["password_hash"] == acc.NO_PASSWORD:
            raise HTTPException(403, {
                "detail": "This account has no password, so it cannot confirm the "
                          "download. Set a password first.",
                "code": "reauth_unavailable"})
        pw = str((payload or {}).get("password") or "")
        if not acc.verify_password(pw, user["password_hash"], user["password_salt"],
                                   user["password_params"]):
            try:
                backup_log.record(dest, "reauth_failed", caller.user_id)
            except Exception:    # noqa: BLE001 - the refusal matters more
                log.exception("could not record the failed re-authentication")
            raise HTTPException(403, {"detail": "The password is incorrect.",
                                      "code": "reauth_failed"})

    @router.post("/backups/{name}/download")
    def backup_download(name: str, request: Request, payload: dict | None = None,
                        caller: acc.Caller = Depends(current_caller)):
        """One backup as a zip, streamed (never held in memory). Needs the
        admin's password in the body; the backup is verified first and the
        download is recorded (who, when) before the first byte."""
        from fastapi.responses import StreamingResponse

        from backend.store import backup_log
        from backend.store import backup_set as bs
        dest = bs.backups_dir(store)
        _reauth(request, caller, payload, dest)
        # Only names the backups directory itself lists: no path is built from input.
        if not dest or name not in {n for n, _m in bs.list_backup_dirs(dest)}:
            raise HTTPException(404, "There is no such backup.")
        directory = os.path.join(dest, name)
        try:
            manifest = bs.verify_backup(directory)
        except (bs.BackupError, ValueError, KeyError) as exc:
            raise HTTPException(409, f"This backup does not verify and is not offered: {exc}") from exc
        names = [bs.MANIFEST] + [e["name"] for e in manifest["files"]]
        try:
            stream = _zip_stream(directory, name, names)
        except (OSError, ValueError) as exc:
            raise HTTPException(409, f"This backup cannot be read now: {exc}") from exc
        backup_log.record(dest, "download", caller.user_id, name)
        log.info("admin %s downloaded backup %s", caller.user_id, name)
        return StreamingResponse(
            stream, media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{name}.zip"',
                     "Cache-Control": "no-store"})

    @router.post("/kek/download")
    def kek_download(request: Request, payload: dict | None = None,
                     caller: acc.Caller = Depends(current_caller)):
        """The key-encryption key as a file (it is NOT in the backups). Needs the
        admin's password; recorded as ``kek_download``."""
        from backend.store import backup_log
        from backend.store import backup_set as bs
        dest = bs.backups_dir(store)
        if not dest:
            raise HTTPException(409, "An in-memory database has no backups folder "
                                     "to keep the download record in.")
        _reauth(request, caller, payload, dest)
        try:
            material = acc.export_kek()
        except acc.KEKMissing as exc:
            raise HTTPException(409, str(exc)) from exc
        kid = acc.kek_id(material)
        backup_log.record(dest, "kek_download", caller.user_id, detail=kid)
        log.info("admin %s downloaded the KEK %s", caller.user_id, kid)
        return Response(material, media_type="application/octet-stream",
                        headers={"Content-Disposition":
                                 f'attachment; filename="ponder-kek-{kid}.key"',
                                 "Cache-Control": "no-store"})

    @router.post("/release")
    def release_now(caller: acc.Caller = Depends(current_caller)):
        """Write a filtered deposit of the public assessments and statements
        (rollout step 5; see backend/export/release.py). Gated by the
        ``integrity`` tier. 409 when the databases are inconsistent or the
        personal-data scan blocks it; the response then names the place, never
        the value. A plain ``def``: it reads a lot."""
        from backend.export import release
        from backend.store import reconcile as rec
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        base = os.path.dirname(os.path.abspath(
            store._paths.assessments if getattr(store, "_split", False)
            else store._path))
        try:
            manifest = release.build_release(
                store, os.path.join(base, "releases", stamp))
        except rec.ReconcileFailed as exc:
            raise HTTPException(409, {"detail": str(exc), "kinds": exc.kinds}) from exc
        except release.ReleaseBlocked as exc:
            raise HTTPException(409, str(exc)) from exc
        log.info("admin %s wrote a release export (%d files)", caller.user_id,
                 len(manifest["files"]))
        return {"directory": f"releases/{stamp}", "manifest": manifest}

    return router, plain
