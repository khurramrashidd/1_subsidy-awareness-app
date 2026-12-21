"""Eligibility checker: a small, explainable rules engine.

Each scheme has machine rules in data/schemes.json, for example
    {"age_min": 18, "age_max": 40, "roles_any": ["farmer"], "flags_none": ["income_tax_payer"]}
A profile is compared with every rule and each scheme gets one status:

    likely  every rule passes
    maybe   no rule fails, but a detail is missing, or the final list is decided
            by government data (for example SECC lists for PM-JAY)
    open    the scheme has no conditions (open to everyone)
    no      at least one rule fails

Every decision carries reasons, shown to the visitor as "Why" bullets.
Nothing here is stored: profiles live only for the request."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import data

GENDERS = ["female", "male", "other"]
AREAS = ["rural", "urban"]
SOCIAL = ["general", "obc", "sc", "st"]
STUDY = ["none", "school_1_8", "school_9_12", "college"]
ROLES = ["farmer", "livestock_fisher", "unorganised_worker", "street_vendor", "artisan", "business_owner",
         "startup_founder", "student", "job_seeker", "salaried_private", "homemaker"]
FLAGS = ["has_land", "ration_card", "no_pucca_house", "no_lpg", "income_tax_payer", "govt_employee", "first_job",
         "pregnant", "child_under_6", "child_6_14", "girl_child_under_10", "disability", "widow", "breadwinner_died",
         "tb_treatment"]


@dataclass
class Profile:
    age: int | None = None
    gender: str | None = None
    area: str | None = None
    income: int | None = None  # yearly family income in rupees
    social: str | None = None
    minority: bool | None = None
    study: str | None = None
    roles: set[str] | None = None
    flags: set[str] = field(default_factory=set)
    flags_known: bool = False  # True when the visitor saw every yes/no question (web form)

    def as_dict(self) -> dict:
        return {"age": self.age, "gender": self.gender, "area": self.area, "income": self.income,
                "social": self.social, "minority": self.minority, "study": self.study,
                "roles": sorted(self.roles) if self.roles is not None else None, "flags": sorted(self.flags),
                "flags_known": self.flags_known}


def _int(value) -> int | None:
    if value in (None, ""):
        return None
    try:
        n = int(float(str(value).replace(",", "").replace("₹", "").strip()))
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def _choice(value, allowed) -> str | None:
    value = (str(value).strip().lower() if value is not None else "")
    return value if value in allowed else None


def from_dict(d: dict, flags_known: bool | None = None) -> Profile:
    """From JSON (API / MCP) or a submitted form (values as strings)."""
    age = _int(d.get("age"))
    if age is not None and age > 120:
        age = None
    roles_raw = d.get("roles")
    if isinstance(roles_raw, str):
        roles_raw = [r for r in roles_raw.replace(" ", ",").split(",") if r]
    roles = None if roles_raw is None else {r for r in roles_raw if r in ROLES}
    flags_raw = d.get("flags") or []
    if isinstance(flags_raw, str):
        flags_raw = [f for f in flags_raw.replace(" ", ",").split(",") if f]
    flags = {f for f in flags_raw if f in FLAGS}
    minority = d.get("minority")
    if isinstance(minority, str):
        minority = minority.lower() in ("1", "true", "yes", "on")
    known = bool(d.get("flags_known")) if flags_known is None else flags_known
    return Profile(age=age, gender=_choice(d.get("gender"), GENDERS), area=_choice(d.get("area"), AREAS),
                   income=_int(d.get("income")), social=_choice(d.get("social"), SOCIAL),
                   minority=minority if isinstance(minority, bool) else None,
                   study=_choice(d.get("study"), STUDY), roles=roles, flags=flags, flags_known=known)


def from_form(form) -> Profile:
    """A web form: every checkbox was shown, so an unticked box means 'no'."""
    d = {k: form.get(k) for k in ("age", "gender", "area", "income", "social", "study")}
    d["roles"] = form.getlist("roles")
    d["flags"] = form.getlist("flags")
    d["minority"] = bool(form.get("minority"))
    return from_dict(d, flags_known=True)


# ------------------------------------------------------------------ engine
@dataclass
class Reason:
    key: str  # i18n key, e.g. ok_age
    params: dict = field(default_factory=dict)


@dataclass
class Result:
    scheme: dict
    status: str
    passed: list[Reason] = field(default_factory=list)
    unknown: list[Reason] = field(default_factory=list)
    failed: list[Reason] = field(default_factory=list)

    @property
    def score(self) -> int:
        return len(self.passed) * 2 - len(self.unknown)

    def as_dict(self) -> dict:
        def pack(rs):
            return [{"key": r.key, **r.params} for r in rs]
        return {"slug": self.scheme["slug"], "status": self.status, "passed": pack(self.passed),
                "unknown": pack(self.unknown), "failed": pack(self.failed)}


def _range(lo, hi) -> dict:
    return {"lo": lo if lo is not None else "", "hi": hi if hi is not None else ""}


def _check(rule: dict, p: Profile) -> tuple[list[Reason], list[Reason], list[Reason]]:
    ok: list[Reason] = []
    unk: list[Reason] = []
    bad: list[Reason] = []
    lo, hi = rule.get("age_min"), rule.get("age_max")
    if lo is not None or hi is not None:
        if p.age is None:
            unk.append(Reason("need_age", _range(lo, hi)))
        elif (lo is not None and p.age < lo) or (hi is not None and p.age > hi):
            bad.append(Reason("no_age", {"age": p.age, **_range(lo, hi)}))
        else:
            ok.append(Reason("ok_age", {"age": p.age, **_range(lo, hi)}))
    if rule.get("genders"):
        if p.gender is None:
            unk.append(Reason("need_gender", {"value": rule["genders"][0]}))
        elif p.gender in rule["genders"]:
            ok.append(Reason("ok_gender", {"value": p.gender}))
        else:
            bad.append(Reason("no_gender", {"value": rule["genders"][0]}))
    if rule.get("area"):
        if p.area is None:
            unk.append(Reason("need_area", {"value": rule["area"][0]}))
        elif p.area in rule["area"]:
            ok.append(Reason("ok_area", {"value": p.area}))
        else:
            bad.append(Reason("no_area", {"value": rule["area"][0]}))
    if rule.get("income_max") is not None:
        cap = rule["income_max"]
        if p.income is None:
            unk.append(Reason("need_income", {"max": cap}))
        elif p.income <= cap:
            ok.append(Reason("ok_income", {"max": cap}))
        else:
            bad.append(Reason("no_income", {"max": cap}))
    if rule.get("roles_any"):
        want = rule["roles_any"]
        if p.roles is None or not p.roles:
            unk.append(Reason("need_role", {"values": want}))
        else:
            hit = [r for r in want if r in p.roles]
            if hit:
                ok.append(Reason("ok_role", {"value": hit[0]}))
            else:
                bad.append(Reason("no_role", {"values": want}))
    if rule.get("social_any"):
        want = rule["social_any"]
        if p.social is None:
            unk.append(Reason("need_social", {"values": want}))
        elif p.social in want:
            ok.append(Reason("ok_social", {"value": p.social}))
        else:
            bad.append(Reason("no_social", {"values": want}))
    if rule.get("minority"):
        if p.minority is None:
            unk.append(Reason("need_minority"))
        elif p.minority:
            ok.append(Reason("ok_minority"))
        else:
            bad.append(Reason("no_minority"))
    if rule.get("study_any"):
        want = rule["study_any"]
        if p.study is None:
            unk.append(Reason("need_study", {"values": want}))
        elif p.study in want:
            ok.append(Reason("ok_study", {"value": p.study}))
        else:
            bad.append(Reason("no_study", {"values": want}))
    for flag in rule.get("flags_all", []):
        if flag in p.flags:
            ok.append(Reason("ok_flag", {"flag": flag}))
        elif p.flags_known:
            bad.append(Reason("no_flag", {"flag": flag}))
        else:
            unk.append(Reason("need_flag", {"flag": flag}))
    for flag in rule.get("flags_none", []):
        if flag in p.flags:
            bad.append(Reason("no_flag_not", {"flag": flag}))
        elif p.flags_known:
            ok.append(Reason("ok_flag_not", {"flag": flag}))
        else:
            unk.append(Reason("need_flag_not", {"flag": flag}))
    if rule.get("any_of"):
        subs = [_check(sub, p) for sub in rule["any_of"]]
        full = [s for s in subs if not s[1] and not s[2]]
        open_ = [s for s in subs if not s[2]]
        if full:
            ok.extend(full[0][0])
        elif open_:
            unk.extend(open_[0][1])
            ok.extend(open_[0][0])
        else:
            bad.append(Reason("no_any_of", {"n": len(subs)}))
    return ok, unk, bad


def check(scheme: dict, p: Profile) -> Result:
    rules = scheme.get("rules") or {}
    if not rules:
        return Result(scheme, "open")
    ok, unk, bad = _check(rules, p)
    if bad:
        return Result(scheme, "no", ok, unk, bad)
    if unk:
        return Result(scheme, "maybe", ok, unk, bad)
    if scheme.get("list_based"):
        return Result(scheme, "maybe", ok, [Reason("list_based")], bad)
    return Result(scheme, "likely", ok, unk, bad)


def match_all(p: Profile, schemes: list[dict] | None = None) -> dict[str, list[Result]]:
    groups: dict[str, list[Result]] = {"likely": [], "maybe": [], "open": [], "no": []}
    for s in schemes if schemes is not None else data.schemes():
        r = check(s, p)
        groups[r.status].append(r)
    for key in ("likely", "maybe"):
        groups[key].sort(key=lambda r: (-r.score, data.CATEGORIES.index(r.scheme["category"])))
    return groups


def documents(results: list[Result] | list[dict]) -> list[tuple[str, int]]:
    """Every document the chosen schemes ask for, most needed first."""
    count: dict[str, int] = {}
    for r in results:
        s = r.scheme if isinstance(r, Result) else r
        for d in s.get("documents", []):
            count[d] = count.get(d, 0) + 1
    return sorted(count.items(), key=lambda kv: (-kv[1], kv[0]))
