from archive import history, local_mode
from formatters import fmt
import streamlit as st


def show():
    if not local_mode():
        st.caption(
            "Download files directly from each page. Shared export storage is disabled."
        )
        return
    try:
        files = history()
        if files:
            f = st.selectbox(
                "Saved on this computer", files, format_func=lambda p: p.name
            )
            if st.checkbox("Prepare a saved file"):
                st.download_button(
                    "Download again · " + fmt(f.stat().st_size / 1024, "KB"),
                    f.read_bytes(),
                    f.name,
                    {".csv": "text/csv", ".html": "text/html", ".txt": "text/plain"}[
                        f.suffix
                    ],
                    on_click="ignore",
                )
        else:
            st.caption("Download a report or a table to start your history.")
    except OSError:
        st.error("Reopen this page and check that the exports folder is readable.")
