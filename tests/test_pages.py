"""Streamlit page tests, including every navigation destination."""

import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import numpy as np
from streamlit.testing.v1 import AppTest
from schema import make_dataset
from engine import WEB_LIMIT
from prediction import train


def btn(app, label):
    return next(b for b in app.button if b.label == label)


class PageTests(unittest.TestCase):
    def clean(self, app):
        self.assertFalse(app.exception, [x.message for x in app.exception])
        self.assertFalse(app.error, [x.value for x in app.error])

    def test_every_page(self):
        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=25).run()
        self.clean(app)
        btn(app, "Try the example").click().run()
        self.clean(app)
        self.assertFalse(app.session_state.dataset.confirmed)
        app.switch_page("lab.py").run()
        self.assertIn("Check the column types", app.info[0].value)
        app.switch_page("review.py").run()
        app.text_input[0].set_value("Reminder channel")
        btn(app, "Apply changes").click().run()
        self.assertEqual(
            app.session_state.dataset.label("reminder"), "Reminder channel"
        )
        btn(app, "Confirm columns and analyze").click().run()
        self.clean(app)
        self.assertEqual(len(app.get("plotly_chart")), 2)
        self.assertIn("78%", app.session_state._plots[1])
        app.toggle[0].set_value(True).run()
        self.assertGreater(len(app.get("plotly_chart")), 2)
        btn(app, "Prepare downloads").click().run()
        self.clean(app)
        self.assertIn("Reminder channel", app.session_state._pack[2])
        btn(app, "See why it flipped").click().run()
        self.clean(app)
        self.assertIn(
            "Ranking reversal", " ".join(str(e.proto) for e in app.get("html"))
        )
        self.assertTrue(len(app.warning) > 0)
        self.assertAlmostEqual(app.slider[0].value, 50.0)
        app.slider[0].set_value(20.0).run()
        btn(app, "Test a prediction").click().run()
        self.clean(app)
        btn(app, "Train and check").click().run()
        self.clean(app)
        self.assertTrue(app.session_state._fit[1].beats_baseline)
        self.assertTrue(
            "Try a new case" in " ".join(str(x.proto) for x in app.get("html"))
        )

    def test_losing_model(self):
        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=25).run()
        btn(app, "Try the example").click().run()
        ds = app.session_state.dataset
        ds.confirmed = True
        app.switch_page("predict_ui.py").run()
        fit = train(ds.df, "attendance", ["reminder", "audience"])
        fit.model_loss = fit.base_loss
        with patch("prediction.train", return_value=fit):
            btn(app, "Train and check").click().run()
        self.clean(app)
        self.assertFalse(
            "Try a new case" in " ".join(str(x.proto) for x in app.get("html"))
        )
        self.assertTrue(any("did not beat" in x.value for x in app.warning))

    def test_all_examples(self):
        for example in ("Daily sales", "Course completion"):
            app = AppTest.from_file(
                str(Path("app.py").resolve()), default_timeout=25
            ).run()
            btn(app, example).click().run()
            btn(app, "Confirm columns and analyze").click().run()
            self.clean(app)
            for path in ["lab.py", "predict_ui.py", "home.py"]:
                app.switch_page(path).run()
                self.clean(app)

    def test_sparse_data(self):
        for raw in (
            b"city\nA\nB\nA",
            b"ID\n42\n84",
            b"message\nhello",
            b"date,value\n2025-01-02,1\n4 May 2025,2\nwrong,4",
            b"group,value\nA,\nB,2\nA,5",
        ):
            app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=20)
            ds = make_dataset(raw, "input.csv", WEB_LIMIT)
            ds.confirmed = True
            app.session_state.dataset = ds
            app.run()
            for path in ["review.py", "explorer.py", "lab.py", "predict_ui.py"]:
                app.switch_page(path).run()
                self.clean(app)

    def test_prediction_widgets(self):
        rng = np.random.default_rng(35)
        x = rng.integers(2, 12, 200)
        df = pd.DataFrame(
            {
                "qty": x,
                "distance": rng.uniform(3, 6, 200),
                "price": x * 30 + rng.normal(size=200),
            }
        )
        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=20)
        ds = make_dataset(df.to_csv(index=False).encode(), "input.csv", WEB_LIMIT)
        ds.confirmed = True
        app.session_state.dataset = ds
        app.run()
        app.switch_page("predict_ui.py").run()
        btn(app, "Train and check").click().run()
        self.clean(app)
        inputs = {x.label: x for x in app.number_input}
        self.assertEqual(inputs["Qty"].min, 2)
        self.assertEqual(inputs["Qty"].max, 11)
        self.assertEqual(inputs["Qty"].step, 1)
        self.assertLess(inputs["Distance"].step, 1)
