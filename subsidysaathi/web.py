"""Flask app: pages, the JSON API, the PWA files and the old routes of the first
version (/, /subsidy/<id>, POST /search) so existing links keep working.

Google sign-in (optional, through the shared "sdg" Firebase project) keeps a
person's saved schemes and document ticks in their account; /admin shows the
feedback to the owner."""

from __future__ import annotations

import hashlib
import json
import secrets
import time
from datetime import timedelta
from urllib.parse import quote, urlparse

from flask import (
    Blueprint,
    Flask,
    Response,
    abort,
    g,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from . import (
    APP_NAME,
    APP_URL,
    APP_VERSION,
    AUTHOR,
    COMPANY,
    REPO_URL,
    STATIC,
    accounts,
    ask,
    config,
    data,
    db,
    eligibility,
    i18n,
    pdf,
    search,
)
from . import helplines as hl
from .guard import UsageGuard
from .store import SQLiteBackend, Store, firestore_from_service_account

web = Blueprint("web", __name__)
api = Blueprint("api", __name__, url_prefix="/api")

SDGS = [
    {"n": 1, "color": "#E5243B", "title": "sdg_1_t", "text": "sdg_1_d"},
    {"n": 10, "color": "#DD1367", "title": "sdg_10_t", "text": "sdg_10_d"},
    {"n": 2, "color": "#DDA63A", "title": "sdg_2_t", "text": "sdg_2_d"},
]
POPULAR = ["pm-kisan", "pm-jay", "pmay-urban", "ujjwala", "apy", "mudra", "nsp", "pm-svanidhi", "surya-ghar",
           "vb-g-ram-g", "pmmvy", "pm-vishwakarma"]
INCOME_CHIPS = [100000, 180000, 250000, 300000, 450000, 600000, 800000, 900000]


# ------------------------------------------------------------------ helpers
def lang() -> str:
    return getattr(g, "lang", "en")


def T(key: str, **params) -> str:  # noqa: N802 - short name used in templates
    return i18n.t(key, lang(), **params)


def lakh(n: int, lg: str | None = None) -> str:
    lg = lg or lang()
    word = {"en": "lakh", "hi": "लाख", "ur": "لاکھ"}[lg]
    if n >= 100000:
        v = n / 100000
        return f"{v:g} {word}"
    return f"{n:,}"


def _label(prefix: str, value: str) -> str:
    for p in (prefix, "role_", "gender_", "area_", "social_", "study_"):
        key = f"{p}{value}"
        if key in i18n.T:
            return T(key)
    return value


def reason(r: eligibility.Reason) -> str:
    p = dict(r.params)
    lo, hi = p.pop("lo", ""), p.pop("hi", "")
    if lo != "" or hi != "":
        if lo != "" and hi != "":
            p["range"] = T("range_lo_hi", lo=lo, hi=hi)
        elif lo != "":
            p["range"] = T("range_lo", lo=lo)
        else:
            p["range"] = T("range_hi", hi=hi)
    if "max" in p:
        p["max"] = lakh(int(p["max"]))
    if "value" in p:
        p["value"] = _label("", str(p["value"]))
    if "values" in p:
        p["values"] = f" {T('or')} ".join(_label("", str(v)) for v in p["values"])
    if "flag" in p:
        p["flag"] = T(f"flag_{p['flag']}")
    return T(r.key, **p)


def visitor() -> str:
    fwd = request.headers.get("X-Forwarded-For", "")
    return (fwd.split(",")[0].strip() if fwd else request.remote_addr) or "unknown"


def guard() -> UsageGuard:
    from flask import current_app

    return current_app.extensions["subsidysaathi_guard"]


def share_url(path: str) -> str:
    return APP_URL.rstrip("/") + path


def whatsapp(text: str, url: str) -> str:
    return "https://wa.me/?text=" + quote(f"{text} {url}")


def store() -> Store:
    from flask import current_app

    return current_app.extensions["subsidysaathi_store"]


# ------------------------------------------------------------------ sign-in helpers
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


def csrf_ok() -> bool:
    body = request.get_json(silent=True) if request.is_json else None
    sent = request.form.get("csrf") or request.headers.get("X-CSRF", "") or (body or {}).get("csrf", "")
    return bool(sent) and secrets.compare_digest(str(sent), session.get("csrf", "") or "-")


def google_on() -> bool:
    """Sign-in needs both the server key (to check Google's token) and the public web config."""
    return bool(config.firebase_service_account() and config.firebase_web_config())


def me() -> dict:
    """Who is signed in, from the session cookie only (no database read per page)."""
    if not session.get("uid"):
        return {"signed_in": False}
    return {"signed_in": True, "uid": session["uid"], "name": session.get("name", ""),
            "email": session.get("email", ""), "admin": is_admin()}


def is_admin() -> bool:
    return bool(session.get("uid") and session.get("admin")
                and accounts.is_admin_email(session.get("email", ""), True))


def safe_next(value: str | None, default: str = "/account") -> str:
    value = (value or "").strip()
    u = urlparse(value)
    if not value.startswith("/") or value.startswith("//") or u.scheme or u.netloc or "\\" in value:
        return default
    return value


def _firebase_ready() -> bool:
    """Make sure the Firebase Admin app exists (it is created with the Firestore client)."""
    import firebase_admin
    from firebase_admin import credentials

    try:
        firebase_admin.get_app()
    except ValueError:
        info = config.firebase_service_account()
        if not info:
            return False
        firebase_admin.initialize_app(credentials.Certificate(info), {"projectId": info.get("project_id")})
    return True


def verify_google_token(token: str) -> dict:
    """Checks a Firebase ID token from the browser. Tests replace this function."""
    from firebase_admin import auth

    if not _firebase_ready():
        raise ValueError("Firebase is not set up")
    return auth.verify_id_token(token, clock_skew_seconds=10)


def delete_firebase_user(uid: str) -> None:
    """Also removes the person from Firebase Authentication. Tests replace this function."""
    try:
        from firebase_admin import auth

        if _firebase_ready():
            auth.delete_user(uid)
    except Exception:  # noqa: BLE001 - the data is gone either way
        pass


def page_lang_url(code: str) -> str:
    args = request.args.to_dict()
    args["lang"] = code
    return request.path + "?" + "&".join(f"{quote(k)}={quote(str(v))}" for k, v in args.items())


# ------------------------------------------------------------------ app
def _make_store(app: Flask) -> Store:
    if app.config.get("STORE") is not None:
        return app.config["STORE"]
    info = config.firebase_service_account()
    if info:
        try:
            return Store(firestore_from_service_account(info, config.FIRESTORE_APP))
        except Exception as exc:  # noqa: BLE001 - a bad key must not take the site down
            app.logger.error("Firestore unavailable, using SQLite: %s", exc)
    return Store(SQLiteBackend(app.config["DB_PATH"]))


def _secret_key(st: Store) -> str:
    """SECRET_KEY if set; otherwise one made once and kept in the store (Firestore keeps it across restarts)."""
    env = config.secret_key_env()
    if env:
        return env
    meta = st.get("meta", "secret")
    if meta and meta.get("key"):
        return meta["key"]
    key = secrets.token_hex(32)
    st.insert("meta", {"key": key}, doc_id="secret")
    return key


def _asset_version() -> str:
    """Short hash of the CSS and JS, so browsers and the offline cache pick up every change."""
    h = hashlib.sha1()
    for path in (STATIC / "css" / "app.css", STATIC / "js" / "app.js", STATIC / "js" / "sw.js"):
        h.update(path.read_bytes())
    return h.hexdigest()[:10]


def create_app(test_config: dict | None = None) -> Flask:
    from . import ROOT

    app = Flask(APP_NAME, root_path=str(ROOT), static_folder="static", template_folder="templates")
    app.config.update(JSON_AS_ASCII=False, DB_PATH=config.DB_PATH, MAX_CONTENT_LENGTH=64 * 1024,
                      SEND_FILE_MAX_AGE_DEFAULT=86400, TEMPLATES_AUTO_RELOAD=False,
                      SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                      PERMANENT_SESSION_LIFETIME=timedelta(days=30))
    if test_config:
        app.config.update(test_config)
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.extensions["subsidysaathi_guard"] = app.config.get("GUARD") or UsageGuard()
    st = _make_store(app)
    app.extensions["subsidysaathi_store"] = st
    app.secret_key = _secret_key(st)
    if not app.config.get("TESTING") and not app.debug:
        app.config["SESSION_COOKIE_SECURE"] = APP_URL.startswith("https") and bool(config.get_secret("RENDER"))
    app.extensions["subsidysaathi_asset"] = _asset_version()
    data.catalogue()  # load and check the data once at start-up

    @app.before_request
    def _pick_language():
        chosen = request.args.get("lang", "")
        if chosen not in i18n.LANGS:
            chosen = request.cookies.get("lang", "")
        if chosen not in i18n.LANGS:
            accept = request.accept_languages.best_match(["en", "hi", "ur"]) or "en"
            chosen = accept
        g.lang = chosen
        g.start = time.perf_counter()

    @app.after_request
    def _headers(resp: Response):
        if request.args.get("lang") in i18n.LANGS:
            resp.set_cookie("lang", request.args["lang"], max_age=60 * 60 * 24 * 365, samesite="Lax")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Permissions-Policy", "microphone=(self), camera=(), geolocation=()")
        if request.path.startswith("/api/"):
            resp.headers["Access-Control-Allow-Origin"] = "*"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        if request.path.startswith(("/account", "/admin", "/me/", "/auth/")):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.context_processor
    def _ctx():
        return {
            "t": T, "lang": lang(), "dir": "rtl" if lang() in i18n.RTL else "ltr", "LANGS": i18n.LANGS,
            "speech_lang": i18n.SPEECH[lang()], "tr": lambda s, f: data.tr(s, f, lang()), "lakh": lakh,
            "reason": reason, "APP_NAME": APP_NAME, "APP_VERSION": APP_VERSION, "APP_URL": APP_URL,
            "REPO_URL": REPO_URL, "COMPANY": COMPANY, "AUTHOR": AUTHOR, "CATEGORIES": data.CATEGORIES,
            "AUDIENCES": data.AUDIENCES, "KINDS": data.KINDS, "MODES": data.MODES, "SDGS": SDGS,
            "data_updated": data.updated(), "lang_url": page_lang_url, "whatsapp": whatsapp, "share_url": share_url,
            "cat_counts": data.counts(),
            "me": me(), "google_on": google_on(), "csrf_token": csrf_token,
            "ASSET_V": app.extensions["subsidysaathi_asset"],
        }

    @app.errorhandler(404)
    def _404(e):
        if request.path.startswith("/api/"):
            return jsonify(error="not found"), 404
        return render_template("error.html", code=404, title=T("e404_title"), text=T("e404_d")), 404

    @app.errorhandler(500)
    def _500(e):
        if request.path.startswith("/api/"):
            return jsonify(error="server error"), 500
        return render_template("error.html", code=500, title=T("e500_title"), text=T("e500_d")), 500

    @app.errorhandler(413)
    def _413(e):
        return jsonify(error="request too large"), 413

    app.register_blueprint(web)
    app.register_blueprint(api)
    return app


# ------------------------------------------------------------------ pages
@web.get("/")
def index():
    popular = data.many(POPULAR)
    return render_template("index.html", popular=popular, total=len(data.schemes()))


@web.get("/schemes")
def schemes_page():
    q = request.args.get("q", "").strip()
    cat = request.args.get("cat", "")
    aud = request.args.get("for", "")
    kind = request.args.get("kind", "")
    mode = request.args.get("mode", "")
    hits = search.search(q, category=cat, audience=aud, kind=kind, mode=mode)
    items = [h.scheme for h in hits]
    if not q:
        items.sort(key=lambda s: (data.CATEGORIES.index(s["category"]), s["name"]["en"]))
    ctx = {"items": items, "q": q, "cat": cat, "aud": aud, "kind": kind, "mode": mode,
           "fallback": data.web_search_fallback(q) if q and not items else []}
    if request.args.get("partial") == "1":
        return render_template("_results.html", **ctx)
    return render_template("schemes.html", **ctx)


def _related(s: dict, n: int = 3) -> list[dict]:
    same = [x for x in data.in_category(s["category"]) if x["slug"] != s["slug"]]
    aud = set(s.get("audiences", []))
    same.sort(key=lambda x: -len(aud & set(x.get("audiences", []))))
    return same[:n]


@web.get("/scheme/<slug>")
def scheme_page(slug: str):
    s = data.get(slug)
    if not s:
        abort(404)
    url = share_url(f"/scheme/{s['slug']}?lang={lang()}")
    text = T("share_text", name=data.tr(s, "name", lang()), short=data.tr(s, "short", lang()))
    return render_template("scheme.html", s=s, related=_related(s), share=url, share_text=text)


@web.get("/subsidy/<int:subsidy_id>")
def legacy_subsidy(subsidy_id: int):
    """Links from the first version (ids 1-20) open the matching new page."""
    s = data.by_legacy_id().get(subsidy_id)
    if not s:
        abort(404)
    return redirect(url_for("web.scheme_page", slug=s["slug"]), code=301)


@web.post("/search")
def legacy_search():
    """POST {"keyword": "..."} -> list of {id, name, category, eligibility, official_link, ...}.
    Same JSON shape as the first version; when nothing matches it returns web search links."""
    body = request.get_json(silent=True) or {}
    keyword = str(body.get("keyword") or request.form.get("keyword") or "").strip()[:120]
    hits = search.search(keyword, limit=30) if keyword else []
    if hits:
        return jsonify([data.legacy(h.scheme) for h in hits])
    if not keyword:
        return jsonify([data.legacy(s) for s in data.schemes()])
    return jsonify(data.web_search_fallback(keyword))


@web.get("/check")
def check_page():
    return render_template("check.html", income_chips=INCOME_CHIPS, roles=eligibility.ROLES, flags=eligibility.FLAGS,
                           profile=None)


@web.post("/check")
def check_results():
    profile = eligibility.from_form(request.form)
    groups = eligibility.match_all(profile)
    chosen = groups["likely"] + groups["maybe"]
    slugs = ",".join(r.scheme["slug"] for r in chosen)
    docs = eligibility.documents(chosen)
    list_url = share_url(f"/list?s={slugs}&lang={lang()}") if slugs else ""
    return render_template("results.html", groups=groups, docs=docs, slugs=slugs, list_url=list_url, profile=profile,
                           income_chips=INCOME_CHIPS, roles=eligibility.ROLES, flags=eligibility.FLAGS)


@web.get("/list")
def list_page():
    items = data.many(data.parse_slugs(request.args.get("s"), config.MAX_LIST))
    slugs = ",".join(s["slug"] for s in items)
    url = share_url(f"/list?s={slugs}&lang={lang()}")
    return render_template("list.html", items=items, docs=eligibility.documents(items), slugs=slugs, share=url,
                           saved=request.args.get("from") == "saved")


@web.get("/saved")
def saved_page():
    return render_template("saved.html")


@web.get("/compare")
def compare_page():
    items = data.many(data.parse_slugs(request.args.get("s"), config.MAX_COMPARE))
    return render_template("compare.html", items=items)


@web.get("/ask")
def ask_page():
    return render_template("ask.html", q=request.args.get("q", "")[:ask.MAX_QUESTION])


@web.get("/helplines")
def helplines_page():
    return render_template("helplines.html", lines=hl.as_list(lang()))


@web.get("/about")
def about_page():
    return render_template("about.html", total=len(data.schemes()))


@web.get("/developers")
def developers_page():
    return render_template("developers.html", example=data.legacy(data.get("pm-kisan")))


@web.get("/checklist.pdf")
def checklist_pdf():
    items = data.many(data.parse_slugs(request.args.get("s"), config.MAX_LIST))
    if not items:
        abort(404)
    g_ = guard()
    if not g_.try_use(visitor(), "pdf"):
        return T("e429", m=g_.minutes_until_free(visitor(), "pdf")), 429
    body = pdf.checklist(items, lang())
    name = "SubsidySaathi-checklist.pdf" if len(items) > 1 else f"SubsidySaathi-{items[0]['slug']}.pdf"
    resp = make_response(body)
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return resp


@web.post("/feedback")
def feedback():
    body = request.get_json(silent=True) or request.form
    slug = str(body.get("slug", ""))
    kind = str(body.get("kind", ""))
    if not data.get(slug) or kind not in db.KINDS:
        return jsonify(ok=False, error="bad request"), 400
    if not guard().try_use(visitor(), "feedback"):
        return jsonify(ok=False, error="limit"), 429
    db.add_feedback(store(), slug, kind, str(body.get("message", "")), lang())
    if request.is_json:
        return jsonify(ok=True, message=T("feedback_thanks"))
    return redirect(url_for("web.scheme_page", slug=slug, thanks=1) + "#feedback")


@web.get("/offline")
def offline_page():
    return render_template("offline.html")


# ------------------------------------------------------------------ account (Google sign-in)
def _signed_in_user() -> dict | None:
    """The account behind the session, or None (and the session is cleared if the account is gone)."""
    uid = session.get("uid")
    if not uid:
        return None
    user = store().get("users", uid)
    if user is None:
        for k in ("uid", "name", "email", "admin"):
            session.pop(k, None)
    return user


@web.get("/account")
def account_page():
    user = _signed_in_user()
    st = accounts.state(user)
    return render_template("account.html", user=user, state=st, saved_items=data.many(st["saved"]),
                           google_config=config.firebase_web_config() if google_on() else None,
                           next=safe_next(request.args.get("next")), storage=store().kind)


@web.post("/auth/google")
def auth_google():
    if not google_on():
        return jsonify(ok=False, error=T("signin_off")), 400
    if not csrf_ok():
        return jsonify(ok=False, error=T("signin_failed")), 400
    if not guard().try_use(visitor(), "login"):
        return jsonify(ok=False, error=T("e429", m=guard().minutes_until_free(visitor(), "login"))), 429
    body = request.get_json(silent=True) or {}
    try:
        info = verify_google_token(str(body.get("token", "")))
    except Exception:  # noqa: BLE001 - any bad, expired or forged token
        return jsonify(ok=False, error=T("signin_failed")), 401
    verified = bool(info.get("email_verified"))
    user = accounts.sign_in(store(), info["uid"], info.get("email", ""), info.get("name", ""), verified)
    session.clear()
    session.permanent = True
    session.update(uid=info["uid"], name=user.get("name", ""), email=user.get("email", ""),
                   admin=accounts.is_admin_email(user.get("email", ""), verified), csrf=secrets.token_urlsafe(24))
    return jsonify(ok=True, next=safe_next(body.get("next")), uid=info["uid"], csrf=session["csrf"],
                   state=accounts.state(user))


@web.post("/auth/logout")
def auth_logout():
    if not csrf_ok():
        return jsonify(ok=False), 400
    session.clear()
    return jsonify(ok=True)


@web.get("/me/state")
def me_state():
    user = _signed_in_user()
    if not user:
        return jsonify(signed_in=False), 401
    return jsonify(signed_in=True, uid=session["uid"], state=accounts.state(user))


@web.post("/me/state")
def me_state_save():
    if not session.get("uid"):
        return jsonify(signed_in=False), 401
    if not csrf_ok():
        return jsonify(ok=False, error="csrf"), 400
    if not guard().try_use("u:" + session["uid"], "sync"):
        return jsonify(ok=False, error="limit"), 429
    body = request.get_json(silent=True) or {}
    new = accounts.save_state(store(), session["uid"], body.get("saved"), body.get("docs"))
    if new is None:
        session.clear()
        return jsonify(signed_in=False), 401
    return jsonify(ok=True, state=new)


@web.post("/me/delete")
def me_delete():
    uid = session.get("uid")
    if not uid:
        return jsonify(signed_in=False), 401
    if not csrf_ok():
        return jsonify(ok=False, error="csrf"), 400
    accounts.delete(store(), uid)
    delete_firebase_user(uid)
    session.clear()
    return jsonify(ok=True, message=T("account_deleted"))


# ------------------------------------------------------------------ admin (owner only)
@web.get("/admin")
def admin_page():
    if not session.get("uid"):
        return redirect(url_for("web.account_page", next="/admin"))
    if not is_admin():
        return render_template("error.html", code=403, title=T("admin_only_t"), text=T("admin_only_d")), 403
    kind = request.args.get("kind", "") if request.args.get("kind") in db.KINDS else ""
    status = request.args.get("status", "") if request.args.get("status") in db.STATUSES else ""
    st = store()
    rows = db.listing(st, kind, status)
    summary = db.summary(st)
    flagged = sorted(((slug, c.get("wrong_info", 0)) for slug, c in summary.items() if c.get("wrong_info")),
                     key=lambda x: -x[1])[:10]
    try:
        users = st.count("users")
    except Exception:  # noqa: BLE001 - a count must never break the page
        users = None
    return render_template("admin.html", rows=rows, totals=db.totals(st), flagged=flagged, users=users, kind=kind,
                           status=status, storage=st.kind, names={s["slug"]: s for s in data.schemes()})


@web.post("/admin/feedback")
def admin_feedback():
    if not is_admin():
        abort(403)
    if not csrf_ok():
        abort(400)
    fid, action = request.form.get("id", ""), request.form.get("action", "")
    if action == "delete":
        db.delete(store(), fid)
    elif action in ("done", "new"):
        db.set_status(store(), fid, action)
    return redirect(safe_next(request.form.get("back"), "/admin"))


# ------------------------------------------------------------------ PWA + crawlers
@web.get("/manifest.webmanifest")
def manifest():
    body = {
        "name": f"{APP_NAME} by {COMPANY['name']}", "short_name": APP_NAME, "start_url": "/?source=pwa",
        "scope": "/", "display": "standalone", "background_color": "#F6F8FC", "theme_color": "#0F4784",
        "description": "Find the Indian government schemes you can get, in English, Hindi and Urdu.",
        "lang": "en-IN", "categories": ["government", "finance", "utilities"],
        "icons": [
            {"src": "/static/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/img/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/static/img/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "shortcuts": [
            {"name": "Check eligibility", "url": "/check", "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192"}]},
            {"name": "Ask SubsidySaathi", "url": "/ask", "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192"}]},
        ],
    }
    return Response(json.dumps(body, ensure_ascii=False), mimetype="application/manifest+json")


