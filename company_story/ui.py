"""Display only. All figures and judgements come from the other modules.

Text from filings is always passed through escape() before it goes into HTML.
"""

from collections import Counter
from html import escape

import plotly.graph_objects as go
import streamlit as st

NAVY, TEAL, RED, AMBER, GREY = "#132a4a", "#0f766e", "#b4452f", "#d38b12", "#8d99aa"
TAGS = {"not_like_for_like": ("Not like-for-like", "grey"),
        "needs_verification": ("⚠ Needs verification", "amber")}

STYLES = """
<style>
  .block-container { max-width: 1160px; padding-top: 2.8rem; padding-bottom: 3rem; }

  .hero { background: #132a4a; border-radius: 14px; padding: 1.5rem 1.8rem; color: #fff; }
  .eyebrow { color: #7fd1c7; font-size: .72rem; font-weight: 700; letter-spacing: .12em;
             text-transform: uppercase; }
  .company { font-size: clamp(1.45rem, 3.4vw, 2rem); font-weight: 700; line-height: 1.25;
             margin: .35rem 0 .7rem; overflow-wrap: anywhere; }
  .meta { display: flex; flex-wrap: wrap; gap: .5rem; font-size: .78rem; color: #dbe4f0; }
  .meta span { border: 1px solid #3a5273; border-radius: 6px; padding: .15rem .6rem; }

  .muted { color: #596579; font-size: .85rem; }
  .source { display: inline-block; color: #4a5a73; background: #eef2f7; border: 1px solid #dde4ee;
            border-radius: 5px; font-size: .68rem; font-weight: 600; padding: 0 .35rem;
            margin-left: .25rem; vertical-align: 1px; overflow-wrap: anywhere; }
  .pill { display: inline-block; font-size: .68rem; font-weight: 700; border-radius: 999px;
          padding: .05rem .5rem; margin-top: .2rem; white-space: nowrap; }
  .pill.red { background: #fbe6e1; color: #8f2f1c; }
  .pill.amber { background: #fcefd0; color: #744b02; }
  .pill.grey { background: #e9edf3; color: #465369; }
  .pill.teal { background: #dcf0ed; color: #0b5c55; }

  .cards, .tiles { display: grid; gap: .8rem; }
  .cards { margin: .9rem 0 .4rem;
           grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr)); }
  .card { background: #fff; border: 1px solid #e0e6ee; border-top: 3px solid #0f766e;
          border-radius: 10px; padding: .9rem 1rem; display: flex; flex-direction: column; }
  .card.alert { border-top-color: #d38b12; }
  .card.clear { border-top-color: #2f855a; }
  .card-label { color: #596579; font-size: .7rem; font-weight: 700; letter-spacing: .05em;
                text-transform: uppercase; min-height: 2.1em; }
  .card-value { color: #132a4a; font-size: 1.45rem; font-weight: 700; line-height: 1.3;
                margin: .2rem 0 .5rem; font-variant-numeric: tabular-nums;
                overflow-wrap: anywhere; }
  .card-value.names { font-size: 1.05rem; }
  .card-value.loss { color: #b4452f; }
  .card-foot { color: #596579; font-size: .74rem; margin-top: auto; }
  .card-foot .source { margin: .25rem .25rem 0 0; }

  [role="tablist"] { gap: 1.4rem; overflow-x: auto; }
  [role="tab"] p { font-weight: 600; }

  .panel { background: #fff; border: 1px solid #e0e6ee; border-radius: 12px; }
  .report-row { display: grid; grid-template-columns: 190px 1fr; gap: 1rem;
                padding: 1.2rem 1.5rem; border-top: 1px solid #e9edf3; }
  .report-row:first-child { border-top: 0; }
  .report-head { color: #132a4a; font-weight: 700; font-size: .95rem; }
  .report-row p { margin: 0 0 .65rem; line-height: 1.7; max-width: 72ch; }
  .report-row p:last-child { margin-bottom: 0; }

  .notice { background: #fff8e8; border: 1px solid #f0dcaa; border-left: 4px solid #d38b12;
            border-radius: 8px; padding: .8rem 1rem; margin-bottom: .2rem; font-size: .9rem; }
  [class*="st-key-chart_"] { background: #fff; border-radius: 12px; }
  .legend { display: flex; flex-wrap: wrap; gap: 1.1rem; font-size: .76rem; color: #596579; }
  .legend i { display: inline-block; width: .7rem; height: .7rem; border-radius: 2px;
              margin-right: .35rem; vertical-align: -1px; }
  .section-title { color: #132a4a; font-size: 1.05rem; font-weight: 700; margin: .9rem 0 .1rem; }

  .table-wrap { overflow-x: auto; background: #fff; border: 1px solid #e0e6ee;
                border-radius: 12px; }
  .table-wrap table { width: 100%; border-collapse: collapse; font-size: .83rem; margin: 0;
                      font-variant-numeric: tabular-nums; }
  .table-wrap th, .table-wrap td { padding: .6rem .75rem; border: 0; text-align: right;
                border-bottom: 1px solid #e9edf3; vertical-align: top; white-space: nowrap; }
  .table-wrap th { color: #fff; background: #132a4a; font-size: .73rem; font-weight: 600; }
  .table-wrap td { background: #fff; }
  .table-wrap tr.check td { background: #fffaed; }
  .table-wrap th:first-child, .table-wrap td:first-child { text-align: left; position: sticky;
                left: 0; }
  .table-wrap td:first-child { font-weight: 700; color: #132a4a; }
  .table-wrap .neg { color: #b4452f; }
  .table-wrap .na { color: #7a8598; }
  .table-wrap .sub { display: block; font-size: .7rem; color: #596579; }
  .table-wrap td .pill { display: table; margin-left: auto; }
  .table-wrap td:first-child .pill { margin-left: 0; }

  .year-row { display: grid; grid-template-columns: 110px 1fr; gap: .8rem; }
  .year { color: #132a4a; font-weight: 700; font-size: .95rem; padding-top: .55rem; }
  .track { border-left: 2px solid #d6dee8; padding: 0 0 1rem 1.3rem; min-width: 0; }
  .event { position: relative; margin-bottom: .55rem; padding: .5rem .9rem;
           overflow-wrap: anywhere; }
  .event::before { content: ""; position: absolute; left: calc(-1.3rem - 5px); top: .95rem;
           width: 8px; height: 8px; border-radius: 50%; background: #aab6c6; }
  .event.major { background: #fff; border: 1px solid #e0e6ee; border-radius: 10px; }
  .event.major::before { width: 12px; height: 12px; left: calc(-1.3rem - 8px);
           background: #0f766e; box-shadow: 0 0 0 3px #f7f8fa; }
  .event-top { display: flex; flex-wrap: wrap; justify-content: space-between; gap: .3rem 1rem; }
  .event-title { color: #132a4a; font-weight: 700; }
  .event:not(.major) .event-title { font-weight: 600; font-size: .88rem; color: #3d4b63; }
  .event-date { color: #596579; font-size: .76rem; }
  .event-body { font-size: .86rem; }
  .flag { margin-top: .3rem; }
  .flag .pill { white-space: normal; border-radius: 6px; }
  .gap { border: 1px dashed #c3ccd9; border-radius: 8px; padding: .4rem .8rem; color: #596579;
         font-size: .82rem; margin-bottom: .55rem; }

  .tiles { grid-template-columns: repeat(3, 1fr); margin-bottom: .4rem; }
  .tile { background: #fff; border: 1px solid #e0e6ee; border-radius: 10px; padding: .7rem 1rem; }
  .tile b { display: block; font-size: 1.5rem; color: #132a4a; line-height: 1.2; }
  .issue { background: #fff; border: 1px solid #e0e6ee; border-left: 4px solid #8d99aa;
           border-radius: 10px; padding: .85rem 1.1rem; margin-bottom: .65rem;
           overflow-wrap: anywhere; }
  .issue.high, .tile.high { border-left: 4px solid #b4452f; }
  .issue.medium, .tile.medium { border-left: 4px solid #d38b12; }
  .tile.low { border-left: 4px solid #8d99aa; }
  .issue-title { color: #132a4a; font-weight: 700; margin-left: .45rem; }
  .issue-text { margin: .45rem 0; font-size: .9rem; line-height: 1.6; }
  .handled { background: #f4f6f9; border-radius: 6px; padding: .35rem .7rem; font-size: .82rem;
             margin-bottom: .4rem; }

  @media (max-width: 640px) {
    .hero { padding: 1.1rem 1.1rem; }
    .cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .card:last-child:nth-child(odd) { grid-column: 1 / -1; }
    .card-value { font-size: 1.2rem; }
    .report-row { grid-template-columns: 1fr; gap: .4rem; padding: 1rem; }
    .year-row { grid-template-columns: 1fr; gap: .2rem; }
    .track { margin-left: .4rem; }
    [role="tablist"] { gap: .9rem; }
  }
</style>
"""


