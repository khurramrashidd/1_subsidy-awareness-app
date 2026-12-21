"""SubsidySaathi MCP server (official MCP Python SDK).

Six read-only tools, one resource and one prompt, for Claude Desktop, Claude
Code, VS Code, Cursor or any MCP app. Everything runs on the bundled scheme
data, so it works offline and needs no key.

    python mcp_server.py               # stdio
    python mcp_server.py --http        # Streamable HTTP on http://127.0.0.1:8000/mcp"""

from __future__ import annotations

import argparse
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import APP_NAME, APP_URL, APP_VERSION, REPO_URL, data, eligibility, i18n, search
from . import helplines as hl

OFFLINE = ToolAnnotations(readOnlyHint=True, openWorldHint=False, idempotentHint=True)
Lang = Literal["en", "hi", "ur"]
Category = Literal["agriculture", "health", "housing", "security", "jobs", "education", "women", "disability",
                   "minority", "tools"]
Audience = Literal["farmers", "women", "students", "workers", "business", "seniors", "disability", "youth", "everyone"]
Role = Literal["farmer", "livestock_fisher", "unorganised_worker", "street_vendor", "artisan", "business_owner",
               "startup_founder", "student", "job_seeker", "salaried_private", "homemaker"]
Flag = Literal["has_land", "ration_card", "no_pucca_house", "no_lpg", "income_tax_payer", "govt_employee", "first_job",
               "pregnant", "child_under_6", "child_6_14", "girl_child_under_10", "disability", "widow",
               "breadwinner_died", "tb_treatment"]
INSTRUCTIONS = (
    "SubsidySaathi knows about 78 Indian central government schemes (cash support, loans, pensions, insurance, housing, "
    "scholarships, health cover) with benefits, eligibility, documents, steps, official links and helplines. "
    "search_schemes finds schemes from plain words (English, Hindi, Urdu, Hinglish, typos are fine). get_scheme gives "
    "the full facts. check_eligibility takes a person's profile and returns likely and possible schemes with reasons. "
    "document_checklist merges the documents several schemes need. Always tell people to confirm on the official "
    "website before applying, and never ask for Aadhaar or bank numbers."
)


def _brief(s: dict, lang: str = "en") -> dict:
    return {"slug": s["slug"], "name": data.tr(s, "name", lang), "summary": data.tr(s, "short", lang),
            "category": s["category"], "type": s["kind"], "official_link": s["official_link"],
            "page": f"{APP_URL}/scheme/{s['slug']}"}


def _full(s: dict, lang: str = "en") -> dict:
    out = _brief(s, lang)
    out.update({k: s.get(k) for k in ("ministry", "benefit", "who", "not_for", "steps", "apply_link", "helpline",
                                     "note", "checked", "mode")})
    out["documents"] = [i18n.t(f"doc_{d}", lang) for d in s.get("documents", [])]
    return out


