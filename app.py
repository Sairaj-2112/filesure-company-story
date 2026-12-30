"""Company Story: page layout. The logic lives in the company_story package."""

from pathlib import Path

import streamlit as st

from company_story import ui
from company_story.analysis import analyse
from company_story.checks import run_checks
from company_story.cleaner import clean
from company_story.loader import LoadError, load_filings
from company_story.story import build_story

DATASET = Path(__file__).parent / "data" / "filings.json"

st.set_page_config(page_title="Company Story", page_icon="📄", layout="wide")
ui.apply_styles()

try:
    data = load_filings(DATASET)
except LoadError as error:
    st.error(str(error))
    st.stop()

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
for tab in (timeline_tab, quality_tab, filings_tab):
    with tab:
        st.info("This section is being built.")

st.caption("Built for the FileSure AI Builder Intern assignment.")
