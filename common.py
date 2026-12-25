"""Presentation shared by the five steps of the workspace."""

from html import escape
import streamlit as st
from formatters import display_table


def heading(step, title, sentence):
    st.html(
        f'<div class="dm heading"><div class="eyebrow">{escape(step)}</div><h1>{escape(title)}</h1><p>{escape(sentence)}</p></div>'
    )


def metrics(items):
    st.html(
        '<div class="statgrid">'
        + "".join(
            "<section><div>"
            + escape(str(a))
            + "</div><strong>"
            + escape(str(b))
            + "</strong></section>"
            for a, b in items
        )
        + "</div>"
    )


def cautions(items):
    if items:
        st.warning(" ".join(dict.fromkeys(items)), icon=":material/info:")


def active(review=True):
    ds = st.session_state.get("dataset")
    if ds is None:
        st.info("Upload a CSV or choose an example on Home to get started.")
        st.page_link("home.py", label="Go to Home", icon=":material/home:")
        st.stop()
    if review and not ds.confirmed:
        st.info("Check the column types and labels before continuing.")
        st.page_link("review.py", label="Review columns", icon=":material/table_view:")
        st.stop()
    return ds


def go(label, path):
    if st.button(label, type="primary", icon=":material/arrow_forward:"):
        st.switch_page(path)


def guided():
    return st.session_state.get("_view") == "Guided (Simple)"


def data_table(frame, **options):
    if frame.shape[1] >= 3:
        st.html('<div class="dm-scroll-hint">Scroll table horizontally →</div>')
    return st.dataframe(frame, **options)


def preview(ds, frame):
    view = display_table(frame.head(100), ds.units).rename(columns=ds.labels)
    data_table(view, hide_index=True, width="stretch")


def plot(fig, key, height=320):
    fig.update_layout(
        height=height,
        margin=dict(l=6, r=12, t=20, b=8),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(color="#17233d", size=12),
        separators=".,",
        hoverlabel=dict(bgcolor="#182344", font_color="white"),
    )
    for axis in [fig.update_xaxes, fig.update_yaxes]:
        axis(
            automargin=True,
            exponentformat="none",
            showexponent="none",
            separatethousands=True,
            gridcolor="#e6e9f0",
        )
    st.plotly_chart(
        fig,
        width="stretch",
        key=key,
        theme=None,
        config={"displayModeBar": False, "responsive": True},
    )


def expert():
    return not guided() and st.session_state.get("detail_level") == "Expert"
