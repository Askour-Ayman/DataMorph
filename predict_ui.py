"""Assess the baseline before making any single or bulk forecast available."""

from pathlib import Path
from html import escape
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from common import active, heading, metrics, cautions, plot, expert, guided, data_table
from formatters import fmt, display_table
from schema import alerts
from prediction import train, daily_totals, forecast
from engine import read_csv
from archive import download, limit
from cleaning import export_csv
from visuals import calculation
from adaptive import score_title
from experience import ribbon, method as calculation_details
from guidance import step, panel, readiness, unavailable, filtered


def results(table, name, filename, units=None):
    data_table(display_table(table.head(50), units), hide_index=True, width="stretch")
    download("Download " + name, export_csv(table), filename + ".csv", "text/csv")


def batch_ui(ds, fit):
    incomplete = ds.df[fit.target].isna()
    if incomplete.any() and st.checkbox("Use rows where this outcome is missing"):
        rows = ds.df.loc[incomplete]
    else:
        st.caption("Use these source headers in a second CSV. The outcome is optional.")
        st.code(", ".join(fit.columns), language=None)
        if set(fit.columns) == {"audience", "reminder"}:
            st.download_button(
                "Example cases",
                Path("examples/new_cases.csv").read_bytes(),
                "new_cases.csv",
                "text/csv",
                on_click="ignore",
            )
        file = st.file_uploader(
            "New cases",
            type=["csv"],
            max_upload_size=limit() // 1048576,
            key="cases" + ds.tag + fit.target,
        )
        if file is None:
            return
        rows = read_csv(file.getvalue(), limit())
    with st.spinner("Checking every new row before predicting…"):
        output = pd.concat(
            [fit.batch(rows.iloc[i : i + 20000]) for i in range(0, len(rows), 20000)]
        )
    failed = output.iloc[:, 1].isna().sum()
    if failed:
        st.warning(
            f"Skipped {failed:,} invalid rows. Fix the issues in the Check column and upload again."
        )
    if fit.binary:
        st.caption("Probabilities in the table and CSV range from 0 to 1.")
    results(
        output, "checked predictions", "predictions", {"Estimate": ds.units[fit.target]}
    )


def benchmark(model, base, unit="", binary=False, train_rows=None, test_rows=None):
    if guided():
        return
    with st.expander("Test details"):
        st.caption(
            "Smaller is better. "
            + (
                "This score measures the mean squared error of probabilities."
                if binary
                else "This is the average absolute difference from each observed value."
            )
        )
        metrics(
            [
                ("Model error", fmt(model, unit, 5)),
                ("Baseline error", fmt(base, unit, 5)),
                ("Test rows", fmt(test_rows)),
            ]
        )
        if train_rows is not None:
            st.caption(
                f"{train_rows:,} training rows. Improvement is the difference in errors divided by the baseline error."
            )
        if base == 0:
            st.caption(
                "The baseline made no errors. A relative reduction cannot be calculated."
            )


