"""Uncertainty estimates and combined subgroups."""

import math
from scipy.stats import t


def infer(c):
    """Difference B minus A with fixed shared weights, assuming independent rows."""
    parts = []
    for w, counts, means, variances in zip(c.pooled, c.counts, c.means, c.variances):
        for n, m, v in zip(counts, means, variances):
            if n < 2 or not math.isfinite(v):
                return {
                    "limit": "Collect more observations in each subgroup to estimate uncertainty."
                }
            if c.rate and min(n * m, n * (1 - m)) < 4.999999:
                return {
                    "limit": "A subgroup has fewer than five positive or negative results. Collect more examples before using an interval."
                }
            parts.append((w * w * v / n, n))
    var = sum(x for x, n in parts)
    if var <= 0 or not math.isfinite(var):
        return {"limit": "There is no measurable variation. Check more rows."}
    df = 1 / sum((x / var) ** 2 / (n - 1) for x, n in parts)
    scale = 100 if c.rate else 1
    delta = (c.standard[1] - c.standard[0]) * scale
    se = math.sqrt(var) * scale
    margin = float(t.ppf(0.975, df)) * se
    return {
        "B minus A": delta,
        "low": delta - margin,
        "high": delta + margin,
        "p": float(2 * t.sf(abs(delta / se), df)),
        "unit": "percentage points" if c.rate else "",
    }


def describe(res, unit=""):
    from formatters import fmt

    if "limit" in res:
        return res["limit"]
    d, lo, hi, p, u = res.values()
    suffix = u or unit
    return (
        f"The adjusted difference (B minus A) is {fmt(d,suffix)}. The estimated 95% interval runs from {fmt(lo,suffix)} to {fmt(hi,suffix)}. "
        + (
            "It includes zero, so the ordering is uncertain."
            if lo <= 0 <= hi
            else "It excludes zero on this sample."
        )
        + (" p < 0.0001" if p < 0.0001 else " p = " + fmt(p, digits=4))
    )


def joint(data, group, metric, names, a, b, maximize):
    from compare import scan

    # Check for collisions after combining the category labels.
    title = a + " × " + b
    while title in data:
        title += "*"
    x = data[a].astype(str)
    y = data[b].astype(str)
    d = data[[group, metric]].copy()
    d[title] = x + " / " + y
    if d[title].nunique() != data.groupby([a, b]).ngroups:
        raise ValueError("Rename overlapping categories before combining them.")
    found, errors = scan(d, group, metric, names, [title], maximize)
    if not found:
        raise ValueError(errors[title])
    return found[0]
