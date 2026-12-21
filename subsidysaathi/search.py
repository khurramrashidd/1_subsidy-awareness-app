"""Typo-tolerant scheme search in English, Hindi, Urdu and Hinglish
("kisan pension", "ghar", "scholership", "منریگا"), with filters."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from rapidfuzz import fuzz

from . import data, i18n

# Words people type that mean the same thing.
SYNONYMS = {
    "house": ["awas", "ghar", "home", "housing"], "ghar": ["house", "awas"], "awas": ["house", "ghar"],
    "farmer": ["kisan", "krishi", "agriculture"], "kisan": ["farmer"], "kheti": ["farmer", "agriculture"],
    "pension": ["pension", "old age", "maandhan"], "loan": ["credit", "rin", "karz"], "karz": ["loan"],
    "scholarship": ["chhatravriti", "vazifa", "student"], "chhatravriti": ["scholarship"],
    "health": ["hospital", "ilaj", "ayushman"], "ilaj": ["health", "hospital"], "hospital": ["ayushman", "health"],
    "job": ["rozgar", "naukri", "employment", "work"], "naukri": ["job"], "rozgar": ["job", "employment"],
    "women": ["mahila", "female", "didi"], "mahila": ["women"], "girl": ["beti", "daughter"], "beti": ["girl"],
    "gas": ["lpg", "cylinder", "ujjwala"], "cylinder": ["lpg", "gas"], "solar": ["surya", "rooftop"],
    "ration": ["anaj", "food", "grain"], "food": ["ration", "meal"], "insurance": ["bima"], "bima": ["insurance"],
    "business": ["vyapar", "udyam", "msme", "startup"], "disabled": ["divyang", "disability"],
    "divyang": ["disability"], "toilet": ["shauchalay"], "electricity": ["bijli", "solar"], "bijli": ["electricity"],
    "خاتون": ["خواتین"], "عورت": ["خواتین"], "औरत": ["महिलाएं"], "महिला": ["महिलाएं"],
    "city": ["urban", "shahar"], "shahar": ["urban"], "village": ["rural", "gramin", "gaon"], "gaon": ["rural", "gramin"],
    "nrega": ["mgnrega", "rozgar", "job card"], "mgnrega": ["vb-g ram g", "rozgar"], "narega": ["mgnrega"],
}
STOP = {"for", "the", "a", "an", "of", "and", "in", "to", "scheme", "yojana", "yojna", "govt", "government", "sarkari",
        "ki", "ka", "ke", "me", "mein", "kaise", "kya", "how", "what", "get", "apply", "i", "my", "is", "can", "which",
        "who", "do", "am", "are", "there", "any", "with", "on", "at", "from", "about",
        "को", "कैसे", "है", "हैं", "क्या", "मुझे", "मेरे", "मेरी", "के", "की", "का", "में", "से", "लिए", "कौन", "सी", "मिलते",
        "मिल", "सकता", "सकती", "योजना", "सरकारी", "और", "या", "कोई", "हूं", "हूँ",
        "کو", "کیسے", "ہے", "ہیں", "کیا", "مجھے", "میرے", "میری", "کے", "کی", "کا", "میں", "سے", "لیے", "کون", "سی",
        "ملتے", "مل", "مدد", "मदद", "help", "سکتا", "سکتی", "یوجنا", "اسکیم", "سرکاری", "اور", "یا", "کوئی", "ہوں"}


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = re.sub(r"(?<=\d)[,.](?=\d)", "", text)  # 6,000 -> 6000
    text = re.sub(r"[^\w\sऀ-ॿ؀-ۿ₹-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Hit:
    scheme: dict
    score: float


@lru_cache(maxsize=1)
def _index() -> list[tuple]:
    rows = []
    for s in data.schemes():
        names = [norm(v) for v in s["name"].values()] + [norm(s["slug"].replace("-", " "))]
        name_tokens = set(" ".join(names).split())
        labels = [i18n.t(f"aud_{a}", lang) for a in s.get("audiences", []) for lang in ("hi", "ur")]
        labels += [i18n.t(f"cat_{s['category']}", lang) for lang in ("en", "hi", "ur")]
        tags = norm(" ".join(s.get("tags", []) + labels) + f" {s['category']} {s['kind']} " + " ".join(s.get("audiences", [])))
        tag_tokens = set(tags.split())
        short_tokens = set(norm(" ".join(s["short"].values())).split())
        body_tokens = set(norm(" ".join([s["benefit"], s["who"], s.get("ministry", "")])).split())
        rows.append((s, names, name_tokens, tags, tag_tokens, short_tokens, body_tokens))
    return rows


def _word_weight(w: str, row) -> float:
    _, names, name_tokens, tags, tag_tokens, short_tokens, body_tokens = row
    if w in name_tokens or w in tag_tokens:
        return 3.0
    if len(w) >= 3 and any(t.startswith(w) for t in name_tokens | tag_tokens):
        return 2.5  # start of a word: "schol" -> scholarship
    if len(w) >= 4:
        if any(fuzz.ratio(w, t) >= 80 for t in name_tokens | tag_tokens if abs(len(t) - len(w)) <= 3):
            return 2.0  # a typo: "scholership", "pensoin"
    if w in short_tokens:
        return 1.2
    if len(w) >= 4 and w in body_tokens:
        return 0.6
    return 0.0


def _importance(words: list[str]) -> dict[str, float]:
    """Rare words count more than common ones ("pregnant" beats "woman")."""
    rows = _index()
    out = {}
    for w in words:
        df = sum(1 for r in rows if _word_weight(w, r) >= 2.5)
        out[w] = 1.0 + math.log((len(rows) + 1) / (1 + df)) if df else 1.0
    return out


def score(q: str, row, importance: dict[str, float] | None = None) -> float:
    words = [w for w in q.split() if w not in STOP and len(w) >= 2] or [w for w in q.split() if len(w) >= 2]
    if not words:
        return 0.0
    imp = importance or {w: 1.0 for w in words}
    total = 0.0
    for w in words:
        weight = _word_weight(w, row)
        if weight < 2.0:
            for syn in SYNONYMS.get(w, []):
                if " " in syn:
                    hit = syn in row[3] or any(syn in n for n in row[1])
                    weight = max(weight, 2.1 if hit else 0.0)
                else:
                    weight = max(weight, 0.7 * _word_weight(syn, row))
        total += weight * imp.get(w, 1.0)
    value = 100.0 * total / (3.0 * sum(imp.get(w, 1.0) for w in words))
    phrase = " ".join(words)
    names = row[1]
    if len(phrase) >= 3 and any(phrase in n for n in names):
        value += 20
    value += max(fuzz.WRatio(phrase, n) for n in names) / 20  # 0-5 point tie-breaker
    return min(value, 125.0)


def filter_schemes(schemes: list[dict], category: str = "", audience: str = "", kind: str = "", mode: str = "") -> list[dict]:
    out = schemes
    if category in data.CATEGORIES:
        out = [s for s in out if s["category"] == category]
    if audience in data.AUDIENCES:
        out = [s for s in out if audience in s.get("audiences", [])]
    if kind in data.KINDS:
        out = [s for s in out if s["kind"] == kind]
    if mode in data.MODES:
        out = [s for s in out if s.get("mode", "online") == mode]
    return out


def search(query: str, category: str = "", audience: str = "", kind: str = "", mode: str = "",
           limit: int = 100, threshold: float = 40.0) -> list[Hit]:
    q = norm(query)[:120]
    allowed = {s["slug"] for s in filter_schemes(data.schemes(), category, audience, kind, mode)}
    rows = [r for r in _index() if r[0]["slug"] in allowed]
    if not q:
        return [Hit(r[0], 0.0) for r in rows][:limit]
    words = [w for w in q.split() if w not in STOP and len(w) >= 2] or [w for w in q.split() if len(w) >= 2]
    imp = _importance(words[:12])
    hits = [Hit(r[0], score(q, r, imp)) for r in rows]
    hits = [h for h in hits if h.score >= threshold]
    hits.sort(key=lambda h: -h.score)
    return hits[:limit]


def suggest(query: str, n: int = 6) -> list[dict]:
    return [h.scheme for h in search(query, limit=n)]
