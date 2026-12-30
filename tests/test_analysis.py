import copy
from datetime import date
from pathlib import Path

import pytest

from company_story.analysis import analyse, profit_change, profit_margin, revenue_change
from company_story.checks import run_checks
from company_story.cleaner import clean
from company_story.loader import load_filings

DATASET = Path(__file__).parent.parent / "data" / "filings.json"
AS_OF = date(2026, 12, 30)


def results_for(data):
    records = clean(data)
    return {r.financial_year: r for r in analyse(records, run_checks(records, as_of=AS_OF))}


def real():
    return results_for(load_filings(DATASET))


def accounts(filing_id, start, revenue=100, profit=10):
    return {
        "id": filing_id, "form": "Accounts", "filed": f"{start + 1}-10-30",
        "financial_year": f"{start}-{(start + 1) % 100:02d}",
        "unit": "lakhs", "revenue": revenue, "profit": profit,
    }


def rounded(value):
    return None if value is None else round(value, 1)


# year, revenue, profit, margin %, revenue change %, profit change %, profit label
EXPECTED = [
    ("2016-17", 18.4, -3.1, -16.8, None, None, "Unavailable"),
    ("2017-18", 96.4, 4.1, 4.3, 423.9, None, "Loss to profit"),
    ("2018-19", 214.7, 18.2, 8.5, 122.7, 343.9, "Increase"),
    ("2019-20", 198.3, -22.6, -11.4, -7.6, None, "Profit to loss"),
    ("2020-21", None, None, None, None, None, "Unavailable"),
    ("2021-22", 412.9, 29.8, 7.2, None, None, "Unavailable"),
    ("2022-23", 638.0, 54.0, 8.5, 54.5, 81.2, "Increase"),
    ("2023-24", 8.91, 0.77, 8.6, -98.6, -98.6, "Decrease"),
    ("2024-25", 1124.6, 102.3, 9.1, 12521.8, 13185.7, "Increase"),
]


def test_real_dataset_results():
    found = [
        (r.financial_year, r.revenue, r.profit, rounded(r.margin),
         rounded(r.revenue_change.percent), rounded(r.profit_change.percent),
         r.profit_change.label)
        for r in real().values()
    ]

    assert found == EXPECTED


def test_missing_year_is_unavailable_not_zero():
    gap = real()["2020-21"]

    assert (gap.status, gap.revenue, gap.profit, gap.margin) == ("unavailable", None, None, None)
    assert gap.source_ids == ()


def test_only_sound_comparisons_are_highlighted():
    highlighted = [y for y, r in real().items() if r.revenue_change.highlight]

    assert highlighted == ["2018-19", "2019-20", "2022-23"]
    assert highlighted == [y for y, r in real().items() if r.profit_change.highlight]


@pytest.mark.parametrize("year, expected", [
    ("2017-18", "not_like_for_like"),
    ("2023-24", "needs_verification"),
    ("2024-25", "needs_verification"),
])
def test_questionable_comparisons_stay_visible(year, expected):
    result = real()[year]

    assert result.revenue_change.percent is not None
    assert result.revenue_change.comparability == expected
    assert result.profit_change.comparability == expected


def test_source_ids():
    results = real()

    assert results["2018-19"].source_ids == ("S1081",)
    assert results["2021-22"].source_ids == ("S1171",)  # the revision
    assert results["2022-23"].previous_source_ids == ("S1171",)
    assert results["2024-25"].previous_source_ids == ("S1239",)
    assert results["2021-22"].previous_source_ids == ()


def test_warnings_reach_the_right_year():
    results = real()

    assert "revision" in results["2021-22"].warnings
    assert "revenue_change" in results["2023-24"].warnings
    assert "revenue_change" not in results["2022-23"].warnings
    assert results["2016-17"].is_partial_year


@pytest.mark.parametrize("old, new, label, percent", [
    (10, 15, "Increase", 50),
    (10, 5, "Decrease", -50),
    (10, 10, "No change", 0),
    (-10, -5, "Loss narrowed", None),
    (-5, -10, "Loss widened", None),
    (-5, -5, "Loss unchanged", None),
    (-5, 5, "Loss to profit", None),
    (5, -5, "Profit to loss", None),
    (0, 5, "Break-even to profit", None),
    (0, -5, "Break-even to loss", None),
    (0, 0, "Break-even both years", None),
    (5, 0, "Profit to break-even", None),
    (-5, 0, "Loss to break-even", None),
])
def test_profit_change(old, new, label, percent):
    change = profit_change(old, new)

    assert (change.label, change.percent, change.amount) == (label, percent, new - old)


def test_revenue_change_edge_cases():
    assert revenue_change(None, 5).amount is None
    assert revenue_change(0, 5).percent is None
    assert revenue_change(0, 5).amount == 5


@pytest.mark.parametrize("revenue, profit, expected", [
    (200, 10, 5), (200, -10, -5), (0, 1, None), (-5, 1, None), (None, 1, None), (5, None, None),
])
def test_profit_margin(revenue, profit, expected):
    assert profit_margin(revenue, profit) == expected


def test_conflicting_year():
    data = {"filings": [accounts("A1", 2019), accounts("A2", 2019, revenue=200),
                        accounts("A3", 2020)]}
    results = results_for(data)

    assert results["2019-20"].status == "conflict"
    assert results["2019-20"].revenue is None
    assert results["2020-21"].revenue_change.label == "Unavailable"
    assert results["2020-21"].previous_source_ids == ("A1", "A2")


def test_no_accounts():
    assert analyse([], []) == []


def test_analysis_changes_nothing():
    records = clean(load_filings(DATASET))
    issues = run_checks(records, as_of=AS_OF)
    before = copy.deepcopy((records, issues))

    analyse(records, issues)

    assert (records, issues) == before
