"""Standardise validated filings without changing the originals.

The cleaner converts dates and money, and gives each record a status:
  active      used in the processed view
  duplicate   a repeat of another record, not counted again
  superseded  replaced by revised accounts
  conflict    records disagree and none can safely be chosen

Nothing is deleted. Spotting unusual values is the job of checks.py.
"""

import copy
import json
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime

# How many lakhs one unit is worth.
LAKHS_PER_UNIT = {"rupees": 0.00001, "lakhs": 1, "crores": 100}
# Slash dates are read the Indian way: day/month/year.
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y")
# Years outside this range are treated as unreadable, most likely typing errors.
PLAUSIBLE_YEARS = range(1850, 2101)


@dataclass
class Record:
    position: int  # place in the file, starting at 1
    id: str
    form: str
    original: dict  # exactly as supplied
    filed: date | None = None
    financial_year: str | None = None
    lakhs: dict = field(default_factory=dict)  # money fields, in lakhs
    status: str = "active"
    reason: str = ""  # why the status is not "active"
    notes: list = field(default_factory=list)  # changes and unreadable values


def clean(data):
    """Return one Record per filing, in file order."""
    records = [_standardise(filing, n) for n, filing in enumerate(data["filings"], start=1)]
    _mark_repeated_ids(records)
    _resolve_accounts(records)
    return records


def parse_date(text):
    """Return a date, or None if the text is not in a known format."""
    for pattern in DATE_FORMATS:
        try:
            day = datetime.strptime(text.strip(), pattern).date()
        except ValueError:
            continue
        return day if day.year in PLAUSIBLE_YEARS else None
    return None


def parse_financial_year(text):
    """Return text like '2018-19' if it is a real financial year, else None."""
    match = re.fullmatch(r"(\d{4})-(\d{2})", text.strip())
    if match and int(match[1]) in PLAUSIBLE_YEARS and (int(match[1]) + 1) % 100 == int(match[2]):
        return match[0]
    return None


def to_lakhs(value, unit):
    """Convert a number to lakhs. Return None if it cannot be done safely."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not isinstance(unit, str) or unit.strip().lower() not in LAKHS_PER_UNIT:
        return None
    try:
        result = value * LAKHS_PER_UNIT[unit.strip().lower()]
        if not math.isfinite(result):
            return None
        # 5 decimal places of a lakh is exactly one rupee.
        return round(float(result), 5)
    except OverflowError:
        return None


def _standardise(filing, position):
    record = Record(
        position=position,
        id=filing["id"],
        form=filing["form"],
        original=copy.deepcopy(filing),
    )

    record.filed = parse_date(filing["filed"])
    if record.filed is None:
        record.notes.append(f"Filing date '{filing['filed']}' could not be read.")
    elif filing["filed"] != record.filed.isoformat():
        record.notes.append(f"Filing date '{filing['filed']}' read as {record.filed.isoformat()}.")

    year = filing.get("financial_year")
    if year is not None:
        record.financial_year = parse_financial_year(year)
        if record.financial_year is None:
            record.notes.append(f"Financial year '{year}' could not be read.")
    elif record.form == "Accounts":
        record.notes.append("Accounts have no financial year.")

    # Fields ending in _inr are in rupees.
    for name, value in filing.items():
        if name.endswith("_inr"):
            _convert(record, name.removesuffix("_inr"), value, "rupees")

    if record.form == "Accounts":
        for name in ("revenue", "profit"):
            _convert(record, name, filing.get(name), filing.get("unit"))

    return record


def _convert(record, name, value, unit):
    amount = to_lakhs(value, unit)
    record.lakhs[name] = amount
    if amount is None:
        record.notes.append(f"Could not convert {name}: value {value!r}, unit {unit!r}.")


def _fingerprint(record):
    """The record's content, with the date written one standard way."""
    content = dict(record.original)
    if record.filed:
        content["filed"] = record.filed.isoformat()
    return json.dumps(content, sort_keys=True)


def _mark_repeated_ids(records):
    by_id = {}
    for record in records:
        by_id.setdefault(record.id, []).append(record)

    for group in by_id.values():
        if len(group) == 1:
            continue
        if len({_fingerprint(r) for r in group}) == 1:
            first = group[0]
            for repeat in group[1:]:
                repeat.status = "duplicate"
                repeat.reason = f"Same content as record {first.position} ({first.id})."
        else:
            for record in group:
                record.status = "conflict"
                record.reason = f"Records with ID {record.id} have different content."


def _resolve_accounts(records):
    """Choose at most one set of accounts for each financial year."""
    by_year = {}
    for record in records:
        if record.form == "Accounts" and record.financial_year and record.status != "duplicate":
            by_year.setdefault(record.financial_year, []).append(record)

    for year, group in by_year.items():
        if any(r.status == "conflict" for r in group):
            _mark_conflict(group, year)
        elif len(group) > 1:
            _choose_accounts(group, year)


def _is_revision(record):
    return str(record.original.get("note", "")).strip().lower().startswith("revised")


def _figures(record):
    return record.lakhs["revenue"], record.lakhs["profit"]


def _choose_accounts(group, year):
    revisions = [r for r in group if _is_revision(r)]

    if revisions and all(r.filed for r in group):
        latest = max(revisions, key=lambda r: r.filed)
        others = [r for r in group if r is not latest]
        # The revision must be newer than everything it replaces,
        # unless a same-day record has the same figures.
        if all(r.filed < latest.filed or _figures(r) == _figures(latest) for r in others):
            for record in others:
                record.status = "superseded"
                record.reason = f"Replaced by revised accounts {latest.id}."
            return

    figures = {_figures(r) for r in group}
    if not revisions and len(figures) == 1 and None not in _figures(group[0]):
        # Same figures under different IDs is not proof of a duplicate.
        # All stay active, and checks.py will flag them for review.
        return

    _mark_conflict(group, year)


def _mark_conflict(group, year):
    for record in group:
        record.status = "conflict"
        record.reason = f"Accounts for {year} disagree, so none was chosen."