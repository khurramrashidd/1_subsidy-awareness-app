"""Signed-in accounts (Google sign-in through the shared "sdg" Firebase project).

An account keeps exactly two things so they follow a person across devices:
the schemes they saved and the documents they ticked as ready. Nothing from
the eligibility form, no phone number, no address. Firestore path:
apps/subsidysaathi/users/<firebase uid>. Anyone can delete their account and
its data from the Account page."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from . import config, data
from .store import Store

DOC_KEY = re.compile(r"^[a-z0-9_]{1,40}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_saved(value) -> list[str]:
    """Known scheme slugs only, no repeats, newest first as sent, at most MAX_SAVED."""
    out: list[str] = []
    if not isinstance(value, list):
        return out
    for slug in value:
        if isinstance(slug, str) and slug not in out and data.get(slug):
            out.append(slug)
        if len(out) >= config.MAX_SAVED:
            break
    return out


def clean_docs(value) -> dict[str, bool]:
    """Ticked documents only ({"aadhaar": true, ...}); unticked ones are simply absent."""
    out: dict[str, bool] = {}
    if not isinstance(value, dict):
        return out
    for key, ticked in value.items():
        if isinstance(key, str) and DOC_KEY.match(key) and ticked is True:
            out[key] = True
        if len(out) >= config.MAX_DOC_TICKS:
            break
    return out


def is_admin_email(email: str, verified: bool) -> bool:
    return bool(verified and email and email.lower() in config.admin_emails())


def sign_in(store: Store, uid: str, email: str, name: str, verified: bool) -> dict:
    """Create the account on first sign-in, refresh name/email after that."""
    email = (email or "").strip().lower()[:200]
    name = (name or "").strip()[:80]
    now = now_iso()
    user = store.get("users", uid)
    if user is None:
        store.insert("users", {"email": email, "name": name, "verified": bool(verified), "created": now,
                               "last_seen": now, "saved": [], "docs": {}, "rev": 0, "updated": ""}, doc_id=uid)
    else:
        store.update("users", uid, email=email, name=name or user.get("name", ""), verified=bool(verified),
                     last_seen=now)
    return store.get("users", uid) or {}


def state(user: dict | None) -> dict:
    if not user:
        return {"saved": [], "docs": {}, "rev": 0, "updated": ""}
    return {"saved": clean_saved(user.get("saved")), "docs": clean_docs(user.get("docs")),
            "rev": int(user.get("rev", 0)), "updated": user.get("updated", "")}


def save_state(store: Store, uid: str, saved, docs) -> dict | None:
    """Replace the account's saved schemes and document ticks (last write wins)."""
    user = store.get("users", uid)
    if user is None:
        return None
    new = store.update("users", uid, saved=clean_saved(saved), docs=clean_docs(docs),
                       rev=int(user.get("rev", 0)) + 1, updated=now_iso(), last_seen=now_iso())
    return state(new)


def delete(store: Store, uid: str) -> bool:
    if store.get("users", uid) is None:
        return False
    store.delete("users", uid)
    return True
