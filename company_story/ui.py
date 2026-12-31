"""Display only. All figures and judgements come from the other modules.

Text from filings is always passed through escape() before it goes into HTML.
"""

import re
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
  .tile.high { border-left: 4px solid #b4452f; }
  .tile.medium { border-left: 4px solid #d38b12; }
  .tile.low { border-left: 4px solid #8d99aa; }
  .issue-text { margin: .45rem 0; font-size: .9rem; line-height: 1.6; }
  .handled { background: #f4f6f9; border-radius: 6px; padding: .35rem .7rem; font-size: .82rem;
             margin-bottom: .4rem; }

  @media (max-width: 640px) {
    .hero { padding: 1.1rem 1.1rem; }
    .cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .card:last-child:nth-child(odd) { grid-column: 1 / -1; }
    .card-value { font-size: 1.2rem; }
    .report-row { grid-template-columns: 1fr; gap: .4rem; padding: 1rem; }
    [role="tablist"] { gap: .9rem; }
  }

  /* Type: Inter where installed, otherwise the system's sans-serif. */
  html, body, .stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp table {
    font-family: Inter, "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif; }
  .company { letter-spacing: -.015em; }
  .card-value { font-size: 1.45rem; letter-spacing: -.02em; }
  .card-value .unit { font-size: .85rem; font-weight: 600; color: #596579; letter-spacing: 0; }
  .card-value.names { font-size: 1.05rem; letter-spacing: 0; }
  .section-title { font-size: 1.1rem; margin: 1.3rem 0 .15rem; }
  .section-note { color: #596579; font-size: .84rem; margin-bottom: .2rem; }
  .report-row p { font-size: .94rem; color: #22304a; }

  /* Blocks */
  .cards { grid-auto-rows: 1fr; }
  .hero, .card, .panel, .tile, .table-wrap, .event.major, [class*="st-key-chart_"],
  [data-testid="stExpander"] details {
    border-radius: 12px; box-shadow: 0 2px 10px rgba(19,42,74,.08); }
  [data-testid="stExpander"] details { background: #fff; border-color: #e0e6ee; }
  [data-testid="stExpander"] summary p { color: #132a4a; font-weight: 600; }
  [class*="st-key-issue_high"] details { border-left: 4px solid #b4452f; }
  [class*="st-key-issue_medium"] details { border-left: 4px solid #d38b12; }
  [class*="st-key-issue_low"] details { border-left: 4px solid #8d99aa; }
  .issue-text { margin-top: 0; }

  /* Hover: decoration only, nothing depends on it. Only transforms, shadows and
     colours change, so the layout never shifts. */
  .card, .event.major { transition: transform .25s ease, box-shadow .25s ease; }
  .tile, .report-row, .table-wrap tbody td, [data-testid="stExpander"] details,
  [data-testid="stExpander"] summary {
    transition: background-color .25s ease, border-color .25s ease, box-shadow .25s ease; }
  .stApp button, .stApp button p {
    transition: background-color .25s ease, color .25s ease, border-color .25s ease; }
  .report-row:first-child { border-radius: 12px 12px 0 0; }
  .report-row:last-child { border-radius: 0 0 12px 12px; }
  .report-row:only-child { border-radius: 12px; }
  .stApp button:focus-visible, .stApp summary:focus-visible {
    outline: 2px solid #0f766e; outline-offset: 2px; }

  /* Mouse and trackpad only, so a tap does not leave a touch screen stuck on hover. */
  @media (hover: hover) and (pointer: fine) {
    .card:hover { transform: translateY(-3px); box-shadow: 0 8px 18px rgba(19,42,74,.12); }
    .event.major:hover { transform: translateY(-2px);
                         box-shadow: 0 6px 14px rgba(19,42,74,.11); }
    .tile:hover { box-shadow: 0 4px 14px rgba(19,42,74,.10); }
    .report-row:hover { background: #f4faf9; box-shadow: inset 0 0 0 1px #a9d3ce; }
    .table-wrap tbody tr:hover td { background: #f1f5f9; }
    [data-testid="stExpander"] details:hover { box-shadow: 0 4px 14px rgba(19,42,74,.10); }
    [data-testid="stExpander"] summary:hover { background: #f4f7fa; }
    /* The left edge keeps its severity colour. */
    [class*="st-key-issue_"] details:hover {
      border-top-color: #8796ad; border-right-color: #8796ad; border-bottom-color: #8796ad; }
    .stApp button[data-testid="stBaseButton-secondary"]:hover,
    .stApp button[data-variant="segmented_control"][aria-checked="false"]:hover {
      background-color: #eaf5f3; color: #0b5c55; border-color: #0f766e; }
  }
  @media (prefers-reduced-motion: reduce) {
    * { transition: none !important; }
    .card:hover, .event.major:hover { transform: none; }
  }

  /* Timeline rows inside each year */
  .track { padding-bottom: .2rem; margin-left: .45rem; }
  .gap { margin-left: 0; }

  .legend { gap: .5rem; margin-top: .1rem; }
  .legend span { background: #fff; border: 1px solid #e0e6ee; border-radius: 999px;
                 padding: .15rem .65rem; }
  .legend i.striped { background: repeating-linear-gradient(
      45deg, #d38b12 0 3px, #fbe3ae 3px 5px) !important; }

  /* Phones: one card per row, readable text, header clear of Streamlit's top bar. */
  @media (max-width: 640px) {
    .block-container { padding-top: 4rem; }
    .cards { grid-template-columns: minmax(0, 1fr); grid-auto-rows: auto; }
    .card-label { min-height: 0; }
    .eyebrow, .card-label, .card-foot, .source, .pill, .table-wrap th,
    .table-wrap .sub { font-size: .75rem; }
    [role="tablist"] { gap: .4rem; }
  }

  /* Selected tab: a pale teal highlight above the usual underline. */
  [role="tablist"] { gap: .5rem; }
  [role="tab"] { padding-left: .8rem; padding-right: .8rem; border-radius: 8px 8px 0 0; }
  [role="tab"][aria-selected="true"] { background: #e3f2f0; }
  [role="tab"][aria-selected="true"] p { color: #0b5c55; }

  /* Phones: spread the five tabs across the width; tight padding keeps them all visible. */
  @media (max-width: 640px) {
    [role="tablist"] { gap: 0; justify-content: space-between; }
    [role="tab"] { padding-left: .2rem; padding-right: .2rem; }
  }
  /* Very narrow phones: slightly smaller tab text leaves room around each label. */
  @media (max-width: 380px) {
    [role="tab"] p { font-size: .81rem; }
    [role="tab"] { padding-left: .3rem; padding-right: .3rem; }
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


def _plain(text):
    """Stop text from a filing being read as Markdown or a link in widget labels."""
    text = re.sub(r"([\\`*_{}\[\]()#+\-.!|>~<$:])", r"\\\1", text)
    # Web and email addresses are linked automatically, even when escaped.
    # An invisible space breaks them up.
    return re.sub(r"(?i)(?<=www)(?=\\\.)|(?=@)|(?<=@)|(?<=:)(?=//)", "\u200b", text)


def _section(title, note=""):
    note_html = f'<div class="section-note">{escape(note)}</div>' if note else ""
    st.html(f'<div class="section-title">{escape(title)}</div>{note_html}')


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
        value = escape(card.value)
        if value.endswith(" lakh"):
            value = f'{value[:-5]} <span class="unit">lakh</span>'
        source = (_chips(card.source_ids) if len(card.source_ids) <= 4
                  else f"{len(card.source_ids)} source filings")
        blocks.append(
            f'<div class="card{style}"><div class="card-label">{escape(card.label)}</div>'
            f'<div class="card-value{value_style}">{value}</div>'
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


def _tooltip(result):
    if "revenue_change" in result.warnings:
        status = "⚠ Needs verification"
    elif result.revenue_change.comparability in TAGS:
        status = f"Comparison: {TAGS[result.revenue_change.comparability][0]}"
    elif result.is_partial_year:
        status = "Partial year"
    else:
        status = "Reported figure"
    margin = "unavailable" if result.margin is None else f"{result.margin:.1f}%"
    # Plotly reads some HTML tags, so filing IDs are escaped.
    return [result.financial_year, margin, status, _sources(result.source_ids)]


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
        customdata=[_tooltip(r) for r in results],
        hovertemplate=(
            "<b>FY%{customdata[0]}</b><br>" + title + ": <b>₹%{y:,.2f} lakh</b><br>"
            "Margin: %{customdata[1]}<br>%{customdata[2]}<br>"
            "Source: %{customdata[3]}<extra></extra>"
        ),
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
        font={"family": "Inter, Segoe UI, Arial, sans-serif"},
        # "x" shows the tooltip anywhere in a year's column, even over a tiny bar.
        hovermode="x",
        hoverlabel={"bgcolor": "#fff", "bordercolor": NAVY, "align": "left",
                    "font": {"size": 12, "color": NAVY}},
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

    _section("Performance by year", "Hover over or tap a year for details.")
    left, right = st.columns(2)
    with left:
        _chart(results, "revenue", "Revenue")
    with right:
        _chart(results, "profit", "Profit or loss")
    legend = [(TEAL, "Reported"), (RED, "Loss"), (AMBER, "Needs verification (striped)"),
              (GREY, "Partial year")]
    st.html('<div class="legend">' + "".join(
        f'<span><i class="{"striped" if colour == AMBER else ""}" '
        f'style="background:{colour}"></i>{text}</span>' for colour, text in legend
    ) + "<span>1 lakh = ₹1,00,000</span></div>")

    _section("Year by year")
    _table(results)
    st.caption("Changes compare consecutive financial years only. "
               "Scroll sideways on a small screen.")


def _event(entry):
    filed = (f"Filed {entry.filed.day} {entry.filed:%b %Y}" if entry.filed
             else "Filing date unreadable")
    details = "".join(f"<div>{escape(line)}</div>" for line in entry.details)
    flags = "".join(
        f'<div class="flag">'
        f'{_pill("⚠ " + i.title, "red" if i.severity == "high" else "amber")}</div>'
        for i in entry.issues if i.severity != "low"
    )
    major = " major" if entry.is_major else ""
    return (
        f'<div class="event{major}"><div class="event-top">'
        f'<span class="event-title">{escape(entry.title)}</span>'
        f'<span class="event-date">{filed}{_chips(entry.source_ids)}</span></div>'
        f'<div class="event-body">{details}</div>{flags}</div>'
    )


def _flagged(entry):
    return any(i.severity != "low" for i in entry.issues)


def timeline_view(timeline):
    if not timeline:
        st.info("This file has nothing to place on a timeline.")
        return
    st.caption("Dates are filing dates, not necessarily when something happened. "
               "Accounts and returns sit under the year they report on.")
    focus = st.toggle("Show only major events and flagged filings", key="timeline_focus")

    for year in timeline:
        entries = [e for e in year.entries if not focus or e.is_major or _flagged(e)]
        if not entries and not year.accounts_missing:
            continue
        label = f"FY{year.financial_year}" if year.financial_year else "Year not known"
        summary = f"{len(entries)} filing{'' if len(entries) == 1 else 's'}"
        flagged = sum(_flagged(e) for e in entries)
        if flagged:
            summary += f" · ⚠ {flagged} flagged"
        if year.accounts_missing:
            summary += " · no accounts"
        with st.expander(f"{_plain(label)}  —  {summary}", expanded=True):
            gap = ('<div class="gap">No accounts for this year in this file.</div>'
                   if year.accounts_missing else "")
            events = "".join(_event(e) for e in entries)
            st.html(f'{gap}<div class="track">{events}</div>')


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

    choice = st.segmented_control(
        "Show severity", ["All", "High", "Medium", "Low"], default="All", key="severity"
    ) or "All"
    shown = [i for i in issues if choice == "All" or i.severity == choice.lower()]
    if not shown:
        st.info(f"No {choice.lower()}-severity issues.")

    colours = {"high": "red", "medium": "orange", "low": "gray"}
    for number, issue in enumerate(shown):
        label = f":{colours[issue.severity]}-badge[{issue.severity.title()}] {_plain(issue.title)}"
        positions = ", ".join(str(position) for position, _ in issue.records)
        with st.container(key=f"issue_{issue.severity}_{number}"):
            with st.expander(label, expanded=issue.severity == "high"):
                st.html(
                    f'<div class="issue-text">{escape(issue.explanation)}</div>'
                    f'<div class="handled"><strong>Treatment:</strong> '
                    f'{escape(issue.treatment)}</div>'
                    f'<div class="muted">Source filings {_chips(issue.source_ids)} · '
                    f'record number in file: {positions}</div>'
                )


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

    _section("Inspect a record")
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
