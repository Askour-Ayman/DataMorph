"""Compare two groups on one common population."""

from dataclasses import dataclass
from math import isclose
import pandas as pd
from formatters import fmt as num


def winner(values, maximize=True):
    a, b = values
    if isclose(a, b, rel_tol=1e-12, abs_tol=1e-12):
        return None
    return 0 if (a > b) == maximize else 1


@dataclass
class Comparison:
    dimension: str
    names: tuple
    labels: list
    counts: list
    means: list
    raw: tuple
    rate: bool
    maximize: bool
    variances: tuple = ()

    @property
    def pooled(self):
        total = sum(map(sum, self.counts))
        return [(a + b) / total for a, b in self.counts]

    def simulate(self, weights):
        if (
            len(weights) != len(self.counts)
            or min(weights) < 0
            or not isclose(sum(weights), 1.0)
        ):
            raise ValueError("Use non-negative shares adding up to 100%.")
        return tuple(
            sum(w * m[i] for w, m in zip(weights, self.means)) for i in range(2)
        )

    @property
    def standard(self):
        return self.simulate(self.pooled)

    @property
    def impact(self):
        return abs((self.raw[0] - self.raw[1]) - (self.standard[0] - self.standard[1]))

    @property
    def smallest(self):
        return min(map(min, self.counts))

    def best(self, values):
        return winner(values, self.maximize)

    @property
    def status(self):
        a, b = self.best(self.raw), self.best(self.standard)
        local = [self.best(m) for m in self.means]
        if a is not None and b is not None and a != b:
            if all(i == b for i in local):
                return "Simpson’s paradox"
            return "Ranking reversed"
        if 0 in local and 1 in local:
            return "Varies by subgroup"
        if a != b:
            return "Tie changed"
        return "Same ranking"

    def value(self, x):
        return num(100 * x) + "%" if self.rate else num(x)

    def leader(self, pair):
        i = self.best(pair)
        return self.names[i] if i is not None else "Tie"

    def gap(self, pair):
        return num(abs(pair[0] - pair[1]) * (100 if self.rate else 1)) + (
            " points" if self.rate else " units"
        )

    def share(self, k, i):
        return self.counts[k][i] / sum(pair[i] for pair in self.counts)

    def threshold(self):
        # Solve for the mixture at which the two averages are equal.
        if len(self.labels) != 2:
            return None
        x, y = (a - b for a, b in self.means)
        return y / (y - x) if x * y < 0 else None


def prepare(data, group, metric, names):
    if (
        group not in data
        or metric not in data
        or not pd.api.types.is_numeric_dtype(data[metric])
        or group == metric
        or len(set(names)) != 2
    ):
        raise ValueError("Pick two different groups and a separate numeric measure.")
    sub = data[data[group].notna() & data[group].astype(str).isin(names)].copy()
    n = len(sub)
    sub = sub.dropna(subset=[metric])
    sub[group] = sub[group].astype(str)
    if not set(names).issubset(set(sub[group])):
        raise ValueError("Choose two groups with at least one known value each.")
    if sub[metric].abs().max() > 1e100:
        raise ValueError("Use smaller values by changing the unit of the measure.")
    return sub, n - len(sub)


def scan(sub, group, metric, names, dimensions, maximize=True):
    """Require complete coverage of every shared subgroup."""
    raw = tuple(float(sub.loc[sub[group] == n, metric].mean()) for n in names)
    rate = bool(sub[metric].isin([0, 1]).all())
    candidates, excluded = [], {}
    for col in dimensions:
        if col in (group, metric):
            continue
        if sub[col].isna().any():
            excluded[col] = "Fill in the missing subgroup labels"
            continue
        if sub[col].nunique() > 12:
            excluded[col] = "Group the values into at most 12 categories"
            continue
        levels = sorted(sub[col].astype(str).unique())
        if not 2 <= len(levels) <= 12:
            excluded[col] = "Choose between 2 and 12 categories"
            continue
        stats = sub.groupby([sub[col].astype(str), sub[group]], sort=False)[metric].agg(
            ["size", "mean", "var"]
        )
        counts, means = [], []
        for level in levels:
            if any((level, name) not in stats.index for name in names):
                excluded[col] = "Both groups must appear in every subgroup"
                break
            counts.append(tuple(int(stats.at[(level, name), "size"]) for name in names))
            means.append(
                tuple(float(stats.at[(level, name), "mean"]) for name in names)
            )
        else:
            candidates.append(
                Comparison(
                    col,
                    tuple(names),
                    levels,
                    counts,
                    means,
                    raw,
                    rate,
                    maximize,
                    tuple(
                        tuple(float(stats.at[(lev, name), "var"]) for name in names)
                        for lev in levels
                    ),
                )
            )
    # Prioritize reversals in an exploratory scan. This ordering is not a significance test.
    priority = [
        "Simpson’s paradox",
        "Ranking reversed",
        "Varies by subgroup",
        "Tie changed",
        "Same ranking",
    ]
    candidates.sort(key=lambda c: (priority.index(c.status), -round(c.impact, 12)))
    return candidates, excluded
