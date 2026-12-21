import re
from pathlib import Path

from subsidysaathi import data, eligibility, i18n

ROOT = Path(__file__).resolve().parent.parent


def test_every_key_has_three_languages():
    assert i18n.missing() == []


def test_every_key_used_in_templates_and_code_exists():
    used = set()
    for f in (ROOT / "templates").glob("*.html"):
        used |= set(re.findall(r"\bt\(\s*'([a-z0-9_]+)'", f.read_text(encoding="utf-8")))
    for f in (ROOT / "subsidysaathi").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        used |= set(re.findall(r"\bT\(\s*\"([a-z0-9_]+)\"", text))
        used |= set(re.findall(r"i18n\.t\(\s*\"([a-z0-9_]+)\"", text))
        used |= set(re.findall(r"\bt\(\s*\"([a-z0-9_]+)\", lang", text))
    missing = sorted(k for k in used if k not in i18n.T and not k.endswith("_"))
    assert not missing, missing
    assert len(used) > 120


def test_dynamic_keys_exist():
    keys = ([f"cat_{c}" for c in data.CATEGORIES] + [f"kind_{k}" for k in data.KINDS] +
            [f"aud_{a}" for a in data.AUDIENCES] + [f"mode_{m}" for m in data.MODES] +
            [f"role_{r}" for r in eligibility.ROLES] + [f"flag_{f}" for f in eligibility.FLAGS] +
            [f"gender_{g}" for g in eligibility.GENDERS] + [f"area_{a}" for a in eligibility.AREAS] +
            [f"social_{s}" for s in eligibility.SOCIAL] + [f"study_{s}" for s in eligibility.STUDY])
    from subsidysaathi.helplines import HELPLINES

    keys += [f"hl_{h[0]}" for h in HELPLINES]
    reasons = ["ok_", "no_", "need_"]
    keys += [p + x for p in reasons for x in ("age", "gender", "area", "income", "role", "social", "minority", "study",
                                              "flag", "flag_not")]
    assert [k for k in keys if k not in i18n.T] == []


def test_formatting_and_fallback():
    assert i18n.t("results_count", "hi", n=5) == "5 योजनाएं"
    assert i18n.t("results_count", "en", n=1) == "1 scheme"
    assert i18n.t("no_such_key", "ur") == "no_such_key"
    assert i18n.t("nav_home", "xx") == "Home"


def test_scheme_translations_use_the_right_script():
    for s in data.schemes():
        assert re.search(r"[ऀ-ॿ]", s["name"]["hi"] + s["short"]["hi"]), s["slug"]
        assert re.search(r"[؀-ۿ]", s["name"]["ur"] + s["short"]["ur"]), s["slug"]
