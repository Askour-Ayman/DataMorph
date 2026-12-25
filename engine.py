"""Read a single UTF-8 table and rank the relevant charts in this session."""

import csv
from io import BytesIO
import pandas as pd
from schema import identifier

WEB_LIMIT = 20 * 1024 * 1024
LOCAL_LIMIT = 100 * 1024 * 1024
LIMIT = WEB_LIMIT


def read_csv(raw, limit=WEB_LIMIT):
    if len(raw) > limit:
        raise ValueError(
            f"Split your file into parts no larger than {limit//1048576} MB each."
        )
    if not raw or not raw.strip():
        raise ValueError(
            "The file is empty. Add a header row and at least one row of data."
        )
    if b"\x00" in raw:
        raise ValueError("Save your spreadsheet as a UTF-8 CSV before uploading it.")
    try:
        first = BytesIO(raw).readline().decode("utf-8-sig")
        candidates = [",", ";", "\t"]
        headers = {d: next(csv.reader([first], delimiter=d)) for d in candidates}
        sep = max(candidates, key=lambda d: len(headers[d]))
        names = [n.strip() for n in headers[sep]]
        if not names or not all(names) or len(names) != len(set(names)):
            raise ValueError(
                "Give each column a unique, non-empty name in the first row."
            )
        if len(names) > 100:
            raise ValueError("Keep 100 columns or fewer and try again.")
        data = pd.read_csv(
            BytesIO(raw),
            sep=sep,
            decimal="," if sep == ";" else ".",
            encoding="utf-8-sig",
            low_memory=False,
            keep_default_na=False,
            na_values=["", "NaN", "nan", "N/A", "NULL", "null"],
            skip_blank_lines=False,
            dtype={n: object for n in headers[sep] if identifier(n)},
        )
    except UnicodeDecodeError:
        raise ValueError(
            "Save your file as CSV UTF-8 to preserve accents, then try again."
        ) from None
    except (
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
        csv.Error,
        StopIteration,
        OverflowError,
    ):
        raise ValueError(
            "Check quotes and delimiters. Use one header row and the same number of fields in every row."
        ) from None
    if data.empty:
        raise ValueError("Only headers were found. Add at least one data row.")
    if not isinstance(data.index, pd.RangeIndex):
        raise ValueError(
            "A row has extra fields. Check the delimiter and quote values containing commas."
        )
    data.columns = names
    if sep == ";":
        for c in data.select_dtypes(include="object"):
            if (
                not identifier(c)
                and data[c].dropna().astype(str).str.fullmatch(r"[+-]?\d+\.\d+").all()
            ):
                data[c] = pd.to_numeric(data[c], errors="coerce")
    return data.replace([float("inf"), -float("inf")], float("nan"))


ROLES = {
    "Overview": [
        "Trend",
        "Group comparison",
        "Distribution",
        "Spread",
        "Relationship",
        "Counts by category",
        "New listings",
        "Missing values",
    ],
    "Marketing": [
        "Group comparison",
        "Counts by category",
        "Distribution",
        "Trend",
        "Spread",
        "Relationship",
        "New listings",
        "Missing values",
    ],
    "Data analyst": [
        "Missing values",
        "Relationship",
        "Spread",
        "Distribution",
        "Group comparison",
        "Counts by category",
        "Trend",
        "New listings",
    ],
}


def rank(role, available, feedback):
    scores = {}
    for i, name in enumerate(ROLES[role]):
        if name in available:
            up, down = feedback.get(name, (0, 0))
            scores[name] = (2 * (0.56 - 0.12 * i / (len(ROLES[role]) - 1)) + up) / (
                2 + up + down
            )
    return sorted(scores, key=scores.get, reverse=True), scores
