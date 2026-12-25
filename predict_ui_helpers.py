from html import escape
import pandas as pd
import streamlit as st
from archive import download
from cleaning import export_csv
from prediction import group_prediction
from formatters import fmt


def next_group(c, weights, metric):
    size = st.number_input(
        "People per group", min_value=1, max_value=1000000, value=1000, step=1
    )
    if not 1 <= size <= 1000000 or int(size) != size:
        st.error("Use a whole number between 1 and 1,000,000.")
        return
    with st.spinner("Simulating the next group…"):
        results, counts = group_prediction(c, weights, int(size))
    lines = []
    rows = []
    for i, (avg, lo, hi) in enumerate(results):
        color = ("#5241bf", "#04746c")[i]
        lines.append(f"""<div class="rangeDM"><div class="line">
        <strong>{escape(c.names[i])}</strong><span>90% range of {fmt(lo)} to {fmt(hi)}</span></div>
        <div class="dmCount" style="color:{color}">≈ {fmt(round(avg))} <small>/ {fmt(size)}</small></div>
        <div class="trackDM"><div style="left:{100*lo/size}%;width:{100*(hi-lo)/size}%;background:{color}42"></div>
        <i style="left:{100*avg/size}%;background:{color}"></i></div></div>""")
        rows.append(
            {
                "Group": c.names[i],
                "Outcome": metric,
                "Size": size,
                "Expected positive cases": round(avg, 2),
                "5th percentile": lo,
                "95th percentile": hi,
            }
        )
    st.html('<div class="dm rangesDM">' + "".join(lines) + "</div>")
    st.caption(
        "Expected counts of outcome 1. We simulate 12,000 new groups with your chosen mix. Adding one positive and one negative case per subgroup reduces extreme rates. These ranges assume conditions stay similar."
    )
    download(
        "Download projection",
        export_csv(pd.DataFrame(rows)),
        "projection.csv",
        "text/csv",
    )
