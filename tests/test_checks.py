import copy
from datetime import date
from pathlib import Path
from typing import Literal

import pytest

from company_story.checks import partial_year_start, run_checks
from company_story.cleaner import clean
from company_story.loader import load_filings

DATASET = Path(__file__).parent.parent / "data" / "filings.json"
AS_OF = date(2026, 12, 30)


def filing(filing_id, form, filed, year=None, **fields):
    return {"id": filing_id, "form": form, "filed": filed, "financial_year": year, **fields}


def accounts(filing_id, start, revenue=100, profit=5, **extra):
    year = f"{start}-{(start + 1) % 100:02d}"
    extra = {"unit": "lakhs", "revenue": revenue, "profit": profit} | extra
    filed = extra.pop("filed", f"{start + 1}-10-30")
    return filing(filing_id, "Accounts", filed, year, **extra)


def incorporated(filed="2018-07-01"):
    return filing("I1", "Incorporation", filed, directors=["A", "B"], capital_inr=100000)


def loan(filing_id, form, filed, amount=500000):
    return filing(filing_id, form, filed, lender="Bank", amount_inr=amount)


def check(*filings):
    return run_checks(clean({"filings": list(filings)}), as_of=AS_OF)


def codes(*filings):
    return {issue.code for issue in check(*filings)}


def real_issues():
    return run_checks(clean(load_filings(DATASET)), as_of=AS_OF)


# ---------- the supplied dataset ----------


def test_exact_issues_in_the_real_dataset():
    found = {(i.code, i.severity, i.source_ids) for i in real_issues()}

    assert found == {
        ("revenue_change", "high", ("S1204", "S1239")),
        ("loan_order", "high", ("S1102", "S1190")),
        ("revision", "medium", ("S1166", "S1171")),
        ("uncertain_base", "medium", ("S1239", "S1266")),
        ("missing_accounts", "medium", ("S1129", "S1171")),
        ("duplicate", "low", ("S1081",)),
        ("date_format", "low", ("S1081",)),
        ("partial_year", "low", ("S1014", "S1042")),
        ("missing_returns", "low", ("S1001", "S1266")),
    }


def test_every_issue_is_complete_and_traceable():
    records = clean(load_filings(DATASET))
    lookup = {r.position: r.id for r in records}

    for issue in run_checks(records, as_of=AS_OF):
        assert issue.severity in {"high", "medium", "low"}
        assert issue.explanation and issue.treatment and issue.records
        assert all(lookup[position] == filing_id for position, filing_id in issue.records)


def test_duplicate_refers_to_both_original_records():
    duplicate = next(i for i in real_issues() if i.code == "duplicate")

    assert [position for position, _ in duplicate.records] == [7, 8]


def test_checks_change_nothing():
    data = load_filings(DATASET)
    original = copy.deepcopy(data)
    records = clean(data)
    cleaned = copy.deepcopy(records)

    run_checks(records, as_of=AS_OF)

    assert records == cleaned
    assert data == original


def test_most_severe_issues_come_first():
    order = [i.severity for i in real_issues()]

    assert order == sorted(order, key=["high", "medium", "low"].index)


# ---------- one rule at a time ----------


def test_a_tidy_file_has_no_issues():
    returns = filing("R1", "Annual return", "2019-11-30", "2018-19", shareholders=2)

    assert check(incorporated("2018-04-01"), accounts("A1", 2018), returns) == []


def test_exact_duplicate():
    assert "duplicate" in codes(accounts("A1", 2019), accounts("A1", 2019))
    assert "duplicate" not in codes(accounts("A1", 2019), accounts("A2", 2020))


def test_revision():
    revised = accounts("A2", 2019, revenue=110, filed="2020-12-01", note="Revised")

    assert "revision" in codes(accounts("A1", 2019), revised)
    assert "revision" not in codes(accounts("A1", 2019))


def test_matching_figures_are_flagged_and_kept():
    records = clean({"filings": [accounts("A1", 2019), accounts("A2", 2019)]})
    issue = next(i for i in run_checks(records, as_of=AS_OF) if i.code == "same_figures")

    assert issue.source_ids == ("A1", "A2")
    assert [r.status for r in records] == ["active", "active"]


def test_conflicting_accounts():
    assert "conflict" in codes(accounts("A1", 2019), accounts("A2", 2019, revenue=200))
    assert "conflict" not in codes(accounts("A1", 2019))


