"""Self-contained, script-free English report with escaped input values."""

from html import escape
import pandas as pd
from schema import alerts
from formatters import fmt, display_table, pretty
from listings import is_rental, rental_checks
from cleaning import unusual


def inspection(ds):
    rows = []
    for c, v in ds.df.items():
        numeric = ds.original[c] in {"Integer", "Decimal", "Binary"}
        rows.append(
            {
                "Column": ds.label(c),
                "Use": ds.roles[c],
                "Missing": fmt(v.isna().sum()),
                "Distinct": fmt(v.nunique()),
                "Minimum": ds.value(c, v.min()) if numeric else "—",
                "Maximum": ds.value(c, v.max()) if numeric else "—",
                "Source header": c,
            }
        )
    return pd.DataFrame(rows)


def report_html(ds, conclusion, metric=None, group=None, selection=None):
    df = ds.df if selection is None else selection

    def table(frame):
        return (
            '<div class="wrap">'
            + frame.to_html(index=False, border=0, escape=True, na_rep="—")
            + "</div>"
        )

    def chart(values, title, unit):
        v = values.dropna().nlargest(15)
        if v.empty:
            return ""
        maximum = v.abs().max()
        body = ""
        for label, y in v.items():
            size = 100 * abs(y) / maximum if maximum else 0
            bar = f'<i style="width:{size:.3f}%"></i>' if v.min() >= 0 else ""
            body += f'<div class="bar"><span>{escape(str(label))}</span><div>{bar}</div><b>{escape(fmt(y,unit))}</b></div>'
        return f"<h3>{escape(title)}</h3>{body}"

    s = ds.log
    content = [f"<h2>What stands out</h2><p>{escape(conclusion)}</p>"]
    for note in alerts(df, [c for c in [metric, group] if c], group):
        content.append("<p>" + escape(note) + "</p>")
    if metric:
        values = df[metric].dropna().astype(float)
        if len(values) and ds.roles[metric] == "Binary":
            content.append(
                f"<h2>{escape(ds.label(metric))} rate</h2><p>{fmt(100*values.mean(),'%')} of {values.count():,} reported outcomes are positive.</p>"
            )
            if group:
                content.append(
                    chart(
                        100 * values.groupby(df[group]).mean(),
                        "Positive rate by " + ds.label(group),
                        "%",
                    )
                )
        elif len(values):
            unit = ds.units[metric]
            content.append(
                f"<h2>{escape(ds.label(metric))}</h2><p>Median <b>{escape(fmt(values.median(),unit))}</b> · Mean <b>{escape(fmt(values.mean(),unit))}</b> · {len(values):,} reported values · {int(unusual(values)[0].sum()):,} unusual values kept.</p>"
            )
            for g in dict.fromkeys(
                [group]
                + (
                    ["room_type", "city"]
                    if is_rental(df) and metric == "price_per_night"
                    else []
                )
            ):
                if g and g != metric:
                    content.append(
                        chart(
                            values.groupby(df[g]).median(),
                            "Median by " + ds.label(g) + " · up to 15 groups",
                            unit,
                        )
                    )
    elif group:
        content.append(
            chart(
                df[group].value_counts(),
                "Rows by " + ds.label(group) + " · up to 15 groups",
                "",
            )
        )
    if is_rental(df):
        flags = rental_checks(df)
        content.append(
            "<h2>Listing checks</h2>"
            + table(
                pd.DataFrame(
                    {
                        "Check": [pretty(c) for c in flags],
                        "Rows": [fmt(n) for n in flags.sum()],
                    }
                )
            )
        )
        content.append(
            "<p>A listing date records publication. It cannot establish how the same property's price changed.</p>"
        )
    content.append(
        f"""<h2>File checks</h2><p>The full file had {s['rows_in']:,} rows. We removed {s['empty']:,} blank rows and trimmed {s['spaces']:,} text values. We found {s['duplicates']:,} extra copies of rows and removed {s['dropped']:,}. Unknown values remain blank.</p>"""
    )
    content.append("<h2>Columns in the full file</h2>" + table(inspection(ds)))
    content.append(
        "<h2>How it is calculated</h2><p>The median is the middle value after sorting. The mean is the sum divided by the number of observed values. Unusual values lie more than 1.5 times the middle half's width beyond either quartile. These checks describe the data and do not establish causes.</p>"
    )
    return (
        """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DataMorph | Analysis</title><style>
    body{font:16px/1.6 system-ui;color:#18213a;max-width:1000px;margin:auto;padding:4%;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}header{background:#192244;color:white;border-radius:20px;padding:28px}header b{letter-spacing:2px;color:#99eddf}h1{margin:.4em 0}h2{margin-top:30px}h3{color:#4432a1}th,td{text-align:left;padding:8px;border-bottom:1px solid #dfdfed}table{font-size:14px;border-collapse:collapse;width:100%}.wrap{overflow:auto}th{color:#3c2887;background:#f0effb}.bar{display:grid;align-items:center;grid-template-columns:30% 1fr minmax(76px,20%);gap:10px;margin:.5em 0}.bar i{display:block;background:#077770;height:13px;border-radius:4px;print-color-adjust:exact}.bar b{text-align:right}
    @media print{header,header b{color:#172342}h2,h3{break-after:avoid}tr{break-inside:avoid}table{font-size:10px}.wrap{overflow:visible}}
    </style></head><body>"""
        + f"<header><b>DATAMORPH / ANALYSIS</b><h1>{escape(ds.name)}</h1>{len(df):,} selected rows of {len(ds.df):,} · {len(df.columns)} columns</header>"
        + "".join(content)
        + "</body></html>"
    )
