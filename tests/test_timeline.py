import copy
from datetime import date
from pathlib import Path

from company_story.analysis import build_timeline
from company_story.checks import run_checks
from company_story.cleaner import clean
from company_story.loader import load_filings

DATASET = Path(__file__).parent.parent / "data" / "filings.json"
AS_OF = date(2026, 12, 30)


def timeline_for(data):
    records = clean(data)
    return build_timeline(records, run_checks(records, as_of=AS_OF))


def real():
    return timeline_for(load_filings(DATASET))


def entries():
    return [e for year in real() for e in year.entries]


def entry(source_id):
    return next(e for e in entries() if source_id in e.source_ids)


def codes(item):
    return {i.code for i in item.issues}


def filing(filing_id, form, filed, year=None, **fields):
    return {"id": filing_id, "form": form, "filed": filed, "financial_year": year, **fields}


def accounts(filing_id, revenue=100):
    return filing(filing_id, "Accounts", "2020-10-30", "2019-20",
                  unit="lakhs", revenue=revenue, profit=5)


def test_years_run_in_order_and_entries_by_filing_date():
    years = real()

    assert [y.financial_year for y in years] == [
        "2016-17", "2017-18", "2018-19", "2019-20", "2020-21",
        "2021-22", "2022-23", "2023-24", "2024-25",
    ]
    for year in years:
        dates = [e.filed for e in year.entries]
        assert dates == sorted(dates)


def test_every_source_filing_is_represented():
    ids = {filing_id for e in entries() for filing_id in e.source_ids}

    assert ids == {f["id"] for f in load_filings(DATASET)["filings"]}
    assert len(entries()) == 17  # 19 records, less one repeat and one earlier version


def test_financial_year_is_separate_from_filing_date():
    first_accounts = entry("S1014")

    assert first_accounts.financial_year == "2016-17"
    assert first_accounts.filed == date(2017, 10, 28)
    assert entry("S1077").financial_year == "2018-19"  # filed February 2019


def test_duplicate_appears_once():
    assert [e.source_ids for e in entries()].count(("S1081",)) == 1
    assert [position for position, _ in entry("S1081").records] == [7, 8]


def test_revision_is_clear():
    revised = entry("S1171")

    assert revised.is_revised
    assert revised.title == "Revised accounts for FY2021-22"
    assert revised.source_ids == ("S1171", "S1166")
    assert revised.details == (
        "Revenue ₹412.9 lakh, profit ₹29.8 lakh",
        "Replaces S1166, filed 2022-10-27: revenue ₹402.9 lakh, profit ₹31.5 lakh",
    )


def test_loans_keep_their_dates_and_are_flagged():
    year = next(y for y in real() if y.financial_year == "2019-20")
    loans = [e for e in year.entries if e.form.startswith("Loan")]

    assert [(e.form, e.filed) for e in loans] == [
        ("Loan repaid", date(2019, 6, 30)), ("Loan registered", date(2020, 1, 20)),
    ]
    assert all("loan_order" in codes(e) for e in loans)


def test_major_events_and_quieter_filings():
    assert all(e.is_major != (e.form in ("Accounts", "Annual return")) for e in entries())


def test_details_come_only_from_the_filing():
    assert entry("S1001").details == ("Directors: Meera Joshi, Arvind Rao", "Capital: ₹1 lakh")
    assert entry("S1077").details == ("Shares: 15,000", "Amount raised: ₹45 lakh")
    assert entry("S1130").title == "Director left: Arvind Rao"
    assert entry("S1130").details == ()
    assert entry("S1014").details == ("Revenue ₹18.4 lakh, loss ₹3.1 lakh",)


def test_comparison_warning_stays_on_its_own_year():
    assert "revenue_change" in codes(entry("S1239"))
    assert "revenue_change" not in codes(entry("S1204"))


def test_missing_year_is_marked():
    missing = [y for y in real() if y.accounts_missing]

    assert [y.financial_year for y in missing] == ["2020-21"]
    assert [e.form for e in missing[0].entries] == ["Director left", "Director joined"]


def test_unreadable_date_goes_in_the_unknown_group():
    years = timeline_for({"filings": [
        accounts("A1"), filing("D1", "Director joined", "soon", name="C"),
    ]})

    assert years[-1].financial_year is None
    assert years[-1].entries[0].filed is None


def test_missing_details_are_not_invented():
    years = timeline_for({"filings": [filing("L1", "Loan repaid", "2020-01-01")]})

    assert years[0].entries[0].details == ()


def test_matching_accounts_share_an_entry_and_conflicts_do_not():
    same = timeline_for({"filings": [accounts("A1"), accounts("A2")]})
    different = timeline_for({"filings": [accounts("A1"), accounts("A2", revenue=200)]})

    assert [e.source_ids for e in same[0].entries] == [("A1", "A2")]
    assert [e.source_ids for e in different[0].entries] == [("A1",), ("A2",)]


def test_timeline_changes_nothing():
    records = clean(load_filings(DATASET))
    issues = run_checks(records, as_of=AS_OF)
    before = copy.deepcopy((records, issues))

    build_timeline(records, issues)

    assert (records, issues) == before

