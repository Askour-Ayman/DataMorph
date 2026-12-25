import streamlit as st
from guidance import panel, readiness, PATHS
from experience import column_preview, remember_goal, suggested_goal, method
from schema import dates_of, alerts
from formatters import fmt
from reports import inspection
from common import active, heading, metrics, cautions, preview, expert, data_table
from listings import is_rental, rental_checks

ds = active(False)
df = ds.df
missing = int(df.isna().sum().sum())


def counted(number, label):
    return f"{number:,} {label}{'' if number == 1 else 's'}"


heading(
    "01  /  Check your data",
    "Review columns",
    f"Review {counted(len(df), 'row')} with "
    f"{counted(len(ds.measures), 'numeric measure')}, "
    f"{counted(len(ds.groups), 'possible group')} and "
    f"{counted(len(ds.dates), 'date column')}.",
)
ready = readiness(ds)
options = [g for g in PATHS if ready.available(g)]
default = st.session_state.get("_goal", "Understand")
if default not in options:
    default = "Understand"
suggestion = suggested_goal(options)
if suggestion and suggestion != default and not ds.confirmed:
    if st.button(
        f"Use {suggestion} again",
        help="You chose this goal on your last two confirmations.",
    ):
        st.session_state["intent" + ds.tag] = suggestion
goal = st.radio(
    "What do you want to do?",
    options,
    index=options.index(default),
    horizontal=True,
    key="intent" + ds.tag,
)
st.session_state._goal = goal
for page, why in ready.reasons.items():
    st.caption(f"{page} unavailable · {why}")
column_preview(ds, ready, goal)
with st.container(key="column_checks", gap="small"):
    metrics(
        [
            ("Empty cells", fmt(missing)),
            ("Identical rows", fmt(ds.log["duplicates"])),
            ("Blank rows removed", fmt(ds.log["empty"])),
        ]
    )
    removed = ds.log["dropped"]
    st.caption(
        "Identical rows can be valid observations. We keep them by default. "
        "Remove them only if the same event was recorded twice."
        + (
            f" You chose to remove {counted(removed, 'repeated row')}."
            if removed
            else ""
        )
    )
issues = alerts(df, list(df))
for d in ds.dates:
    errors = int((df[d].notna() & dates_of(df[d]).isna()).sum())
    if errors:
        issues.append(
            f"{ds.label(d)} has {errors:,} unrecognized dates. Use YYYY-MM-DD. Only time charts skip these rows."
        )
cautions(issues)
if is_rental(df):
    flags = rental_checks(df)
    if "unusual_price" in flags:
        st.caption(
            f"{flags.unusual_price.sum():,} unusual prices kept for review. Publication dates are used to count new listings."
        )
    with st.expander("Listing checks"):
        st.dataframe(
            flags.sum().rename_axis("Check").reset_index(name="Rows"), hide_index=True
        )
if not ds.measures:
    st.info(
        "No varying numeric measure found. You can still explore category counts. Add a numeric outcome for prediction."
    )
data_table(
    inspection(ds),
    hide_index=True,
    width="stretch",
    height=min(300, 39 + 35 * len(df.columns)),
)
with st.expander("Edit names, units and column roles", expanded=expert()):
    col = st.selectbox("Source column", list(df), key="review_" + ds.key)
    with st.form("edit" + ds.tag + col):
        a, b, c = st.columns([2, 1, 1])
        name = a.text_input("Display name", ds.label(col), max_chars=64)
        unit = b.text_input(
            "Unit",
            ds.units[col],
            max_chars=12,
            help="Display only. Percent means the file already uses the 0–100 scale. No conversion is applied.",
        )
        options = ds.allowed(col)
        role = c.selectbox(
            "Column role",
            options,
            index=options.index(ds.roles[col]),
            help="Ignore an identifier or use a short numeric code as a category.",
        )
        if st.form_submit_button("Apply changes"):
            try:
                ds.update(col, name, unit, role)
            except ValueError as exc:
                st.error(str(exc))
            else:
                for k in (
                    "_fit",
                    "_filter",
                    "_comparison",
                    "_derived",
                    "_pack",
                    "_plots",
                    "_ready",
                ):
                    st.session_state.pop(k, None)
                st.rerun()
with method("review_math"):
    st.write(
        f"Trimmed {ds.log['spaces']:,} text values and removed {ds.log['dropped']:,} duplicate rows. Unknown values are left blank. Bounds are the smallest and largest recorded values. Integers have no fractional part."
    )
    st.write(
        "Names and units affect display and reports. Downloaded source tables keep original headers unless you select display names. Dates such as 03/04/2025 mean 3 April. Use ISO dates to remove ambiguity."
    )
with st.expander("Preview the first 100 rows"):
    preview(ds, df)
with panel():
    label = {
        "Understand": "Confirm columns and analyze",
        "Compare": "Confirm columns and compare",
        "Predict": "Confirm columns and predict",
    }[goal]
    if st.button(label, type="primary", icon=":material/check:"):
        ds.confirmed = True
        if not st.session_state.get("_demo"):
            remember_goal(goal)
        if goal == "Predict" and ready.forecasts:
            forecast_target = next(iter(ready.forecasts))
        else:
            forecast_target = None
        if goal in ("Compare", "Predict"):
            for name in (
                "_filter",
                "_compare_link",
                "_forecast_link",
                "_preferred",
                "_last_settings",
            ):
                st.session_state.pop(name, None)
        if forecast_target:
            st.session_state._forecast_link = (ds.tag, forecast_target, None)
        st.switch_page(PATHS[goal])
