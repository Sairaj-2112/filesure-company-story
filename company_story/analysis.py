"""Calculate year-by-year financial results from cleaned records and issues.

This module changes neither input. It decides no thresholds: whether a
comparison is questionable comes from checks.py. All money is in ₹ lakh.
"""

from dataclasses import dataclass

from company_story.checks import partial_year_start

LIKE_FOR_LIKE = "like_for_like"
NOT_LIKE_FOR_LIKE = "not_like_for_like"
NEEDS_VERIFICATION = "needs_verification"

# Issue codes from checks.py that make a comparison questionable.
VERIFICATION_CODES = {"revenue_change", "uncertain_base"}
# These cite neighbouring records only to mark a gap, not to flag them.
GAP_CODES = {"missing_accounts", "missing_returns"}


@dataclass(frozen=True)
class Change:
    """One year compared with the year before."""

    label: str
    percent: float | None = None
    amount: float | None = None  # change in ₹ lakh
    comparability: str | None = None
    highlight: bool = False  # may the story or summary cards use it?


UNAVAILABLE = Change("Unavailable")


@dataclass(frozen=True)
class YearResult:
    financial_year: str
    status: str  # "available", "unavailable" or "conflict"
    revenue: float | None
    profit: float | None
    margin: float | None  # per cent
    revenue_change: Change
    profit_change: Change
    is_partial_year: bool
    warnings: tuple  # issue codes from checks.py
    source_ids: tuple
    previous_source_ids: tuple


def profit_margin(revenue, profit):
    """Profit as a percentage of revenue, or None if it has no meaning."""
    if revenue is None or profit is None or revenue <= 0:
        return None
    return profit / revenue * 100


def _direction(amount, up, down, same):
    return up if amount > 0 else down if amount < 0 else same


def revenue_change(old, new):
    if old is None or new is None:
        return UNAVAILABLE
    amount = round(new - old, 5)
    label = _direction(amount, "Increase", "Decrease", "No change")
    percent = amount / old * 100 if old > 0 else None
    return Change(label, percent, amount)


def profit_change(old, new):
    """A percentage is given only when both years made a profit."""
    if old is None or new is None:
        return UNAVAILABLE
    amount = round(new - old, 5)
    percent = None

    if old > 0 and new > 0:
        label = _direction(amount, "Increase", "Decrease", "No change")
        percent = amount / old * 100
    elif old < 0 and new < 0:
        label = _direction(amount, "Loss narrowed", "Loss widened", "Loss unchanged")
    elif old == 0:
        label = _direction(new, "Break-even to profit", "Break-even to loss", "Break-even both years")
    elif new == 0:
        label = "Profit to break-even" if old > 0 else "Loss to break-even"
    else:
        label = "Loss to profit" if new > 0 else "Profit to loss"

    return Change(label, percent, amount)


def _compared(change, comparability):
    """Attach the comparability and decide whether it may be highlighted."""
    if change.amount is None:
        return change
    return Change(
        change.label, change.percent, change.amount, comparability,
        highlight=comparability == LIKE_FOR_LIKE,
    )


def _label(start):
    return f"{start}-{(start + 1) % 100:02d}"


def _warnings(label, records, issues):
    positions = {r.position for r in records}
    codes = []
    for issue in issues:
        if issue.financial_year:
            applies = issue.financial_year == label
        else:
            applies = issue.code not in GAP_CODES and any(p in positions for p, _ in issue.records)
        if applies:
            codes.append(issue.code)
    return tuple(dict.fromkeys(codes))


def _ids(records):
    return tuple(dict.fromkeys(r.id for r in records))


def analyse(records, issues):
    """Return one YearResult per financial year, oldest first, including gaps."""
    by_year = {}
    for r in records:
        if r.form == "Accounts" and r.financial_year and r.status in ("active", "conflict"):
            by_year.setdefault(int(r.financial_year[:4]), []).append(r)
    if not by_year:
        return []

    partial = partial_year_start(records)
    first = min(by_year) if partial is None else min(partial, min(by_year))

    results = []
    previous = None
    for year in range(first, max(by_year) + 1):
        label = _label(year)
        found = by_year.get(year, [])
        active = [r for r in found if r.status == "active"]

        revenue = profit = None
        if active:
            status = "available"
            # checks.py and cleaner.py ensure active records for a year agree.
            revenue, profit = active[0].lakhs["revenue"], active[0].lakhs["profit"]
        else:
            status = "conflict" if found else "unavailable"

        warnings = _warnings(label, found, issues)

        if previous is None:
            revenue_move = profit_move = UNAVAILABLE
        else:
            if year - 1 == partial:
                comparability = NOT_LIKE_FOR_LIKE
            elif VERIFICATION_CODES & set(warnings):
                comparability = NEEDS_VERIFICATION
            else:
                comparability = LIKE_FOR_LIKE
            revenue_move = _compared(revenue_change(previous.revenue, revenue), comparability)
            profit_move = _compared(profit_change(previous.profit, profit), comparability)

        previous = YearResult(
            financial_year=label,
            status=status,
            revenue=revenue,
            profit=profit,
            margin=profit_margin(revenue, profit),
            revenue_change=revenue_move,
            profit_change=profit_move,
            is_partial_year=year == partial,
            warnings=warnings,
            source_ids=_ids(active or found),
            previous_source_ids=previous.source_ids if previous else (),
        )
        results.append(previous)

    return results