def time_page(ds, df, target, slot, calendar):
    dates = list(calendar)
    inputs = st.expander("Forecast settings") if st.session_state.get("_demo") else st
    a, b, c = inputs.columns(3)
    date = a.selectbox("Observation date", dates, format_func=ds.label)
    op = b.selectbox(
        "Daily calculation", ["Mean", "Sum"], index=int(calculation(target) == "Sum")
    )
    horizon = c.selectbox(
        "Days ahead", [h for h in [7, 14, 28] if calendar[date] >= h + 28]
    )
    with st.spinner("Checking dates and testing against the last week…"):
        values = daily_totals(df, date, target, op.lower())
        test, err, future = forecast(
            values, horizon, ds.original[target] == "Binary" and op == "Mean"
        )
    win = err.Model < err.Baseline
    method = "Model" if win else "Baseline"
    projection = future[method]
    estimate = projection.sum() if op == "Sum" else projection.mean()
    sentence = f"{ds.label(target)} · {horizon}-day forecast · {'Total' if op=='Sum' else 'Daily average'} of {ds.value(target,estimate)}."
    with slot.container():
        heading(
            "03  /  Forecast",
            (
                score_title(err.Model, err.Baseline, weekly=True)
                if win
                else "Repeating last week was just as good or better"
            ),
            sentence,
        )
        ribbon(
            "Predict",
            f"{calendar[date]:,} consecutive days",
            f"{horizon}-day forecast · "
            + ("Model selected" if win else "Repeat last week"),
            f"On the last {horizon} days, we checked which method made smaller errors. Ties go to the weekly baseline.",
        )
    if values.min() >= 0 and projection.min() < 0:
        st.warning(
            "The forecast goes below zero. Check whether this is meaningful for the measure."
        )
    if len(values) < 60:
        st.warning(
            "The history covers fewer than 60 days. Try a longer period before relying on weekly patterns."
        )
    fig = go.Figure()
    for series, title, color, dash in [
        (values.tail(65), "History", "#5140bd", "solid"),
        (
            pd.concat([values.tail(1), projection]),
            method + " forecast",
            "#05756b",
            "dash",
        ),
    ]:
        fig.add_scatter(
            x=series.index,
            y=series.values,
            name=title,
            mode="lines",
            line=dict(color=color, width=3, dash=dash),
        )
    fig.update_layout(yaxis_title=ds.axis(target), legend=dict(orientation="h"))
    fig.update_yaxes(tickformat=",.4~f", hoverformat=",.4~f")
    plot(fig, "future")
    benchmark(
        err.Model,
        err.Baseline,
        ds.units[target],
        train_rows=len(values) - horizon,
        test_rows=horizon,
    )
    if not win:
        step(
            "Try other inputs or collect more data",
            body="Repeating last week was at least as accurate on the test period, so only that baseline is shown.",
        )
    elif len(values) < 50:
        step(
            "Collect more data before deciding",
            body="This forecast has fewer than 50 days of history.",
        )
    else:
        step(
            "Check the forecast against actuals",
            body=f"Compare the next {horizon} observed days with the downloaded forecast.",
        )
    if not guided():
        with calculation_details("prediction_math", expert()):
            st.write(
                f"We hide the final {horizon} days. A fitted trend with weekday effects competes with repeating the previous week. The lower test error wins, with ties going to the weekly baseline. The selected method then uses the full history. One test period is not a guarantee."
            )
    with st.expander("Exports"):
        for table, label in [
            (projection.to_frame(method + " forecast"), "forecast"),
            (test, "backtest"),
        ]:
            table.insert(0, "Date", table.index.strftime("%Y-%m-%d"))
            results(
                table, label, label, {k: ds.units[target] for k in table if k != "Date"}
            )


