import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from schema import make_dataset, leakage
from prediction import train, forecast, daily_totals, group_prediction
from engine import WEB_LIMIT
from compare import scan, prepare
from reliability import infer, joint


class TestComparison(unittest.TestCase):
    def test_reversal(self):
        d = pd.read_csv("examples/campus.csv")
        params = d, "reminder", "attendance", ("Email", "SMS")
        c = scan(*params, ["audience", "campus"])[0][0]
        self.assertEqual(c.status, "Simpson’s paradox")
        self.assertEqual(c.raw, (0.78, 0.55))
        self.assertEqual(c.standard, (0.6, 0.7))
        self.assertAlmostEqual(infer(c)["B minus A"], 10.0)
        self.assertEqual(len(joint(*params, "audience", "campus", True).labels), 4)
        sim, n = group_prediction(c, [0.5, 0.5], 1000)
        self.assertEqual([round(t[0]) for t in sim], [600, 698])
        with self.assertRaises(ValueError):
            group_prediction(c, [0.5, 0.5], 1.5)
        with self.assertRaises(ValueError):
            prepare(d, "reminder", "audience", ("Email", "SMS"))

    def test_change_in_mix(self):
        d = pd.read_csv("examples/courses.csv")
        c = scan(d, "format", "completion", ("Video", "Handout"), ["level"])[0][0]
        self.assertAlmostEqual(c.threshold(), 3 / 7)
        self.assertNotEqual(
            c.best(c.simulate([0.2, 0.8])), c.best(c.simulate([0.8, 0.2]))
        )
        with self.assertRaises(ValueError):
            c.simulate([0.8, 0.8])


class TestPrediction(unittest.TestCase):
    def test_predictor_screen(self):
        rng = np.random.default_rng(23)
        y = rng.uniform(1, 100, 200)
        d = pd.DataFrame(
            {
                "person_id": range(200),
                "age": rng.integers(18, 70, 200),
                "price": y,
                "log_price": np.log(y).round(3),
                "result_copy": y,
                "rescaled": y * 4 + 30,
                "unknown": np.sqrt(y),
            }
        )
        ds = make_dataset(d.to_csv(index=False).encode(), "rows", WEB_LIMIT)
        self.assertEqual(ds.targets[0], "price")
        self.assertEqual(ds.predictors("price")[0], ["age"])
        for c in ["person_id", "rescaled", "log_price", "unknown", "result_copy"]:
            with self.assertRaises(ValueError):
                train(d, "price", [c])

    def test_bounds(self):
        rng = np.random.default_rng(23)
        x = rng.integers(1, 10, 200)
        z = rng.uniform(0.05, 5.0, 200)
        d = pd.DataFrame(
            {"qty": x, "distance": z, "price": x * 10 + z + rng.normal(0, 0.8, len(x))}
        )
        fit = train(d, "price", ["qty", "distance"])
        self.assertTrue(fit.beats_baseline)
        self.assertEqual(fit.whole, {"qty"})
        valid = pd.DataFrame(
            {
                "qty": [1, 9],
                "distance": [fit.inputs["distance"][0], fit.inputs["distance"][2]],
            }
        )
        self.assertEqual(len(fit.predict(valid)), 2)
        bad = pd.DataFrame(
            {
                "qty": [3, 1.5, 0, 10, 4, 4, 4, 4],
                "distance": [2.0, 2.0, 2.0, 2.0, -1.0, 8.0, np.nan, "bad"],
            }
        )
        self.assertEqual(fit.batch(bad).Estimate.isna().sum(), 7)
        with self.assertRaises(ValueError):
            fit.predict(bad)
        with self.assertRaises(ValueError):
            fit.predict(bad.drop(columns="distance"))
        fit.model_loss = fit.base_loss
        self.assertFalse(fit.beats_baseline)
        with self.assertRaises(ValueError):
            fit.predict(valid)
        with self.assertRaises(ValueError):
            fit.batch(valid)

    def test_binary(self):
        df = pd.read_csv("examples/campus.csv")
        fit = train(df, "attendance", ["reminder", "audience"])
        cases = pd.read_csv("examples/new_cases.csv")
        probs = fit.predict(cases)
        self.assertTrue(probs[1] > probs[0] > probs[3] > probs[2])
        with self.assertRaises(ValueError):
            fit.predict(cases.assign(audience="Unknown"))
        with self.assertRaises(ValueError):
            train(df.head(20), "attendance", ["reminder"])

    def test_dates(self):
        df = pd.read_csv("examples/sales.csv")
        series = daily_totals(df, "date", "sales_mad", "sum")
        for h in [7, 14, 28]:
            original, err, future = forecast(series, h)
            self.assertEqual(len(future), h)
            s = series.copy()
            s.iloc[-h:] += 1000
            changed = forecast(s, h)[0]
            np.testing.assert_allclose(original.Model, changed.Model)
        with self.assertRaises(ValueError):
            daily_totals(df.drop(index=[9, 10, 11]), "date", "sales_mad", "sum")