@pytest.mark.parametrize("new, flagged", [(49, True), (50, False), (300, False), (301, True)])
def test_revenue_thresholds(new: Literal[49] | Literal[50] | Literal[300] | Literal[301], flagged: bool):
    found = codes(accounts("A1", 2019), accounts("A2", 2020, revenue=new))

    assert ("revenue_change" in found) is flagged


def test_no_growth_comparison_across_a_gap():
    assert "revenue_change" not in codes(accounts("A1", 2019), accounts("A2", 2021, revenue=1))


def test_year_after_a_questioned_figure():
    found = codes(accounts("A1", 2019), accounts("A2", 2020, revenue=10),
                  accounts("A3", 2021, revenue=12))

    assert "uncertain_base" in found


def test_partial_first_year_is_caveated_even_for_a_small_change():
    pair = accounts("A1", 2018), accounts("A2", 2019, revenue=110)

    assert "partial_year" in codes(incorporated(), *pair)
    assert "partial_year" not in codes(incorporated("2018-04-01"), *pair)

@pytest.mark.parametrize("filed, expected", [
    ("2018-07-01", 2018), ("2019-02-01", 2018), ("2018-04-01", None),
])
def test_partial_year_start(filed: Literal['2018-07-01'] | Literal['2019-02-01'] | Literal['2018-04-01'], expected: None | Literal[2018]):
    records = clean({"filings": [incorporated(filed)]})

    assert partial_year_start(records) == expected

def test_missing_accounts_and_returns():
    found = check(accounts("A1", 2019), accounts("A2", 2021))
    missing = next(i for i in found if i.code == "missing_accounts")

    assert "FY2020-21" in missing.title
    assert "missing_returns" in {i.code for i in found}
    assert "missing_accounts" not in codes(accounts("A1", 2019), accounts("A2", 2020))


def test_loan_order():
    registered = loan("L1", "Loan registered", "2020-01-20")

    assert "loan_order" in codes(registered, loan("L2", "Loan repaid", "2019-06-30"))
    assert "loan_order" not in codes(registered, loan("L2", "Loan repaid", "2021-06-30"))


def test_repayment_without_a_matching_loan():
    registered = loan("L1", "Loan registered", "2020-01-20")
    repaid = loan("L2", "Loan repaid", "2021-01-20", amount=1)

    assert "unmatched_repayment" in codes(registered, repaid)


@pytest.mark.parametrize(
    "record, code",
    [
        (accounts("A1", 2019, unit="millions"), "invalid_field"),
        (filing("S1", "Share allotment", "2020-01-01", shares=0, raised_inr=5), "invalid_field"),
        (filing("D1", "Director joined", "2020-01-01"), "invalid_field"),
        (filing("X1", "Charge", "2020-01-01"), "unknown_form"),
        (filing("R1", "Annual return", "2020-10-01", "2019", shareholders=2), "invalid_year"),
        (accounts("A1", 2019, filed="soon"), "unreadable_date"),
        (accounts("A1", 2019, filed="30/10/2020"), "date_format"),
        (accounts("A1", 2019, filed="2027-01-01"), "future_date"),
        (accounts("A1", 2019, filed="2020-03-31"), "filed_before_year_end"),
        (accounts("A1", 2019, revenue=-1, profit=-2), "negative_revenue"),
        (accounts("A1", 2019, revenue=1, profit=2), "profit_above_revenue"),
    ],
)
def test_record_rules(record: dict, code: Literal['invalid_field'] | Literal['unknown_form'] | Literal['invalid_year'] | Literal['unreadable_date'] | Literal['date_format'] | Literal['future_date'] | Literal['filed_before_year_end'] | Literal['negative_revenue'] | Literal['profit_above_revenue']):
    assert code in codes(record)


def test_event_before_incorporation():
    early = filing("D1", "Director joined", "2017-01-01", name="C")

    assert "before_incorporation" in codes(incorporated(), early)


@pytest.mark.parametrize("form, name, flagged", [
    ("Director left", "A", False), ("Director left", "Z", True),
    ("Director joined", "C", False), ("Director joined", "A", True),
])
def test_director_changes(form: Literal['Director left'] | Literal['Director joined'], name: Literal['A'] | Literal['Z'] | Literal['C'], flagged: bool):
    found = codes(incorporated(), filing("D1", form, "2020-01-01", name=name))

    assert ("director_mismatch" in found) is flagged
