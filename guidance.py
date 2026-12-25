"""Contextual actions use the same checks as page access and never store other sessions' data."""

from html import escape
import streamlit as st
from adaptive import assess, comparison, preview_pair, outcome
from compare import winner
from experience import ribbon

PATHS = {"Understand": "explorer.py", "Compare": "lab.py", "Predict": "predict_ui.py"}


def readiness(ds, frame=None, selection=None):
    key = (ds.tag, selection)
    cache = "_ready" if selection is None else "_scoped_ready"
    if st.session_state.get(cache, (None,))[0] != key:
        with st.spinner("Checking available comparisons and forecasts…"):
            st.session_state[cache] = (key, assess(ds, frame))
    return st.session_state[cache][1]


def panel(title=None, body=None, destination=None):
    box = st.container(key="next_action", border=True)
    with box:
        st.html(
            '<div class="dm next"><div class="eyebrow">Next step'
            + (" · " + escape(destination) if destination else "")
            + "</div>"
            + (f"<h3>{escape(title)}</h3>" if title else "")
            + (f"<p>{escape(body)}</p>" if body else "")
            + "</div>"
        )
    return box


def step(label, path=None, body=None, title=None, disabled=False):
    if not path:
        panel(label, body)
        return
    with panel(
        title,
        body,
        {
            "lab.py": "Compare",
            "predict_ui.py": "Predict",
            "explorer.py": "Analyze",
            "review.py": "Columns",
        }.get(path),
    ):
        if st.button(
            label,
            key="take_step",
            icon=":material/arrow_forward:",
            type="primary",
            disabled=disabled,
        ):
            st.switch_page(path)


def unavailable(ds, goal):
    reason = readiness(ds).reasons.get(goal)
    if reason:
        st.info(f"{goal} is unavailable. {reason}")
        step(
            "Review columns",
            "review.py",
            "Check the column roles or upload a different file.",
        )
        st.stop()


def filtered(ds):
    f = st.session_state.get("_filter")
    if f and f[0] == ds.tag and f[1] and f[2]:
        _, group, chosen, _ = f
        return ds.df.loc[ds.df[group].isin(chosen)], (group, tuple(chosen))
    return ds.df, None


def scan_pair(ds, df, metric, group, names, selection=None, maximize=True):
    token = ds.tag, selection, metric, group, names, maximize
    if st.session_state.get("_comparison", (None,))[0] != token:
        with st.spinner("Matching groups and checking the ranking…"):
            st.session_state._comparison = (
                token,
                *comparison(ds, df, metric, group, names, maximize),
            )
    return st.session_state._comparison[1:]


