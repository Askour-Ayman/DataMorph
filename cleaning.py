"""Normalize a copy and keep the source schema stable."""

import numpy as np
import pandas as pd


def clean(raw, deduplicate=False):
    df = raw.copy()
    headers = [col.strip() for col in df]
    if len(set(headers)) != len(headers) or not all(headers):
        raise ValueError("Use unique, non-empty column names.")
    df.columns = headers
    edits = 0
    for col in df.select_dtypes(include=["object", "string"]):
        original = df[col]
        stripped = original.astype("string").str.strip()
        edits += int((original.astype("string") != stripped).fillna(False).sum())
        df[col] = (
            stripped.replace("", pd.NA)
            .astype(object)
            .where(stripped.notna() & stripped.ne(""), np.nan)
        )
    n_blank = int(df.isna().all(axis=1).sum())
    df = df.dropna(how="all")
    if df.empty:
        raise ValueError(
            "No complete data was found. Add at least one row with a value."
        )
    dup = int(df.duplicated().sum())
    if deduplicate:
        df = df.drop_duplicates()
    stats = {
        "rows_in": len(raw),
        "rows_out": len(df),
        "empty": n_blank,
        "spaces": edits,
        "duplicates": dup,
        "dropped": dup if deduplicate else 0,
        "headers": sum(a != b for a, b in zip(raw.columns, headers)),
    }
    return df, stats


def unusual(series):
    q1, q3 = series.quantile([0.25, 0.75])
    margin = 1.5 * (q3 - q1)
    return (
        (series.lt(q1 - margin) | series.gt(q3 + margin)).fillna(False),
        q1 - margin,
        q3 + margin,
    )


def export_csv(data):
    # Escape spreadsheet formulas in textual fields only.
    out = data.copy()
    for col in out.select_dtypes(include=["object", "string"]):
        mask = out[col].astype("string").str.match(r"^\s*[=+@-]", na=False)
        out.loc[mask, col] = "'" + out.loc[mask, col].astype(str)
    out.columns = [
        "'" + s if s.lstrip().startswith(("=", "+", "@", "-")) else s
        for s in out.columns
    ]
    return out.to_csv(index=False).encode("utf-8-sig")
