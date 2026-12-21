from subsidysaathi import data, eligibility, i18n


def test_catalogue_is_valid():
    assert data.validate() == []
    assert len(data.schemes()) >= 70


def test_old_ids_1_to_20_all_map_to_a_scheme():
    assert sorted(data.by_legacy_id()) == list(range(1, 21))
    assert data.by_legacy_id()[11]["slug"] == "vb-g-ram-g"  # MGNREGA was replaced on 1 July 2026
    assert data.by_legacy_id()[1]["slug"] == "pm-kisan"


def _walk(rule, out):
    for k, v in rule.items():
        out.setdefault(k, set())
        if k == "any_of":
            for sub in v:
                _walk(sub, out)
        elif isinstance(v, list):
            out[k].update(v)
        else:
            out[k].add(v)


def test_rules_only_use_known_fields_and_values():
    used = {}
    for s in data.schemes():
        _walk(s["rules"], used)
    allowed = {"age_min", "age_max", "genders", "area", "income_max", "roles_any", "social_any", "minority",
               "study_any", "flags_all", "flags_none", "any_of"}
    assert set(used) <= allowed
    assert used.get("roles_any", set()) <= set(eligibility.ROLES)
    assert (used.get("flags_all", set()) | used.get("flags_none", set())) <= set(eligibility.FLAGS)
    assert used.get("study_any", set()) <= set(eligibility.STUDY)
    assert used.get("genders", set()) <= set(eligibility.GENDERS)


def test_every_document_has_a_translated_label():
    docs = {d for s in data.schemes() for d in s["documents"]}
    for d in docs:
        assert f"doc_{d}" in i18n.T, d


def test_links_are_official_or_known():
    for s in data.schemes():
        for link in (s["official_link"], s["apply_link"]):
            host = link.split("/")[2]
            assert host.endswith((".gov.in", ".nic.in", ".in")) or host == "www.aicte-india.org", (s["slug"], link)


def test_facts_have_a_check_date():
    for s in data.schemes():
        assert len(s["checked"]) == 10 and s["checked"].startswith("2026-")


def test_changed_schemes_carry_current_facts():
    assert "4 subsidised refills" in data.get("ujjwala")["benefit"]
    assert "125 days" in data.get("vb-g-ram-g")["benefit"]
    assert "₹9,000" in data.get("pm-internship")["short"]["en"]
    assert "2031" in data.get("stand-up-india")["benefit"]
