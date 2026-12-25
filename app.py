"""Run with Streamlit. Local history requires the explicit loopback launcher."""

from pathlib import Path
import streamlit as st
from archive import local_mode
from files_page import show
from guidance import readiness, filtered
from experience import preferences, suggest_mode, visit
from journey import demo_bar, leave_demo

st.set_page_config(
    page_title="DataMorph",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)
steps = [
    ("home.py", "Home", "home"),
    ("review.py", "Columns", "table_view"),
    ("explorer.py", "Analyze", "insert_chart_outlined"),
    ("lab.py", "Compare", "compare_arrows"),
    ("predict_ui.py", "Predict", "trending_up"),
]
pages = [
    st.Page(
        file, title=label, default=i == 0, url_path=None if i == 0 else label.lower()
    )
    for i, (file, label, icon) in enumerate(steps)
]
page = st.navigation(pages, position="hidden")
st.html(Path(__file__).with_name("style.css"))
if page.title == "Home" and st.session_state.get("_demo"):
    leave_demo()
ds = st.session_state.get("dataset")
in_demo = bool(st.session_state.get("_demo"))
visit(page.title)
reasons = {}
if ds is not None:
    reasons = readiness(ds).reasons.copy()
    if ds.confirmed and page.title in ("Analyze", "Compare"):
        frame, selection = filtered(ds)
        if selection:
            reasons.update(readiness(ds, frame, selection).reasons)
    if not ds.confirmed:
        for title in ("Analyze", "Compare", "Predict"):
            reasons.setdefault(title, "Confirm your columns first.")
else:
    reasons = {
        title: "Upload a file or try an example first."
        for title in ("Columns", "Analyze", "Compare", "Predict")
    }
with st.container(
    horizontal=True, vertical_alignment="center", gap="small", key="mainnav"
):
    st.html('<div class="brand"><span>≋</span>DataMorph</div>', width="content")
    for p, (_, label, icon) in zip(pages, steps):
        st.page_link(
            p,
            label=label,
            icon=f":material/{icon}:",
            width="content",
            disabled=label in reasons,
            help=reasons.get(label),
        )
if in_demo:
    demo_bar()
profile = st.sidebar if in_demo else st
with profile.container(horizontal=True, vertical_alignment="center", key="profilebar"):
    views = ["Full Analysis", "Guided (Simple)"]
    st.session_state._view = st.selectbox(
        "View mode",
        views,
        index=views.index(st.session_state.get("_view", views[0])),
        key="view_mode",
        width=176,
    )
    if ds is not None and st.session_state._view == "Full Analysis":

        def remember_detail():
            st.session_state._detail = st.session_state.get("detail_level", "Simple")

        st.segmented_control(
            "Details",
            ["Simple", "Expert"],
            format_func=lambda value: "Standard" if value == "Simple" else value,
            default=st.session_state.get("_detail", "Simple"),
            key="detail_level",
            required=True,
            on_change=remember_detail,
            help="Expert adds diagnostic tables and calculation controls.",
        )
    if ds is not None:
        st.caption(
            f"{ds.name}   ·   {len(ds.df):,} rows   ·   {len(ds.df.columns)} columns"
        )
if ds is not None:
    preferences()
    if page.title in ("Analyze", "Compare", "Predict"):
        suggest_mode()
with st.sidebar.expander("Exports", expanded=False):
    show()
if st.session_state.get("_archive_notice"):
    ok, message = st.session_state.pop("_archive_notice")
    if ok:
        st.toast("Saved to local exports.")
    else:
        st.warning(message)
try:
    page.run()
except MemoryError:
    st.error(
        "This file needs more memory. Close other apps or split the CSV into smaller files."
    )