def case_page(ds, df, target, slot, tag):
    with slot.container():
        heading(
            "03  /  Predict",
            "Can the model beat a simple rule?",
            f"Test {ds.label(target)} on unseen rows before estimating a new case.",
        )
    predkey = tag, target
    if st.session_state.get("_derived", (None,))[0] != predkey:
        with st.spinner("Checking for copies and derived columns…"):
            st.session_state._derived = (predkey, *ds.predictors(target, df))
    _, options, excluded = st.session_state._derived
    options = [c for c in options if df[c].nunique() >= 2]
    recommended = [c for c in options if df[c].isna().mean() <= 0.2]
    preferred = [
        "room_type",
        "city",
        "bedrooms",
        "distance_to_center_km",
        "reminder",
        "audience",
        "format",
        "level",
        "product",
    ]
    defaults = (
        [c for c in preferred if c in recommended][:4] or recommended[:4] or options[:1]
    )
    features = st.multiselect(
        "What will you know before the result?",
        options,
        default=defaults,
        format_func=ds.label,
        max_selections=12,
        key="features" + tag,
        help="Keep only information available when you make this prediction.",
    )
    with st.sidebar.expander("Advanced settings", expanded=expert()):
        dates = [c for c in ds.dates if c != "listed_date"]
        split = st.selectbox(
            "Test rows",
            [None] + dates,
            index=0,
            format_func=lambda c: (
                "Most recent by " + ds.label(c) if c else "Random 20%"
            ),
            key="split" + tag,
        )
        for col, reason in excluded.items():
            st.caption(f"{ds.label(col)} · {reason}")
    if not options:
        step("Try other inputs or collect more data")
        st.info(
            "Add a varying input known before the outcome. Check the excluded fields in Advanced settings."
        )
        return
    cautions(alerts(df, features + [target]))
    if df[target].count() < 50:
        step("Collect more data before deciding")
        st.info(
            "Add at least 50 rows with the outcome filled in, or clear the analysis filters."
        )
        return
    token = tag, tuple(features), split
    result = st.session_state.get("_fit")
    fitted = bool(result and result[0] == token)
    if not fitted:
        ribbon(
            "Predict",
            f"{df[target].count():,} known outcomes",
            "Test before estimating",
            "New estimates appear only if the model beats a simple guess on unseen rows.",
        )
        with panel(body="Use at least one input you will know before the outcome."):
            if not st.button("Train and check", type="primary", disabled=not features):
                return
            with st.spinner("Training and checking unseen rows…"):
                try:
                    result = (token, train(df, target, features, split))
                except ValueError as exc:
                    st.error(str(exc))
                    return
                st.session_state._fit = result
                st.rerun()
    fit = result[1]
    unit = "" if fit.binary else ds.units[target]

    def value(x):
        return fmt(x * 100, "%") if fit.binary else ds.value(target, x)

    if fit.beats_baseline:
        baseline = "the training positive rate" if fit.binary else "the training median"
        msg = f"On {len(fit.test):,} unseen rows, the model predicted {ds.label(target).lower()} more accurately than using {baseline} for everyone."
    else:
        msg = f"For {ds.label(target)}, the simple guess is {value(fit.reference)}. New estimates are hidden."
    with slot.container():
        heading(
            "03  /  Prediction check", score_title(fit.model_loss, fit.base_loss), msg
        )
        ribbon(
            "Predict",
            f"{len(fit.test):,} unseen rows tested",
            "New estimates enabled" if fit.beats_baseline else "New estimates hidden",
            (
                "The model beat a simple guess on this split."
                if fit.beats_baseline
                else "The model tied or lost to a simple guess. Try different inputs before estimating."
            ),
        )
    if fit.beats_baseline:
        step(
            "Try a new case",
            body="Change one input below to see how the estimate responds.",
        )
    else:
        st.warning("The model did not beat the baseline on unseen rows.")
        step(
            "Try other inputs or collect more data",
            body="Change the inputs above to run a fresh test.",
        )
    benchmark(
        fit.model_loss, fit.base_loss, unit, fit.binary, fit.n_train, len(fit.test)
    )
    if expert():
        st.caption(
            f"{len(df)-fit.labeled:,} missing outcomes excluded · {int(fit.test['Outside training range'].sum()):,} test rows outside the learned range."
        )
        if excluded:
            with st.expander("Excluded inputs", expanded=True):
                for col, reason in excluded.items():
                    st.caption(f"{ds.label(col)} · {reason}")
    if fit.labeled > fit.n_train + len(fit.test):
        st.caption("We sampled up to 100,000 rows to limit memory use.")
    if len(fit.test) < 30:
        st.warning(
            "Fewer than 30 test rows. The score may change on a different sample."
        )
    if not guided():
        with calculation_details("prediction_math", expert()):
            st.write(
                "The model combines 64 decision trees. We measure error on rows held out from training. The baseline always predicts the training positive rate for a binary outcome or the training median for other numbers. The model must have strictly lower error."
            )
            st.write(
                "We exclude known IDs, direct copies and common transformations. Check the remaining inputs for information recorded after the outcome. Individual input limits come from training rows only. Test rows outside those limits are still counted in the score."
            )
        with st.expander("Test rows and exports"):
            if fit.binary:
                st.caption("Probabilities are given on a scale from 0 to 1.")
            results(
                fit.test,
                "test results",
                "test_results",
                {k: unit for k in ("Observed", "Prediction", "Baseline")},
            )
    if not fit.beats_baseline:
        return
    st.markdown("### New case")
    row = {}
    cols = st.columns(2)
    for i, col in enumerate(features):
        ui = cols[i % 2]
        key = "sim" + repr(token) + col
        if col in fit.numeric:
            lo, mid, hi = fit.inputs[col]
            integral = col in fit.whole
            decimals = min(
                10, max(2, max(len(str(x).split(".")[-1]) for x in (lo, mid, hi)))
            )
            row[col] = ui.number_input(
                ds.axis(col),
                min_value=lo,
                max_value=hi,
                value=mid,
                step=1 if integral else 10.0 ** (-decimals),
                format="%d" if integral else f"%.{decimals}f",
                key=key,
                help="Training range. Values outside it cannot be estimated.",
            )
            ui.caption(
                ("Whole number" if integral else "Decimal")
                + " · "
                + fmt(lo, digits=10)
                + " to "
                + fmt(hi, ds.units[col], 10)
            )
        else:
            row[col] = ui.selectbox(ds.label(col), fit.inputs[col], key=key)
    pred = fit.predict(pd.DataFrame([row]))[0]
    title = (
        ("Probability of " + ds.label(target) + " = 1")
        if fit.binary
        else "Estimated " + ds.label(target).lower()
    )
    st.html(
        f'<div class="dm"><div class="summary forecastHero"><div class="badge">{escape(title)}</div><div class="result">{escape(value(pred))}</div><div class="sm">Based on training examples. A new combination may behave differently.</div></div></div>'
    )
    with st.expander("Predict multiple rows"):
        batch_ui(ds, fit)


