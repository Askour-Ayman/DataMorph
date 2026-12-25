"""Column inference and conservative screening before selecting a model."""

from dataclasses import dataclass
from hashlib import sha256
import re
import unicodedata
import pandas as pd
import numpy as np
from formatters import pretty, default_unit, fmt


def tokens(name):
    name = re.sub(r"([a-z])([A-Z])", r"\1_\2", name)
    return set(
        re.findall(
            "[a-z0-9]+",
            unicodedata.normalize("NFKD", name)
            .encode("ascii", "ignore")
            .decode()
            .lower(),
        )
    )


def identifier(name):
    return bool(
        tokens(name)
        & set(
            "id identifiant identifier uuid guid sku isbn email mail phone telephone tel zip postcode postal ref reference matricule code index unnamed numero url siret ssn serial rowid full_name passport".split()
        )
    ) or name.lower() in {
        "listingid",
        "customerid",
        "userid",
        "orderid",
        "employeeid",
        "rownum",
        "full_name",
        "first_name",
        "last_name",
    }


def dates_of(s):
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_datetime(
            s.astype("Int64").astype("string"), format="%Y", errors="coerce"
        )
    if pd.api.types.is_datetime64_any_dtype(s):
        return pd.to_datetime(s, utc=True).dt.tz_localize(None)
    # Never flip an ISO month and day because the same file contains European dates.
    local = s.astype("string").str.match(r"^\d{1,2}[./-]\d{1,2}[./-]\d{4}", na=False)
    parsed = pd.to_datetime(s, format="mixed", errors="coerce", utc=True)
    if local.any():
        parsed.loc[local] = pd.to_datetime(
            s[local], format="mixed", dayfirst=True, errors="coerce", utc=True
        )
    return parsed.dt.tz_localize(None)


def kind(s):
    if s.nunique() < 2:
        return "Empty" if s.count() == 0 else "Constant"
    if identifier(s.name) or s.name.startswith("dm_"):
        return "Ignore"
    words = tokens(s.name)
    if pd.api.types.is_bool_dtype(s):
        return "Binary"
    if pd.api.types.is_numeric_dtype(s):
        v = s.dropna()
        whole = (v % 1 == 0).all()
        if whole and words & {"year", "annee", "date"} and v.between(1700, 2200).all():
            return "Date"
        if v.isin([0, 1]).all():
            return "Binary"
        if (
            whole
            and len(v) > 15
            and v.nunique() == len(v)
            and (v.diff().dropna().abs() == 1).all()
            and not words & OUTCOMES
        ):
            return "Ignore"
        return "Integer" if whole else "Decimal"
    sample = s.dropna().head(500)
    pattern = r"^(?:\d{1,4}[./-]\d{1,2}[./-]\d{1,4}|\d{1,2} [A-Za-z]{3,9} \d{4}|[A-Za-z]{3,9} \d{1,2},? \d{4})"
    looks_date = (
        bool(words & {"date", "day", "jour", "datetime", "timestamp", "time"})
        or sample.astype(str).str.match(pattern).mean() >= 0.6
    )
    if looks_date and dates_of(sample).notna().mean() >= 0.5:
        return "Date"
    if (
        s.nunique() <= 250
        and sample.astype(str).str.len().median() <= 60
        and (s.nunique() <= 8 or s.nunique() <= 0.8 * s.count())
    ):
        return "Category"
    return "Text"


OUTCOMES = set(
    "target outcome result label success churn converted conversion attended completed attendance completion response default fraud revenue sales ventes prix price profit salaire salary rent amount cost income duration score demand valeur total value temperature reading y".split()
)
DERIVED = set(
    "log log10 ln log1p sqrt squared square cube scaled normalized normalised standardized normalise zscore rank bin binned bucket class band group copy copie transformed encoded predicted prediction forecast rounded double doubled".split()
)
NUMERIC = {"Binary", "Integer", "Decimal"}


def linked(a, b):
    return bool((tokens(a) & tokens(b)) and ((tokens(a) | tokens(b)) & DERIVED))


