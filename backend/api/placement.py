"""Which project a newly created item goes into (project-console step 1).

The old rule fell back silently to the caller's first project when the
``X-Ponder-Project`` header was missing or named a project the caller is not in,
so a custom KE, KER or AOP could land in a project the user was not working in.
That matters more now that custom items are private to their project.

The rule here: use the header when the caller is a member of that project; with
no usable header, use the caller's only project if they have exactly one;
otherwise refuse with 400 and say why.
"""

from __future__ import annotations

from fastapi import HTTPException, Request


def project_for_new_item(store, request: Request) -> str | None:
    """The project id for a new item, or raise 400 when it is ambiguous.

    Returns ``None`` only when the caller belongs to no project at all, so the
    caller of this function decides whether that is an error (authored items) or
    has a legacy fallback (AOPs).
    """
    caller = getattr(request.state, "caller", None)
    mine = store.list_projects(
        None if getattr(caller, "is_admin", False)
        else getattr(caller, "user_id", None))
    ids = [p["id"] for p in mine]
    asked = (request.headers.get("x-ponder-project") or "").strip()
    if asked:
        if asked in ids:
            return asked
        raise HTTPException(
            400, "The project named in X-Ponder-Project is not one you belong to.")
    if len(ids) == 1:
        return ids[0]
    if not ids:
        return None
    raise HTTPException(
        400, "Say which project this belongs to (X-Ponder-Project): you are in "
             "more than one.")
