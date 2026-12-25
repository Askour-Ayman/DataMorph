"""Two-group comparison with optional standardization and sensitivity analysis."""

from html import escape
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from archive import download
from common import active, heading, metrics, plot, expert, guided, data_table
from adaptive import pair_options, verdict, warning_sentence
from formatters import fmt
from experience import ribbon, method, event
from guidance import readiness, unavailable, filtered, scan_pair, verdict_card, step
from reliability import infer, describe, joint
from predict_ui_helpers import next_group


def mix_chart(c, metric_label, pct, pair, value):
    """Two exact straight lines, the equal-rate crossing and the chosen mix."""
    fig = go.Figure()
    scale = 100 if c.rate else 1
    for i, name in enumerate(c.names):
        values = [c.means[1][i], pair[i], c.means[0][i]]
        fig.add_scatter(
            name=name,
            mode="lines+markers",
            x=[0, pct, 100],
            y=[x * scale for x in values],
            text=[value(x) for x in values],
            hovertemplate="%{x:.1f}% · %{text}<extra></extra>",
            marker=dict(size=[0, 11, 0]),
            cliponaxis=False,
            line=dict(
                width=3, color=["#5140bd", "#007367"][i], dash="dash" if i else "solid"
            ),
        )
    fig.add_vline(
        x=100 * c.threshold(), line_width=1.5, line_dash="dot", line_color="#667492"
    )
    fig.update_xaxes(
        title="Share of " + str(c.labels[0]), ticksuffix="%", range=[-2, 102]
    )
    fig.update_yaxes(title=metric_label, tickformat=",.4~f")
    fig.update_layout(legend=dict(orientation="h", y=1.16))
    plot(fig, "mix_lines", 300)


def scenario(
    c, ds, metric, group, format_value, summary, adjusted, source, chart_slot=None
):
    st.html(
        Path("motion.html").read_text(encoding="utf-8"), unsafe_allow_javascript=True
    )
    st.markdown("### What if the mix changed?")
    parts = c.pooled
    if len(parts) == 2:
        pct = st.slider(
            "Share of " + c.labels[0],
            0.0,
            100.0,
            round(parts[0] * 100, 2),
            step=0.1,
            format="%.1f%%",
            key="mix" + ds.tag + c.dimension + repr(c.names),
        )
        weights = [pct / 100, 1 - pct / 100]
        st.caption(f"{c.labels[1]} · {fmt(100-pct)}% of each group")
        if c.threshold() is not None:
            st.caption(
                f"The ranking changes at {fmt(100*c.threshold())}% for {c.labels[0]}."
            )
    else:
        st.caption("Enter relative weights. They will be divided by their sum.")
        weights = [
            st.number_input(
                str(label),
                0.0,
                100.0,
                100 * parts[i],
                key="wg" + ds.tag + c.dimension + str(i) + repr(c.names),
            )
            for i, label in enumerate(c.labels)
        ]
        if sum(weights) <= 0:
            st.error("Use at least one positive weight.")
            return
        weights = [n / sum(weights) for n in weights]
    pair = c.simulate(weights)
    lead = c.leader(pair)
    if len(parts) == 2:
        signature = (c.dimension, tuple(c.names), pct)
        previous = st.session_state.get("_simulation")
        if previous and previous[:2] == signature[:2] and signature != previous:
            event(
                "Simulation",
                f"{c.labels[0]} at {fmt(pct)}% · "
                + ("Tie" if c.best(pair) is None else f"{lead} leads"),
            )
        st.session_state._simulation = signature
    change = c.best(pair) != c.best(c.standard)
    line = (
        "The simulated groups tie."
        if c.best(pair) is None
        else (
            f"{lead} now leads in this scenario."
            if change
            else f"{lead} leads in this scenario."
        )
    )
    st.html(f'<div class="mix-result" role="status">{escape(line)}</div>')
    metrics([(name, format_value(x)) for name, x in zip(c.names, pair)])
    if chart_slot is not None:
        with chart_slot:
            mix_chart(
                c,
                ds.label(metric) + " (%)" if c.rate else ds.axis(metric),
                pct,
                pair,
                format_value,
            )
    note = "\n".join(
        [
            "DataMorph | Comparison",
            source,
            summary,
            adjusted,
            f"Measure · {ds.axis(metric)}",
            "Groups · " + ds.label(group),
            "Adjusted for · " + ds.label(c.dimension),
            "Observed and adjusted values",
        ]
        + [
            f"{n} · {format_value(c.raw[i])} → {format_value(c.standard[i])}"
            for i, n in enumerate(c.names)
        ]
        + ["Scenario"]
        + [f"{n} · {format_value(x)}" for n, x in zip(c.names, pair)]
        + ["Subgroup mix and results"]
        + [
            f"{n} · observed {fmt(100*parts[i])}% · simulated {fmt(100*weights[i])}% · "
            + ", ".join(
                f"{k} {format_value(c.means[i][j])} ({c.counts[i][j]:,} rows)"
                for j, k in enumerate(c.names)
            )
            for i, n in enumerate(c.labels)
        ]
        + [
            "Both groups use the same subgroup shares. This comparison cannot establish cause."
        ]
    )
    st.html(
        f'<div class="bookmark" data-title="{escape(ds.label(metric))}" data-result="{escape(c.leader(pair))}" data-report="{escape(note)}"></div>'
    )
    with st.expander("Exports"):
        download("Download comparison", note, "comparison.txt", "text/plain")
    if c.rate and st.toggle("Simulate a new group"):
        next_group(c, weights, ds.label(metric))
    return pair