@web.get("/sw.js")
def service_worker():
    from flask import current_app

    body = (STATIC / "js" / "sw.js").read_text(encoding="utf-8")
    body = body.replace("__ASSET__", current_app.extensions["subsidysaathi_asset"])
    resp = Response(body, mimetype="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@web.get("/favicon.ico")
def favicon():
    return send_from_directory(STATIC / "img", "favicon.ico", mimetype="image/x-icon")


@web.get("/robots.txt")
def robots():
    return Response(f"User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /admin\nDisallow: /account\nSitemap: {APP_URL}/sitemap.xml\n", mimetype="text/plain")


@web.get("/sitemap.xml")
def sitemap():
    urls = ["/", "/schemes", "/check", "/ask", "/helplines", "/about"] + [f"/scheme/{s['slug']}" for s in data.schemes()]
    body = "".join(f"<url><loc>{APP_URL}{u}</loc></url>" for u in urls)
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    f"{body}</urlset>", mimetype="application/xml")


@web.get("/healthz")
def healthz():
    return jsonify(ok=True, app=APP_NAME, version=APP_VERSION, schemes=len(data.schemes()), storage=store().kind,
                   google_sign_in=google_on())


# ------------------------------------------------------------------ JSON API
def _scheme_json(s: dict, lg: str) -> dict:
    out = {k: v for k, v in s.items() if k not in ("tags",)}
    out["name_local"] = data.tr(s, "name", lg)
    out["short_local"] = data.tr(s, "short", lg)
    out["url"] = share_url(f"/scheme/{s['slug']}")
    return out