def apply_styles():
    st.html(STYLES)


def _sources(ids):
    return escape(", ".join(ids))


def _chips(ids):
    return "".join(f'<span class="source">{escape(i)}</span>' for i in ids)


def _pill(text, colour):
    return f'<span class="pill {colour}">{escape(text)}</span>'


def header(company, note, record_count):
    chips = [f"{record_count} filing record{'' if record_count == 1 else 's'}",
             "Amounts in ₹ lakh"]
    if note:
        chips.append(note)
    meta = "".join(f"<span>{escape(chip)}</span>" for chip in chips)
    st.html(
        f'<div class="hero"><div class="eyebrow">Company story · Filing analysis</div>'
        f'<div class="company">{escape(company)}</div><div class="meta">{meta}</div></div>'
    )


def summary_cards(cards):
    blocks = []
    for card in cards:
        style, value_style, note = "", "", card.note
        if card.label == "High-severity issues":
            style = " clear" if card.value == "0" else " alert"
        if card.label == "Latest indicated directors":
            value_style = " names"
        if card.label == "Latest loss":
            value_style = " loss"
        if "needs verification" in note:
            style = " alert"
        if note.startswith("FY"):
            note = f"Financial year {note[2:]}"
        # A long list of source IDs would swamp the card.
        source = (_chips(card.source_ids) if len(card.source_ids) <= 4
                  else f"{len(card.source_ids)} source filings")
        blocks.append(
            f'<div class="card{style}"><div class="card-label">{escape(card.label)}</div>'
            f'<div class="card-value{value_style}">{escape(card.value)}</div>'
            f'<div class="card-foot">{escape(note)}<br>{source}</div></div>'
        )
    st.html(f'<div class="cards">{"".join(blocks)}</div>')


