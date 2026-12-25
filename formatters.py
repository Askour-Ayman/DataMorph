"""English display only. CSV values stay machine-readable."""

from decimal import Decimal
import re
import numpy as np
import pandas as pd
import math


def fmt(x, unit="", digits=2):
    if x is None or pd.isna(x):
        return "—"
    if not isinstance(x, (int, float, np.number, Decimal)) or isinstance(
        x, (bool, np.bool_)
    ):
        return str(x)
    if not math.isfinite(x):
        return "—"
    if isinstance(x, (int, np.integer)):
        s = f"{x:,}"
    else:
        if x and abs(x) < 10 ** (-digits):
            digits = min(325, 2 - int(math.floor(math.log10(abs(x)))))
        s = f"{x:,.{digits}f}"
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        if s == "-0":
            s = "0"
    return s + ("" if not unit or s == "—" else ("%" if unit == "%" else " " + unit))


def pretty(name):
    s = re.sub("([a-z0-9])([A-Z])", r"\1 \2", str(name))
    parts = re.sub(r"[_\s.-]+", " ", s).strip().split()
    label = " ".join(
        (
            x.upper()
            if x.lower()
            in {
                "id",
                "sku",
                "api",
                "url",
                "usd",
                "mad",
                "eur",
                "gdp",
                "utc",
                "iso",
                "zip",
            }
            else x.lower()
        )
        for x in parts
    )
    return label[:1].upper() + label[1:] or str(name)


def default_unit(name):
    tag = re.split(r"[_\s.-]+", name.lower())[-1]
    units = {
        "dh": "MAD",
        "mad": "MAD",
        "usd": "USD",
        "eur": "EUR",
        "gbp": "GBP",
        "pct": "%",
        "percent": "%",
        "%": "%",
        "km": "km",
        "kg": "kg",
        "cm": "cm",
        "ms": "ms",
        "minutes": "min",
        "hours": "h",
        "years": "years",
        "days": "days",
    }
    return units.get(tag, "%" if name.endswith("%") else "")


def display_table(df, units=None):
    units = units or {}
    out = df.copy()
    for col in df:
        if pd.api.types.is_numeric_dtype(df[col]):
            out[col] = df[col].map(lambda x: fmt(x, units.get(col, ""), 4))
    return out