def _api_lang() -> str:
    lg = request.args.get("lang", "")
    return lg if lg in i18n.LANGS else "en"


@api.get("/schemes")
def api_schemes():
    lg = _api_lang()
    if request.args.get("slugs"):
        items = data.many(data.parse_slugs(request.args["slugs"], config.MAX_LIST))
    else:
        items = search.filter_schemes(data.schemes(), request.args.get("cat", ""), request.args.get("for", ""),
                                      request.args.get("kind", ""), request.args.get("mode", ""))
    return jsonify(updated=data.updated(), count=len(items), schemes=[_scheme_json(s, lg) for s in items])


@api.get("/schemes/<slug>")
def api_scheme(slug: str):
    s = data.get(slug)
    if not s:
        return jsonify(error="not found"), 404
    return jsonify(_scheme_json(s, _api_lang()))


@api.get("/search")
def api_search():
    lg = _api_lang()
    q = request.args.get("q", "")
    hits = search.search(q, request.args.get("cat", ""), request.args.get("for", ""), request.args.get("kind", ""),
                         request.args.get("mode", ""), limit=min(50, int(request.args.get("limit", 20) or 20)))
    return jsonify(query=q, count=len(hits), results=[
        {"slug": h.scheme["slug"], "score": round(h.score, 1), "name": data.tr(h.scheme, "name", lg),
         "short": data.tr(h.scheme, "short", lg), "category": h.scheme["category"],
         "url": share_url(f"/scheme/{h.scheme['slug']}")} for h in hits])


