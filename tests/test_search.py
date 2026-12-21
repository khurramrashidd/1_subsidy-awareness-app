import pytest

from subsidysaathi import search


def top(q, n=3):
    return [h.scheme["slug"] for h in search.search(q, limit=n)]


@pytest.mark.parametrize("query, expected", [
    ("pm kisan", "pm-kisan"), ("kisan pension", "pm-kmy"), ("scholership", "nsp"), ("منریگا", "vb-g-ram-g"),
    ("mgnrega", "vb-g-ram-g"), ("gas cylinder", "ujjwala"), ("street vendor", "pm-svanidhi"), ("tb", "nikshay-poshan"),
    ("ayushman card", "pm-jay"), ("solar", "surya-ghar"), ("girl child savings", "ssy"), ("widow", "ignwps"),
    ("house in city", "pmay-urban"), ("किसान", "pm-kisan"), ("mudra", "mudra"), ("old age pension", "ignoaps"),
])
def test_finds_the_right_scheme(query, expected):
    assert expected in top(query), (query, top(query))


def test_nonsense_finds_nothing_and_empty_lists_all():
    assert search.search("qqqzzzxx") == []
    assert len(search.search("")) == len(search.search("", limit=500))


def test_filters():
    hits = search.search("", category="health", limit=200)
    assert hits and all(h.scheme["category"] == "health" for h in hits)
    hits = search.search("", audience="seniors", limit=200)
    assert {"vay-vandana", "ignoaps"} <= {h.scheme["slug"] for h in hits}
    assert all(h.scheme["kind"] == "loan" for h in search.search("", kind="loan", limit=200))
