"""Session-only explanations, preferences and reversible filter choices."""

from datetime import datetime, timezone
from html import escape

import streamlit as st

ACCENTS = {
    "Understand": ("#5140bd", "#f0eeff"),
    "Compare": ("#006a62", "#dcf6ef"),
    "Predict": ("#1555a6", "#e6f1ff"),
    "Review": ("#8a4a0d", "#fff3dc"),
}


def event(title, message):
    log = st.session_state.setdefault("_adaptations", [])
    if not log or log[-1][1:] != (title, message):
        log.append((datetime.now(timezone.utc).strftime("%H:%M:%S"), title, message))
        del log[:-20]


def ribbon(goal, signal, action, reason):
    """Use only real events. UI redraws alone should never create entries."""
    state = st.session_state
    mode = state.get("_view", "Full Analysis")
    if mode == "Full Analysis" and state.get("detail_level") == "Expert":
        mode += " · Expert"
    token = goal, signal, action, reason, mode
    if state.get("_live") != token:
        previous = state.get("_live")
        if previous and previous[-1] != mode:
            event("View changed", mode)
        event(goal, signal + " → " + action)
        state._live = token

    rows = "".join(
        f"<li><time>{t}</time><span><b>{escape(title)}</b> · {escape(text)}</span></li>"
        for t, title, text in reversed(state._adaptations)
    )
    accent, tint = ACCENTS[goal]
    st.html(f"""<style>
    .stApp {{ --dm-accent: {accent}; --dm-tint: {tint}; }}
    </style>
    <section class="dm-live">
      <div class="live-row">
        <div class="live-label"><span>Live adaptation</span><b>{goal}</b></div>
        <div class="live-facts" role="status" aria-live="polite">
          <span>{escape(signal)}</span><i aria-hidden="true">→</i><b>{escape(action)}</b>
        </div>
      </div>
      <details><summary>Why this view?</summary>
        <p>{escape(reason)}</p>
        <div class="log-title">Adaptation history · UTC</div>
        <ol>{rows}</ol>
      </details>
    </section>""")


def column_preview(ds, ready, goal):
    if goal == "Compare":
        metric = next(iter(ready.groups))
        group = ready.groups[metric][0]
        signal = f"{ds.label(metric)} across {ds.df[group].nunique():,} groups"
        action = "Compare two groups"
        why = f"Check {ds.label(group)} and {ds.label(metric)}. We can match groups only when they share complete subgroups."
    elif goal == "Predict":
        target = next(iter(ready.forecasts or ready.cases))
        if target in ready.forecasts:
            days = next(iter(ready.forecasts[target].values()))
            signal = f"{days:,} consecutive days"
            action = f"Forecast {ds.label(target).lower()}"
            why = "The dates cover every day. We can test a forecast against repeating last week."
        else:
            signal = f"{ds.df[target].count():,} known outcomes"
            action = f"Test a prediction for {ds.label(target)}"
            why = "We found a usable input. Check that you would know it before the outcome happens."
    elif len(ds.df) < 50:
        signal = f"Only {len(ds.df):,} rows"
        action = "Check data quality first"
        why = "Small groups can be misleading. We will show counts and flag small samples before suggesting a decision."
    elif ds.measures:
        measure = ds.measures[0]
        signal = f"{ds.label(measure)} varies across rows"
        action = "Explore patterns"
        why = "The charts will follow your selected measure, groups, dates and chart feedback."
    else:
        signal = "No varying numeric measure"
        action = "Review rows and category counts"
        why = "The data preview stays available even when no chart fits."
    ribbon(goal, signal, action, why)


def remember_goal(goal):
    prefs = st.session_state.setdefault("_goals", [])
    prefs.append(goal)
    del prefs[:-6]


def suggested_goal(options):
    choices = st.session_state.get("_goals", [])
    if len(choices) >= 2 and choices[-1] == choices[-2] and choices[-1] in options:
        return choices[-1]


def note_detail(key):
    if st.session_state.get(key):
        s = st.session_state
        s._opened = s.get("_opened", 0) + 1


def method(key, expanded=False):
    return st.expander(
        "How it is calculated",
        expanded=expanded,
        key=key,
        on_change=note_detail,
        args=(key,),
    )


def visit(page):
    s = st.session_state
    if page in ("Analyze", "Compare", "Predict") and not s.get("_demo"):
        s.setdefault("_visited", set()).add(page)


def switch_to(suggestion):
    if suggestion == "Expert":
        st.session_state.detail_level = "Expert"
        st.session_state._detail = "Expert"
    else:
        st.session_state.view_mode = "Guided (Simple)"
        st.session_state._view = "Guided (Simple)"
    dismiss()


def dismiss():
    st.session_state._dismissed = True


def suggest_mode():
    s = st.session_state
    if (
        s.get("_demo")
        or s.get("_dismissed")
        or s.get("_view") != "Full Analysis"
        or s.get("detail_level") == "Expert"
    ):
        return
    if s.get("_opened", 0) >= 2:
        text = "You often open calculations."
        suggestion = "Expert"
    elif len(s.get("_visited", ())) >= 3 and not s.get("_opened"):
        text = "Prefer just the verdict and one main chart?"
        suggestion = "Guided (Simple)"
    else:
        return
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(text, width="content")
        st.button("Try " + suggestion, on_click=switch_to, args=(suggestion,))
        st.button("Dismiss", type="tertiary", on_click=dismiss)


def reset_preferences():
    for key in (
        "_votes",
        "_goals",
        "_visited",
        "_opened",
        "_dismissed",
        "_chart_picks",
    ):
        st.session_state.pop(key, None)
    event("Preferences", "Chart order and suggestions reset")


def reset_history():
    st.session_state._adaptations = []
    st.session_state.pop("_live", None)


def preferences():
    with st.sidebar.expander("Personalization"):
        st.caption(
            "Chart feedback and suggestions last for this session. Only you can change your goal or view mode."
        )
        st.button("Reset preferences", on_click=reset_preferences)
        st.button("Clear adaptation history", on_click=reset_history)


def remember_filters(ds, metric, group, chosen):
    """Store only widget choices and row counts, never copies of a filtered table."""
    s = st.session_state
    snapshot = (ds.tag, metric, group, tuple(chosen))
    old = s.get("_filters_now")
    if old and old[0] == ds.tag and old != snapshot:
        if s.pop("_undoing", False):
            s.pop("_undo_filters", None)
        else:
            s._undo_filters = old
            measure = ds.label(metric) if metric else "Row count"
            axis = ds.label(group) if group else "No grouping"
            scope = f"{len(chosen)} selected" if chosen else "Full sample"
            event("Filters", f"{measure} · {axis} · {scope}")
    s._filters_now = snapshot
    previous = s.get("_undo_filters")
    return previous if previous and previous[0] == ds.tag else None


def restore_filters(ds):
    s = st.session_state
    tag, m, g, keep = s._undo_filters
    if tag != ds.tag:
        return
    for label, items, value in [
        ("Measure", ds.measures, m),
        ("Group by", [c for c in ds.groups if c != m], g),
    ]:
        if items:
            s[label + tag + str(items)] = value
    if g:
        s["selection_" + tag + g] = list(keep)
    s._undoing = True
    event("Filters", "Previous selection restored")
