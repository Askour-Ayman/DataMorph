# DataMorph

**One-line pitch**

Your data changes. Your workspace adapts. DataMorph shows when a ranking flips, when to forecast and when a prediction is too weak to use.

## Inspiration

Imagine running a student workshop. Your dashboard says 78% of students who received an email attended, compared with 55% of those who received a text message. Should you switch to email?

There is a catch. Returning students were more likely to attend, and most of them received email. I wanted to build a tool that makes that kind of hidden difference visible before someone acts on a chart.

## What it does

DataMorph guides you from a raw CSV to a result you can question. It checks the columns, suggests readable labels, selects charts based on the data and puts one finding at the top of each page. You can edit the labels, units and roles before comparing groups.

In the synthetic workshop example, giving both groups the same mix of new and returning students changes the attendance rates to **60% for email and 70% for SMS**. DataMorph flags the reversal and lets you change the audience mix yourself. This comparison gives the organizer a reason to run a fair test. It cannot prove that one reminder caused higher attendance.

The prediction page checks a model on rows it has never seen. If the model ties or loses to a simple baseline, the app shows the test results and hides new case estimates.

The workspace adapts to the question as well as the file. Users choose **Understand**, **Compare** or **Predict**. A single **Next step** explains what to check next. If a column is missing or the sample is too small, DataMorph explains what would make the analysis possible. Guided (Simple) highlights the verdict and the main chart. Full Analysis shows the same results with more detail.

## Try the adaptive experience

Select **See adaptation in action**. Switch from **Campus attendance** to **Daily sales** and watch the comparison turn into a forecast. Then choose **Course completion** and drag the advanced student share from 50% to 20%. The leading format changes as the two curves cross.

**Why this view?** shows the evidence behind each decision. Every example runs on a synthetic CSV. The app recomputes results when you change the audience or filter the data. It also uses chart votes and repeated choices to suggest a more useful view for the current session. You can undo the latest filter change, dismiss a suggestion or reset preferences.

## How I built it

I used Python, Streamlit, pandas, NumPy, Plotly, SciPy and scikit-learn. Column names and observed values guide chart selection. The same rules generate short conclusions without an external language model. Feedback reorders charts during a session.

The comparison engine calculates subgroup averages and applies the same weights to both groups. A random forest estimates individual outcomes. For daily data, a trend model with weekday effects competes with repeating the previous week.

## Challenges

A column can give away the answer. For example, the logarithm of a nightly price would make a price predictor look artificially accurate. DataMorph screens for identifiers, copied values and common transformations. Some leaks require domain knowledge, so users can remove fields they would not know in advance.

Another challenge was keeping large files practical. The app aggregates charts before display, limits scatter plots to 5,000 points and caps model training and testing at 100,000 labeled rows.

## What I learned

The first question to ask about two percentages is who went into each one. A simple baseline also changes how a prediction should be presented. A score only becomes useful when someone can compare it with a simpler alternative.

## Try it

1. Pick a reminder you think will lead on equal terms and select **Try the example**.
2. Choose **Understand**, confirm the columns and select **See why it flipped**. Read the verdict, then change the audience mix.
3. Select **Test a prediction** and **Train and check**. On this synthetic example the error drops by about 20% against the baseline. Open **Test details** to check the numbers.

## What's next

Add more date and unit formats, test model performance across several time windows, and let users save their own domain rules for repeated imports.

**Built with** Python, Streamlit, pandas, NumPy, Plotly, SciPy and scikit-learn.
