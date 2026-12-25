"""Controls, feedback and downloads kept separate from chart computations."""

import streamlit as st
from visuals import calculation, PERIODS
from schema import linked
from engine import rank, ROLES
from experience import event, remember_filters, restore_filters
from common import plot, expert, guided
from archive import download
from cleaning import export_csv
from listings import marked
from reports import report_html


def settings(ds):
    key = ds.tag
    saved = st.session_state.get("_last_settings")
    saved = saved[1] if saved and saved[0] == key else {}

    def choose(title, items, empty):
        if not items:
            return None
        allitems = items + [None]
        old = saved.get(title, items[0])
        return st.selectbox(
            title,
            allitems,
            index=allitems.index(old) if old in allitems else 0,
            format_func=lambda c: ds.label(c) if c else empty,
            key=title + key + str(items),
        )

    with st.container(border=True, key="filterbar"):
        st.markdown("**Filters**")
        cols = st.columns([1, 1, 1.35])
        with cols[0]:
            m = choose("Measure", ds.measures, "Count rows")
        groups = [c for c in ds.groups if c != m]
        with cols[1]:
            g = choose("Group by", groups, "No group")
        with cols[2]:
            if g:
                old = saved.get("keep", []) if saved.get("Group by") == g else []
                chosen = st.multiselect(
                    "Keep groups",
                    ds.df[g].dropna().unique().tolist(),
                    default=old,
                    key="selection_" + key + g,
                    placeholder="All groups",
                )
            else:
                chosen = []
                st.caption(
                    "Select a group to filter individual categories."
                    if groups
                    else "No category filter for this file."
                )
        if remember_filters(ds, m, g, chosen):
            st.button(
                "Restore previous filters",
                icon=":material/undo:",
                type="tertiary",
                on_click=restore_filters,
                args=(ds,),
            )
    op = calculation(m)
    if saved.get("Measure") == m:
        op = saved.get("op", op)
    with st.sidebar:
        with st.expander("Advanced settings", expanded=expert()):
            role = st.selectbox("Chart priority", list(ROLES))
            if m:
                ops = ["Mean", "Median", "Sum", "Count"]
                op = st.selectbox(
                    "Calculation",
                    ops,
                    index=ops.index(op),
                    key=key + m + "calc",
                    help="Count includes all rows with a known group. Only sum values that can be added.",
                )
            others = (
                [c for c in ds.measures if c not in [m, g] and not linked(c, m)]
                if m
                else []
            )
            others.sort(
                key=lambda c: (c != "distance_to_center_km", ds.roles[c] == "Binary")
            )
            other = choose("Horizontal axis", others, "Hide relationship")
            rest = [c for c in groups if c != g]
            cross = (
                st.selectbox(
                    "Cross with",
                    [None] + rest,
                    index=int(not m or ds.roles[m] == "Binary"),
                    format_func=lambda c: ds.label(c) if c else "Off",
                )
                if g and rest
                else None
            )
            date = choose("Date", ds.dates, "Hide time chart")
            period = (
                st.selectbox("Time interval", ["Auto"] + list(PERIODS))
                if date
                else "Auto"
            )
            limit = st.slider("Group limit", 3, 20, 10) if g else 10
            if st.button("Reset chart feedback"):
                st.session_state.pop("_votes", None)
                st.session_state.pop("_chart_picks", None)
                event("Charts", "Feedback reset")
    st.session_state._last_settings = (
        key,
        {
            "Measure": m,
            "Group by": g,
            "keep": chosen,
            "op": op,
            "Date": date,
            "Horizontal axis": other,
        },
    )
    return (m, g, op, other, cross, date, period, limit), chosen, role


def render(charts, role, tag):
    votes = st.session_state.setdefault("_votes", {}).setdefault(role, {})
    picks = st.session_state.setdefault("_chart_picks", {})
    effective = dict(votes)
    for name, count in picks.items():
        if count >= 2 and not any(votes.get(name, ())):
            effective[name] = (1, 0)
    order, _ = rank(role, charts, effective)

    def picked():
        choice = st.session_state.get("focus_chart")
        if choice in charts:
            picks[choice] = picks.get(choice, 0) + 1
            if picks[choice] == 2:
                event("Charts", f"{choice} selected twice")

    if not order:
        st.info(
            "No useful chart for these columns. Check the preview or change a column role."
        )
        return
    if expert() and len(order) > 1:
        selected = st.selectbox(
            "Chart view",
            ["Recommended"] + order,
            key="focus_chart",
            on_change=picked,
            help="Choose a single chart, or keep the order based on your chart priority and feedback.",
        )
        if selected != "Recommended":
            order = [selected]

    if (
        order
        and any(any(effective.get(c, ())) for c in order)
        and st.session_state.get("focus_chart") not in charts
    ):
        st.caption(f"Your chart preferences put {order[0].lower()} first in this view.")

    def vote(name, val):
        if not val:
            picks.pop(name, None)
        event(
            "Chart feedback",
            name + {1: " · Useful", -1: " · Less useful", 0: " · Reset"}[val],
        )
        a, b = votes.get(name, (0, 0))
        votes[name] = (a + (val > 0), b + (val < 0)) if val else (0, 0)

    def one(name):
        fig, caption = charts[name]
        with st.container(border=True):
            st.markdown(f"### {name}")
            st.caption(caption)
            height = (
                max(280, 130 + 28 * len(fig.data[0].y))
                if name
                in {
                    "Group comparison",
                    "Spread",
                    "Missing values",
                    "Counts by category",
                }
                else 300
            )
            plot(fig, "plot" + name, height)
            if guided():
                return
            with st.container(
                horizontal=True, gap="small", key="feedback" + name.replace(" ", "")
            ):
                for text, val, icon in [
                    ("Useful", 1, "thumb_up"),
                    ("Less useful", -1, "thumb_down"),
                    ("Reset", 0, "restart_alt"),
                ]:
                    st.button(
                        text,
                        key=tag + role + name + text,
                        icon=f":material/{icon}:",
                        type="tertiary",
                        on_click=vote,
                        args=(name, val),
                    )

    if guided():
        one(order[0])
        return
    for name in order[:2]:
        one(name)
    if len(order) > 2:
        if st.toggle(
            "Show more",
            key="show" + tag,
            help="Display all remaining charts for these fields.",
        ):
            for name in order[2:]:
                one(name)


def exports(ds, frame, m, g, conclusion, token):
    with st.expander("Exports"):
        st.caption(
            "The CSV and report use the current selection. The report also lists the original file checks."
        )
        renamed = st.checkbox("Use display names in the CSV", key="ren" + ds.tag)
        if st.button("Prepare downloads", key="prep" + ds.tag):
            with st.spinner("Preparing your CSV and report…"):
                out = marked(frame)
                if renamed:
                    out = out.rename(columns=ds.labels)
                st.session_state._pack = (
                    (token, renamed),
                    export_csv(out),
                    report_html(ds, conclusion, m, g, frame),
                )
        result = st.session_state.get("_pack")
        if result and result[0] == (token, renamed):
            download("Download clean CSV", result[1], "clean_data.csv", "text/csv")
            download("Download report", result[2], "analysis.html", "text/html")
