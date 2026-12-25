"""Analyze page. Column rules live in schema, charts in visuals, controls in dashboard."""

import streamlit as st
from common import active, heading, metrics, cautions, preview, expert, guided
from guidance import analysis_action
from experience import method
from dashboard import settings, render, exports
from schema import alerts
from visuals import build, aggregate
from formatters import fmt

ds = active()
slot = st.empty()
args, chosen, role = settings(ds)
metric, group, op, other, cross, date, period, limit = args
token = ds.tag, args, tuple(chosen)
frame = ds.df if not chosen else ds.df[ds.df[group].isin(chosen)]
previous = st.session_state.get("_filter")
st.session_state._filter = (ds.tag, group, chosen, metric)
if previous and previous != st.session_state._filter and (previous[2] or chosen):
    st.rerun()
if st.session_state.get("_plots", (None,))[0] != token:
    with st.spinner("Calculating the summary and selecting charts…"):
        st.session_state._plots = (token, *build(ds, frame, *args))
_, summary, charts = st.session_state._plots
with slot.container():
    heading("02  /  Explore", "Analyze your data", summary)
last = (
    (
        ds.measure_name(metric, op),
        ds.measure_value(metric, aggregate(frame[metric].astype(float), op), op),
    )
    if metric and op != "Count"
    else ("Columns", len(frame.columns))
)
metrics(
    [
        ("Selected rows", fmt(len(frame))),
        ("Empty cells", fmt(frame.isna().sum().sum())),
        last,
    ]
)
cautions(alerts(frame, [c for c in [metric, group, date] if c], group))
if date and not ({"Trend", "New listings"} & charts.keys()):
    st.info(
        "Choose a time interval spanning 2 to 601 periods with at least two observed dates."
    )
analysis_action(
    ds, frame, metric, group, op, (group, tuple(chosen)) if chosen else None
)
if expert() and metric:
    with st.expander("Measure diagnostics", expanded=True):
        values = frame[metric].dropna().astype(float)
        if len(values):
            metrics(
                [
                    ("Minimum", ds.value(metric, values.min())),
                    ("Median", ds.value(metric, values.median())),
                    ("Maximum", ds.value(metric, values.max())),
                ]
            )
            st.caption(
                f"{len(values):,} reported values · {len(frame)-len(values):,} missing · {values.nunique():,} distinct. Use Advanced settings in the sidebar to adjust calculations."
            )
        else:
            st.caption("This selection contains no reported values.")
render(charts, role, ds.tag)
if guided() and not charts:
    preview(ds, frame)
elif not guided():
    with method("analysis_math"):
        st.write(
            "The mean adds reported values and divides by their count. The median is the middle value after sorting. Empty values are skipped. Each point in a relationship chart is one row. We sample up to 5,000 points for speed."
        )
        st.write(
            "Chart order starts with your selected priority. Useful and Less useful votes update this order for the current session. Reset clears the votes for a chart."
        )
    with st.expander("Preview selected rows"):
        preview(ds, frame)
exports(ds, frame, metric, group, summary, token)
