"""Find data-quality issues in cleaned records.

This module only reads records. It never changes or corrects them.
"Missing" always means "not present in the supplied file". It says nothing
about whether the company actually filed it.
"""

from dataclasses import dataclass
from datetime import date

# Screening thresholds chosen for this project. They are NOT accounting or
# regulatory standards. A flag means "please verify", not "this is wrong".
FALL_THRESHOLD = 0.50  # flag a year-on-year revenue fall of more than 50%
RISE_THRESHOLD = 2.00  # flag a year-on-year revenue rise of more than 200%

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str  # "high", "medium" or "low"
    title: str
    explanation: str
    treatment: str
    records: tuple  # (position in file, filing ID) pairs
    financial_year: str | None = None

    @property
    def source_ids(self):
        return tuple(dict.fromkeys(filing_id for _, filing_id in self.records))


def run_checks(records, as_of=None):
    """Return all issues, most severe first."""
    as_of = as_of or date.today()
    issues = [
        *_check_statuses(records),
        *_check_values(records),
        *_check_dates(records, as_of),
        *_check_missing_years(records),
        *_check_revenue(records),
        *_check_loans(records),
        *_check_directors(records),
    ]
    return sorted(issues, key=lambda i: (SEVERITY_ORDER[i.severity], i.records))


# ---------- small helpers ----------


def _issue(code, severity, title, explanation, treatment, records, year=None):
    refs = tuple((r.position, r.id) for r in records)
    return Issue(code, severity, title, explanation, treatment, refs, year)


def _counted(records):
    """Every record except exact repeats."""
    return [r for r in records if r.status != "duplicate"]


def _start(financial_year):
    """'2018-19' -> 2018"""
    return int(financial_year[:4])


def _label(start):
    return f"{start}-{(start + 1) % 100:02d}"


def _year_of(day):
    """Indian financial years run from 1 April to 31 March."""
    return day.year if day.month >= 4 else day.year - 1


def _incorporation(records):
    found = [r for r in _counted(records) if r.form == "Incorporation" and r.filed]
    return min(found, key=lambda r: r.filed) if found else None

def partial_year_start(records):
    """Start year of the first, incomplete financial year, or None.

    It is based on the incorporation filing date. A company incorporated on
    1 April has a full first year.
    """
    incorporation = _incorporation(records)
    if incorporation and (incorporation.filed.month, incorporation.filed.day) != (4, 1):
        return _year_of(incorporation.filed)
    return None

def _accounts_by_year(records, statuses=("active",)):
    years = {}
    for r in records:
        if r.form == "Accounts" and r.financial_year and r.status in statuses:
            years.setdefault(_start(r.financial_year), []).append(r)
    return years


def _is_text(value):
    return isinstance(value, str) and value.strip() != ""


def _is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


# ---------- duplicates, revisions, conflicts ----------


def _check_statuses(records):
    by_position = {r.position: r for r in records}

    for r in records:
        if r.status == "duplicate":
            originals = [o for o in by_position.values() if o.id == r.id and o.status != "duplicate"]
            yield _issue(
                "duplicate", "low", f"Filing {r.id} appears more than once", r.reason,
                "Counted once. Every original record is kept.", [*originals, r],
                r.financial_year,
            )

    all_years = _accounts_by_year(records, ("active", "superseded"))
    for start, group in sorted(all_years.items()):
        if any(r.status == "superseded" for r in group):
            values = "; ".join(
                f"{r.id}: revenue {r.lakhs['revenue']}, profit {r.lakhs['profit']} (₹ lakh)"
                for r in group
            )
            yield _issue(
                "revision", "medium", f"Accounts for FY{_label(start)} were revised", values,
                "The revised filing is used. Earlier filings are kept.", group, _label(start),
            )

    for start, group in sorted(_accounts_by_year(records).items()):
        if len(group) > 1:
            yield _issue(
                "same_figures", "medium",
                f"FY{_label(start)} has matching figures under different filing IDs",
                "This may or may not be a duplicate filing.",
                "All records stay active. Please review manually.", group, _label(start),
            )

    conflicts = {}
    for r in records:
        if r.status == "conflict":
            conflicts.setdefault(r.reason, []).append(r)
    for reason, group in conflicts.items():
        yield _issue(
            "conflict", "high", "Records disagree", reason,
            "No record was chosen. All are kept for review.", group, group[0].financial_year,
        )


# ---------- missing or invalid values ----------


