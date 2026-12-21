"""The scheme catalogue (data/schemes.json): central government schemes checked
against official sources, with names and summaries in English, Hindi and Urdu."""

from __future__ import annotations

import json
from functools import lru_cache
from urllib.parse import quote_plus

from . import DATA

LANGS = ("en", "hi", "ur")
CATEGORIES = ["agriculture", "health", "housing", "security", "jobs", "education", "women", "disability", "minority",
              "tools"]
KINDS = ["cash", "loan", "subsidy", "insurance", "pension", "savings", "kind", "service"]
MODES = ["online", "offline"]
# "Who is it for" filter chips, worked out from each scheme's rules.
AUDIENCES = ["farmers", "women", "students", "workers", "business", "seniors", "disability", "youth", "everyone"]
REQUIRED = ("slug", "category", "kind", "checked", "name", "short", "ministry", "benefit", "who", "documents", "steps",
            "official_link", "rules")


def _audiences(s: dict) -> list[str]:
    r = s.get("rules", {})
    found: set[str] = set()

    def walk(rule: dict) -> None:
        roles = set(rule.get("roles_any", []))
        if roles & {"farmer", "livestock_fisher"}:
            found.add("farmers")
        if roles & {"student"} or rule.get("study_any"):
            found.add("students")
        if roles & {"unorganised_worker", "street_vendor", "artisan", "salaried_private"}:
            found.add("workers")
        if roles & {"business_owner", "startup_founder"}:
            found.add("business")
        if "female" in rule.get("genders", []) or "pregnant" in rule.get("flags_all", []):
            found.add("women")
        if rule.get("age_min", 0) >= 60:
            found.add("seniors")
        if "disability" in rule.get("flags_all", []):
            found.add("disability")
        if roles & {"job_seeker"} or (rule.get("age_max") and rule.get("age_max") <= 45 and rule.get("age_min", 0) >= 14):
            found.add("youth")
        for sub in rule.get("any_of", []):
            walk(sub)

    walk(r)
    if s["category"] == "disability":
        found.add("disability")
    if s["category"] == "women":
        found.add("women")
    if not r:
        found.add("everyone")
    return [a for a in AUDIENCES if a in found]


@lru_cache(maxsize=1)
def catalogue() -> dict:
    raw = json.loads((DATA / "schemes.json").read_text(encoding="utf-8"))
    schemes = raw["schemes"]
    for s in schemes:
        s["audiences"] = _audiences(s)
    return {"updated": raw.get("updated", ""), "schemes": schemes}


def schemes() -> list[dict]:
    return catalogue()["schemes"]


@lru_cache(maxsize=1)
def by_slug() -> dict[str, dict]:
    return {s["slug"]: s for s in schemes()}


@lru_cache(maxsize=1)
def by_legacy_id() -> dict[int, dict]:
    return {i: s for s in schemes() for i in s.get("legacy_ids", [])}


def get(slug: str) -> dict | None:
    return by_slug().get((slug or "").strip().lower())


def many(slugs) -> list[dict]:
    seen, out = set(), []
    for slug in slugs or []:
        s = get(slug)
        if s and s["slug"] not in seen:
            seen.add(s["slug"])
            out.append(s)
    return out


def parse_slugs(value: str | None, limit: int) -> list[str]:
    return [x for x in (value or "").replace(" ", ",").split(",") if x][:limit]


def tr(s: dict, field: str, lang: str) -> str:
    """Name / short summary in the visitor's language, English when missing."""
    value = s.get(field, "")
    if isinstance(value, dict):
        return value.get(lang) or value.get("en", "")
    return value


def in_category(cat: str) -> list[dict]:
    return [s for s in schemes() if s["category"] == cat]


def counts() -> dict[str, int]:
    out = {c: 0 for c in CATEGORIES}
    for s in schemes():
        out[s["category"]] += 1
    return out


def updated() -> str:
    return catalogue()["updated"]


# ------------------------------------------------------- old /search JSON format
def legacy(s: dict) -> dict:
    """Keeps the shape the first version of this app returned from POST /search
    (id, name, category, eligibility, official_link), with the new fields added."""
    return {
        "id": (s.get("legacy_ids") or [None])[0],
        "slug": s["slug"],
        "name": s["name"]["en"],
        "category": s["category"].title(),
        "eligibility": s["who"],
        "official_link": s["official_link"],
        "benefit": s["benefit"],
        "url": f"/scheme/{s['slug']}",
    }


def web_search_fallback(keyword: str) -> list[dict]:
    q = quote_plus(keyword)
    return [
        {"name": f"Search myScheme for '{keyword}'", "category": "myScheme (Government of India)",
         "official_link": "https://www.myscheme.gov.in/",
         "eligibility": "myScheme lists central and state schemes. Open it and search for your keyword."},
        {"name": f"Search results for '{keyword}'", "category": "Google Search",
         "official_link": f"https://www.google.com/search?q={q}+government+scheme+India+site%3Agov.in",
         "eligibility": "Click the link to view search results on Google (official .gov.in sites only)."},
    ]


def validate() -> list[str]:
    """Problems in data/schemes.json (used by the tests and scripts/check_data.py)."""
    problems: list[str] = []
    slugs: set[str] = set()
    legacy_ids: set[int] = set()
    for s in schemes():
        slug = s.get("slug", "?")
        for key in REQUIRED:
            if key not in s or s[key] in ("", None):
                problems.append(f"{slug}: missing {key}")
        if slug in slugs:
            problems.append(f"{slug}: duplicate slug")
        slugs.add(slug)
        for field in ("name", "short"):
            for lang in LANGS:
                if not s.get(field, {}).get(lang):
                    problems.append(f"{slug}: {field}.{lang} missing")
        if s.get("category") not in CATEGORIES:
            problems.append(f"{slug}: unknown category {s.get('category')}")
        if s.get("kind") not in KINDS:
            problems.append(f"{slug}: unknown kind {s.get('kind')}")
        for link in (s.get("official_link", ""), s.get("apply_link", "")):
            if link and not link.startswith("https://"):
                problems.append(f"{slug}: link must be https: {link}")
        for i in s.get("legacy_ids", []):
            if i in legacy_ids:
                problems.append(f"{slug}: legacy id {i} used twice")
            legacy_ids.add(i)
    return problems