def build_server(log_level: str = "INFO") -> MCPServer:
    server = MCPServer(APP_NAME, title="SubsidySaathi: Indian government schemes", instructions=INSTRUCTIONS,
                       website_url=REPO_URL, version=APP_VERSION, log_level=log_level)

    @server.tool(annotations=OFFLINE)
    def search_schemes(query: Annotated[str, Field(max_length=200, description="Plain words, e.g. 'pension for farmers'")] = "",
                       category: Category | None = None, for_whom: Audience | None = None, lang: Lang = "en",
                       limit: Annotated[int, Field(ge=1, le=50)] = 10) -> dict:
        """Find central government schemes by need, name or keyword, with optional category / audience filters."""
        hits = search.search(query, category=category or "", audience=for_whom or "", limit=limit)
        return {"count": len(hits), "schemes": [_brief(h.scheme, lang) for h in hits],
                "note": "Central schemes only. For state schemes see https://www.myscheme.gov.in/"}

    @server.tool(annotations=OFFLINE)
    def get_scheme(slug: Annotated[str, Field(description="Scheme id from search_schemes, e.g. 'pm-kisan'")],
                   lang: Lang = "en") -> dict:
        """Full facts for one scheme: benefit, who can apply, who cannot, documents, steps, links, helpline."""
        s = data.get(slug)
        if not s:
            raise ToolError(f"No scheme with id '{slug}'. Use search_schemes first.")
        return _full(s, lang)

    @server.tool(annotations=OFFLINE)
    def check_eligibility(age: Annotated[int | None, Field(ge=0, le=120)] = None,
                          gender: Literal["female", "male", "other"] | None = None,
                          area: Literal["rural", "urban"] | None = None,
                          yearly_family_income: Annotated[int | None, Field(ge=0, description="Rupees per year")] = None,
                          social_category: Literal["general", "obc", "sc", "st"] | None = None,
                          minority: bool | None = None,
                          studying: Literal["none", "school_1_8", "school_9_12", "college"] | None = None,
                          roles: list[Role] | None = None, flags: list[Flag] | None = None,
                          all_flags_known: Annotated[bool, Field(description="True if every flag that applies was given")] = False,
                          lang: Lang = "en") -> dict:
        """Match a person's profile to schemes. 'likely' = meets every known rule; 'possible' = a detail is missing or the
        final list is made by the government. Each result lists the reasons and what is still to check."""
        p = eligibility.from_dict({"age": age, "gender": gender, "area": area, "income": yearly_family_income,
                                   "social": social_category, "minority": minority, "study": studying, "roles": roles,
                                   "flags": flags or []}, flags_known=all_flags_known)
        groups = eligibility.match_all(p)

        def pack(r):
            return _brief(r.scheme, lang) | {"reasons": [x.key for x in r.passed], "to_check": [x.key for x in r.unknown]}

        return {"likely": [pack(r) for r in groups["likely"]], "possible": [pack(r) for r in groups["maybe"][:25]],
                "open_to_all": [r.scheme["slug"] for r in groups["open"]],
                "disclaimer": "Indicative only. The official authority decides eligibility."}

    @server.tool(annotations=OFFLINE)
    def document_checklist(slugs: Annotated[list[str], Field(min_length=1, max_length=40)], lang: Lang = "en") -> dict:
        """The documents to keep ready for several schemes, most needed first."""
        items = data.many(slugs)
        if not items:
            raise ToolError("None of those scheme ids exist. Use search_schemes first.")
        docs = eligibility.documents(items)
        return {"schemes": [s["slug"] for s in items],
                "documents": [{"document": i18n.t(f"doc_{d}", lang), "needed_by": n} for d, n in docs],
                "pdf": f"{APP_URL}/checklist.pdf?s={','.join(s['slug'] for s in items)}&lang={lang}"}

    @server.tool(annotations=OFFLINE)
    def list_categories(lang: Lang = "en") -> dict:
        """Scheme categories with how many schemes each has."""
        counts = data.counts()
        return {"categories": [{"id": c, "name": i18n.t(f"cat_{c}", lang), "schemes": counts[c]} for c in data.CATEGORIES]}

    @server.tool(annotations=OFFLINE)
    def helplines(lang: Lang = "en") -> dict:
        """Free national helplines (emergency, women, children, seniors, health, farmers, workers, fraud)."""
        return {"helplines": hl.as_list(lang)}

    @server.resource("subsidysaathi://about", name="about", title="About the scheme data", mime_type="text/plain")
    def about() -> str:
        return (f"{APP_NAME} {APP_VERSION} by Ibtidaa Tech. {len(data.schemes())} central schemes, facts checked up to "
                f"{data.updated()} from official portals and PIB releases. Not a government service. {APP_URL}")

    @server.prompt(title="Find schemes for someone")
    def find_schemes_for(description: str) -> str:
        return (f"Use SubsidySaathi to find Indian government schemes for this person: {description}. Call "
                "check_eligibility with what you know, then get_scheme for the best 3, and finish with a "
                "document_checklist. Keep it simple and remind them to confirm on the official site.")

    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="SubsidySaathi MCP server (Indian government scheme tools).")
    parser.add_argument("--http", action="store_true", help="serve Streamable HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    server = build_server()
    if args.http:
        print(f"SubsidySaathi MCP server on http://{args.host}:{args.port}/mcp  (Ctrl+C to stop)", flush=True)
        server.run("streamable-http", host=args.host, port=args.port)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
