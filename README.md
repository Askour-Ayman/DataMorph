# DataMorph

**Your data changes. Your workspace adapts.**

DataMorph is a Python and Streamlit app that helps you explore a CSV, compare groups on equal terms, and check whether a prediction beats a simple guess.

[**Open the live demo**](https://datamorph-ceebn6k4idsffu8t43uzgy.streamlit.app/) · [Run locally](#run-locally) · [Use your own CSV](#use-your-own-csv)

Select **See adaptation in action** to explore three synthetic datasets without uploading a file.

## Would you choose email or SMS?

In the [synthetic campus dataset](examples/campus.csv), **78%** of students who received email attended a workshop, compared with **55%** who received SMS. Look at new and returning students separately, though, and SMS leads in both groups.

| Attendance | Email | SMS |
| --- | ---: | ---: |
| All 2,000 students | **78%** | 55% |
| New students | 30% | **45%** |
| Returning students | 90% | **95%** |
| Same mix of new and returning students | 60% | **70%** |

Why does the ranking flip? Returning students attended more often. They made up 80% of the email group and only 20% of the SMS group. DataMorph spots the reversal and shows what happens when both groups have the same 50/50 mix.

This is **Simpson’s paradox**. The comparison gives you a reason to investigate. It cannot tell you whether changing the reminder would cause attendance to rise.

## Try the adaptive demo

Switch examples at the top of the workspace. Open **Why this view?** to see what triggered each change.

| Choose | What to try |
| --- | --- |
| [Campus attendance](examples/campus.csv) | Compare the original attendance rates with the rates for the same audience mix. |
| [Daily sales](examples/sales.csv) | See how 120 consecutive days unlock a forecast. Check whether the model beats repeating last week. |
| [Course completion](examples/courses.csv) | Move **Share of Advanced** from 50% to 20%. Video overtakes Handout as the share falls below 42.86%. |

To make a guess before seeing the campus result, select **Try the example** on Home after choosing which reminder you think will lead. Confirm the columns, then follow **See why it flipped** on Analyze.

## Run locally

Use **Python 3.12**. Download and extract the repository, or clone it with Git.

```sh
git clone https://github.com/Askour-Ayman/DataMorph.git
cd DataMorph
```

Run the commands for your system from the folder containing `app.py` and `requirements.txt`.

**Windows** — Double-click [Start.cmd](Start.cmd) with the Python launcher installed, or run these commands in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe local.py
```

**macOS or Linux**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python local.py
```

The local launcher opens a browser and prints the address in the terminal. Press Ctrl+C in the terminal to stop it.

## Use your own CSV

The live app processes uploaded files on the hosting server. For the public demo, use synthetic data or a file you have permission to share.

1. **Upload** a UTF-8 file with a header row and up to 100 columns. Use commas, semicolons, or tabs. The local launcher accepts up to 100 MiB. The standard Streamlit configuration accepts 20 MiB.
2. **Check the columns.** Review names, units, and missing values. Identical rows stay by default because distinct observations can look alike.
3. **Choose your goal.** Understand shows charts, Compare checks two groups, and Predict tests a model or a forecast. If a goal is unavailable, DataMorph explains which data it needs.

### How the experience adapts

- **To your data.** With fewer than 50 rows, Analyze puts a sample-size warning first. A complete daily series can still support a seven-day forecast with 35 days.
- **To your goal.** The next step changes with the result. A ranking reversal leads to Compare. A weak prediction prompts you to review the inputs.
- **To your preferences.** Chart feedback can change the order of charts in your session. Choose **Guided (Simple)** for the verdict and main chart or **Full Analysis** for the calculations and simulations. You control the switch.

<details>
<summary><strong>How comparisons and predictions work</strong></summary>

### Compare

Select two groups and a numeric measure. To adjust the comparison, choose a column with 2 to 12 categories represented in both groups. DataMorph gives each category the same weight in both groups, using its share of the combined sample. Check group sizes and missing values before drawing conclusions.

### Predict a new case

Use at least 50 rows with known outcomes and choose only inputs available before the outcome. DataMorph tests a random forest on held-out rows. For a numeric outcome, the reference guess is the training median. For a binary outcome, it is the share of positive cases in training.

If the model ties or loses, DataMorph shows the test results and hides new estimates. Be especially careful with repeated observations of the same person and with time-ordered data.

### Forecast daily values

Choose a horizon of 7, 14, or 28 days. Provide at least 28 earlier days plus the chosen horizon, with no missing days. DataMorph tests on the most recent days and uses the weekly pattern if the model fails to improve on it.

</details>

<details>
<summary><strong>Deployment and tests</strong></summary>

### Streamlit Community Cloud

Use [app.py](app.py) as the entry point. Keep [requirements.txt](requirements.txt) and [.streamlit/config.toml](.streamlit/config.toml) in the project and leave `DATAMORPH_LOCAL` unset.

### Tests

From the project folder, activate the environment created above. Run `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash or Zsh.

```sh
python -m pip check
python -m unittest discover -s tests -v
```

The optional browser checks exercise the app at widths of 1,366, 390, and 320 pixels.

```sh
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
python tests/browser_adaptation.py
```

</details>

## Built with

Python, Streamlit, pandas, NumPy, Plotly, SciPy, and scikit-learn.

## Copyright

Copyright © 2026 DataMorph Contributors.
All rights reserved.

Commercial use of new contributions requires prior
written permission from the respective copyright holders.
