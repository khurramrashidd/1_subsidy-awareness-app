from subsidysaathi import data
from subsidysaathi import eligibility as el


def slugs(group):
    return [r.scheme["slug"] for r in group]


def test_farmer_with_land_gets_pm_kisan():
    p = el.Profile(age=40, roles={"farmer"}, flags={"has_land"}, flags_known=True)
    r = el.check(data.get("pm-kisan"), p)
    assert r.status == "likely"
    assert {x.key for x in r.passed} >= {"ok_role", "ok_flag"}


def test_income_tax_payer_cannot_get_pm_kisan_or_apy():
    p = el.Profile(age=30, roles={"farmer"}, flags={"has_land", "income_tax_payer"}, flags_known=True)
    assert el.check(data.get("pm-kisan"), p).status == "no"
    assert el.check(data.get("apy"), p).status == "no"


def test_apy_age_window():
    assert el.check(data.get("apy"), el.Profile(age=41, flags_known=True)).status == "no"
    assert el.check(data.get("apy"), el.Profile(age=18, flags_known=True)).status == "likely"
    r = el.check(data.get("apy"), el.Profile())
    assert r.status == "maybe" and {x.key for x in r.unknown} == {"need_age", "need_flag_not"}


def test_unknown_details_give_maybe_not_no():
    r = el.check(data.get("pmay-urban"), el.Profile(area="urban"))
    assert r.status == "maybe"


def test_any_of_for_stand_up_india():
    s = data.get("stand-up-india")
    woman = el.Profile(age=30, gender="female", roles={"business_owner"}, flags_known=True)
    sc_man = el.Profile(age=30, gender="male", social="sc", roles={"business_owner"}, flags_known=True)
    gen_man = el.Profile(age=30, gender="male", social="general", roles={"business_owner"}, flags_known=True)
    assert el.check(s, woman).status == "likely"
    assert el.check(s, sc_man).status == "likely"
    r = el.check(s, gen_man)
    assert r.status == "no" and r.failed[0].key == "no_any_of"


def test_list_based_schemes_are_never_certain():
    p = el.Profile(age=40, flags={"ration_card"}, flags_known=True)
    r = el.check(data.get("pm-jay"), p)
    assert r.status == "maybe" and r.unknown[-1].key == "list_based"


def test_seniors_70_plus_get_vay_vandana():
    assert el.check(data.get("vay-vandana"), el.Profile(age=72)).status == "likely"
    assert el.check(data.get("vay-vandana"), el.Profile(age=60)).status == "no"


def test_open_schemes():
    assert el.check(data.get("jan-aushadhi"), el.Profile()).status == "open"


def test_match_all_groups_and_documents():
    p = el.Profile(age=26, gender="female", area="rural", income=120000, social="sc", roles={"street_vendor"},
                   flags={"pregnant", "ration_card", "no_lpg"}, flags_known=True)
    g = el.match_all(p)
    likely = slugs(g["likely"])
    for want in ("pmmvy", "ujjwala", "jsy", "pm-svanidhi", "mudra", "apy"):
        assert want in likely, want
    assert "pm-kisan" not in likely + slugs(g["maybe"])
    docs = dict(el.documents(g["likely"]))
    assert docs["aadhaar"] >= 5


def test_from_form_and_from_dict_parse_safely():
    p = el.from_dict({"age": "₹ 35", "gender": "WOMAN?", "income": "1,50,000", "roles": "farmer, nonsense",
                      "flags": ["has_land", "hack"], "minority": "yes"})
    assert p.age == 35 and p.gender is None and p.income == 150000
    assert p.roles == {"farmer"} and p.flags == {"has_land"} and p.minority is True
    assert el.from_dict({"age": 500}).age is None
