"""Google sign-in, account sync, admin and the shared "sdg" Firestore layout.
Firebase itself is replaced: tokens are checked by a fake verify function."""

import re

import pytest

from subsidysaathi import accounts, config, db, web
from subsidysaathi.store import FirestoreBackend, SQLiteBackend, Store

from .conftest import FakeFirestore

OWNER = "khurramrashid0786@gmail.com"
SA = {"type": "service_account", "project_id": "ibtidaa-sdg"}
WEBCFG = {"apiKey": "AIza-test", "authDomain": "ibtidaa-sdg.firebaseapp.com", "projectId": "ibtidaa-sdg",
          "appId": "1:2:web:3"}


@pytest.fixture()
def firebase_on(monkeypatch):
    """Pretend the Render env has the Firebase keys; tokens look like 'ok|uid|email|verified'."""
    monkeypatch.setattr(config, "firebase_service_account", lambda: SA)
    monkeypatch.setattr(config, "firebase_web_config", lambda: WEBCFG)
    deleted = []

    def verify(token):
        parts = token.split("|")
        if parts[0] != "ok":
            raise ValueError("bad token")
        return {"uid": parts[1], "email": parts[2], "name": parts[1].title(), "email_verified": parts[3] == "1"}

    monkeypatch.setattr(web, "verify_google_token", verify)
    monkeypatch.setattr(web, "delete_firebase_user", deleted.append)
    return deleted


def page_csrf(client, path="/account"):
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'SS_CSRF="([^"]+)"', html) or re.search(r'csrf:"([^"]+)"', html)
    return m.group(1)


def sign_in(client, uid="asha", email="asha@example.com", verified="1"):
    token = page_csrf(client)
    r = client.post("/auth/google", json={"token": f"ok|{uid}|{email}|{verified}", "next": "/saved"},
                    headers={"X-CSRF": token})
    assert r.status_code == 200, r.get_json()
    return r.get_json()


# ------------------------------------------------------------------ cleaning
def test_clean_saved_keeps_known_unique_slugs():
    assert accounts.clean_saved(["pm-kisan", "nope", "pm-kisan", "apy", 5]) == ["pm-kisan", "apy"]
    assert accounts.clean_saved("pm-kisan") == []
    many = [s["slug"] for s in __import__("subsidysaathi").data.schemes()]
    assert len(accounts.clean_saved(many)) == config.MAX_SAVED


def test_clean_docs_keeps_ticked_simple_keys_only():
    got = accounts.clean_docs({"aadhaar": True, "bank": False, "Bad Key": True, "x" * 41: True, "ration": "yes"})
    assert got == {"aadhaar": True}
    assert accounts.clean_docs(["aadhaar"]) == {}


def test_admin_email_needs_verification():
    assert accounts.is_admin_email(OWNER, True)
    assert accounts.is_admin_email(OWNER.upper(), True)
    assert not accounts.is_admin_email(OWNER, False)
    assert not accounts.is_admin_email("someone@example.com", True)


# ------------------------------------------------------------------ sign-in off (no keys)
def test_account_page_without_firebase(client):
    html = client.get("/account").get_data(as_text=True)
    assert "Sign-in is not switched on yet" in html
    assert "firebasejs" not in html
    assert client.post("/auth/google", json={"token": "ok|a|a@x.com|1"}).status_code == 400
    assert client.get("/me/state").status_code == 401
    assert client.post("/me/state", json={}).status_code == 401
    assert client.get("/healthz").get_json()["google_sign_in"] is False


def test_pages_do_not_load_firebase_or_set_cookies(client):
    r = client.get("/")
    assert "firebasejs" not in r.get_data(as_text=True)
    assert "session" not in (r.headers.get("Set-Cookie") or "")


# ------------------------------------------------------------------ sign-in on
def test_sign_in_needs_csrf_and_a_good_token(client, firebase_on):
    html = client.get("/account").get_data(as_text=True)
    assert "Sign in with Google" in html and "firebase-auth-compat.js" in html and "ibtidaa-sdg" in html
    assert client.post("/auth/google", json={"token": "ok|a|a@x.com|1"}).status_code == 400  # no CSRF
    token = page_csrf(client)
    assert client.post("/auth/google", json={"token": "forged"}, headers={"X-CSRF": token}).status_code == 401
    out = sign_in(client)
    assert out["ok"] and out["next"] == "/saved" and out["state"]["saved"] == []


