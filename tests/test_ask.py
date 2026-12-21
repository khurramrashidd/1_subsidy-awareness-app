from subsidysaathi import ask


def test_numbers_are_removed_before_sending():
    assert "1234" not in ask.clean_question("my aadhaar is 1234 5678 9012, which pension?")
    assert "[number removed]" in ask.clean_question("call me 9876543210")


def test_context_finds_relevant_schemes():
    slugs = [s["slug"] for s in ask.context_for("I sell vegetables on a cart, can I get a loan?")]
    assert "pm-svanidhi" in slugs


def test_ai_answer_is_grounded_and_links_are_checked(scripted_ai):
    scripted_ai["reply"] = ("You can get **₹6,000 a year** from [[pm-kisan]].\n- Also see [[pm-kmy]] for pension\n"
                            "- [[made-up-scheme]] is not real")
    a = ask.answer("pm kisan money and kisan pension", "en")
    assert a.provider == "pollinations"
    assert a.schemes == ["pm-kisan", "pm-kmy"]
    assert "<strong>₹6,000 a year</strong>" in a.html and "<li>" in a.html
    assert "made-up-scheme" not in a.html and 'href="/scheme/pm-kisan?lang=en"' in a.html
    sent = scripted_ai["calls"][0]
    assert "[[pm-kisan]]" in sent["user"] and "ONLY the facts" in sent["system"]


def test_ai_reply_language_instruction(scripted_ai):
    scripted_ai["reply"] = "पीएम-किसान [[pm-kisan]] से हर साल ₹6,000 मिलते हैं।"
    a = ask.answer("kisan", "hi")
    assert "Hindi" in scripted_ai["calls"][0]["system"] and "प्रधानमंत्री किसान" in a.html


def test_html_in_ai_reply_is_escaped(scripted_ai):
    scripted_ai["reply"] = "<script>alert(1)</script> see [[apy]] for pension details today"
    a = ask.answer("pension", "en")
    assert "<script>" not in a.html and "&lt;script&gt;" in a.html


def test_ai_failure_falls_back_to_builtin(scripted_ai):
    scripted_ai["reply"] = RuntimeError("busy")
    a = ask.answer("old age pension", "ur")
    assert a.provider == "rules" and a.schemes and a.notes


def test_no_match_says_so():
    a = ask.answer("qqqzzzxx vvvwwwyy", "en")
    assert a.provider == "rules" and not a.schemes and "myScheme" in a.text
