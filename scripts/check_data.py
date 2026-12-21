"""Check data/schemes.json after you edit it:  python scripts/check_data.py

Prints any problem (missing translation, bad link, unknown rule value) and a
count per category. Exit code 1 if something is wrong."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from subsidysaathi import data, eligibility, i18n  # noqa: E402


def main() -> int:
    problems = data.validate()
    known_flags, known_roles = set(eligibility.FLAGS), set(eligibility.ROLES)

    def walk(slug, rule):
        for f in rule.get("flags_all", []) + rule.get("flags_none", []):
            if f not in known_flags:
                problems.append(f"{slug}: unknown flag {f}")
        for r in rule.get("roles_any", []):
            if r not in known_roles:
                problems.append(f"{slug}: unknown role {r}")
        for sub in rule.get("any_of", []):
            walk(slug, sub)

    for s in data.schemes():
        walk(s["slug"], s["rules"])
        for d in s["documents"]:
            if f"doc_{d}" not in i18n.T:
                problems.append(f"{s['slug']}: document '{d}' has no label in i18n.py (add doc_{d})")
    for p in problems:
        print("PROBLEM:", p)
    for cat, n in data.counts().items():
        print(f"{cat:12} {n}")
    print(f"{len(data.schemes())} schemes, updated {data.updated()}, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
