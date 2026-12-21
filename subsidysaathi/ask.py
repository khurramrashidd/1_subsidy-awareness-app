"""Ask SubsidySaathi: answers grounded only in the app's own scheme data.

1. The question is searched in the catalogue; the best matching schemes become the
   context (nothing else is sent; Aadhaar-like numbers are removed first).
2. A free AI writes a short answer in the visitor's language and cites schemes as
   [[slug]]. Unknown slugs are dropped, known ones become links.
3. When every AI service is busy or switched off, the built-in answer lists the
   closest schemes with their one-line summaries."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from . import data, i18n, llm, search
from .guard import UsageGuard

MAX_QUESTION = 600
CONTEXT_SCHEMES = 6
_LONG_NUMBER = re.compile(r"\b(?:\d[\s-]?){10,}\b")  # Aadhaar, account or phone numbers
_CITE = re.compile(r"\[\[\s*([a-z0-9-]+)\s*\]\]")


@dataclass
class Answer:
    question: str
    text: str  # plain text with [[slug]] citations
    html: str
    provider: str
    schemes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"question": self.question, "answer": self.text, "html": self.html, "provider": self.provider,
                "provider_label": llm.PROVIDER_LABELS.get(self.provider, self.provider), "schemes": self.schemes,
                "notes": self.notes}


def clean_question(q: str) -> str:
    q = re.sub(r"\s+", " ", (q or "")).strip()[:MAX_QUESTION]
    return _LONG_NUMBER.sub("[number removed]", q)


def context_for(question: str) -> list[dict]:
    hits = search.search(question, limit=CONTEXT_SCHEMES, threshold=35)
    if len(hits) < 3:  # long questions: search each meaningful word too
        seen = {h.scheme["slug"] for h in hits}
        for word in sorted(set(search.norm(question).split()), key=len, reverse=True)[:8]:
            if len(word) < 4 or word in search.STOP:
                continue
            for h in search.search(word, limit=3, threshold=60):
                if h.scheme["slug"] not in seen and len(hits) < CONTEXT_SCHEMES:
                    seen.add(h.scheme["slug"])
                    hits.append(h)
    return [h.scheme for h in hits]


def _fact_sheet(s: dict) -> str:
    lines = [f"[[{s['slug']}]] {s['name']['en']}", f"Benefit: {s['benefit']}", f"Who: {s['who']}"]
    if s.get("not_for"):
        lines.append("Not for: " + "; ".join(s["not_for"]))
    if s.get("note"):
        lines.append(f"Note: {s['note']}")
    lines.append("Apply: " + " ".join(s["steps"][:2]))
    lines.append(f"Official site: {s['official_link']}" + (f" | Helpline: {s['helpline']}" if s.get("helpline") else ""))
    lines.append(f"Facts checked: {s['checked']}")
    return "\n".join(lines)


def system_prompt(lang: str) -> str:
    return (
        "You are SubsidySaathi, a friendly helper that explains Indian central government schemes to ordinary people. "
        "Use ONLY the facts in the SCHEMES block. If the answer is not there, say you do not know and suggest the "
        "official website or myScheme (www.myscheme.gov.in). Never invent amounts, dates, rules or links. "
        f"Write in {i18n.AI_LANGUAGE.get(lang, 'English')}, in simple words, under 170 words, using short lines or "
        "'- ' bullets. Every time you mention a scheme, add its id in double square brackets, for example [[pm-kisan]]. "
        "Remind the person to confirm on the official site before applying. Never ask for Aadhaar, bank or phone "
        "numbers. This is general information, not legal advice."
    )


def _accept(text: str) -> bool:
    return len(text.strip()) >= 20


def render(text: str, lang: str) -> tuple[str, list[str]]:
    """Plain AI text -> safe HTML with scheme links. Returns (html, cited slugs)."""
    cited: list[str] = []
    out = html.escape(text.strip())

    def link(m: re.Match) -> str:
        s = data.get(m.group(1))
        if not s:
            return ""
        if s["slug"] not in cited:
            cited.append(s["slug"])
        return f'<a class="cite" href="/scheme/{s["slug"]}?lang={lang}">{html.escape(data.tr(s, "name", lang))}</a>'

    out = _CITE.sub(link, out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    lines, items = [], []
    for raw in out.split("\n"):
        line = raw.strip()
        if re.match(r"^[-*•]\s+", line):
            items.append(re.sub(r"^[-*•]\s+", "", line))
            continue
        if items:
            lines.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
            items = []
        if line:
            lines.append("<p>" + re.sub(r"^#+\s*", "", line) + "</p>")
    if items:
        lines.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
    return "".join(lines), cited


def builtin(question: str, schemes: list[dict], lang: str, notes: list[str] | None = None) -> Answer:
    if not schemes:
        text = i18n.t("ask_nothing", lang)
        return Answer(question, text, f"<p>{html.escape(text)}</p>", "rules", [], notes or [])
    parts = [i18n.t("ask_rules", lang)]
    for s in schemes[:4]:
        parts.append(f"- [[{s['slug']}]]: {data.tr(s, 'short', lang)}")
    text = "\n".join(parts)
    body, cited = render(text, lang)
    return Answer(question, text, body, "rules", cited, notes or [])


def answer(question: str, lang: str = "en", guard: UsageGuard | None = None) -> Answer:
    q = clean_question(question)
    schemes = context_for(q)
    if not schemes:
        return builtin(q, [], lang)
    sheet = "\n\n".join(_fact_sheet(s) for s in schemes)
    user = f"SCHEMES:\n{sheet}\n\nQUESTION: {q}"

    def allow_cloud() -> bool:
        return guard.allow_daily("cloud_text") if guard else True

    result = llm.complete(system_prompt(lang), user, _accept, max_tokens=700, allow_cloud=allow_cloud)
    if result is None or result.provider == "rules" or not result.text:
        return builtin(q, schemes, lang, result.notes if result else [])
    text = llm.strip_ads(result.text)
    body, cited = render(text, lang)
    if not cited:  # the AI forgot to cite: show the context schemes under the answer
        cited = [s["slug"] for s in schemes[:3]]
    return Answer(q, text, body, result.provider, cited, result.notes)
