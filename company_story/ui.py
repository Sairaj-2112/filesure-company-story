"""Display only. All figures and judgements come from the other modules.

Text from filings is always passed through escape() before it goes into HTML.
"""

from html import escape

import plotly.graph_objects as go
import streamlit as st

TEAL, RED, AMBER, PALE = "#0f766e", "#b4533c", "#d9901a", "#8fbdb8"

STYLES = """
<style>
  .block-container { max-width: 1120px; padding-top: 3rem; padding-bottom: 3rem; }
  .eyebrow { color: #0f766e; font-size: .75rem; font-weight: 700; letter-spacing: .12em;
             text-transform: uppercase; }
  .company { font-size: clamp(1.6rem, 4vw, 2.4rem); font-weight: 750; line-height: 1.2;
             margin: .3rem 0; }
  .muted { color: #5b6677; font-size: .9rem; }
  .cards { display: grid; gap: .8rem; margin: 1.2rem 0 .6rem;
           grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr)); }
  .card { background: #fff; border: 1px solid #e2e6eb; border-radius: 12px; padding: 1rem; }
  .card.alert { border-left: 4px solid #d9901a; }
  .card-label { color: #5b6677; font-size: .8rem; font-weight: 600; }
  .card-value { font-size: 1.4rem; font-weight: 700; margin: .25rem 0; line-height: 1.3; }
  .card-foot { color: #687385; font-size: .75rem; }
  .story { background: #fff; border: 1px solid #e2e6eb; border-radius: 12px;
           padding: .4rem 1.4rem 1.2rem; max-width: 820px; }
  .story h3 { font-size: 1.05rem; margin: 1.1rem 0 .4rem; color: #0f766e; }
  .story p { margin: 0 0 .7rem; line-height: 1.65; }
  .source { display: inline-block; color: #5b6677; background: #eef1f4; border-radius: 5px;
            font-size: .7rem; padding: 0 .35rem; margin-left: .3rem; white-space: nowrap; }
  .table-wrap { overflow-x: auto; background: #fff; border: 1px solid #e2e6eb;
                border-radius: 12px; }
  .table-wrap table { width: 100%; border-collapse: collapse; font-size: .85rem; margin: 0; }
  .table-wrap th, .table-wrap td { padding: .6rem .7rem; border: 0; text-align: right;
                border-bottom: 1px solid #edf0f3; vertical-align: top; white-space: nowrap; }
  .table-wrap th { color: #5b6677; font-size: .75rem; background: #fafbfc; }
  .table-wrap th:first-child, .table-wrap td:first-child { text-align: left; font-weight: 600;
                position: sticky; left: 0; background: #fff; }
  .tag { display: block; font-size: .7rem; color: #8a5a06; }
</style>
"""


def apply_styles():
    st.html(STYLES)


def _sources(ids):
    return escape(", ".join(ids))


def header(company, note, record_count):
    note_html = f" · {escape(note)}" if note else ""
    st.html(
        f'<div class="eyebrow">Company story</div>'
        f'<div class="company">{escape(company)}</div>'
        f'<div class="muted">Built from {record_count} filing records{note_html}</div>'
    )


def summary_cards(cards):
    blocks = []
    for card in cards:
        alert = " alert" if card.label == "High-severity issues" and card.value != "0" else ""
        note = card.note
        if note.startswith("FY"):
            note = f"Financial year {note[2:]}"
        # A long list of source IDs would swamp the card.
        source = (_sources(card.source_ids) if len(card.source_ids) <= 4
                  else f"{len(card.source_ids)} filings")
        blocks.append(
            f'<div class="card{alert}"><div class="card-label">{escape(card.label)}</div>'
            f'<div class="card-value">{escape(card.value)}</div>'
            f'<div class="card-foot">{escape(note)}<br>Source: {source}</div></div>'
        )
    st.html(f'<div class="cards">{"".join(blocks)}</div>')


def story_view(story):
    if not story.sections:
        st.info("There is not enough information in this file to write a story.")
        return
    parts = []
    for section in story.sections:
        parts.append(f"<h3>{escape(section.title)}</h3>")
        for sentence in section.sentences:
            parts.append(
                f'<p>{escape(sentence.text)}'
                f'<span class="source">{_sources(sentence.source_ids)}</span></p>'
            )
    st.html(f'<div class="story">{"".join(parts)}</div>')
    st.caption("The grey labels are the IDs of the filings behind each sentence.")