def run():
    ds = active()
    unavailable(ds, "Predict")
    df, selection = filtered(ds)
    if selection and not st.checkbox("Use only groups selected in Analyze", True):
        df, selection = ds.df, None
    ready = readiness(ds, df, selection)
    if not ready.available("Predict"):
        heading(
            "03  /  Predict", "Check the current selection", ready.reasons["Predict"]
        )
        if len(df) < 50:
            step(
                "Collect more data before deciding",
                body="Clear the filter to use the complete file.",
            )
        else:
            step(
                "Change filters",
                "explorer.py",
                "Include more groups or choose a different measure.",
            )
        return
    slot = st.empty()
    candidates = [c for c in ds.targets if c in ready.cases or c in ready.forecasts]
    matched = st.session_state.get("_forecast_link")
    forecast = (
        matched[1]
        if matched
        and matched[0] == ds.tag
        and matched[-1] == selection
        and matched[1] in ready.forecasts
        else None
    )
    preferred = st.session_state.get("_preferred")
    priority = (
        preferred[1]
        if preferred and preferred[0] == ds.tag and preferred[-1] == selection
        else None
    )
    previous = st.session_state.get("_filter")
    measure = previous[-1] if previous and previous[0] == ds.tag else None
    first = next(
        (c for c in [forecast, priority, measure] if c in candidates), candidates[0]
    )
    context = ds.tag + repr((selection, first, bool(forecast)))
    controls = st.expander("Edit prediction") if st.session_state.get("_demo") else st
    a, b = controls.columns(2)
    target = a.selectbox(
        "Outcome to predict",
        candidates,
        index=candidates.index(first),
        format_func=ds.axis,
        key="target" + context,
    )
    modes = (["New case"] if target in ready.cases else []) + (
        ["Next days"] if target in ready.forecasts else []
    )
    index = (
        modes.index("Next days")
        if "Next days" in modes and (target == forecast or target == "sales_mad")
        else 0
    )
    mode = b.radio(
        "Prediction type",
        modes,
        index=index,
        horizontal=True,
        key="mode" + context + target,
    )
    if mode == "Next days":
        time_page(ds, df, target, slot, ready.forecasts[target])
    else:
        case_page(ds, df, target, slot, context + target)


try:
    run()
except (ValueError, OverflowError, TypeError, IndexError) as exc:
    st.error(
        str(exc)
        if isinstance(exc, ValueError)
        else "Check that all selected fields have valid values, then try again."
    )
