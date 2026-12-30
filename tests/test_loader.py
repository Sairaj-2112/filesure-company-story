import json
from pathlib import Path

import pytest

from company_story.loader import LoadError, load_filings, parse_filings

DATASET = Path(__file__).parent.parent / "data" / "filings.json"


def valid_data():
    return {
        "company": "Example Private Limited",
        "filings": [
            {"id": "A1", "form": "Accounts", "filed": "2020-10-30", "financial_year": "2019-20"}
        ],
    }


def as_bytes(data):
    return json.dumps(data).encode("utf-8")


def test_loads_the_real_dataset_without_changing_it():
    before = DATASET.read_bytes()

    data = load_filings(DATASET)

    assert len(data["filings"]) == 19  # duplicates are still there
    assert DATASET.read_bytes() == before


def test_returns_valid_data_as_it_is():
    assert parse_filings(as_bytes(valid_data())) == valid_data()


def test_accepts_a_windows_byte_order_mark():
    assert parse_filings(b"\xef\xbb\xbf" + as_bytes(valid_data())) == valid_data()


def test_missing_file(tmp_path):
    with pytest.raises(LoadError, match="File not found"):
        load_filings(tmp_path / "nothing.json")


@pytest.mark.parametrize(
    "raw, message",
    [
        (b"", "file is empty"),
        (b"  \n ", "file is empty"),
        (b"\xff\xfe\x00", "not UTF-8"),
        (b"{not json", "Invalid JSON at line 1"),
        (b'{"company": "A", "company": "B"}', "appears twice"),
        (b'{"company": NaN}', "not a valid JSON number"),
        (b"[]", "top level"),
    ],
)
def test_unreadable_content(raw, message):
    with pytest.raises(LoadError, match=message):
        parse_filings(raw)


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"company": None}, "'company'"),
        ({"company": "  "}, "'company'"),
        ({"filings": {}}, "must be a list"),
        ({"filings": []}, "is empty"),
        ({"filings": ["text"]}, "Filing 1 must be a JSON object"),
        ({"filings": [{"form": "Accounts", "filed": "2020-01-01"}]}, "'id'"),
        ({"filings": [{"id": "A1", "filed": "2020-01-01"}]}, "'form'"),
        ({"filings": [{"id": "A1", "form": "Accounts", "filed": 2020}]}, "'filed'"),
        (
            {"filings": [{"id": "A1", "form": "X", "filed": "2020-01-01", "financial_year": 2020}]},
            "'financial_year'",
        ),
    ],
)
def test_wrong_structure(changes, message):
    with pytest.raises(LoadError, match=message):
        parse_filings(as_bytes(valid_data() | changes))


@pytest.mark.parametrize("field", ["company", "filings"])
def test_missing_top_level_field(field):
    data = valid_data()
    del data[field]
    with pytest.raises(LoadError, match=f"'{field}'"):
        parse_filings(as_bytes(data))