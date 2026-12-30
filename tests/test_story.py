from datetime import date
from pathlib import Path

from company_story.analysis import analyse
from company_story.checks import run_checks
from company_story.cleaner import clean
from company_story.loader import load_filings
from company_story.story import build_story

DATASET = Path(__file__).parent.parent / "data" / "filings.json"
AS_OF = date(2026, 12, 30)


def story_for(data):
    records = clean(data)
    issues = run_checks(records, as_of=AS_OF)
    return build_story(data["company"], records, analyse(records, issues), issues)


def real():
    return story_for(load_filings(DATASET))


def sentences(story):
    return [s for section in story.sections for s in section.sentences]


def all_text(story):
    cards = [f"{c.label} {c.value} {c.note}" for c in story.cards]
    return " ".join([*(s.text for s in sentences(story)), *cards])


def filing(filing_id, form, filed, year=None, **fields):
    return {"id": filing_id, "form": form, "filed": filed, "financial_year": year, **fields}


def other_company():
    """A second made-up company with different names and figures."""
    return {
        "company": "Example Looms Private Limited",
        "filings": [
            filing("B1", "Incorporation", "2020-04-01", directors=["Test Person"],
                   capital_inr=500000),
            filing("B2", "Accounts", "2021-10-01", "2020-21", unit="lakhs",
                   revenue=50, profit=-4),
            filing("B3", "Accounts", "2022-10-01", "2021-22", unit="lakhs",
                   revenue=75, profit=6),
        ],
    }


def test_real_story():
    text = all_text(real())

    for expected in [
        "incorporation was filed on 11 July 2016",
        "15,000 shares raising ₹45 lakh",
        "Based on the director changes recorded in the supplied filings, "
        "Meera Joshi and Farah Khan are the latest indicated directors.",
        "earlier than the registration filing date of 20 January 2020. "
        "This requires verification.",
        "2 shareholders for FY2016-17 and FY2017-18 and 5 shareholders for FY2022-23",
        "Revenue rose 122.7% to ₹214.7 lakh in FY2018-19",
        "Revenue fell 7.6% to ₹198.3 lakh in FY2019-20, with a loss of ₹22.6 lakh.",
        "FY2020-21 accounts are not in this file.",
        "Revised FY2021-22 accounts report revenue of ₹412.9 lakh",
        "Revenue rose 54.5% to ₹638 lakh in FY2022-23",
        "FY2024-25 accounts report revenue of ₹1,124.6 lakh and a profit of ₹102.3 lakh.",
    ]:
        assert expected in text


def test_questionable_growth_is_never_shown():
    text = all_text(real())

    for excluded in ["423.9", "98.6", "12,521", "13,185", "8.91"]:
        assert excluded not in text


def test_loan_is_introduced_first_and_not_described_as_repaid():
    text = all_text(real())

    assert text.index("registers a ₹120 lakh loan") < text.index("The repayment filing")
    assert "was repaid" not in text.lower()


def test_every_sentence_and_card_has_real_source_ids():
    ids = {f["id"] for f in load_filings(DATASET)["filings"]}
    story = real()

    for item in [*sentences(story), *story.cards]:
        assert item.source_ids
        assert set(item.source_ids) <= ids


def test_works_for_a_second_company():
    text = all_text(story_for(other_company()))

    assert "Example Looms Private Limited's incorporation was filed on 1 April 2020" in text
    assert "naming Test Person as director, with capital of ₹5 lakh." in text
    assert "Revenue rose 50.0% to ₹75 lakh in FY2021-22, with a profit of ₹6 lakh." in text
    assert "Tarangini" not in text


def test_sections_without_data_are_left_out():
    story = story_for(other_company())

    assert [s.title for s in story.sections] == ["Beginning", "Performance"]


def test_missing_values_leave_sentences_out():
    data = {"company": "Example", "filings": [
        filing("S1", "Share allotment", "2020-01-01", shares=10),
        filing("L1", "Loan registered", "2020-01-01", amount_inr=100000),
        filing("D1", "Director joined", "soon", name="C"),
    ]}
    story = story_for(data)

    assert story.sections == ()
    assert [c.label for c in story.cards] == ["High-severity issues"]


def test_latest_loss_is_labelled_as_a_loss():
    data = other_company()
    data["filings"][2]["profit"] = -6

    card = next(c for c in story_for(data).cards if c.label == "Latest loss")
    assert card.value == "₹6 lakh"