def test_next_cannot_leave_the_site(client, firebase_on):
    token = page_csrf(client)
    for bad in ("//evil.com", "https://evil.com", "/\\evil.com", "javascript:alert(1)"):
        r = client.post("/auth/google", json={"token": "ok|a|a@x.com|1", "next": bad}, headers={"X-CSRF": token})
        assert r.get_json()["next"] == "/account"
        token = r.get_json()["csrf"]


def test_state_round_trip_and_cleaning(client, firebase_on, app):
    sign_in(client)
    csrf = page_csrf(client, "/")
    assert client.post("/me/state", json={"saved": ["apy"]}).status_code == 400  # CSRF needed
    r = client.post("/me/state", json={"saved": ["apy", "nope", "pm-kisan"], "docs": {"aadhaar": True, "pan": False}},
                    headers={"X-CSRF": csrf})
    st = r.get_json()["state"]
    assert st["saved"] == ["apy", "pm-kisan"] and st["docs"] == {"aadhaar": True} and st["rev"] == 1
    got = client.get("/me/state").get_json()
    assert got["signed_in"] and got["state"]["saved"] == ["apy", "pm-kisan"]
    page = client.get("/account").get_data(as_text=True)
    assert "Signed in as Asha" in page and "data-signout" in page and "Atal Pension" in page
    assert "feedback admin" not in page  # not the owner


def test_header_shows_signed_in_initial_and_sync_settings(client, firebase_on):
    sign_in(client, uid="zoya", email="zoya@example.com")
    html = client.get("/schemes").get_data(as_text=True)
    assert 'class="avatar avatar-sm"' in html and ">Z</span>" in html
    assert 'me:{uid:"zoya",csrf:"' in html