@api.get("/categories")
def api_categories():
    lg = _api_lang()
    counts = data.counts()
    return jsonify([{"id": c, "name": i18n.t(f"cat_{c}", lg), "count": counts[c]} for c in data.CATEGORIES])


@api.post("/eligibility")
def api_eligibility():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="send a JSON object, e.g. {\"age\": 30, \"roles\": [\"farmer\"]}"), 400
    profile = eligibility.from_dict(body)
    groups = eligibility.match_all(profile)
    return jsonify(profile=profile.as_dict(),
                   likely=[r.as_dict() for r in groups["likely"]], maybe=[r.as_dict() for r in groups["maybe"]],
                   open=[r.scheme["slug"] for r in groups["open"]],
                   fields={"gender": eligibility.GENDERS, "area": eligibility.AREAS, "social": eligibility.SOCIAL,
                           "study": eligibility.STUDY, "roles": eligibility.ROLES, "flags": eligibility.FLAGS})


@api.post("/ask")
def api_ask():
    body = request.get_json(silent=True) or {}
    lg = body.get("lang") if body.get("lang") in i18n.LANGS else lang()
    q = ask.clean_question(str(body.get("question", "")))
    if len(q) < 3:
        return jsonify(error=i18n.t("ask_short", lg)), 400
    g_ = guard()
    who = visitor()
    if not g_.try_use(who, "ai"):
        return jsonify(error=i18n.t("ask_limit", lg, m=g_.minutes_until_free(who, "ai"))), 429
    a = ask.answer(q, lg, g_)
    out = a.as_dict()
    out["cards"] = [{"slug": s["slug"], "name": data.tr(s, "name", lg), "short": data.tr(s, "short", lg),
                     "url": f"/scheme/{s['slug']}"} for s in data.many(a.schemes)] if a.provider != "rules" else []
    out["label"] = i18n.t("ask_source", lg, p=out["provider_label"]) if a.provider != "rules" else ""
    return jsonify(out)


@api.get("/helplines")
def api_helplines():
    return jsonify(hl.as_list(_api_lang()))


@api.get("/health")
def api_health():
    return jsonify(ok=True, version=APP_VERSION, schemes=len(data.schemes()), updated=data.updated())
