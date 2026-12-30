"""Build financial results and the filing timeline from records and issues.

This module changes neither input. It decides no thresholds: whether a
comparison is questionable comes from checks.py. All money is in ₹ lakh.
"""

from dataclasses import dataclass
from datetime import date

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


# ---------- timeline ----------

# These forms belong to the year they report on, not the year they were filed.
REPORTING_FORMS = {"Accounts", "Annual return"}
MAJOR_FORMS = {
    "Incorporation", "Director joined", "Director left",
    "Share allotment", "Loan registered", "Loan repaid",
}


@dataclass(frozen=True)
class TimelineEntry:
    title: str
    form: str
    filed: date | None  # when it was filed, not when the event happened
    financial_year: str | None
    details: tuple  # short lines of text taken from the filing
    is_major: bool
    is_revised: bool
    issues: tuple  # data-quality issues from checks.py
    records: tuple  # (position in file, filing ID) pairs

    @property
    def source_ids(self):
        return tuple(dict.fromkeys(filing_id for _, filing_id in self.records))


@dataclass(frozen=True)
class TimelineYear:
    financial_year: str | None  # None means the year is not known
    entries: tuple
    accounts_missing: bool


def _number(value):
    return f"{value:,.5f}".rstrip("0").rstrip(".")


def _money(value):
    return f"₹{_number(value)} lakh"


def _figures_text(record):
    parts = []
    revenue, profit = record.lakhs.get("revenue"), record.lakhs.get("profit")
    if revenue is not None:
        parts.append(f"revenue {_money(revenue)}")
    if profit is not None:
        parts.append(f"loss {_money(-profit)}" if profit < 0 else f"profit {_money(profit)}")
    return ", ".join(parts)


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _describe(record):
    """Title and detail lines. Anything missing from the filing is left out."""
    data = record.original
    title, details = record.form, []
    year = f" for FY{record.financial_year}" if record.financial_year else ""

    if record.form == "Incorporation":
        title = "Company incorporated"
        names = data.get("directors")
        if isinstance(names, list) and all(_text(n) for n in names) and names:
            details.append(f"Directors: {', '.join(names)}")
        if record.lakhs.get("capital") is not None:
            details.append(f"Capital: {_money(record.lakhs['capital'])}")
    elif record.form in ("Director joined", "Director left"):
        if _text(data.get("name")):
            title = f"{record.form}: {_text(data['name'])}"
    elif record.form == "Share allotment":
        title = "Shares allotted"
        if _count(data.get("shares")):
            details.append(f"Shares: {data['shares']:,}")
        if record.lakhs.get("raised") is not None:
            details.append(f"Amount raised: {_money(record.lakhs['raised'])}")
    elif record.form in ("Loan registered", "Loan repaid"):
        if _text(data.get("lender")):
            details.append(f"Lender: {_text(data['lender'])}")
        if record.lakhs.get("amount") is not None:
            details.append(f"Amount: {_money(record.lakhs['amount'])}")
    elif record.form == "Accounts":
        title = f"Accounts{year}"
        if _figures_text(record):
            details.append(_figures_text(record).capitalize())
    elif record.form == "Annual return":
        title = f"Annual return{year}"
        if _count(data.get("shareholders")):
            details.append(f"Shareholders: {data['shareholders']:,}")

    return title, details


def _financial_year_of(day):
    return _label(day.year if day.month >= 4 else day.year - 1)


def _entry_issues(record, positions, issues):
    found = []
    for issue in issues:
        if issue.code in GAP_CODES or not any(p in positions for p, _ in issue.records):
            continue
        # A year's comparison warning must not appear on the previous year.
        if record.form in REPORTING_FORMS and issue.financial_year not in (
            None, record.financial_year,
        ):
            continue
        found.append(issue)
    return tuple(found)


def _make_entry(record, extra, issues):
    """extra: other records folded into this entry (repeats, earlier versions)."""
    title, details = _describe(record)
    earlier = [r for r in extra if r.status == "superseded"]
    for old in earlier:
        filed = f", filed {old.filed.isoformat()}" if old.filed else ""
        details.append(f"Replaces {old.id}{filed}: {_figures_text(old)}")

    if record.form in REPORTING_FORMS:
        year = record.financial_year
    else:
        year = _financial_year_of(record.filed) if record.filed else None

    group = [record, *extra]
    return TimelineEntry(
        title=f"Revised {title[0].lower()}{title[1:]}" if earlier else title,
        form=record.form,
        filed=record.filed,
        financial_year=year,
        details=tuple(details),
        is_major=record.form in MAJOR_FORMS,
        is_revised=bool(earlier),
        issues=_entry_issues(record, {r.position for r in group}, issues),
        records=tuple((r.position, r.id) for r in group),
    )


def _entries(records, issues):
    main = [r for r in records if r.status in ("active", "conflict")]
    extra = {r.position: [] for r in main}

    for other in records:
        if other.status == "duplicate":
            home = next((r for r in main if r.id == other.id), None)
        elif other.status == "superseded":
            home = next((r for r in main if r.form == "Accounts" and r.status == "active"
                         and r.financial_year == other.financial_year), None)
        else:
            continue
        if home:
            extra[home.position].append(other)

    # Matching accounts under different IDs share one entry that cites both.
    first_of_year = {}
    for r in list(main):
        if r.form == "Accounts" and r.status == "active" and r.financial_year:
            first = first_of_year.setdefault(r.financial_year, r)
            if first is not r:
                extra[first.position] += [r, *extra[r.position]]
                main.remove(r)

    return [_make_entry(r, extra[r.position], issues) for r in main]


def build_timeline(records, issues):
    """Return TimelineYears, oldest first, with any unknown year at the end."""
    grouped = {}
    for entry in _entries(records, issues):
        grouped.setdefault(entry.financial_year, []).append(entry)

    missing = {r.financial_year for r in analyse(records, issues) if r.status == "unavailable"}
    starts = [int(label[:4]) for label in [*grouped, *missing] if label]
    labels = [_label(y) for y in range(min(starts), max(starts) + 1)] if starts else []
    if None in grouped:
        labels.append(None)

    def order(entry):
        return entry.filed or date.max, entry.records[0][0]

    return [
        TimelineYear(label, tuple(sorted(grouped.get(label, []), key=order)), label in missing)
        for label in labels
    ]
