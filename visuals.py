"""Produce only applicable chart types. Work with source keys until rendering."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from schema import dates_of, tokens
from formatters import fmt

TEAL, PURPLE = "#06756F", "#5241BF"
PERIODS = {
    "Minute": "min",
    "Hour": "h",
    "Day": "D",
    "Week": "W-SUN",
    "Month": "M",
    "Quarter": "Q",
    "Year": "Y",
}


def calculation(name):
    w = tokens(name or "")
    if w & {"prix", "price", "salary", "salaire", "rent", "duration", "duree", "loyer"}:
        return "Median"
    if w & {"rate", "ratio", "taux", "percent", "pct", "score", "rating", "age"}:
        return "Mean"
    if w & {
        "sales",
        "revenue",
        "ventes",
        "amount",
        "profit",
        "quantity",
        "units",
        "montant",
        "quantite",
    }:
        return "Sum"
    return "Mean" if name else "Count"


def aggregate(s, op):
    if op == "Sum":
        return s.sum(min_count=1)
    return getattr(s, op.lower())()


def frequency(times):
    span = times.max() - times.min()
    if span < pd.Timedelta(hours=3):
        return "Minute"
    if span < pd.Timedelta(days=2) and times.dt.hour.fillna(0).ne(0).any():
        return "Hour"
    for days, name in [(60, "Day"), (260, "Week"), (2400, "Month"), (5500, "Quarter")]:
        if span.days <= days:
            return name
    return "Year"


def timeseries(df, date, m, op, period):
    t = dates_of(df[date])
    if t.nunique() < 2:
        return None
    period = frequency(t) if period == "Auto" else period
    key = t.dt.to_period(PERIODS[period])
    count = not m or op == "Count" or date == "listed_date"
    vals = (
        key.value_counts().sort_index()
        if count
        else aggregate(df[m].astype(float).groupby(key), op).dropna()
    )
    if len(vals) < 2 or vals.index[-1].ordinal - vals.index[0].ordinal > 600:
        return None
    vals = vals.reindex(
        pd.period_range(vals.index.min(), vals.index.max(), freq=PERIODS[period])
    )
    vals.index = vals.index.to_timestamp()
    return vals, period, count, int(t.isna().sum())


def bar(values, xname, yname, color=TEAL, unit=""):
    v = values.sort_values()
    names = v.index.astype(str)
    fig = go.Figure(
        go.Bar(
            x=v.values,
            y=names,
            orientation="h",
            marker_color=color,
            text=[fmt(x, unit) for x in v],
            textposition="auto",
            hovertemplate="%{y} · %{text}<extra></extra>",
        )
    )
    fig.update_xaxes(title=xname, rangemode="tozero", tickformat=",.4~f")
    fig.update_yaxes(title=yname, type="category")
    return fig


def distribution(series, axis):
    v = series.dropna().astype(float)
    if v.nunique() <= 15:
        counts = v.value_counts().sort_index()
        fig = go.Figure(
            go.Bar(
                x=[fmt(x, digits=6) for x in counts.index],
                y=counts.values,
                marker_color=TEAL,
            )
        )
        fig.update_xaxes(type="category")
        caption = "Number of rows at each observed value."
    else:
        counts, edges = np.histogram(v, bins=min(36, max(6, int(np.sqrt(len(v))))))
        tips = [
            f"{fmt(a,digits=4)} – {fmt(b,digits=4)}" for a, b in zip(edges, edges[1:])
        ]
        fig = go.Figure(
            go.Bar(
                x=(edges[:-1] + edges[1:]) / 2,
                y=counts,
                width=np.diff(edges) * 0.97,
                customdata=tips,
                marker_color=TEAL,
                hovertemplate="%{customdata}<br>%{y:,} rows<extra></extra>",
            )
        )
        fig.add_vline(x=v.median(), line_color=PURPLE, line_dash="dash")
        fig.update_xaxes(tickformat=",.4~f")
        caption = f"Each bar counts rows in a range. The dashed line marks the median ({fmt(v.median())})."
    fig.update_layout(xaxis_title=axis, yaxis_title="Rows")
    return fig, caption


def build(ds, df, m, g, op, other=None, cross=None, date=None, period="Auto", limit=10):
    charts = {}
    missing = df.isna().sum()
    has_measure = bool(m and df[m].notna().any())
    count = op == "Count" or not m
    rate = bool(m and ds.roles[m] == "Binary" and op == "Mean")
    label = "Rows" if count else ds.measure_name(m, op)
    unit = "" if count else "%" if rate else ds.units[m]
    headline = f"{len(df):,} rows are available, but no selected field varies enough to compare."
    if has_measure:
        v = df[m].astype(float)
        if not count:
            headline = f"The {label.lower()} is {ds.measure_value(m,aggregate(v,op),op)} across {v.count():,} reported values."
        else:
            headline = f"{v.count():,} of {len(df):,} rows include {ds.label(m)}."
        if v.nunique() > 1:
            charts["Distribution"] = distribution(v, ds.axis(m))
    if g:
        values = (
            df[g].value_counts()
            if count
            else aggregate(df[m].astype(float).groupby(df[g]), op).dropna()
        )
        if rate:
            values = values * 100
        if len(values) > 1:
            top = values.nlargest(limit)
            tied = int(values.eq(values.max()).sum())
            if tied == 1:
                headline = (
                    f"{top.index[0]} has the most rows ({fmt(top.iloc[0])}) by {ds.label(g)}."
                    if count
                    else f"{top.index[0]} has the highest {label.lower()} at {fmt(top.iloc[0],unit)} among {len(values):,} groups."
                )
            else:
                headline = f"{tied:,} groups tie for the highest {label.lower()} at {fmt(top.iloc[0],unit)}."
            charts["Group comparison"] = (
                bar(top, label, ds.label(g), unit=unit),
                f"{label} by {ds.label(g)} · {len(top)} of {len(values):,} groups, excluding incomplete pairs.",
            )
            if not count and has_measure and v.nunique() > 2:
                grouped = v.loc[df[g].isin(top.index)].dropna().groupby(df[g])
                box = grouped.quantile([0, 0.25, 0.5, 0.75, 1]).unstack()
                box = box.loc[grouped.size() >= 4].sort_values(0.5)
                if len(box) >= 2:
                    fig = go.Figure(
                        go.Box(
                            q1=box[0.25],
                            median=box[0.5],
                            q3=box[0.75],
                            lowerfence=box[0],
                            upperfence=box[1],
                            y=box.index.astype(str),
                            orientation="h",
                            marker_color=PURPLE,
                            fillcolor="#e4e1fb",
                            boxpoints=False,
                        )
                    )
                    fig.update_yaxes(type="category")
                    fig.update_xaxes(
                        title=ds.axis(m), tickformat=",.4~f", hoverformat=",.4~f"
                    )
                    charts["Spread"] = (
                        fig,
                        "Each box shows the middle half of the data. The line is the median. Ends show the minimum and maximum for groups with at least four values.",
                    )
        elif len(values) and not has_measure:
            headline = f"{values.index[0]} is the only remaining group, with {int(values.iloc[0]):,} rows."
        if cross and cross != g:
            sub = df[[g, cross]].dropna()
            mask = sub[g].isin(sub[g].value_counts().head(limit).index) & sub[
                cross
            ].isin(sub[cross].value_counts().head(limit).index)
            sub = sub.loc[mask]
            if sub[g].nunique() > 1 and sub[cross].nunique() > 1:
                mat = pd.crosstab(sub[g], sub[cross])
                fig = go.Figure(
                    go.Heatmap(
                        x=mat.columns.astype(str),
                        y=mat.index.astype(str),
                        z=mat.values,
                        texttemplate="%{z:,}",
                        colorscale=["#f1effc", PURPLE],
                        showscale=False,
                    )
                )
                fig.update_xaxes(title=ds.label(cross), type="category")
                fig.update_yaxes(title=ds.label(g), type="category")
                charts["Counts by category"] = (
                    fig,
                    f"Each cell counts rows with both values. Showing {len(sub):,} complete rows for the most frequent categories.",
                )
    if m and other and m != other:
        pts = df[[other, m]].dropna()
        n = len(pts)
        if n >= 3 and pts[other].nunique() > 1 and pts[m].nunique() > 1:
            if n > 5000:
                pts = pts.sample(5000, random_state=2026)
            fig = go.Figure(
                go.Scattergl(
                    x=pts[other].astype(float),
                    y=pts[m].astype(float),
                    mode="markers",
                    marker=dict(color=PURPLE, size=7, opacity=0.52),
                    hovertemplate="%{x:,.4~f} · %{y:,.4~f}<extra></extra>",
                )
            )
            fig.update_xaxes(title=ds.axis(other), tickformat=",.4~f")
            fig.update_yaxes(title=ds.axis(m), tickformat=",.4~f")
            charts["Relationship"] = (
                fig,
                f"Showing {len(pts):,} of {n:,} complete pairs. An association does not establish cause.",
            )
    if date:
        result = timeseries(df, date, m, op, period)
        if result:
            vals, p, is_count, omitted = result
            name = "New listings" if date == "listed_date" else "Trend"
            ylabel = "Rows" if is_count else f"{op} · {ds.axis(m)}"
            if rate and not is_count:
                vals = 100 * vals
                ylabel = label + " (%)"
            fig = go.Figure(
                go.Bar(x=vals.index, y=vals, marker_color=TEAL)
                if is_count
                else go.Scatter(
                    x=vals.index,
                    y=vals,
                    mode="lines+markers",
                    line_color=PURPLE,
                    connectgaps=False,
                )
            )
            fig.update_xaxes(title=ds.label(date))
            fig.update_yaxes(title=ylabel, tickformat=",.4~f", hoverformat=",.4~f")
            charts[name] = (
                fig,
                f"{ylabel} per {p.lower()} · {omitted:,} missing or invalid dates excluded. Gaps remain blank."
                + (
                    " These dates count publications, not changes in rent."
                    if date == "listed_date"
                    else ""
                ),
            )
            if not g and not has_measure:
                headline = f"{int(vals.sum()):,} dated rows cover {vals.count():,} observed periods."
    missing = missing[missing > 0].nlargest(12)
    if len(missing):
        charts["Missing values"] = (
            bar(missing.rename(index=ds.labels), "Empty cells", "Column", PURPLE),
            "Up to twelve columns with the most missing values.",
        )
    return headline, charts