def leakage(y, x):
    if linked(y.name, x.name):
        return "Name suggests a transformation of the outcome"
    pair = pd.concat([y, x], axis=1).dropna()
    if len(pair) < 5:
        return None
    a, b = pair.iloc[:, 0], pair.iloc[:, 1]
    if a.nunique() < 2 or b.nunique() < 2:
        return None
    if not pd.api.types.is_numeric_dtype(b):
        if (
            a.nunique() <= 30
            and a.nunique() == b.nunique()
            and pair.drop_duplicates().shape[0] == a.nunique()
        ):
            return "One-to-one encoding of the outcome"
        return None
    a = a.to_numpy(dtype=float)
    b = b.to_numpy(dtype=float)
    if np.allclose(a, b, rtol=1e-9, atol=1e-10):
        return "Copy of the outcome"
    if (
        np.unique(a).size <= 2
        and np.unique(b).size <= 2
        and len(np.unique(np.stack((a, b), axis=1), axis=0)) == 2
    ):
        return "Re-encoded outcome"
    if np.unique(a).size >= 4:
        for source, other in [(a, b), (b, a)]:
            if np.ptp(source) == 0:
                continue
            lo, hi = source.argmin(), source.argmax()
            linear = other[lo] + (source - source[lo]) * (
                (other[hi] - other[lo]) / (source[hi] - source[lo])
            )
            if np.allclose(other, linear, atol=1e-7, rtol=1e-7):
                return "Exact rescaling of the outcome"
            with np.errstate(all="ignore"):
                for transformed in (
                    np.log(source),
                    np.log1p(source),
                    np.sqrt(source),
                    source**2,
                    np.log10(source),
                ):
                    if np.isfinite(transformed).all() and np.allclose(
                        other, transformed, atol=0.00051, rtol=1e-8
                    ):
                        return "Transformation of the outcome"
    return None


@dataclass
class Dataset:
    df: pd.DataFrame
    name: str
    log: dict
    key: str
    roles: dict
    labels: dict
    units: dict
    original: dict
    confirmed: bool = False
    version: int = 0

    @property
    def tag(self):
        return self.key + "_" + str(self.version)

    def label(self, col):
        return self.labels.get(col, str(col))

    def axis(self, col):
        return self.label(col) + (
            f" ({self.units[col]})" if self.units.get(col) else ""
        )

    def value(self, col, x):
        return fmt(x, self.units.get(col, ""))

    def measure_value(self, col, x, op):
        return (
            fmt(100 * x, "%")
            if self.roles[col] == "Binary" and op == "Mean"
            else self.value(col, x)
        )

    def measure_name(self, col, op):
        if self.roles[col] == "Binary" and op == "Mean":
            return self.label(col) + " rate"
        return op + " " + self.label(col).lower()

    @property
    def dates(self):
        return [c for c in self.df if self.roles[c] == "Date"]

    @property
    def groups(self):
        return sorted(
            [
                c
                for c in self.df
                if self.roles[c] in {"Category", "Binary"}
                or (
                    self.roles[c] == "Integer"
                    and self.df[c].nunique() <= 12
                    and tokens(c)
                    & {"bedrooms", "grade", "stars", "level", "floor", "rooms"}
                )
            ],
            key=lambda c: (
                c != "room_type",
                self.roles[c] != "Category",
                self.df[c].nunique() > 15,
            ),
        )

    @property
    def measures(self):
        def priority(c):
            words = tokens(c)
            return (
                bool(words & DERIVED),
                not bool(words & {"target", "outcome", "label", "result"}),
                c != "price_per_night",
                not bool(words & OUTCOMES),
                self.df[c].count() < 50,
                self.roles[c] == "Binary",
            )

        return sorted([c for c in self.df if self.roles[c] in NUMERIC], key=priority)

    @property
    def targets(self):
        return [
            c
            for c in self.measures
            if not identifier(c)
            and not c.startswith("dm_")
            and not (
                tokens(c) & DERIVED
                and any(linked(c, d) and d != c for d in self.measures)
            )
        ]

    def update(self, col, label, unit, role):
        label = label.strip()
        if (
            not label
            or len(label) > 64
            or any(
                v.casefold() == label.casefold()
                for k, v in self.labels.items()
                if k != col
            )
        ):
            raise ValueError("Use a unique display name with 1 to 64 characters.")
        if role not in self.allowed(col):
            raise ValueError("Pick a role compatible with the column values.")
        self.labels[col] = label
        self.units[col] = unit.strip()
        self.roles[col] = role
        self.version += 1
        self.confirmed = False

    def allowed(self, c):
        base = self.original[c]
        opts = [base]
        if base not in {"Constant", "Empty"}:
            if (
                not identifier(c)
                and not c.startswith("dm_")
                and 2 <= self.df[c].nunique() <= 250
            ):
                opts += ["Category"]
            if (
                base == "Ignore"
                and not identifier(c)
                and not c.startswith("dm_")
                and pd.api.types.is_numeric_dtype(self.df[c])
            ):
                opts += ["Integer"]
            opts += ["Ignore"]
        return list(dict.fromkeys(opts))

    def predictors(self, target, frame=None, first_only=False):
        ok = []
        excluded = {}
        df = self.df if frame is None else frame
        indices = df.index[df[target].notna()]
        if len(indices) > 5000:
            indices = np.random.default_rng(2026).choice(
                indices, size=5000, replace=False
            )
        sample = df.loc[indices]
        for c in self.df:
            if c == target:
                continue
            role = self.roles[c]
            if (
                identifier(c)
                or role not in NUMERIC | {"Category"}
                or c.startswith("dm_")
            ):
                excluded[c] = "ID, date, free text, ignored or constant"
            elif role == "Category" and df[c].nunique() > 60:
                excluded[c] = "More than 60 categories"
            elif sample[c].nunique() < 2:
                excluded[c] = "No variation where outcome is known"
            else:
                reason = leakage(sample[target], sample[c])
                if reason:
                    excluded[c] = reason
                else:
                    ok.append(c)
                    if first_only:
                        break
        return ok, excluded


