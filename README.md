# DataMorph

DataMorph is a Streamlit app for exploring CSV data, comparing groups on equal terms, and testing predictions against a simple baseline. Its bundled examples are synthetic; it does not require an API key.

**Live demo:**(https://datamorph-ceebn6k4idsffu8t43uzgy.streamlit.app/)

## Try it in 30 seconds

1. Open the live demo when its URL is available.
2. On **Home**, select **See adaptation in action**.
3. Switch between Campus attendance, Daily sales, and Course completion to see the workspace adapt to each example.

## Install and run

### Streamlit Community Cloud

1. Push this project folder to a GitHub repository.
2. In Streamlit Community Cloud, create an app from that repository and select `app.py` as the entry point.
3. Deploy. The project includes `requirements.txt` and `.streamlit/config.toml`.

### Local setup (Python 3.12)

Create a virtual environment, install the pinned dependencies, and start Streamlit from the project root.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

On Windows, use the Python launcher and activate the environment's executable directly:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Show adaptation in a minute

On Home, click **See adaptation in action**. Switch between the three synthetic datasets at the top. The demo has a separate adaptation history, so labels from your previous CSV stay out of the demo log. The demo uses the same Python calculations as the rest of the app. It skips manual confirmation for these bundled examples only.

| Example | What to show |
| --- | --- |
| Campus attendance | Email leads 78% to 55%. Use the same audience mix and SMS leads 70% to 60%. Compare places the verdict beside the chart. |
| Daily sales | 120 consecutive days allow a forecast. A seven-day test determines whether to use the model or repeat last week. |
| Course completion | Drag **Share of Advanced** from 50% to 20%. The lines cross at about 42.86%. At 20% Video reaches 74% and Handout reaches 58%. These are simulated averages. |

Open **Why this view?** to see the reason for the current layout and a short history. **End demo** returns to Home. If you had a dataset open, **Return to your current data** brings it back. View controls are in the sidebar during the demo.

## See the reversal in a minute

1. On **Home**, make an optional call about which reminder will lead after adjustment. Select **Try the example**. This fictional workshop has 2,000 observations.
2. On **Columns**, choose **Understand** and confirm. To jump directly to a comparison or a prediction, choose **Compare** or **Predict** before confirming.
3. On **Analyze**, email has 78% attendance and SMS has 55%. The challenge asks **Will this still be true on equal terms?** Choose **See why it flipped**.
4. On **Compare**, the verdict shows both channels with the same mix of new and returning students. Email now has 60% attendance and SMS has 70%. This reversal illustrates Simpson’s paradox. It does not establish cause.
5. Choose **Test a prediction** and **Train and check**. On this synthetic example the model reduces test error by about 20% relative to always guessing the training attendance rate. Open **Test details** to see the actual scores. Try a new case or use examples/new_cases.csv.

**More examples** includes daily sales in MAD and course completion. Sales supports forecasting. The course example lets you explore how the result changes with the share of beginners. All example data is synthetic.

## How the workspace adapts

- **Live adaptation.** The banner shows which observation triggered the recommendation. Analysis uses violet, comparison uses teal, forecasting uses blue and a small-sample review uses amber. Each also has a text label. History keeps up to 20 events with UTC times in session memory. It can include field names and category labels. Clear it from **Personalization** in the sidebar. The current view then starts a fresh history.
- **Filters.** Under Analyze, choose a measure, grouping or category selection. **Restore previous filters** undoes the latest change to those three controls. With fewer than 50 rows, review comes first. The availability of comparisons, new cases and time forecasts is recalculated for the selection.
- **Preferences.** A repeated goal can be suggested on a compatible file after two confirmations. Useful and Less useful votes can change chart order. Choosing a specific chart twice in Expert gives it priority when it is available. Explicit votes take precedence. Preferences last for the current Streamlit session and can be reset from the sidebar.
- **Optional hints.** Opening calculation details twice can trigger an Expert suggestion. Visiting Analyze, Compare and Predict without opening calculations can trigger a Guided suggestion. Accept or dismiss the suggestion. DataMorph never switches your view mode automatically. These are simple rules, with no background account tracking.

- **Goal.** Understand opens Analyze. Compare opens the groups with a usable shared measure. Predict opens an available outcome. The column review comes first in every route. Disabled pages have explanations in the review and in navigation hints.
- **Next step.** Each page recommends one action. Analyze prioritizes a small-sample caution under 50 rows, then a reversal, an eligible forecast and other checks. A 35-day forecast can still be available in Predict even when there are too few rows for a new-case model. A losing model prompts a change of inputs or more data.
- **Equal terms.** Analyze checks the two groups with the highest raw means among the current selection. If more than two groups exist, the result applies to that pair only. This is a separate comparison of means even when the chart shows medians or totals. The link carries the same measure, pair, filters and first eligible adjustment into Compare. A single group cannot trigger a ranking alert. The verdict distinguishes reversal, unchanged order, ties, broken ties and raw-only results.
- **View mode.** Full Analysis is the default. Choose Standard or Expert under Details to control how many checks appear. Guided (Simple) focuses on the verdict and the main chart. Switch back to Full Analysis for calculations, simulations and detailed scores. The same data and calculations drive both views. Your optional guess appears with the matching example verdict and resets when you load another dataset.

## Upload a CSV

- Save a UTF-8 file with one header row and up to 100 distinct column names. Use commas with decimal points, semicolons with decimal commas, or tabs. Use a consistent delimiter. Quote fields containing delimiters. Split large files before uploading.
- The app trims outer whitespace, removes blank rows and optionally removes exact duplicates. It treats empty fields, N/A, NaN, nan, NULL, null and numeric infinities as missing. Missing outcomes are never invented. Unusual values are flagged for review and kept. Check the source before accepting a suspicious value.
- Prefer YYYY-MM-DD for dates. Mixed date formats are supported. Dates like 03/04/2025 mean 3 April. Times with a time zone are converted to UTC. Unknown dates are excluded from time charts. A forecast needs complete dates and one or more measurements on every day.
- Change a label or unit on **Columns**. Units are display labels, without conversion. Use % only when a measure is already on a 0–100 scale. A binary mean is displayed as the percentage of ones. Header changes keep source keys intact. Batch prediction expects the original source keys shown above the second uploader.
- The dashboard can show a distribution, group comparison, spread, relationship, trend, category counts or missing values. A file with only IDs or constants gets a preview and guidance. A count chart requires no numeric outcome. Top categories can truncate long lists. Scatter plots use up to 5,000 complete rows, sampled with a fixed seed.
- The optional listing checks apply to a recognizable set of listing columns. The dashboard still uses the common code. Publication dates count listings. They do not form a price history. The exported copy includes additional dm_ check flags for those files.

## Interpret the results

**Analyze** uses the current filter. Feedback adjusts chart order in the current session. **Compare** follows the selected groups from Analyze and states the number of rows retained. Starting a new comparison from Columns uses the full file. **Predict** offers the option to reuse Analyze filters.

**Compare** requires two groups and a separate numeric measure. Adjustment also requires 2 to 12 complete subgroups, each containing both groups. If that fails, raw results stay visible with a correction hint. The adjusted comparison applies the combined sample shares to both groups. The default explores splits with rank reversals first. The sidebar can change this split or add a second matching column. The approximate 95% interval assumes independent rows and fixed weights. It does not adjust for exploring multiple splits.

Warnings flag samples below 50 rows, groups below 10 rows, comparisons with subgroup cells below 30, group sizes differing by at least 4 to 1, or at least 20% incomplete rows among the checked columns. These are prompts to investigate. A ranking reversal is evaluated on unrounded values.

**Predict** suggests a numeric outcome from the checked fields. The model uses 1 to 12 inputs. It needs at least 50 labeled rows, and a random binary split needs at least 10 examples of each outcome. Keep only fields known before the outcome. Screening excludes named identifiers, known check flags, copies, common mathematical transforms and highly varied text. This cannot identify every leak. Review the input choices, especially when records concern the same person or a future event.

The model uses 64 trees and holds back approximately 20% for testing. It samples at most 100,000 labeled rows for fitting and evaluation. The baseline is the training median for a numeric value or the training positive rate for a binary outcome. Lower mean absolute error or lower mean squared probability error wins. A tie goes to the baseline. Invalid new cases are blocked. Invalid batch rows keep an explanation and a blank estimate. The observed training minimum, maximum and integer status are conservative limits, not physical laws. A real value outside that range needs more representative training examples.

For **Next days**, use a genuine measurement date. The 7, 14 and 28 day forecasts require the horizon plus at least 28 earlier days. If a weekday trend fails to improve on repeating the previous week, the forecast uses the weekly baseline. Future performance can differ.

## Exports and hosting

| Setting | Local launcher | Hosted entry point |
| --- | --- | --- |
| Start | python local.py | python -m streamlit run app.py |
| Address | 127.0.0.1 | Supplied by the host |
| Maximum file | 100 MiB | 20 MiB |
| Archived copies | In the local exports folder | Disabled |

In **Analyze → Exports**, choose **Prepare downloads**, then download the selected data and the English HTML report. Prepared files are scoped to the session. Exports keep numeric fields usable by other software. Text beginning with a spreadsheet formula marker receives an apostrophe. The report contains the current selection and full-file checks.

The local launcher is for a single trusted user. On explicit download it keeps a dated copy under exports beside app.py. Use **Exports** in the sidebar to download it again, including after a restart. Delete local copies from that folder when finished. The uploaded data and model are not restored after a reload. The host must have write permission for local history.

For a Streamlit host, deploy from the folder containing app.py, requirements.txt and .streamlit/config.toml. Choose **app.py** and leave DATAMORPH_LOCAL unset. The default config does not force loopback. Where the host requires an explicit network binding and injects PORT, use the following Linux command.

```sh
python -m streamlit run app.py --server.address=0.0.0.0 --server.port="$PORT"
```

The app does not write exports to shared disk in this mode. Processing occurs on the host, which receives the uploaded file. Use synthetic or approved data for a public demo. The app does not provide its own authentication. A server needs more memory than the CSV file size, especially for text-heavy data or simultaneous users. A new browser session starts a new workspace.

## Tests

Run from the project root with the virtual environment's Python.

```sh
python -m pip check
python -m unittest discover -s tests -v
```

The tests cover all five pages, goal routing, disabled destinations, the verdict states, mode changes, the 35-day and 50-row thresholds, invalid files, single columns, text-only input, accents, semicolons, mixed dates, model guardrails, ties, reversal, filtering, display formats, selected palette contrast and export isolation. The limit test allocates 20 MiB and 100 MiB files in memory. Allow extra RAM for parsing.

An optional browser test starts a temporary loopback server with shared downloads disabled, visits each page at 1,366, 390 and 320 CSS pixels, downloads both analysis files and checks a second session.

```sh
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
python tests/browser_adaptation.py
```

The second browser check switches among the three live examples, crosses the simulated threshold, filters the campus dataset and restores the previous selection at each width.

## Project layout

- app.py, home.py and review.py manage navigation, import and review.
- schema.py, engine.py, cleaning.py and listings.py handle column inference, reading, normalization and optional checks.
- experience.py handles live explanations, preferences, history and undo. journey.py opens a synthetic demo and restores the active dataset.
- adaptive.py contains eligibility checks and verdict rules. guidance.py connects them to the active session.
- explorer.py coordinates the analysis. dashboard.py manages controls. visuals.py builds charts.
- lab.py, compare.py and reliability.py handle the group comparison.
- prediction.py, predict_ui.py and predict_ui_helpers.py handle training, new cases and simulated groups.
- archive.py, files_page.py and reports.py handle downloads. formatters.py and common.py share display rules.
- examples contains the public synthetic CSVs. tests contains all checks. DEVPOST.md is an English submission draft.

## License

MIT. See LICENSE. Third-party packages keep their own licenses.
