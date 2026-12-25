"""Local predictors evaluated on held-out rows."""

from dataclasses import dataclass
import numpy as np
import pandas as pd
from schema import leakage, identifier, dates_of
from formatters import fmt
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

SEED = 2026
MAX_TRAIN_ROWS = 100_000


def group_prediction(c, weights, size):
    """Predict a binary outcome for a group with known size."""
    if (
        not c.rate
        or not isinstance(size, (int, np.integer))
        or not 1 <= size <= 1000000
    ):
        raise ValueError("Use a binary outcome and a positive group size.")
    c.simulate(weights)  # validation des proportions
    targets = np.asarray(weights) * size
    ns = np.floor(targets).astype(int)
    ns[np.argsort(-(targets - ns))[: size - ns.sum()]] += 1
    rng = np.random.default_rng(SEED)
    results = []
    for i in range(2):
        samples = np.zeros(12000, dtype=int)
        average = 0.0
        for k, count in enumerate(ns):
            if count == 0:
                continue
            n = c.counts[k][i]
            yes = round(n * c.means[k][i])
            a, b = yes + 1, n - yes + 1
            average += count * a / (a + b)
            samples += rng.binomial(count, rng.beta(a, b, len(samples)))
        lo, hi = np.quantile(samples, [0.05, 0.95], method="nearest")
        results.append((average, int(lo), int(hi)))
    return results, ns


def daily_totals(frame, date, target, agg):
    """Missing days are not assumed to have zero activity."""
    day = dates_of(frame[date]).dt.normalize()
    if day.isna().any() or frame[target].isna().any():
        raise ValueError(
            "Fill in missing dates and measures. Use YYYY-MM-DD for dates."
        )
    ts = frame[target].astype(float).groupby(day).agg(agg).sort_index()
    if len(ts) < 35:
        raise ValueError("Provide at least 35 consecutive days of data.")
    if not ts.index.to_series().diff().dropna().eq(pd.Timedelta(days=1)).all():
        raise ValueError("Fill in the missing days before forecasting.")
    if not np.isfinite(ts).all() or ts.abs().max() > 1e50:
        raise ValueError("Rescale the measure to a smaller unit before forecasting.")
    return ts


def ahead(y, horizon, rate):
    """Trend with weekly effects and a 7-day repeating reference."""
    idx = np.arange(len(y) + horizon)
    x = np.column_stack([idx, np.eye(7)[idx % 7, 1:]])
    pred = LinearRegression().fit(x[: len(y)], y).predict(x[len(y) :])
    if rate:
        pred = np.clip(pred, 0, 1)
    return pred, np.resize(y[-7:], horizon)


def forecast(series, horizon, rate=False):
    """Backtest on the last period before refitting on all known dates."""
    if horizon not in (7, 14, 28) or len(series) < horizon + 28:
        raise ValueError(
            "Keep 28 training days in addition to the chosen forecast horizon."
        )
    y = series.to_numpy(float)
    pred, naive = ahead(y[:-horizon], horizon, rate)
    test = pd.DataFrame(
        {"Observed": y[-horizon:], "Model": pred, "Baseline": naive},
        index=series.index[-horizon:],
    )
    err = (test[["Model", "Baseline"]].sub(test.Observed, axis=0)).abs().mean()
    next_pred, next_naive = ahead(y, horizon, rate)
    dates = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=horizon)
    future = pd.DataFrame({"Model": next_pred, "Baseline": next_naive}, index=dates)
    return test, err, future


def numeric(col):
    return pd.api.types.is_numeric_dtype(col) and not pd.api.types.is_bool_dtype(col)


def transform_inputs(df, features, numbers):
    missing = set(features) - set(df.columns)
    if missing:
        raise ValueError(
            "Missing columns. Add these original headers to the CSV — "
            + ", ".join(sorted(missing))
        )
    x = df[features].copy()
    for col in features:
        if col in numbers:
            valid = pd.to_numeric(x[col], errors="coerce").astype(float)
            if (x[col].notna() & valid.isna()).any() or (valid.abs() > 1e30).any():
                raise ValueError(f"Enter a valid number for {col}.")
            x[col] = valid
        else:
            x[col] = x[col].astype("string").str.strip().fillna("∅").astype(str)
    return x