def story_view(story):
    if not story.sections:
        st.info("There is not enough information in this file to write a story.")
        return
    rows = []
    for section in story.sections:
        sentences = "".join(
            f"<p>{escape(s.text)}{_chips(s.source_ids)}</p>" for s in section.sentences
        )
        rows.append(f'<div class="report-row"><div class="report-head">{escape(section.title)}'
                    f'</div><div>{sentences}</div></div>')
    st.html(f'<div class="panel">{"".join(rows)}</div>')
    st.caption("The labels after each sentence are the IDs of the filings behind it.")


def _short(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _chart(results, field, title):
    years = [r.financial_year[2:] for r in results]
    values = [getattr(r, field) for r in results]
    colours, patterns, labels = [], [], []
    for r, value in zip(results, values):
        flagged = "revenue_change" in r.warnings
        if flagged:
            colours.append(AMBER)
        elif value is not None and value < 0:
            colours.append(RED)
        else:
            colours.append(GREY if r.is_partial_year else TEAL)
        patterns.append("/" if flagged else "")
        # Flagged and missing years are labelled by the notes added below.
        labels.append("" if flagged or value is None else _short(value))

    figure = go.Figure(go.Bar(
        x=years, y=values, text=labels, textposition="outside", textangle=0,
        textfont={"size": 10, "color": NAVY}, cliponaxis=False,
        marker={"color": colours, "pattern": {"shape": patterns}},
        customdata=[[r.financial_year, ", ".join(r.source_ids)] for r in results],
        hovertemplate="FY%{customdata[0]}<br>₹%{y:,.2f} lakh<br>%{customdata[1]}<extra></extra>",
    ))

    for year, r, value in zip(years, results, values):
        if value is None:
            text, colour = "No<br>data", "#596579"
        elif "revenue_change" in r.warnings:
            text, colour = f"⚠<br>{_short(value)}", "#744b02"
        else:
            continue
        figure.add_annotation(x=year, y=max(value or 0, 0), text=text, showarrow=False,
                              yshift=20, font={"size": 10, "color": colour})

    # Leave room above and below the bars for their labels.
    known = [v for v in values if v is not None] or [0]
    top, bottom = max(*known, 0), min(*known, 0)
    span = (top - bottom) or 1
    figure.update_layout(
        title={"text": f"{title} <span style='font-size:11px;color:#596579'>₹ lakh</span>",
               "font": {"size": 14, "color": NAVY}, "x": 0, "xref": "paper"},
        height=330, margin={"l": 0, "r": 0, "t": 48, "b": 0}, showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", dragmode=False,
    )
    figure.update_xaxes(type="category", fixedrange=True, tickfont={"size": 10},
                        title={"text": "Financial year", "font": {"size": 11}})
    figure.update_yaxes(gridcolor="#e9edf3", zerolinecolor="#8d99aa", fixedrange=True,
                        tickfont={"size": 10},
                        range=[bottom - (0.14 * span if bottom < 0 else 0), top + 0.14 * span])
    with st.container(border=True, key=f"chart_{field}"):
        st.plotly_chart(figure, config={"displayModeBar": False})


def _amount(value):
    if value is None:
        return '<span class="na">Unavailable</span>'
    return f'<span class="{"neg" if value < 0 else ""}">{value:,.2f}</span>'


def _change(change):
    if change.percent is not None:
        text = f"{change.percent:+,.1f}%"
    elif change.amount is not None:
        text = escape(change.label)
    else:
        return '<span class="na">—</span>'
    if change.comparability in TAGS:
        text += _pill(*TAGS[change.comparability])
    return text


def _table(results):
    headings = ["Financial year", "Revenue (₹ lakh)", "Profit / loss (₹ lakh)", "Margin",
                "Revenue change", "Profit change", "Source filings"]
    rows = []
    for r in results:
        year = f"FY{escape(r.financial_year)}"
        if r.is_partial_year:
            year += "<br>" + _pill("Partial year", "grey")
        if "revision" in r.warnings:
            year += "<br>" + _pill("Revised", "teal")
        sources = _sources(r.source_ids) or '<span class="na">—</span>'
        if r.previous_source_ids and r.revenue_change.amount is not None:
            sources += f'<span class="sub">Compared with {_sources(r.previous_source_ids)}</span>'
        cells = [
            year, _amount(r.revenue), _amount(r.profit),
            '<span class="na">—</span>' if r.margin is None else f"{r.margin:.1f}%",
            _change(r.revenue_change), _change(r.profit_change), sources,
        ]
        check = (' class="check"' if "revenue_change" in r.warnings
                 or r.revenue_change.comparability == "needs_verification" else "")
        rows.append(f"<tr{check}>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    head = "".join(f"<th>{h}</th>" for h in headings)
    st.html(f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def financials_view(results, issues):
    if not results:
        st.info("This file has no accounts that can be shown.")
        return

    for issue in issues:
        if issue.code == "revenue_change":
            st.html(f'<div class="notice"><strong>⚠ {escape(issue.title)}.</strong> '
                    f'{escape(issue.explanation)}</div>')

    left, right = st.columns(2)
    with left:
        _chart(results, "revenue", "Revenue")
    with right:
        _chart(results, "profit", "Profit or loss")
    legend = [(TEAL, "Reported"), (RED, "Loss"), (AMBER, "Needs verification (striped)"),
              (GREY, "Partial year")]
    st.html('<div class="legend">' + "".join(
        f'<span><i style="background:{colour}"></i>{text}</span>' for colour, text in legend
    ) + "<span>1 lakh = ₹1,00,000</span></div>")

    st.html('<div class="section-title">Year by year</div>')
    _table(results)
    st.caption("Changes compare consecutive financial years only. "
               "Scroll sideways on a small screen.")


def timeline_view(timeline):
    if not timeline:
        st.info("This file has nothing to place on a timeline.")
        return
    st.caption("Dates are filing dates, not necessarily when something happened. "
               "Accounts and returns sit under the year they report on.")
    rows = []
    for year in timeline:
        label = f"FY{year.financial_year}" if year.financial_year else "Year not known"
        parts = []
        if year.accounts_missing:
            parts.append('<div class="gap">No accounts for this year in this file.</div>')
        for entry in year.entries:
            filed = (f"Filed {entry.filed.day} {entry.filed:%b %Y}" if entry.filed
                     else "Filing date unreadable")
            details = "".join(f"<div>{escape(line)}</div>" for line in entry.details)
            flags = "".join(
                f'<div class="flag">'
                f'{_pill("⚠ " + i.title, "red" if i.severity == "high" else "amber")}</div>'
                for i in entry.issues if i.severity != "low"
            )
            major = " major" if entry.is_major else ""
            parts.append(
                f'<div class="event{major}"><div class="event-top">'
                f'<span class="event-title">{escape(entry.title)}</span>'
                f'<span class="event-date">{filed}{_chips(entry.source_ids)}</span></div>'
                f'<div class="event-body">{details}</div>{flags}</div>'
            )
        rows.append(f'<div class="year-row"><div class="year">{escape(label)}</div>'
                    f'<div class="track">{"".join(parts)}</div></div>')
    st.html("".join(rows))


def quality_view(issues):
    if not issues:
        st.success("The checks in this app found no issues. This is not an audit of the data.")
        return
    counts = Counter(i.severity for i in issues)
    st.html('<div class="tiles">' + "".join(
        f'<div class="tile {level}"><b>{counts[level]}</b>'
        f'<span class="muted">{level.title()} severity</span></div>'
        for level in ("high", "medium", "low")
    ) + "</div>")
    st.caption(f"{len(issues)} issue{'' if len(issues) == 1 else 's'} in total. "
               "A flag means please verify, not that a record is wrong.")
    colours = {"high": "red", "medium": "amber", "low": "grey"}
    blocks = []
    for issue in issues:
        positions = ", ".join(str(position) for position, _ in issue.records)
        blocks.append(
            f'<div class="issue {issue.severity}">'
            f'{_pill(issue.severity.upper(), colours[issue.severity])}'
            f'<span class="issue-title">{escape(issue.title)}</span>'
            f'<div class="issue-text">{escape(issue.explanation)}</div>'
            f'<div class="handled"><strong>Treatment:</strong> {escape(issue.treatment)}</div>'
            f'<div class="muted">Source filings {_chips(issue.source_ids)} · '
            f'record number in file: {positions}</div></div>'
        )
    st.html("".join(blocks))


def filings_view(records):
    counts = Counter(r.status for r in records)
    summary = " · ".join(f"{number} {status}" for status, number in counts.items())
    st.caption(f"Every record in the file, including repeats and earlier versions: {summary}.")
    st.dataframe(
        [
            {"Record": r.position, "Filing ID": r.id, "Type": r.form,
             "Filed (as supplied)": r.original["filed"], "Status": r.status.title()}
            for r in records
        ],
        hide_index=True,
        column_config={"Record": st.column_config.NumberColumn(width="small")},
    )

    st.html('<div class="section-title">Inspect a record</div>')
    chosen = st.selectbox(
        "Inspect a record", records, label_visibility="collapsed",
        format_func=lambda r: f"Record {r.position}: {r.id} · {r.form}",
    )
    left, right = st.columns([2, 3])
    with left, st.container(border=True, key="chart_status"):
        st.markdown("**Processing status**")
        colour = {"active": "teal", "conflict": "red"}.get(chosen.status, "grey")
        st.html(_pill(chosen.status.title(), colour))
        if chosen.reason:
            st.text(chosen.reason)
        for note in chosen.notes:
            st.text(note)
        if not (chosen.reason or chosen.notes):
            st.text("No changes or notes for this record.")
    with right, st.container(border=True, key="chart_record_json"):
        st.markdown("**Original record, as supplied**")
        st.json(chosen.original)
