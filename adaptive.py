"""File and selection checks shared by navigation, analysis and prediction."""

from dataclasses import dataclass
from math import isfinite
import pandas as pd
from compare import prepare, scan, winner
from schema import dates_of
from formatters import fmt


@dataclass
class Readiness:
    groups: dict
    cases: list
    forecasts: dict
    reasons: dict

    def available(self, goal):
        return goal not in self.reasons

    def forecast_for(self, target):
        return self.forecasts.get(target, {})


def assess(ds, frame=None):
    df = ds.df if frame is None else frame
    groups = {}
    reasons = {}
    possible = [c for c in ds.groups if 2 <= df[c].nunique() <= 100]
    for m in ds.measures:
        valid = df[m].notna()
        matching = [
            c
            for c in possible
            if c != m and (valid.all() or df.loc[valid, c].nunique() >= 2)
        ]
        if matching:
            groups[m] = matching
    if not groups:
        reasons["Compare"] = (
            "Needs a column with two groups."
            if not possible
            else "Needs a separate numeric measure with values in both groups."
        )
    cases = []
    forecasts = {}
    calendar = {}
    for date in ds.dates:
        if date == "listed_date" or len(df) < 35:
            continue
        days = dates_of(df[date]).dt.normalize()
        if days.isna().any():
            continue
        n = days.nunique()
        if n >= 35 and n == (days.max() - days.min()).days + 1:
            calendar[date] = n
    targets = ds.targets
    for m in targets:
        y = df[m].dropna()
        if y.nunique() < 2:
            continue
        if calendar and len(y) == len(df) and y.astype(float).abs().max() <= 1e30:
            forecasts[m] = calendar.copy()
        if len(y) < 50 or y.astype(float).abs().max() > 1e30:
            continue
        if y.isin([0, 1]).all() and y.value_counts().min() < 10:
            continue
        if ds.predictors(m, df, first_only=True)[0]:
            cases.append(m)
    if not cases and not forecasts:
        if not targets:
            reason = "Needs a numeric outcome with at least two values."
        elif len(df) < 50:
            reason = "Needs 50 labeled rows for cases or 35 complete daily observations for a forecast."
        elif not any(df[t].count() >= 50 for t in targets):
            reason = "Needs 50 known outcomes or a complete daily series."
        elif all(
            df[t].dropna().isin([0, 1]).all() and df[t].value_counts().min() < 10
            for t in targets
        ):
            reason = "Needs at least 10 examples of each outcome."
        elif ds.dates:
            reason = "Needs a usable input or 35 consecutive days without missing dates or values."
        else:
            reason = "Needs an independent input that varies and is known before the outcome."
        reasons["Predict"] = reason
    return Readiness(groups, cases, forecasts, reasons)


def pair_options(df, metric, group):
    values = df.loc[df[metric].notna(), group].dropna().astype(str)
    return sorted(values.unique().tolist())


def comparison(ds, frame, metric, group, names, maximize=True):
    sub, missing = prepare(frame, group, metric, names)
    dims = [c for c in ds.groups if c not in (group, metric)]
    options, ignored = scan(sub, group, metric, names, dims, maximize)
    return sub, missing, options, ignored


def preview_pair(frame, m, g):
    """Compare just the leading two means. No implication about the other groups."""
    if not (m and g):
        return ()
    means = frame[m].astype(float).groupby(frame[g]).mean().dropna()
    if not 2 <= len(means) <= 100:
        return ()
    return tuple(str(v) for v in means.nlargest(2).index)


def outcome(raw, adjusted):
    if adjusted is None:
        return "raw"
    r = winner(raw)
    a = winner(adjusted)
    if a is None:
        return "tie"
    if r is None:
        return "separated"
    return "stable" if a == r else "reversal"


def verdict(raw, adjusted, names, value, maximize=True):
    state = outcome(raw, adjusted)
    before = winner(raw, maximize)
    after = winner(adjusted, maximize) if adjusted is not None else None
    direction = "higher" if maximize else "lower"
    if state == "raw":
        fact = (
            "The raw values are tied"
            if before is None
            else f"{names[before]} is {direction} in the raw data"
        )
        return (
            state,
            "Raw comparison only",
            fact + ", and there is no complete shared subgroup.",
        )
    if state == "tie":
        return (
            state,
            "The groups now tie" if before is not None else "Still tied",
            f"Both groups reach {value(adjusted[0])} with the same mix.",
        )
    a, b = names[after], names[1 - after]
    line = f"{a} is {direction} on equal terms ({value(adjusted[after])} vs {value(adjusted[1-after])})."
    if state == "reversal":
        return (
            state,
            "Ranking reversal",
            f"{names[before]} was {direction} before adjustment, but " + line,
        )
    if state == "separated":
        return state, "The tie breaks", "The raw values were tied, but " + line
    return state, "The ranking holds", line


def warning_sentence(c, sub, group, missing, flip):
    risks = []
    if len(sub) < 50:
        risks.append("fewer than 50 rows")
    if missing >= 0.2 * (len(sub) + missing):
        risks.append("many missing values")
    counts = sub[group].value_counts()
    if counts.min() * 4 <= counts.max():
        risks.append("uneven group sizes")
    if c and c.smallest < 30:
        risks.append("small subgroups")
    if (
        c
        and max(abs(c.share(i, 0) - c.share(i, 1)) for i in range(len(c.labels))) >= 0.2
    ):
        risks.append("different subgroup mixes")
    if flip:
        return (
            "The ranking flips at the same mix, but some subgroups have fewer than 30 rows."
            if c and c.smallest < 30
            else "The ranking flips when both groups have the same mix, so check the subgroup sizes before deciding."
        )
    if risks:
        return (
            "Treat this result cautiously because of "
            + (", ".join(risks[:-1]) + " and " if len(risks) > 1 else "")
            + risks[-1]
            + "."
        )
    return ""


def score_title(model, base, weekly=False):
    if not all(isfinite(v) for v in [model, base]) or model >= base or base <= 0:
        return (
            "The weekly baseline holds up"
            if weekly
            else "A simple guess did just as well or better"
        )
    gain = 100 * (1 - model / base)
    pct = "<1" if gain < 1 else ">99" if 99.5 <= gain < 100 else fmt(round(gain))
    return (
        pct
        + "% less error than "
        + ("repeating last week" if weekly else "a simple guess")
    )
