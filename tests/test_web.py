import re

import pytest

PAGES = ["/", "/schemes", "/schemes?q=kisan", "/schemes?cat=health&for=women", "/scheme/pm-kisan", "/check", "/ask",
         "/helplines", "/about", "/developers", "/compare?s=pm-kisan,apy,mudra", "/compare", "/list?s=pm-kisan,apy",
         "/saved", "/offline"]


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize("lang", ["en", "hi", "ur"])
def test_pages_render_in_every_language(client, path, lang):
    r = client.get(path + ("&" if "?" in path else "?") + f"lang={lang}")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert f'lang="{lang}"' in html
    assert ('dir="rtl"' in html) == (lang == "ur")
    assert "Ibtidaa Tech" in html
    assert not re.search(r">\s*(?:nav|cat|kind|aud|doc|flag|role)_[a-z_]+\s*<", html), "untranslated key"


def test_every_scheme_page_renders(client):
    from subsidysaathi import data

    for s in data.schemes():
        r = client.get(f"/scheme/{s['slug']}")
        assert r.status_code == 200, s["slug"]
        assert s["official_link"] in r.get_data(as_text=True)


def test_language_choice_is_remembered(client):
    client.get("/?lang=hi")
    assert 'lang="hi"' in client.get("/schemes").get_data(as_text=True)


def test_old_detail_links_redirect(client):
    for old in range(1, 21):
        r = client.get(f"/subsidy/{old}")
        assert r.status_code == 301 and r.headers["Location"].startswith("/scheme/")
    assert client.get("/subsidy/0").status_code == 404
    assert client.get("/scheme/not-a-scheme").status_code == 404


def test_old_search_endpoint_keeps_its_shape(client):
    r = client.post("/search", json={"keyword": "pension"})
    assert r.status_code == 200
    first = r.json[0]
    assert {"name", "category", "eligibility", "official_link"} <= set(first)
    none = client.post("/search", json={"keyword": "qqqzzzxx"}).json
    assert none[-1]["category"] == "Google Search" and "google.com" in none[-1]["official_link"]
    assert len(client.post("/search", json={"keyword": ""}).json) >= 70


def test_partial_search_results(client):
    r = client.get("/schemes?q=solar&partial=1")
    assert r.status_code == 200 and "<html" not in r.get_data(as_text=True) and "surya-ghar" in r.get_data(as_text=True)


def test_eligibility_form_results(client):
    r = client.post("/check?lang=en", data={"age": "34", "gender": "female", "area": "rural", "income": "150000",
                                           "roles": ["farmer"], "flags": ["has_land", "ration_card", "no_lpg"]})
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "Strong match" in html and "PM-KISAN" in html and "Ujjwala" in html
    assert "/checklist.pdf?s=" in html and "wa.me" in html
    assert "150000" not in html.split("Change my answers")[0]  # no personal data in share links


def test_checklist_pdf_in_three_languages(client):
    for lang in ("en", "hi", "ur"):
        r = client.get(f"/checklist.pdf?s=pm-kisan,ujjwala&lang={lang}")
        assert r.status_code == 200 and r.data[:5] == b"%PDF-" and len(r.data) > 20000
    assert client.get("/checklist.pdf?s=nope").status_code == 404


def test_pdf_rate_limit(client):
    codes = [client.get("/checklist.pdf?s=apy").status_code for _ in range(7)]
    assert codes[:5] == [200] * 5 and codes[-1] == 429


def test_feedback_is_stored(client, app):
    from subsidysaathi import db

    assert client.post("/feedback", json={"slug": "pm-kisan", "kind": "helpful"}).json["ok"]
    assert client.post("/feedback", json={"slug": "pm-kisan", "kind": "wrong_info", "message": "x" * 900}).status_code == 200
    assert client.post("/feedback", json={"slug": "nope", "kind": "helpful"}).status_code == 400
    assert client.post("/feedback", json={"slug": "apy", "kind": "bad"}).status_code == 400
    assert db.summary(app.extensions["subsidysaathi_store"])["pm-kisan"] == {"helpful": 1, "wrong_info": 1}


def test_api(client):
    assert client.get("/api/schemes").json["count"] >= 70
    assert client.get("/api/schemes?cat=education").json["count"] >= 5
    assert client.get("/api/schemes?slugs=apy,pm-kisan").json["count"] == 2
    one = client.get("/api/schemes/pm-kisan?lang=ur").json
    assert one["slug"] == "pm-kisan" and "کسان" in one["name_local"]
    assert client.get("/api/schemes/zzz").status_code == 404
    hits = client.get("/api/search?q=scholarship").json
    assert hits["count"] > 3 and hits["results"][0]["url"].startswith("https://")
    assert len(client.get("/api/categories").json) == 10
    assert client.get("/api/helplines?lang=hi").json[0]["number"] == "112"
    r = client.get("/api/health")
    assert r.json["ok"] and r.headers["Access-Control-Allow-Origin"] == "*"


def test_api_eligibility(client):
    r = client.post("/api/eligibility", json={"age": 30, "roles": ["street_vendor"], "flags": [], "flags_known": True})
    assert r.status_code == 200
    assert "pm-svanidhi" in [x["slug"] for x in r.json["likely"]]
    assert client.post("/api/eligibility", data="x").status_code == 400


def test_api_ask_offline_uses_builtin_answer(client):
    r = client.post("/api/ask", json={"question": "pension for street vendor", "lang": "en"})
    assert r.status_code == 200
    assert r.json["provider"] == "rules" and r.json["schemes"] and 'href="/scheme/' in r.json["html"]
    assert client.post("/api/ask", json={"question": "a"}).status_code == 400


def test_api_ask_rate_limit(client):
    codes = [client.post("/api/ask", json={"question": "farmer scheme"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_pwa_and_crawler_files(client):
    m = client.get("/manifest.webmanifest")
    assert m.mimetype == "application/manifest+json" and m.json["icons"]
    sw = client.get("/sw.js")
    assert sw.headers["Service-Worker-Allowed"] == "/" and b"caches" in sw.data
    assert client.get("/favicon.ico").status_code == 200
    assert b"Sitemap" in client.get("/robots.txt").data
    assert b"/scheme/pm-kisan" in client.get("/sitemap.xml").data
    for f in ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "logo.svg", "og-card.png", "apple-touch-icon.png"):
        assert client.get(f"/static/img/{f}").status_code == 200, f


def test_security_headers(client):
    r = client.get("/")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert "SAMEORIGIN" in r.headers["X-Frame-Options"]


def test_search_input_is_escaped(client):
    html = client.get('/schemes?q=<script>alert(1)</script>').get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