def _field_problems(record):
    data = record.original

    def amount(name):
        value = record.lakhs.get(name)
        return value is not None and value > 0

    def names(value):
        return isinstance(value, list) and value and all(_is_text(v) for v in value)

    loan = {"lender": _is_text(data.get("lender")), "amount_inr": amount("amount")}
    rules = {
        "Incorporation": {"directors": names(data.get("directors")), "capital_inr": amount("capital")},
        "Accounts": {
            "financial_year": data.get("financial_year") is not None,
            "revenue": record.lakhs.get("revenue") is not None,
            "profit": record.lakhs.get("profit") is not None,
        },
        "Annual return": {
            "financial_year": data.get("financial_year") is not None,
            "shareholders": _is_count(data.get("shareholders")),
        },
        "Share allotment": {"shares": _is_count(data.get("shares")), "raised_inr": amount("raised")},
        "Loan registered": loan,
        "Loan repaid": loan,
        "Director joined": {"name": _is_text(data.get("name"))},
        "Director left": {"name": _is_text(data.get("name"))},
    }
    if record.form not in rules:
        return None
    return [name for name, ok in rules[record.form].items() if not ok]


def _check_values(records):
    for r in _counted(records):
        problems = _field_problems(r)
        if problems is None:
            yield _issue(
                "unknown_form", "medium", f"Unrecognised filing type '{r.form}'",
                "No rules exist for this type.", "Kept, but not interpreted.", [r],
            )
        elif problems:
            yield _issue(
                "invalid_field", "high", f"Missing or invalid values in {r.id}",
                f"Check these fields: {', '.join(problems)}.",
                "Values that cannot be read are left out. Nothing is filled in.", [r],
                r.financial_year,
            )

        year = r.original.get("financial_year")
        if year is not None and r.financial_year is None:
            yield _issue(
                "invalid_year", "high", f"Unreadable financial year in {r.id}",
                f"'{year}' is not a financial year like 2018-19.",
                "Left out of year-by-year results.", [r],
            )

        for name in ("revenue", "profit"):
            value = r.lakhs.get(name)
            if name == "revenue" and value is not None and value < 0:
                yield _issue(
                    "negative_revenue", "medium", f"Negative revenue in {r.id}",
                    f"Revenue is {value} lakh.", "Shown as reported.", [r], r.financial_year,
                )
        revenue, profit = r.lakhs.get("revenue"), r.lakhs.get("profit")
        if revenue is not None and profit is not None and profit > revenue >= 0:
            yield _issue(
                "profit_above_revenue", "medium", f"Profit exceeds revenue in {r.id}",
                f"Profit {profit} lakh, revenue {revenue} lakh.", "Shown as reported.", [r],
                r.financial_year,
            )


# ---------- dates ----------


def _check_dates(records, as_of):
    incorporation = _incorporation(records)

    for r in _counted(records):
        if r.filed is None:
            yield _issue(
                "unreadable_date", "high", f"Unreadable filing date in {r.id}",
                f"'{r.original['filed']}' is not a recognised date.",
                "Left undated. No date is assumed.", [r], r.financial_year,
            )
            continue

        if r.original["filed"] != r.filed.isoformat():
            yield _issue(
                "date_format", "low", f"Different date format in {r.id}",
                f"'{r.original['filed']}' was read as {r.filed.isoformat()} (day/month/year).",
                "Standardised in the processed view only.", [r], r.financial_year,
            )

        if r.filed > as_of:
            yield _issue(
                "future_date", "high", f"{r.id} is dated in the future",
                f"Filing date {r.filed.isoformat()}.", "Shown as reported.", [r],
            )

        if r.form in ("Accounts", "Annual return") and r.financial_year:
            year_end = date(_start(r.financial_year) + 1, 3, 31)
            if r.filed <= year_end:
                yield _issue(
                    "filed_before_year_end", "high", f"{r.id} is dated before its year ended",
                    f"FY{r.financial_year} ends on {year_end.isoformat()}; filing date is "
                    f"{r.filed.isoformat()}.", "Shown as reported.", [r], r.financial_year,
                )

        if incorporation and r.filed < incorporation.filed:
            yield _issue(
                "before_incorporation", "medium", f"{r.id} is dated before incorporation",
                "Its filing date is earlier than the incorporation filing.",
                "Both dates are shown as reported.", [incorporation, r],
            )


# ---------- missing years ----------