def test_sync_is_rate_limited(app, firebase_on):
    from subsidysaathi.guard import UsageGuard

    app.extensions["subsidysaathi_guard"] = UsageGuard(limits={"sync": 2})
    c = app.test_client()
    sign_in(c)
    csrf = page_csrf(c, "/")
    codes = [c.post("/me/state", json={"saved": []}, headers={"X-CSRF": csrf}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_logout_and_delete(client, firebase_on, app):
    sign_in(client)
    csrf = page_csrf(client, "/")
    assert client.post("/auth/logout").status_code == 400
    assert client.post("/auth/logout", headers={"X-CSRF": csrf}).get_json()["ok"]
    assert client.get("/me/state").status_code == 401
    # account is still there after sign-out; delete removes it and the Firebase user
    sign_in(client)
    csrf = page_csrf(client, "/")
    st = app.extensions["subsidysaathi_store"]
    assert st.get("users", "asha") is not None
    r = client.post("/me/delete", headers={"X-CSRF": csrf})
    assert r.get_json()["ok"] and st.get("users", "asha") is None and firebase_on == ["asha"]
    assert client.get("/me/state").status_code == 401


def test_account_deleted_elsewhere_ends_the_session(client, firebase_on, app):
    sign_in(client)
    app.extensions["subsidysaathi_store"].delete("users", "asha")
    assert client.get("/me/state").status_code == 401
    assert "Sign in with Google" in client.get("/account").get_data(as_text=True)


# ------------------------------------------------------------------ admin
def test_admin_requires_verified_owner(client, firebase_on):
    assert client.get("/admin").headers["Location"].endswith("/account?next=/admin")
    sign_in(client, uid="other", email="other@example.com")
    assert client.get("/admin").status_code == 403
    sign_in(client, uid="fake-owner", email=OWNER, verified="0")  # unverified email: not admin
    assert client.get("/admin").status_code == 403
    sign_in(client, uid="owner", email=OWNER)
    assert client.get("/admin").status_code == 200
    assert "feedback admin" in client.get("/account").get_data(as_text=True)


def test_admin_lists_and_handles_feedback(client, firebase_on, app):
    client.post("/feedback", json={"slug": "pm-kisan", "kind": "wrong_info", "message": "new amount is 8000"})
    client.post("/feedback", json={"slug": "apy", "kind": "helpful"})
    sign_in(client, uid="owner", email=OWNER)
    html = client.get("/admin").get_data(as_text=True)
    assert "new amount is 8000" in html and "Open wrong-info reports" in html and "Storage: SQLite demo" in html
    assert "Schemes with the most wrong-info reports" in html
    st = app.extensions["subsidysaathi_store"]
    fid = next(f["id"] for f in st.all("feedback") if f["kind"] == "wrong_info")
    token = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    assert client.post("/admin/feedback", data={"id": fid, "action": "done"}).status_code == 400  # no CSRF
    r = client.post("/admin/feedback", data={"csrf": token, "id": fid, "action": "done", "back": "/admin?kind=wrong_info"})
    assert r.status_code == 302 and r.headers["Location"] == "/admin?kind=wrong_info"
    assert st.get("feedback", fid)["status"] == "done"
    assert db.totals(st)["open_reports"] == 0
    assert "new amount" not in client.get("/admin?status=new").get_data(as_text=True)
    client.post("/admin/feedback", data={"csrf": token, "id": fid, "action": "delete"})
    assert st.get("feedback", fid) is None


def test_admin_post_needs_admin(client, firebase_on):
    sign_in(client, uid="other", email="other@example.com")
    csrf = page_csrf(client, "/")
    assert client.post("/admin/feedback", data={"csrf": csrf, "id": "x", "action": "delete"}).status_code == 403


# ------------------------------------------------------------------ Firestore layout (shared "sdg" project)
def test_firestore_layout_and_persistent_secret(firebase_on):
    from subsidysaathi import create_app

    fs = FakeFirestore()
    st = Store(FirestoreBackend(fs, "subsidysaathi"))
    app = create_app({"TESTING": True, "STORE": st})
    c = app.test_client()
    c.post("/feedback", json={"slug": "apy", "kind": "helpful"})
    sign_in(c, uid="u1", email="u1@example.com")
    csrf = page_csrf(c, "/")
    c.post("/me/state", json={"saved": ["apy"], "docs": {"aadhaar": True}}, headers={"X-CSRF": csrf})
    paths = sorted(fs.data)
    assert ("apps", "subsidysaathi", "users", "u1") in paths
    assert ("apps", "subsidysaathi", "meta", "secret") in paths
    assert any(p[:3] == ("apps", "subsidysaathi", "feedback") for p in paths)
    assert all(p[:2] == ("apps", "subsidysaathi") for p in paths)  # never touches other apps' folders
    assert fs.data[("apps", "subsidysaathi", "users", "u1")]["saved"] == ["apy"]
    # a restart reads feedback again, keeps the same session key, and users are read on demand only
    app2 = create_app({"TESTING": True, "STORE": Store(FirestoreBackend(fs, "subsidysaathi"))})
    assert app2.secret_key == app.secret_key
    st2 = app2.extensions["subsidysaathi_store"]
    assert "users" not in st2._cache and len(st2.all("feedback")) == 1 and st2.count("users") == 1
    assert c.get("/healthz").get_json()["storage"] == "firestore"


def test_sqlite_users_are_uncached_but_work(tmp_path):
    st = Store(SQLiteBackend(str(tmp_path / "x.db")))
    accounts.sign_in(st, "u9", "U9@Example.com", "U Nine", True)
    assert st.get("users", "u9")["email"] == "u9@example.com"
    assert accounts.save_state(st, "u9", ["apy"], {})["rev"] == 1
    assert accounts.save_state(st, "missing", [], {}) is None
    assert st.count("users") == 1 and accounts.delete(st, "u9") and st.count("users") == 0


# ------------------------------------------------------------------ caching and offline
def test_service_worker_uses_asset_hash_and_skips_personal_pages(client, app):
    v = app.extensions["subsidysaathi_asset"]
    sw = client.get("/sw.js").get_data(as_text=True)
    assert "__ASSET__" not in sw and f"ss-{v}" in sw and f"app.js?v={v}" in sw and "account|admin" in sw
    assert f"app.css?v={v}" in client.get("/").get_data(as_text=True)


def test_personal_pages_are_not_cached(client):
    for path in ("/account", "/me/state", "/admin"):
        assert client.get(path).headers.get("Cache-Control") == "no-store"
    robots = client.get("/robots.txt").get_data(as_text=True)
    assert "Disallow: /admin" in robots and "Disallow: /account" in robots