def analysis_action(ds, df, m, g, op, selection):
    ready = readiness(ds, df, selection)
    pair = preview_pair(df, m, g) if m in ready.groups and g in ready.groups[m] else ()
    st.session_state.pop("_compare_link", None)
    st.session_state.pop("_forecast_link", None)
    st.session_state.pop("_preferred", None)
    challenge = None
    if pair:
        _, _, candidates, _ = scan_pair(ds, df, m, g, pair, selection)
        check = candidates[0] if candidates else None
        st.session_state._compare_link = (
            ds.tag,
            m,
            g,
            pair,
            check.dimension if check else None,
            selection,
        )
        if check:
            flip = outcome(check.raw, check.standard) == "reversal"
            label = ds.label(check.dimension).lower()
            subject = ds.measure_name(m, "Mean").lower()
            if flip:
                before = pair[winner(check.raw)]
                after = pair[winner(check.standard)]
                sentence = f"The {subject} ranking flips from {before} to {after} when both groups have the same {label} mix."
            else:
                sentence = f"Check {subject} for {pair[0]} and {pair[1]} with the same {label} mix."
            if op != "Mean":
                sentence += " This check compares means, even when the chart uses a different calculation."
            if df[g].nunique() > 2:
                sentence += " Only the top two raw averages are compared."
            challenge = (flip, sentence)
    scope = f"{len(ds.df):,} → {len(df):,} rows" if selection else f"{len(df):,} rows"
    if len(df) < 50:
        ribbon(
            "Review",
            scope,
            "Check the sample size first",
            "Below 50 rows, a few observations can change the result. New-case models need at least 50 known outcomes.",
        )
    elif challenge and challenge[0]:
        ribbon(
            "Understand",
            "The ranking changes",
            "Check the group mix first",
            f"Matching {label} changes the order of the two leading averages. This is a comparison, not evidence of cause.",
        )
    elif m in ready.forecasts:
        days = next(iter(ready.forecasts[m].values()))
        ribbon(
            "Understand",
            f"{days:,} consecutive days",
            "Forecast available",
            "The daily series has no gaps. The next step checks the forecast on dates hidden from training.",
        )
    elif selection and g and df[g].nunique() == 1:
        ribbon(
            "Understand",
            scope,
            f"One {ds.label(g).lower()} group left",
            f"The comparison by {ds.label(g)} needs two groups. Restore previous filters or change the grouping.",
        )
    elif challenge:
        ribbon(
            "Understand",
            "Shared subgroups found",
            "Check the same mix",
            f"Both groups contain the same {label} categories. That lets us compare their averages using identical weights.",
        )
    elif pair:
        ribbon(
            "Understand",
            scope,
            "Raw comparison available",
            "No shared breakdown covers the two leading groups. Only observed values can be compared.",
        )
    else:
        ribbon(
            "Understand",
            scope,
            "Explore available values",
            ready.reasons.get(
                "Predict",
                "Charts follow the measure, groups and dates in the current selection.",
            ),
        )
    if len(df) < 50:
        if challenge and challenge[0]:
            st.info(challenge[1])
            st.page_link(
                "lab.py", label="See why it flipped", icon=":material/swap_vert:"
            )
        step(
            "Collect more data before deciding",
            body=f"Only {len(df):,} rows are in this view. Broaden the filters or add observations.",
        )
        return
    title = "Will this still be true on equal terms?"
    if challenge and challenge[0]:
        step("See why it flipped", "lab.py", challenge[1], title)
        return
    if m in ready.forecasts:
        st.session_state._forecast_link = (ds.tag, m, selection)
        step(
            "Forecast the next days",
            "predict_ui.py",
            "The selected measure has a complete daily history. Test it against last week.",
        )
    elif challenge:
        step("Check on equal terms", "lab.py", challenge[1], title)
    elif pair:
        step(
            "Compare groups",
            "lab.py",
            "These groups have enough values for a raw comparison.",
        )
    elif ready.groups and not g:
        step("Compare groups", "lab.py", "Compare two categories on a shared measure.")
    elif ready.cases:
        step(
            "Test a prediction",
            "predict_ui.py",
            "Check the model against a simple guess on unseen rows.",
        )
    elif selection:
        step(
            "Broaden the filters",
            body="Include more groups to compare them or recover a complete time series.",
        )
    else:
        step(
            "Review columns", "review.py", "Check for another usable measure or group."
        )


def verdict_card(state, title, text, names, raw, adjusted, value, feedback=""):
    rows = []
    for i, name in enumerate(names):
        end = (
            f"<strong>{escape(value(adjusted[i]))}</strong>"
            if adjusted is not None
            else ""
        )
        rows.append(
            f'<div class="verdictRow"><span>{escape(str(name))}</span><span>{escape(value(raw[i]))}</span>{end}</div>'
        )
    final = "<span>Same mix</span>" if adjusted is not None else ""
    banner = f'<div class="dm-pick">{escape(feedback)}</div>' if feedback else ""
    st.html(f"""<section class="vcard {state}">
    <div class="eyebrow">Verdict</div><h2>{escape(title)}</h2>
    {banner}<p>{escape(text)}</p>
    <div class="verdictRow labels"><span>Group</span><span>Raw</span>{final}</div>
    {''.join(rows)}</section>""")