def _check_missing_years(records):
    counted = _counted(records)
    accounts = _accounts_by_year(counted, ("active", "superseded", "conflict"))
    if not accounts:
        return

    incorporation = _incorporation(records)
    first = _year_of(incorporation.filed) if incorporation else min(accounts)
    last = max(accounts)

    def best(start):
        group = accounts[start]
        return next((r for r in group if r.status == "active"), group[0])

    # One issue for each unbroken run of missing accounts.
    present = sorted(accounts)
    edges = [first - 1, *[y for y in present if y >= first]]
    for before, after in zip(edges, edges[1:]):
        if after - before > 1:
            years = ", ".join(f"FY{_label(y)}" for y in range(before + 1, after))
            neighbours = [best(before) if before in accounts else incorporation, best(after)]
            yield _issue(
                "missing_accounts", "medium", f"No accounts in this file for {years}",
                "These accounts are not present in the supplied dataset. This does not show "
                "that they were never filed.",
                "Shown as unavailable, never as zero.", [r for r in neighbours if r],
            )

    returns = {
        _start(r.financial_year)
        for r in counted
        if r.form == "Annual return" and r.financial_year
    }
    missing = [y for y in range(first, last + 1) if y not in returns]
    if missing:
        years = ", ".join(f"FY{_label(y)}" for y in missing)
        yield _issue(
            "missing_returns", "low", "Some annual returns are not in this file",
            f"No annual return record for {years}. This is a gap in the supplied dataset, "
            "not a finding of non-compliance. The source records mark the range checked.",
            "Shareholder numbers are shown only for years that have a return.",
            [r for r in (incorporation, best(last)) if r],
        )


# ---------- unusual revenue changes ----------


def _check_revenue(records):
    partial = partial_year_start(records)
    accounts = _accounts_by_year(records)
    # Active records for one year always have the same figures.
    revenue = {y: g[0].lakhs["revenue"] for y, g in accounts.items()}
    questioned = set()

    for year in sorted(accounts):
        previous = year - 1
        old, new = revenue.get(previous), revenue[year]
        if old is None or new is None or old <= 0:
            continue

        change = (new - old) / old
        unusual = change < -FALL_THRESHOLD or change > RISE_THRESHOLD
        sources = [*accounts[previous], *accounts[year]]
        move = (
            f"Revenue went from ₹{old} lakh to ₹{new} lakh ({change:+.1%}) between "
            f"FY{_label(previous)} and FY{_label(year)}."
        )

        if previous == partial:
            yield _issue(
                "partial_year", "low", f"FY{_label(previous)} is a partial year",
                f"{move} The company was incorporated during FY{_label(previous)}, so this "
                "is not a like-for-like comparison.",
                "Reported values are shown with this caveat.", sources, _label(year),
            )
        elif previous in questioned:
            yield _issue(
                "uncertain_base", "medium",
                f"FY{_label(year)} growth rests on a questioned figure",
                f"{move} The FY{_label(previous)} figure needs verification.",
                "Reported values are shown. The growth rate is not highlighted.",
                sources, _label(year),
            )
        elif unusual:
            questioned.add(year)
            yield _issue(
                "revenue_change", "high", f"Unusual revenue change in FY{_label(year)}",
                f"{move} This crosses a project screening threshold and needs verification.",
                "Reported values are shown unchanged, with a warning.", sources, _label(year),
            )


# ---------- loans and directors ----------


def _check_loans(records):
    def key(r):
        return r.original["lender"].strip().lower(), r.lakhs["amount"]

    loans = [r for r in _counted(records)
             if r.form in ("Loan registered", "Loan repaid") and not _field_problems(r)]
    unmatched = [r for r in loans if r.form == "Loan registered"]

    for repaid in (r for r in loans if r.form == "Loan repaid"):
        matches = [r for r in unmatched if key(r) == key(repaid)]
        if not matches:
            yield _issue(
                "unmatched_repayment", "medium", f"No matching loan for repayment {repaid.id}",
                "The file has no registration with the same lender and amount.",
                "Shown as reported.", [repaid],
            )
            continue

        earlier = [r for r in matches
                   if r.filed and repaid.filed and r.filed <= repaid.filed]
        registered = (earlier or matches)[0]
        unmatched.remove(registered)
        if not earlier and registered.filed and repaid.filed:
            yield _issue(
                "loan_order", "high", "Loan repayment is dated before its registration",
                f"Repayment {repaid.id} is dated {repaid.filed.isoformat()}; registration "
                f"{registered.id} is dated {registered.filed.isoformat()}. The records are "
                "chronologically inconsistent. The file does not show which date is wrong.",
                "Both dates are kept unchanged.", [registered, repaid],
            )


def _check_directors(records):
    incorporation = _incorporation(records)
    if not incorporation or _field_problems(incorporation):
        return
    board = set(incorporation.original["directors"])

    changes = sorted(
        (r for r in _counted(records)
         if r.form in ("Director joined", "Director left")
         and r.filed and _is_text(r.original.get("name"))),
        key=lambda r: (r.filed, r.position),
    )
    for r in changes:
        name = r.original["name"]
        joining = r.form == "Director joined"
        if joining == (name in board):
            problem = "is already listed" if joining else "is not listed"
            yield _issue(
                "director_mismatch", "medium", f"Director record {r.id} does not fit",
                f"{name} {problem} as a director at this point.", "Shown as reported.",
                [incorporation, r],
            )
        board.add(name) if joining else board.discard(name)