def _chart(results, field, title):
    years = [r.financial_year[2:] for r in results]
    values = [getattr(r, field) for r in results]
    colours, patterns = [], []
    for r, value in zip(results, values):
        flagged = "revenue_change" in r.warnings
        if flagged:
            colours.append(AMBER)
        elif value is not None and value < 0:
            colours.append(RED)
        else:
            colours.append(PALE if r.is_partial_year else TEAL)
        patterns.append("/" if flagged else "")

    figure = go.Figure(go.Bar(
        x=years, y=values,
        marker={"color": colours, "pattern": {"shape": patterns}},
        customdata=[[r.financial_year, ", ".join(r.source_ids)] for r in results],
        hovertemplate="FY%{customdata[0]}<br>₹%{y:,.2f} lakh<br>%{customdata[1]}<extra></extra>",
    ))

    for year, r, value in zip(years, results, values):
        text = None
        if value is None:
            text = "No<br>data"
        elif "revenue_change" in r.warnings:
            text = "⚠<br>Verify"
        if text:
            figure.add_annotation(
                x=year, y=max(value or 0, 0), text=text, showarrow=False, yshift=20,
                font={"size": 11, "color": "#8a5a06" if value is not None else "#5b6677"},
            )

    figure.update_layout(
        title={"text": title, "font": {"size": 15}, "x": 0, "xref": "paper"},
        height=320, margin={"l": 0, "r": 0, "t": 45, "b": 0}, showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", dragmode=False,
    )
    figure.update_xaxes(type="category", fixedrange=True, tickfont={"size": 11})
    figure.update_yaxes(gridcolor="#e2e6eb", zerolinecolor="#9aa4b2", fixedrange=True)
    st.plotly_chart(figure, config={"displayModeBar": False})


def _amount(value):
    return "Unavailable" if value is None else f"{value:,.2f}"


def _change(change):
    if change.percent is not None:
        text = f"{change.percent:+,.1f}%"
    elif change.amount is not None:
        text = escape(change.label)
    else:
        return "—"
    tags = {"not_like_for_like": "Not like-for-like", "needs_verification": "⚠ Needs verification"}
    if change.comparability in tags:
        text += f'<span class="tag">{tags[change.comparability]}</span>'
    return text


def _table(results):
    headings = ["Financial year", "Revenue (₹ lakh)", "Profit / loss (₹ lakh)", "Margin",
                "Revenue change", "Profit change", "Source filings"]
    rows = []
    for r in results:
        year = f"FY{escape(r.financial_year)}"
        if r.is_partial_year:
            year += '<span class="tag">Partial year</span>'
        if "revision" in r.warnings:
            year += '<span class="tag">Revised</span>'
        sources = _sources(r.source_ids) or "—"
        if r.previous_source_ids and r.revenue_change.amount is not None:
            sources += f'<span class="tag">Compared with {_sources(r.previous_source_ids)}</span>'
        cells = [
            year, _amount(r.revenue), _amount(r.profit),
            "—" if r.margin is None else f"{r.margin:.1f}%",
            _change(r.revenue_change), _change(r.profit_change), sources,
        ]
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    head = "".join(f"<th>{h}</th>" for h in headings)
    st.html(f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def financials_view(results, issues):
    if not results:
        st.info("This file has no accounts that can be shown.")
        return

    for issue in issues:
        if issue.code == "revenue_change":
            st.warning(f"**{issue.title}.** {issue.explanation}", icon="⚠️")

    left, right = st.columns(2)
    with left:
        _chart(results, "revenue", "Revenue (₹ lakh)")
    with right:
        _chart(results, "profit", "Profit or loss (₹ lakh)")
    st.caption("Amber striped bars need verification. Red bars are losses. "
               "A lighter bar is a partial year. 1 lakh = ₹1,00,000.")

    st.subheader("Year by year")
    _table(results)
    st.caption("Changes compare consecutive financial years only. "
               "Scroll sideways on a small screen.")
