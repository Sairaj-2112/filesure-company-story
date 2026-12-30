"""A smoke test: the whole page runs on the sample file without errors."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).parent.parent / "app.py"


def test_app_shows_the_sample_company():
    app = AppTest.from_file(str(APP)).run(timeout=60)

    assert not app.exception
    assert not app.error
    assert [tab.label for tab in app.tabs] == [
        "Story", "Financials", "Timeline", "Data quality", "Filings",
    ]
