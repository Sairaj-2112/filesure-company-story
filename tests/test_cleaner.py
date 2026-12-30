import copy
from datetime import date
from pathlib import Path

import pytest

from company_story.cleaner import clean, parse_date, parse_financial_year, to_lakhs
from company_story.loader import load_filings

DATASET = Path(__file__).parent.parent / "data" / "filings.json"


def accounts(filing_id="A1", filed="2020-10-30", revenue=10, profit=1, **extra):
    filing = {
        "id": filing_id,
        "form": "Accounts",
        "filed": filed,
        "financial_year": "2019-20",
        "unit": "lakhs",
        "revenue": revenue,
        "profit": profit,
    }
    return filing | extra


def statuses(*filings):
    return [r.status for r in clean({"filings": list(filings)})]


def real_records():
    return clean(load_filings(DATASET))


def test_keeps_every_record_and_does_not_change_the_input():
    data = load_filings(DATASET)
    before = copy.deepcopy(data)

    records = clean(data)

    assert len(records) == 19
    assert [r.original for r in records] == before["filings"]
    assert data == before


def test_real_duplicate_is_marked_not_deleted():
    first, second = [r for r in real_records() if r.id == "S1081"]

    assert (first.status, second.status) == ("active", "duplicate")
    assert first.filed == second.filed == date(2019, 10, 29)
    assert first.original["filed"] == "29/10/2019"


def test_real_revision_replaces_the_original_accounts():
    by_id = {r.id: r for r in real_records()}

    assert by_id["S1166"].status == "superseded"
    assert by_id["S1171"].status == "active"
    assert by_id["S1171"].lakhs == {"revenue": 412.9, "profit": 29.8}


def test_real_units_are_converted_to_lakhs():
    by_id = {r.id: r for r in real_records()}

    assert by_id["S1014"].lakhs == {"revenue": 18.4, "profit": -3.1}  # rupees
    assert by_id["S1204"].lakhs == {"revenue": 638.0, "profit": 54.0}  # crores
    assert by_id["S1077"].lakhs == {"raised": 45.0}


def test_suspicious_values_are_not_corrected():
    by_id = {r.id: r for r in real_records()}

    assert by_id["S1239"].lakhs == {"revenue": 8.91, "profit": 0.77}
    assert by_id["S1190"].filed == date(2019, 6, 30)


@pytest.mark.parametrize("text", ["31/02/2020", "2020/01/01", "soon"])
def test_unreadable_dates_are_not_guessed(text):
    assert parse_date(text) is None


@pytest.mark.parametrize("text, expected", [("2018-19", "2018-19"), ("1999-00", "1999-00"),
                                            ("2018-20", None), ("2018", None)])
def test_financial_year(text, expected):
    assert parse_financial_year(text) == expected


@pytest.mark.parametrize("value, unit", [(5, "millions"), (5, None), ("5", "lakhs"),
                                         (True, "lakhs"), (float("inf"), "lakhs")])
def test_values_that_cannot_be_converted(value, unit):
    assert to_lakhs(value, unit) is None


@pytest.mark.parametrize("day, year", [("0001-01-01", "0000-01"), ("9999-12-31", "9999-00")])
def test_implausible_years_are_unreadable(day, year):
    assert parse_date(day) is None
    assert parse_financial_year(year) is None


def test_bad_values_are_noted():
    record = clean({"filings": [accounts(unit="millions")]})[0]

    assert record.lakhs == {"revenue": None, "profit": None}
    assert len(record.notes) == 2


def test_same_id_with_different_content_is_a_conflict():
    assert statuses(accounts(), accounts(revenue=11)) == ["conflict", "conflict"]


def test_different_accounts_without_revision_marker_are_a_conflict():
    assert statuses(accounts(), accounts("A2", revenue=11)) == ["conflict", "conflict"]


def test_same_figures_under_two_ids_both_stay_active():
    assert statuses(accounts(), accounts("A2")) == ["active", "active"]


def test_revision_order_in_the_file_does_not_matter():
    revised = accounts("A2", filed="2020-12-01", revenue=11, note="Revised")
    assert statuses(revised, accounts()) == ["active", "superseded"]


def test_revision_dated_before_the_original_is_a_conflict():
    revised = accounts("A2", filed="2020-01-01", revenue=11, note="Revised")
    assert statuses(accounts(), revised) == ["conflict", "conflict"]