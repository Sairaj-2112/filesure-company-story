"""Company Story: starter page (Stage 1)."""

import streamlit as st

st.set_page_config(page_title="Company Story", page_icon="📄", layout="centered")

st.caption("FILING INTELLIGENCE")
st.title("Company Story")
st.write(
    "Turn a company's filings into a clear account of what happened, how it "
    "performed, and which records need a closer look."
)

st.divider()

sections = [
    ("Timeline", "Important company events, year by year."),
    ("Financials", "Revenue and profit, compared in one unit."),
    ("Data quality", "Issues found, with their source filings."),
]

for column, (heading, description) in zip(st.columns(3), sections):
    with column, st.container(border=True):
        st.subheader(heading)
        st.write(description)
        st.caption("Coming soon")

st.divider()
st.caption("Built for the FileSure AI Builder Intern assignment.")