def compare_page():
    ds = active()
    unavailable(ds, "Compare")
    source, selection = filtered(ds)
    ready = readiness(ds, source, selection)
    if not ready.groups:
        heading("02  /  Compare", "Check your filters", ready.reasons["Compare"])
        step(
            "Change filters",
            "explorer.py",
            "Include two groups with known measurements.",
        )
        return
    linked = st.session_state.get("_compare_link")
    if not linked or linked[0] != ds.tag or linked[-1] != selection:
        linked = None
    slot = st.empty()
    if selection:
        st.caption(
            f"Using {len(source):,} rows from the Analyze filters. Change them on Analyze."
        )
    key = ds.tag + str(selection) + str(linked)
    fields = list(ready.groups)
    initial_m = linked[1] if linked else None
    demo = bool(st.session_state.get("_demo"))
    controls = st.expander("Edit comparison") if guided() or demo else st
    a, b = controls.columns(2)
    metric = a.selectbox(
        "Measure",
        fields,
        index=fields.index(initial_m) if initial_m in fields else 0,
        format_func=ds.axis,
        key="cmp_m" + key,
    )
    groups = ready.groups[metric]
    initial_g = linked[2] if linked else None
    group = b.selectbox(
        "Compare by",
        groups,
        index=groups.index(initial_g) if initial_g in groups else 0,
        format_func=ds.label,
        key="cmp_g" + key + metric,
    )
    names = pair_options(source, metric, group)
    initial = linked[3] if linked and linked[1:3] == (metric, group) else ()
    a, b = controls.columns(2)
    first = a.selectbox(
        "Group A",
        names,
        index=names.index(initial[0]) if initial and initial[0] in names else 0,
        key="cmp_a" + key + metric + group,
    )
    others = [s for s in names if s != first]
    second = b.selectbox(
        "Group B",
        others,
        index=others.index(initial[1]) if initial and initial[1] in others else 0,
        key="cmp_b" + key + metric + group + first,
    )
    names = (first, second)
    goal = st.sidebar.expander("Advanced settings").selectbox(
        "How to read the measure",
        ["Compare values", "Higher is better", "Lower is better"],
        help="Only set a preference when you know the objective.",
    )
    maximize = goal != "Lower is better"
    sub, missing, candidates, excluded = scan_pair(
        ds, source, metric, group, names, selection, maximize
    )
    raw = tuple(float(sub.loc[sub[group] == n, metric].mean()) for n in names)
    rate = ds.original[metric] == "Binary"

    def value(x):
        return fmt(x * 100, "%") if rate else ds.value(metric, x)

    c = None
    if candidates:
        by = {item.dimension: item for item in candidates}
        with st.sidebar.expander("Adjust the comparison", expanded=expert()):
            dim = st.selectbox(
                "Match the mix of",
                list(by),
                key="match" + key + repr((metric, group, names)),
                format_func=ds.label,
                help="Use one common distribution of these subgroups for both groups.",
            )
            c = by[dim]
            more = st.selectbox(
                "Also match",
                [None] + [x for x in by if x != dim],
                key="also" + key + repr((metric, group, names, dim)),
                format_func=lambda x: ds.label(x) if x else "None",
            )
            if more:
                try:
                    c = joint(sub, group, metric, names, dim, more, maximize)
                except ValueError as exc:
                    st.warning(str(exc) + " Using the first field only.")
    adjusted = c.standard if c else None
    state, title, summary = verdict(raw, adjusted, names, value, maximize)
    direction = "higher" if maximize else "lower"
    what = ds.label(metric).lower() + (" rate" if rate else "")
    question = f"Which group has the {direction} {what}?"
    detail_line = "These are the observed group averages."
    if c:
        match = (
            ds.label(c.dimension)
            if not more or c.dimension == dim
            else ds.label(dim) + " × " + ds.label(more)
        )
        k = max(
            range(len(c.labels)),
            key=lambda j: (abs(c.share(j, 0) - c.share(j, 1)), c.share(j, 0)),
        )
        detail_line = f"“{c.labels[k]}” makes up {fmt(100*c.share(k,0))}% of {first} and {fmt(100*c.share(k,1))}% of {second}. Both groups now use {fmt(100*c.pooled[k])}% for this subgroup."
        if abs(c.share(k, 0) - c.share(k, 1)) < 1e-8:
            detail_line = f"Both groups already have the same mix by {match}."
    crossing = c.threshold() if c and len(c.labels) == 2 else None
    simulator = crossing is not None and 0 < crossing < 1 and state != "reversal"
    interactive = simulator and (demo or not guided())
    if not interactive:
        with slot.container():
            heading("02  /  Compare", question, summary)
    if not c:
        ribbon(
            "Compare",
            "No complete shared subgroups",
            "Show raw values only",
            "A fair adjustment requires both groups to have observations in every shared category.",
        )
    elif state == "reversal":
        ribbon(
            "Compare",
            f"Different {match.lower()} mix",
            "Show the reversal",
            f"Both groups now use the same shares by {match}. Their order changes, so the raw ranking alone can mislead.",
        )
    elif interactive:
        live = st.empty()
    else:
        ribbon(
            "Compare",
            f"Matched by {match}",
            "Use the same mix for both groups",
            "Each group uses the same weights, based on the combined number of rows in each subgroup.",
        )
    feedback = ""
    guess = st.session_state.get("_guess")
    if (
        guess
        and c
        and maximize
        and metric == "attendance"
        and group == "reminder"
        and c.dimension == "audience"
        and set(names) == {"Email", "SMS"}
    ):
        if state == "tie":
            feedback = (
                "You called it! Both groups tie on equal terms."
                if guess == "They tie"
                else "You picked a winner, but both groups tie on equal terms."
            )
        else:
            leader = names[0] if adjusted[0] > adjusted[1] else names[1]
            pick = {"Email stays ahead": "Email", "SMS moves ahead": "SMS"}.get(guess)
            if pick == leader:
                feedback = (
                    "You called it! You spotted the reversal."
                    if state == "reversal"
                    else f"You called it! {leader} leads on equal terms."
                )
            elif guess == "They tie":
                gap = fmt(100 * abs(adjusted[0] - adjusted[1]))
                feedback = (
                    f"You expected a tie. {leader} leads by {gap} percentage points."
                )
            else:
                feedback = (
                    f"Plot twist! You picked {pick}, but {leader} leads on equal terms."
                )
    if interactive:
        with st.container(border=True, key="mix_lab"):
            left, right = st.columns([1, 1.15])
            with left:
                result = scenario(
                    c,
                    ds,
                    metric,
                    group,
                    value,
                    summary,
                    describe(infer(c), ds.units[metric]),
                    ds.name,
                    right,
                )
        winner = c.leader(result)
        with slot.container():
            heading(
                "02  /  Compare · Simulation",
                f"How does the mix affect {what}?",
                f"{names[0]} reaches {value(result[0])} and {names[1]} reaches {value(result[1])} in this scenario.",
            )
        with live.container():
            ribbon(
                "Compare",
                f"The ranking changes at {fmt(crossing*100)}% {c.labels[0]}",
                (
                    "A tie in this scenario"
                    if c.best(result) is None
                    else f"{winner} leads in this scenario"
                ),
                f"Move the slider across the dotted line to see the order change. Both groups use the new shares. The original comparison below stays fixed.",
            )
        st.markdown("### Original comparison")
    if c and not interactive:
        verdict_box, chart_box = st.columns([1, 1])
        with verdict_box:
            verdict_card(
                state, title, detail_line, names, raw, adjusted, value, feedback
            )
    else:
        verdict_card(state, title, detail_line, names, raw, adjusted, value, feedback)
    warning = warning_sentence(c, sub, group, missing, state == "reversal")
    if warning:
        st.warning(warning, icon=":material/info:")
    st.caption(
        f"{len(sub):,} rows used · {missing:,} missing measures excluded · {len(source)-len(sub)-missing:,} rows outside the pair."
    )
    if not c:
        st.info(
            "Raw comparison only. Choose another column with 2–12 complete categories, each covering both groups, for an adjusted result."
        )
        if not guided():
            with method("compare_math", expert()):
                st.write(
                    "Each group uses the mean of its known values. For a 0/1 outcome this is the percentage of ones."
                )
        with st.expander("Exports"):
            download(
                "Download comparison",
                "DataMorph | Raw comparison\n"
                + summary
                + "\n"
                + "\n".join(f"{n} · {value(x)}" for n, x in zip(names, raw)),
                "comparison.txt",
                "text/plain",
            )
    else:
        st.caption(
            f"Adjusted for {match} · the same proportions are used in both groups."
        )
        if not interactive:
            with chart_box:
                chart = go.Figure()
                for i, name in enumerate(names):
                    vals = [raw[i], adjusted[i]]
                    chart.add_bar(
                        name=name,
                        x=["Raw", "Same mix"],
                        y=[v * 100 if rate else v for v in vals],
                        marker_color=["#5140bd", "#03746e"][i],
                        text=[value(x) for x in vals],
                        textposition="outside",
                        cliponaxis=False,
                        hovertemplate="%{text}<extra></extra>",
                    )
                chart.update_layout(
                    barmode="group",
                    yaxis_title=ds.label(metric) + " (%)" if rate else ds.axis(metric),
                    legend=dict(orientation="h", y=-0.15),
                    bargap=0.38,
                )
                chart.update_yaxes(tickformat=",.4~f", rangemode="tozero")
                plot(chart, "paired", 330)
        if not guided():
            detail = describe(infer(c), ds.units[metric])
            with method("compare_math", expert()):
                st.write(
                    "Raw values are group means. For a 0/1 outcome, they show the percentage of ones. For each subgroup we calculate its share of all selected rows, then use that same weight for both groups."
                )
                st.write(detail)
                st.caption(
                    "The interval assumes independent observations and fixed weights. Trying multiple splits can produce chance patterns. The default split puts rank reversals first. This is exploratory, not evidence of cause."
                )
                table = pd.DataFrame(
                    {
                        "Subgroup": c.labels,
                        "Share": [fmt(100 * p, "%") for p in c.pooled],
                    }
                )
                for i, n in enumerate(names):
                    table[f"{'AB'[i]} · {n}"] = [
                        value(m[i]) + f"  ({k[i]:,} rows)"
                        for m, k in zip(c.means, c.counts)
                    ]
                data_table(table, hide_index=True, width="stretch")
                for k, v in excluded.items():
                    st.caption(ds.label(k) + " · " + v)
            if not simulator:
                with st.expander("Change the audience mix", expanded=expert()):
                    scenario(c, ds, metric, group, value, summary, detail, ds.name)
    if len(sub) < 50:
        step(
            "Collect more data before deciding",
            body=f"This comparison uses only {len(sub):,} rows.",
        )
    elif metric in ready.forecasts:
        st.session_state._forecast_link = (ds.tag, metric, selection)
        step(
            "Forecast the next days",
            "predict_ui.py",
            "Check the time trend for this measure.",
        )
    elif ready.cases:
        st.session_state._forecast_link = None
        st.session_state._preferred = (ds.tag, metric, selection)
        step(
            "Test a prediction",
            "predict_ui.py",
            "Use unseen rows to check how well the inputs predict the result.",
        )
    else:
        step(
            "Explore the distribution",
            "explorer.py",
            "Look at variation within each group before deciding.",
        )


try:
    compare_page()
except ValueError as e:
    st.error(str(e))
