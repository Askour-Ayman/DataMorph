from pathlib import Path
import streamlit as st
from schema import make_dataset
from guidance import panel
from archive import limit
from journey import activate, demo


def start(raw, name, remove=False, guess=None):
    try:
        with st.spinner("Reading your file and checking the columns…"):
            ds = make_dataset(raw, name, limit(), remove)
    except (ValueError, OverflowError, TypeError) as e:
        st.error(
            str(e)
            if isinstance(e, ValueError)
            else "Check column types and export a fresh UTF-8 CSV."
        )
        return
    activate(ds, guess)
    st.switch_page("review.py")


with st.container(key="hero"):
    st.html("""
    <div class="intro">
      <div class="intro-kicker">DataMorph &nbsp; / &nbsp; Adaptive analytics</div>
      <h1>Your data changes.<br><span>Your workspace adapts.</span></h1>
      <p>Explore a CSV, compare groups on equal terms or test a prediction. See why each view changes as you go.</p>
      <div class="weave" aria-hidden="true"></div>
    </div>""")
    if st.button(
        "See adaptation in action", type="primary", icon=":material/play_circle:"
    ):
        demo("Campus attendance", st.session_state.get("campus_call"))
with st.container(border=True):
    a, b = st.columns([1.1, 1], gap="large")
    with a:
        st.markdown("### Explore an example")
        st.caption("Synthetic example dataset")
        st.write(
            "Email leads SMS on attendance, 78% to 55%. Will this still be true on equal terms?"
        )
        pick = st.radio(
            "Your call before seeing the data (optional)",
            ["Email stays ahead", "SMS moves ahead", "They tie"],
            index=None,
            horizontal=True,
            key="campus_call",
        )
        demo_slot = st.empty()
        with st.expander("More examples"):
            for label, path in [
                ("Daily sales", "sales"),
                ("Course completion", "courses"),
            ]:
                if st.button(label):
                    start(Path(f"examples/{path}.csv").read_bytes(), label)
    with b:
        st.markdown("### Use your own data")
        st.caption(
            "Try a numeric measure or a 0/1 outcome, plus a group or date column."
        )
        upload = st.file_uploader(
            "Upload a CSV",
            type=["csv"],
            label_visibility="collapsed",
            max_upload_size=limit() // 1048576,
        )
        st.caption(
            f"UTF-8 · up to {limit()//1048576} MB · 100 columns · comma, semicolon or tab"
        )
        if upload is not None:
            drop = st.checkbox(
                "Remove identical rows",
                value=False,
                help="Remove rows only if the same event was recorded twice.",
            )
            with panel():
                if st.button("Check my file", type="primary"):
                    start(upload.getvalue(), upload.name, drop)
    if upload is None:
        with demo_slot.container():
            with panel():
                if st.button(
                    "Try the example", type="primary", icon=":material/play_arrow:"
                ):
                    start(
                        Path("examples/campus.csv").read_bytes(),
                        "Campus attendance",
                        guess=pick,
                    )
st.html(
    """<div class="steps"><article><b>01</b><h3>Check your columns</h3><p>Verify names, units and missing values.</p></article><article><b>02</b><h3>Analyze and compare</h3><p>Explore patterns and see when the ranking changes.</p></article><article><b>03</b><h3>Test a prediction</h3><p>Check the error on rows the model has never seen.</p></article></div>"""
)
if st.session_state.get("dataset"):
    st.page_link(
        "review.py",
        label="Return to your current data",
        icon=":material/arrow_forward:",
    )