@dataclass
class Fit:
    estimator: object
    columns: list
    numeric: list
    inputs: dict
    binary: bool
    test: pd.DataFrame
    n_train: int
    labeled: int
    model_loss: float
    base_loss: float
    target: str
    chronological: bool
    whole: set
    reference: float

    @property
    def beats_baseline(self):
        return bool(np.isfinite(self.model_loss) and self.model_loss < self.base_loss)

    def violations(self, rows):
        missing = set(self.columns) - set(rows)
        if missing:
            raise ValueError(
                "Add the original column headers — " + ", ".join(sorted(missing))
            )
        reasons = pd.Series("", index=rows.index, dtype=object)
        for col in self.columns:
            if col in self.numeric:
                lo, _, hi = self.inputs[col]
                series = pd.to_numeric(rows[col], errors="coerce")
                valid = series.between(lo, hi).fillna(False)
                if col in self.whole:
                    valid &= series.mod(1).eq(0).fillna(False)
                message = (
                    f"{col} needs "
                    + ("a whole number" if col in self.whole else "a number")
                    + f" from {fmt(lo,digits=10)} to {fmt(hi,digits=10)}"
                )
            else:
                series = rows[col].astype("string").str.strip()
                valid = series.isin(self.inputs[col]) & series.ne("∅").fillna(False)
                message = f"Use a known non-empty category for {col}"
            reasons.loc[(~valid) & reasons.eq("")] = message
        return reasons

    def _estimate(self, rows):
        x = transform_inputs(rows, self.columns, self.numeric)
        return (
            self.estimator.predict_proba(x)[:, 1]
            if self.binary
            else self.estimator.predict(x)
        )

    def predict(self, rows):
        if not self.beats_baseline:
            raise ValueError(
                "Try different inputs. The model did not beat the baseline."
            )
        reasons = self.violations(rows)
        if reasons.ne("").any():
            raise ValueError(reasons[reasons.ne("")].iloc[0])
        return self._estimate(rows)

    def batch(self, rows):
        if not self.beats_baseline:
            raise ValueError(
                "No model estimates available. The baseline performed at least as well."
            )
        notes = self.violations(rows)
        ok = notes.eq("")
        result = pd.Series(np.nan, index=rows.index)
        if ok.any():
            result.loc[ok] = self.predict(rows.loc[ok])
        return pd.DataFrame(
            {
                "Source row": rows.index + 1,
                "Probability of 1" if self.binary else "Estimate": result,
                "Check": notes.mask(ok, "Valid"),
            }
        )


