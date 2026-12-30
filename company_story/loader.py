"""Read a filings JSON file and check that its structure is usable.

This module only reads and validates. Cleaning happens in cleaner.py.
"""

import json
from pathlib import Path

# Every filing must have these, as non-empty text.
REQUIRED_FILING_FIELDS = ("id", "form", "filed")


class LoadError(ValueError):
    """The input cannot be used. The message is safe to show to a user."""


def load_filings(path):
    """Read a JSON file from disk and return its validated contents."""
    path = Path(path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise LoadError(f"File not found: {path}") from None
    except OSError as error:
        raise LoadError(f"Could not read {path}: {error.strerror}") from None
    return parse_filings(raw)


def parse_filings(raw):
    """Validate the raw bytes of a JSON file (from disk or from an upload)."""
    try:
        # "utf-8-sig" also accepts the hidden marker some Windows editors add.
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise LoadError("The file is not UTF-8 text.") from None

    if not text.strip():
        raise LoadError("The file is empty.")

    try:
        data = json.loads(
            text,
            object_pairs_hook=_reject_repeated_keys,
            parse_constant=_reject_constant,
        )
    except LoadError:
        raise
    except json.JSONDecodeError as error:
        raise LoadError(
            f"Invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}."
        ) from None
    except (ValueError, RecursionError):
        raise LoadError("The JSON is too large or too deeply nested to read.") from None

    _validate(data)
    return data


def _reject_repeated_keys(pairs):
    """Python would silently keep only the last value, so stop instead."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise LoadError(f"The field '{key}' appears twice in the same record.")
        result[key] = value
    return result


def _reject_constant(value):
    raise LoadError(f"'{value}' is not a valid JSON number.")


def _is_text(value):
    return isinstance(value, str) and value.strip() != ""


def _validate(data):
    if not isinstance(data, dict):
        raise LoadError("The top level must be a JSON object with 'company' and 'filings'.")

    if not _is_text(data.get("company")):
        raise LoadError("'company' is missing or is not a non-empty name.")

    if "filings" not in data:
        raise LoadError("'filings' is missing.")

    filings = data["filings"]
    if not isinstance(filings, list):
        raise LoadError("'filings' must be a list.")
    if not filings:
        raise LoadError("'filings' is empty, so there is nothing to show.")

    for position, filing in enumerate(filings, start=1):
        _validate_filing(filing, position)


def _validate_filing(filing, position):
    if not isinstance(filing, dict):
        raise LoadError(f"Filing {position} must be a JSON object.")

    for field in REQUIRED_FILING_FIELDS:
        if not _is_text(filing.get(field)):
            raise LoadError(f"Filing {position}: '{field}' is missing or is not text.")

    year = filing.get("financial_year")
    if year is not None and not _is_text(year):
        raise LoadError(f"Filing {position}: 'financial_year' must be text or null.")