def make_dataset(raw, name, limit, dedup=False):
    from engine import read_csv
    from cleaning import clean

    df, log = clean(read_csv(raw, limit), dedup)
    roles = {c: kind(df[c]) for c in df}
    labels = {}
    units = {}
    for c in df:
        unit = default_unit(c) if roles[c] in NUMERIC else ""
        if c == "occupancy_rate" and roles[c] in NUMERIC and df[c].max() > 1:
            unit = "%"
        units[c] = unit
        label = pretty(c)
        if unit and label.lower().endswith(" " + unit.lower()):
            label = label[: -(len(unit) + 1)]
        if not label:
            label = pretty(c)
        count = 2
        candidate = label
        while candidate.casefold() in {v.casefold() for v in labels.values()}:
            candidate = f"{label} ({count})"
            count += 1
        labels[c] = candidate
    return Dataset(
        df,
        name,
        log,
        sha256(raw).hexdigest()[:16] + str(int(dedup)),
        roles,
        labels,
        units,
        roles.copy(),
    )


def alerts(df, cols=(), group=None, cells=None):
    issues = []
    if len(df) < 50:
        issues.append(f"Only {len(df):,} rows. Check the result on a larger sample.")
    if cols and len(df):
        frac = df[list(dict.fromkeys(cols))].isna().any(axis=1).mean()
        if frac >= 0.2:
            issues.append(
                f"{fmt(100*frac)}% of rows lack at least one selected value. Review missing entries."
            )
    if group:
        counts = df[group].value_counts()
        if len(counts) > 1 and counts.min() * 4 <= counts.max():
            issues.append(
                "Uneven groups. The largest has at least four times as many rows as the smallest."
            )
        if len(counts) and counts.min() < 10:
            issues.append(
                "A group has fewer than 10 rows. Its average can change quickly."
            )
    if cells and min(map(min, cells)) < 30:
        issues.append(
            "A subgroup has fewer than 30 observations. Treat small differences cautiously."
        )
    return issues