def train(data, target, features, date=None):
    if (
        not features
        or len(features) > 12
        or target in features
        or (date and date in features)
        or len(set(features)) != len(features)
        or set(features) - set(data)
        or target not in data
    ):
        raise ValueError(
            "Choose 1–12 different inputs. Exclude the outcome and the date used to split the data."
        )
    if any(identifier(c) or c.startswith("dm_") for c in [target] + features):
        raise ValueError("Remove identifiers and audit flags before training.")
    df = data.loc[data[target].notna(), features + [target] + ([date] if date else [])]
    labeled = len(df)
    if labeled < 50:
        raise ValueError("Add at least 50 rows with a known outcome.")
    if not pd.api.types.is_numeric_dtype(df[target]):
        raise ValueError("Choose a numeric outcome. Use 1 and 0 for yes and no.")
    if df[target].nunique() < 2 or df[target].astype(float).abs().max() > 1e30:
        raise ValueError(
            "Choose an outcome with at least two different values. Rescale extremely large values."
        )
    binary = bool(df[target].isin([0, 1]).all())
    if date:
        days = dates_of(df[date]).dt.normalize()
        if days.isna().any() or days.nunique() < 5:
            raise ValueError(
                "Use at least five distinct, valid dates or switch to a random split."
            )
        ordered = days.drop_duplicates().sort_values()
        split = ordered.iloc[int(0.8 * len(ordered))]
        learn, holdout = df[days < split], df[days >= split]
        if len(learn) < 30 or len(holdout) < 10:
            raise ValueError(
                "Collect more rows before and after the split or choose a random split."
            )
        if len(learn) > 80000:
            learn = learn.sample(80000, random_state=SEED)
        if len(holdout) > 20000:
            holdout = holdout.sample(20000, random_state=SEED)
    else:
        if labeled > MAX_TRAIN_ROWS:
            df = df.sample(MAX_TRAIN_ROWS, random_state=SEED)
        if binary and df[target].value_counts().min() < 10:
            raise ValueError("Add at least ten examples of each outcome.")
        learn, holdout = train_test_split(
            df,
            test_size=0.2,
            random_state=SEED,
            stratify=df[target] if binary else None,
        )
    y = learn[target].astype(float)
    truth = holdout[target].to_numpy(float)
    if y.nunique() < 2 or (
        binary and (y.value_counts().min() < 5 or len(set(truth)) < 2)
    ):
        raise ValueError(
            "Use a different split. Both sets need enough examples of each outcome."
        )
    numbers = [col for col in features if numeric(learn[col])]
    categories = [col for col in features if col not in numbers]
    x = transform_inputs(learn, features, numbers)
    inputs = {}
    for col in features:
        reason = leakage(learn[target], learn[col])
        if reason:
            raise ValueError(f"Remove {col}. {reason}.")
        if learn[col].nunique() < 2:
            raise ValueError(f"Remove {col}. It has only one training value.")
        if (x[col].astype(str) == learn[target].astype(str)).all() or (
            col in numbers and np.array_equal(x[col].values, y.values)
        ):
            raise ValueError(f"Remove {col}. It copies the outcome.")
        if col in numbers:
            inputs[col] = tuple(
                float(n) for n in (x[col].min(), x[col].median(), x[col].max())
            )
        else:
            if x[col].nunique() > 60:
                raise ValueError(
                    f"Reduce {col} to 60 categories or fewer, or remove it."
                )
            inputs[col] = x[col][x[col] != "∅"].value_counts().index.tolist()
    encode = ColumnTransformer(
        [
            ("num", SimpleImputer(strategy="median"), numbers),
            ("cat", OneHotEncoder(handle_unknown="ignore"), categories),
        ]
    )
    family = RandomForestClassifier if binary else RandomForestRegressor
    pipe = make_pipeline(
        encode,
        family(
            n_estimators=64,
            max_depth=10,
            min_samples_leaf=5,
            n_jobs=2,
            random_state=SEED,
        ),
    )
    pipe.fit(x, y)
    whole = {c for c in numbers if x[c].dropna().mod(1).eq(0).all()}
    for col in whole:
        lo, mid, hi = inputs[col]
        if max(abs(lo), abs(hi)) > 2**53 - 1:
            raise ValueError(
                f"Rescale {col} to keep whole numbers below 9,007,199,254,740,992."
            )
        inputs[col] = (int(lo), int(round(mid)), int(hi))
    fit = Fit(
        pipe,
        features,
        numbers,
        inputs,
        binary,
        None,
        len(y),
        labeled,
        0.0,
        0.0,
        target,
        bool(date),
        whole,
        float(y.mean() if binary else y.median()),
    )
    # Evaluate every held-out row, even if it lies outside the training range.
    pred = fit._estimate(holdout)
    warnings = fit.violations(holdout).ne("").to_numpy()
    ref = float(y.mean() if binary else y.median())
    loss = np.square if binary else np.abs
    fit.model_loss = float(loss(truth - pred).mean())
    fit.base_loss = float(loss(truth - ref).mean())
    fit.test = pd.DataFrame(
        {
            "Source row": holdout.index.to_numpy() + 1,
            "Observed": truth,
            "Prediction": pred,
            "Baseline": ref,
            "Outside training range": warnings,
        }
    )
    return fit
