"""Free national helplines (numbers that are stable and published by the
ministries). Names are translated in i18n as hl_<key>."""

HELPLINES = [
    # (i18n key suffix, number shown, tel: value, group)
    ("112", "112", "112", "emergency"),
    ("181", "181", "181", "emergency"),
    ("1098", "1098", "1098", "emergency"),
    ("108", "108 / 102", "108", "emergency"),
    ("1930", "1930", "1930", "emergency"),
    ("14567", "14567", "14567", "care"),
    ("14416", "14416", "14416", "care"),
    ("14555", "14555", "14555", "care"),
    ("18001166666", "1800-11-6666", "18001166666", "care"),
    ("155261", "155261 / 1800-115-526", "155261", "schemes"),
    ("18001801551", "1800-180-1551", "18001801551", "schemes"),
    ("14447", "14447", "14447", "schemes"),
    ("14434", "14434", "14434", "schemes"),
    ("1967", "1967", "1967", "schemes"),
    ("1906", "1906", "1906", "schemes"),
    ("15555", "15555", "15555", "schemes"),
    ("18002677777", "1800-267-7777", "18002677777", "schemes"),
    ("1915", "1915", "1915", "schemes"),
]


def as_list(lang: str = "en") -> list[dict]:
    from .i18n import t

    return [{"name": t(f"hl_{k}", lang), "number": shown, "tel": tel, "group": group}
            for k, shown, tel, group in HELPLINES]
