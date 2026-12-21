"""Anonymous feedback ("was this useful?", "report wrong info").

No personal data: no name, no account, no IP address, no answers from the
eligibility form. Saved in the document store: Firestore (apps/subsidysaathi/
feedback/...) when the shared "sdg" Firebase project is connected, otherwise
SQLite, which Render's free plan wipes on every deploy or restart."""

from __future__ import annotations

from datetime import datetime, timezone

from .store import Store

KINDS = ("helpful", "not_helpful", "wrong_info")
STATUSES = ("new", "done")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def add_feedback(store: Store, slug: str, kind: str, message: str = "", lang: str = "en") -> str:
    if kind not in KINDS:
        raise ValueError("unknown feedback kind")
    message = (message or "").strip()[:500]
    return store.insert("feedback", {"slug": slug, "kind": kind, "message": message, "lang": lang,
                                     "created": now_iso(), "status": "new"})


def summary(store: Store) -> dict[str, dict[str, int]]:
    """{slug: {kind: count}} for every scheme that has feedback."""
    out: dict[str, dict[str, int]] = {}
    for f in store.all("feedback"):
        row = out.setdefault(f["slug"], {})
        row[f["kind"]] = row.get(f["kind"], 0) + 1
    return out


def listing(store: Store, kind: str = "", status: str = "", limit: int = 300) -> list[dict]:
    """Newest first, optionally filtered by kind and status."""
    rows = [f for f in store.all("feedback")
            if (not kind or f.get("kind") == kind) and (not status or f.get("status", "new") == status)]
    rows.sort(key=lambda f: f.get("created", ""), reverse=True)
    return rows[:limit]


def totals(store: Store) -> dict[str, int]:
    out = {k: 0 for k in KINDS}
    out["open_reports"] = 0
    for f in store.all("feedback"):
        out[f["kind"]] = out.get(f["kind"], 0) + 1
        if f["kind"] == "wrong_info" and f.get("status", "new") == "new":
            out["open_reports"] += 1
    return out


def set_status(store: Store, feedback_id: str, status: str) -> bool:
    if status not in STATUSES:
        return False
    return store.update("feedback", feedback_id, status=status, handled=now_iso()) is not None


def delete(store: Store, feedback_id: str) -> bool:
    if store.get("feedback", feedback_id) is None:
        return False
    store.delete("feedback", feedback_id)
    return True
