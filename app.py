"""Company Story: page layout. The logic lives in the company_story package."""

import logging
from pathlib import Path

import streamlit as st

from company_story import ui
from company_story.analysis import analyse, build_timeline
from company_story.checks import run_checks
from company_story.cleaner import clean
from company_story.loader import LoadError, load_filings, parse_filings
from company_story.story import build_story

DATASET = Path(__file__).parent / "data" / "filings.json"

st.set_page_config(page_title="Company Story", page_icon="📄", layout="wide")
ui.apply_styles()


def show(data):
    records = clean(data)
    issues = run_checks(records)
    results = analyse(records, issues)
    story = build_story(data["company"], records, results, issues)

    note = data.get("note")
    ui.header(data["company"], note if isinstance(note, str) else "", len(records))
    ui.summary_cards(story.cards)

    story_tab, financials_tab, timeline_tab, quality_tab, filings_tab = st.tabs(
        ["Story", "Financials", "Timeline", "Data quality", "Filings"]
    )
    with story_tab:
        ui.story_view(story)
    with financials_tab:
        ui.financials_view(results, issues)
    with timeline_tab:
        ui.timeline_view(build_timeline(records, issues))
    with quality_tab:
        ui.quality_view(issues)
    with filings_tab:
        ui.filings_view(records)


with st.sidebar:
    st.subheader("Data source")
    upload = st.file_uploader("Upload a filings JSON (optional)", type="json")
    st.caption("The sample file is shown until you upload one. The app does not save uploads.")

try:
    data = parse_filings(upload.getvalue()) if upload else load_filings(DATASET)
    show(data)
except LoadError as error:
    st.error(f"This file could not be loaded. {error}")
except Exception:
    # A last safety net for unusual uploads; details go to the server log.
    logging.exception("Could not process filings")
    st.error("Something in this file could not be processed. Remove it to return to the sample.")

st.caption("Built for the FileSure AI Builder Intern assignment.")
