"""Run the same screens on bundled, trusted samples. Uploads always go to review."""

from pathlib import Path
import streamlit as st
from guidance import readiness, PATHS
from schema import make_dataset
from archive import limit
from experience import event

DEMOS = {
    "Campus attendance": "campus",
    "Daily sales": "sales",
    "Course completion": "courses",
}

TRANSIENT = (
    "_fit",
    "_pack",
    "_filter",
    "_comparison",
    "_derived",
    "_archive_notice",
    "_ready",
    "_plots",
    "_scenario",
    "_compare_link",
    "_forecast_link",
    "_preferred",
    "_intent",
    "_scoped_ready",
    "_last_settings",
    "_last_scope",
    "_goal",
    "_last_compare",
    "_undo_filters",
    "_filters_now",
    "_undoing",
    "_live",
    "_guess",
    "_demo",
    "dataset",
    "_simulation",
)


def activate(ds, guess=None):
    for key in TRANSIENT:
        st.session_state.pop(key, None)
    st.session_state.dataset = ds
    st.session_state._guess = guess
    event("Data checked", f"{len(ds.df):,} rows · {len(ds.df.columns)} columns")


def demo(label, pick=None):
    s = st.session_state
    ds = make_dataset(Path(f"examples/{DEMOS[label]}.csv").read_bytes(), label, limit())
    if not s.get("_demo"):
        s._before_demo = {k: s[k] for k in TRANSIENT if k in s}
        # Demo history should never reveal labels from a previously uploaded CSV.
        s._before_demo["_adaptations"] = s.pop("_adaptations", [])
        s._demo_pick = pick
    event("Demo", label)
    activate(ds, s.get("_demo_pick") if DEMOS[label] == "campus" else None)
    s._demo = label
    ds.confirmed = True
    ready = readiness(ds)
    if ready.forecasts:
        s._forecast_link = (ds.tag, next(iter(ready.forecasts)), None)
        goal = "Predict"
    elif ready.groups:
        goal = "Compare"
    else:
        goal = "Understand"
    s._goal = goal
    st.switch_page(PATHS[goal])


def leave_demo():
    s = st.session_state
    for k in TRANSIENT:
        s.pop(k, None)
    s.update(s.pop("_before_demo", {}))
    s.pop("_demo_pick", None)
    event("Demo", "Returned to Home")


def demo_bar():
    active = st.session_state._demo
    with st.container(
        key="demo_bar", horizontal=True, vertical_alignment="center", gap="small"
    ):
        st.html('<div class="demo-label">Synthetic demo</div>', width="content")
        for i, name in enumerate(DEMOS):
            if st.button(
                name, key=f"demo_{i}", type="primary" if name == active else "secondary"
            ):
                if name != active:
                    demo(name)
        if st.button("End demo", type="tertiary", icon=":material/close:"):
            leave_demo()
            st.switch_page("home.py")
