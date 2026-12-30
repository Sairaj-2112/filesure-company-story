"""Turn records, financial results and issues into a plain-language story.

Every sentence is a fixed template filled with values from the filings, and
carries the IDs of those filings. Nothing explains why something happened.
A sentence is left out when the data it needs is missing.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Sentence:
    text: str
    source_ids: tuple


@dataclass(frozen=True)
class Section:
    title: str
    sentences: tuple


@dataclass(frozen=True)
class Card:
    label: str
    value: str
    note: str
    source_ids: tuple


@dataclass(frozen=True)
class Story:
    cards: tuple
    sections: tuple


# ---------- formatting ----------


def _number(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _money(value):
    """Small amounts keep more decimals, so they never show as zero."""
    if 0 < abs(value) < 0.01:
        return f"₹{value:,.5f} lakh"
    return f"₹{_number(value)} lakh"


def _date(day):
    return f"{day.day} {day:%B %Y}"


def _join(parts):
    parts = list(parts)
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} and {parts[-1]}"


def _ids(*groups):
    return tuple(dict.fromkeys(filing_id for group in groups for filing_id in group))


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _of(records, *forms):
    """Usable records of the given forms, oldest first. Undated ones are left out."""
    found = [r for r in records if r.form in forms and r.status == "active" and r.filed]
    return sorted(found, key=lambda r: (r.filed, r.position))


# ---------- beginning ----------


def _founders(record):
    names = record.original.get("directors")
    if isinstance(names, list) and names and all(_text(n) for n in names):
        return [_text(n) for n in names]
    return []


def _beginning(company, records):
    for r in _of(records, "Incorporation")[:1]:
        text = f"{company}'s incorporation was filed on {_date(r.filed)}"
        names = _founders(r)
        if names:
            text += f", naming {_join(names)} as director{'s' if len(names) > 1 else ''}"
        capital = r.lakhs.get("capital")
        if capital is not None:
            text += f", with capital of {_money(capital)}"
        yield Sentence(text + ".", (r.id,))


# ---------- funding ----------


def _funding(records, issues):
    for r in _of(records, "Share allotment"):
        shares, raised = _count(r.original.get("shares")), r.lakhs.get("raised")
        if shares and raised is not None:
            yield Sentence(
                f"A filing dated {_date(r.filed)} records {shares:,} shares raising "
                f"{_money(raised)}.",
                (r.id,),
            )

    by_position = {r.position: r for r in records}
    # repayment position -> registration filed after it
    out_of_order = {
        issue.records[1][0]: by_position[issue.records[0][0]]
        for issue in issues if issue.code == "loan_order"
    }
    unmatched = {i.records[0][0] for i in issues if i.code == "unmatched_repayment"}

    # Introduce each loan before talking about its repayment, whatever the dates.
    for r in [*_of(records, "Loan registered"), *_of(records, "Loan repaid")]:
        lender, amount = _text(r.original.get("lender")), r.lakhs.get("amount")
        if not lender or amount is None:
            continue
        if r.form == "Loan registered":
            yield Sentence(
                f"A filing dated {_date(r.filed)} registers a {_money(amount)} loan "
                f"from {lender}.",
                (r.id,),
            )
        elif r.position in out_of_order:
            registered = out_of_order[r.position]
            yield Sentence(
                f"The repayment filing for the {_money(amount)} loan from {lender} is dated "
                f"{_date(r.filed)}, earlier than the registration filing date of "
                f"{_date(registered.filed)}. This requires verification.",
                (registered.id, r.id),
            )
        else:
            text = (f"A repayment filing dated {_date(r.filed)} refers to {_money(amount)} "
                    f"from {lender}")
            if r.position in unmatched:
                text += ", with no matching loan registration in this file"
            yield Sentence(text + ".", (r.id,))


# ---------- people ----------


def _directors(records, issues):
    """(names, source IDs, has changes), or None if the records are unreliable."""
    incorporations = _of(records, "Incorporation")
    if not incorporations or not _founders(incorporations[0]):
        return None
    changes = [r for r in records
               if r.form in ("Director joined", "Director left") and r.status != "duplicate"]
    if any(i.code == "director_mismatch" for i in issues) or any(
        r.status != "active" or not r.filed or not _text(r.original.get("name"))
        for r in changes
    ):
        return None

    board = dict.fromkeys(_founders(incorporations[0]))
    for r in sorted(changes, key=lambda r: (r.filed, r.position)):
        name = _text(r.original["name"])
        if r.form == "Director joined":
            board[name] = None
        else:
            board.pop(name, None)
    return list(board), _ids([incorporations[0].id], [r.id for r in changes]), bool(changes)


def _people(records, issues):
    by_date = {}
    for r in _of(records, "Director joined", "Director left"):
        if _text(r.original.get("name")):
            by_date.setdefault(r.filed, []).append(r)

    for filed, group in by_date.items():
        moves = [
            f"{_text(r.original['name'])} {'joining' if r.form == 'Director joined' else 'leaving'}"
            for r in group
        ]
        start = "A filing" if len(group) == 1 else "Filings"
        verb = "records" if len(group) == 1 else "record"
        yield Sentence(f"{start} dated {_date(filed)} {verb} {_join(moves)}.",
                       _ids(r.id for r in group))

    directors = _directors(records, issues)
    if directors and directors[0] and directors[2]:
        names, ids, _ = directors
        ending = "is the latest indicated director" if len(names) == 1 \
            else "are the latest indicated directors"
        yield Sentence(
            "Based on the director changes recorded in the supplied filings, "
            f"{_join(names)} {ending}.",
            ids,
        )

    yield from _shareholders(records)


def _shareholders(records):
    years = {}
    for r in _of(records, "Annual return"):
        count = _count(r.original.get("shareholders"))
        if r.financial_year and count:
            years.setdefault(r.financial_year, []).append((count, r.id))

    # Group years in a row that report the same number. Skip years that disagree.
    groups = []
    for year, found in sorted(years.items()):
        counts = {count for count, _ in found}
        if len(counts) != 1:
            continue
        count = counts.pop()
        if not groups or groups[-1][0] != count:
            groups.append((count, [], []))
        groups[-1][1].append(f"FY{year}")
        groups[-1][2].extend(filing_id for _, filing_id in found)

    if groups:
        parts = [
            f"{count:,} shareholder{'s' if count > 1 else ''} for {_join(labels)}"
            for count, labels, _ in groups
        ]
        yield Sentence(f"Annual returns in this file show {_join(parts)}.",
                       _ids(*(ids for _, _, ids in groups)))


# ---------- performance ----------


def _result_words(profit):
    if profit is None:
        return ""
    if profit < 0:
        return f"a loss of {_money(-profit)}"
    return f"a profit of {_money(profit)}"


def _year_sentence(result, is_latest):
    """A sentence for one year, or None if the year needs no mention."""
    year = f"FY{result.financial_year}"
    change = result.revenue_change
    revised = "revision" in result.warnings
    accounts = f"Revised {year} accounts" if revised else f"{year} accounts"
    outcome = _result_words(result.profit)

    if change.highlight and change.percent is not None:
        move = "rose" if change.percent > 0 else "fell" if change.percent < 0 else None
        if move:
            text = (f"Revenue {move} {abs(change.percent):,.1f}% to {_money(result.revenue)} "
                    f"in {year}")
        else:
            text = f"Revenue was unchanged at {_money(result.revenue)} in {year}"
        if outcome:
            text += f", with {outcome}"
        if revised:
            text += ", based on revised accounts"
        return Sentence(text + ".", _ids(result.source_ids, result.previous_source_ids))

    if not (is_latest or revised):
        return None
    parts = []
    if result.revenue is not None:
        parts.append(f"revenue of {_money(result.revenue)}")
    if outcome:
        parts.append(outcome)
    if not parts:
        return None
    return Sentence(f"{accounts} report {_join(parts)}.", result.source_ids)


def _performance(results, issues):
    available = [r for r in results if r.status == "available"]
    latest = available[-1] if available else None

    for result in results:
        year = f"FY{result.financial_year}"
        if result.status == "unavailable":
            gap = [i for i in issues if i.code == "missing_accounts" and year in i.title]
            if gap:
                yield Sentence(f"{year} accounts are not in this file.", _ids(gap[0].source_ids))
        elif result.status == "conflict":
            yield Sentence(f"The {year} accounts in this file disagree, so no figures are used.",
                           result.source_ids)
        else:
            sentence = _year_sentence(result, result is latest)
            if sentence:
                yield sentence

    doubtful = [r for r in results
                if r.revenue_change.comparability == "needs_verification"]
    if doubtful:
        years = _join(f"FY{r.financial_year}" for r in doubtful)
        yield Sentence(
            f"Revenue and profit comparisons for {years} need verification, so their growth "
            "rates are not highlighted here.",
            _ids(*(r.previous_source_ids + r.source_ids for r in doubtful)),
        )


# ---------- summary cards ----------


def _cards(records, results, issues):
    available = [r for r in results if r.status == "available"]
    if available:
        latest = available[-1]
        note = f"FY{latest.financial_year}"
        if "revenue_change" in latest.warnings:
            note += " · needs verification"
        if latest.revenue is not None:
            yield Card("Latest revenue", _money(latest.revenue), note, latest.source_ids)
        if latest.profit is not None:
            label = "Latest loss" if latest.profit < 0 else "Latest profit"
            yield Card(label, _money(abs(latest.profit)), note, latest.source_ids)
        if latest.margin is not None:
            yield Card("Profit margin", f"{latest.margin:.1f}%", note, latest.source_ids)

    directors = _directors(records, issues)
    if directors and directors[0]:
        names, ids, _ = directors
        yield Card("Latest indicated directors", ", ".join(names), "From supplied filings", ids)

    high = [i for i in issues if i.severity == "high"]
    sources = _ids(*(i.source_ids for i in high)) if high else _ids(r.id for r in records)
    yield Card("High-severity issues", str(len(high)), "See data quality", sources)


def build_story(company, records, results, issues):
    """company is the name from the file; the rest come from earlier steps."""
    sections = [
        ("Beginning", _beginning(company, records)),
        ("Funding and borrowing", _funding(records, issues)),
        ("People", _people(records, issues)),
        ("Performance", _performance(results, issues)),
    ]
    built = [Section(title, tuple(sentences)) for title, sentences in sections]
    return Story(
        cards=tuple(_cards(records, results, issues)),
        sections=tuple(s for s in built if s.sentences),
    )
