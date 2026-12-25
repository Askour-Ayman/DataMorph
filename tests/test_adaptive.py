"""Behavior of the challenge, evidence card and file-dependent routes."""

import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
from adaptive import assess, verdict, score_title
from engine import WEB_LIMIT
from schema import make_dataset


def button(a, label):
    return next(b for b in a.button if b.label == label)


def html(a):
    return " ".join(str(e.proto) for e in a.get("html"))


def app():
    return AppTest.from_file(str(Path("app.py").resolve()), default_timeout=30).run()


class ChallengeTests(unittest.TestCase):
    def test_flip_to_verdict(self):
        a = app()
        button(a, "Try the example").click().run()
        button(a, "Confirm columns and analyze").click().run()
        self.assertFalse(a.exception)
        self.assertIn("Will this still be true on equal terms?", html(a))
        self.assertIn("flips from Email to SMS", html(a))
        button(a, "See why it flipped").click().run()
        self.assertFalse(a.exception)
        self.assertIn("Ranking reversal", html(a))
        self.assertIn("80%", html(a))
        self.assertIn("20%", html(a))
        self.assertEqual(len(a.warning), 1)
        self.assertEqual(a.warning[0].value.count("."), 1)
        for v in ("78%", "55%", "60%", "70%"):
            self.assertIn(v, html(a))

    def test_stable_link(self):
        a = app()
        button(a, "Course completion").click().run()
        button(a, "Confirm columns and analyze").click().run()
        button(a, "Check on equal terms").click().run()
        self.assertFalse(a.exception)
        self.assertIn("The ranking holds", html(a))
        self.assertNotIn("Ranking reversal", html(a))

    def test_all_verdict_types(self):
        for raw, adjusted, state in [
            ((1, 3), (4, 1), "reversal"),
            ((1, 3), (1, 4), "stable"),
            ((3, 1), (2, 2), "tie"),
            ((3, 3), (5, 4), "separated"),
            ((2, 4), None, "raw"),
        ]:
            with self.subTest(state=state):
                result = verdict(raw, adjusted, ("a", "b"), str)
                self.assertEqual(result[0], state)
                self.assertTrue(result[2])

    def test_filtered_pair(self):
        a = app()
        button(a, "Try the example").click().run()
        button(a, "Confirm columns and analyze").click().run()
        next(s for s in a.multiselect if s.label == "Keep groups").set_value(
            ["Email"]
        ).run()
        self.assertNotIn("See why it flipped", [b.label for b in a.button])
        self.assertNotIn("flips from", html(a))
        self.assertEqual(a.session_state._filter[2], ["Email"])


class RoutingTests(unittest.TestCase):
    def test_goals_and_user_guess(self):
        for goal, label in [
            ("Compare", "Confirm columns and compare"),
            ("Predict", "Confirm columns and predict"),
        ]:
            a = app()
            a.radio[0].set_value("SMS moves ahead").run()
            button(a, "Try the example").click().run()
            a.radio[0].set_value(goal).run()
            button(a, label).click().run()
            self.assertFalse(a.exception)
            if goal == "Compare":
                self.assertIn("You called it", html(a))
                self.assertIn("Ranking reversal", html(a))
            else:
                self.assertIn("Train and check", [b.label for b in a.button])

    def test_no_false_claims(self):
        self.assertEqual(score_title(0.2, 0.25), "20% less error than a simple guess")
        self.assertEqual(score_title(0.3, 0.5), "40% less error than a simple guess")
        for m, b in [(0, 0), (1, 1), (2, 1)]:
            self.assertNotIn("less error", score_title(m, b))

    def test_short_or_unusable(self):
        a = app()
        ds = make_dataset(b"city\nA\nB\nA", "small.csv", WEB_LIMIT)
        ds.confirmed = True
        a.session_state.dataset = ds
        a.switch_page("explorer.py").run()
        self.assertFalse(a.exception)
        links = {v.proto.label: v.proto.disabled for v in a.get("page_link")}
        self.assertTrue(links["Compare"] and links["Predict"])
        self.assertFalse(links["Analyze"])
        self.assertIn("Collect more data before deciding", html(a))
        a.switch_page("lab.py").run()
        self.assertIn("Needs a separate numeric measure", a.info[0].value)
        numeric = make_dataset(b"score\n4\n6\n1", "small.csv", WEB_LIMIT)
        self.assertIn(
            "Needs a column with two groups", assess(numeric).reasons["Compare"]
        )
        a.switch_page("review.py").run()
        self.assertEqual(a.radio[0].options, ["Understand"])

    def test_no_group_with_usable_measure(self):
        raw = b"class,x\nA,1\nB,\nA,2"
        self.assertFalse(
            assess(make_dataset(raw, "missing.csv", WEB_LIMIT)).available("Compare")
        )

    def test_forecast_boundaries(self):
        import pandas as pd

        for n in (34, 35, 49, 50, 60):
            df = pd.DataFrame(
                {"date": pd.date_range("2026-01-01", periods=n), "value": range(n)}
            )
            ds = make_dataset(df.to_csv(index=False).encode(), "dates.csv", WEB_LIMIT)
            self.assertEqual(bool(assess(ds).forecasts), n >= 35)
            df.loc[3, "date"] = None
            ds = make_dataset(df.to_csv(index=False).encode(), "dates.csv", WEB_LIMIT)
            self.assertFalse(assess(ds).forecasts)
        a = app()
        button(a, "Daily sales").click().run()
        button(a, "Confirm columns and analyze").click().run()
        button(a, "Forecast the next days").click().run()
        self.assertFalse(a.exception)
        self.assertIn("Days ahead", [s.label for s in a.selectbox])
        self.assertIn("Test details", [e.label for e in a.expander])

    def test_threshold_for_cases(self):
        for n in (49, 50):
            raw = "topic,score\n" + "\n".join(f"{'abc'[i%3]},{i%7}" for i in range(n))
            ds = make_dataset(raw.encode(), "cases.csv", WEB_LIMIT)
            self.assertEqual(bool(assess(ds).cases), n >= 50)

    def test_expert_preserves_result(self):
        a = app()
        button(a, "Try the example").click().run()
        button(a, "Confirm columns and analyze").click().run()
        first = a.session_state._plots[1]
        self.assertEqual(a.segmented_control[0].value, "Simple")
        a.segmented_control[0].set_value("Expert").run()
        self.assertEqual(first, a.session_state._plots[1])
        self.assertIn("Measure diagnostics", [x.label for x in a.expander])
        button(a, "See why it flipped").click().run()
        self.assertIn("Ranking reversal", html(a))
        self.assertEqual(a.segmented_control[0].value, "Expert")
        button(a, "Test a prediction").click().run()
        button(a, "Train and check").click().run()
        self.assertIn("20% less error than a simple guess", html(a))
        self.assertIn("Test details", [e.label for e in a.expander])
        a.segmented_control[0].set_value("Simple").run()
        self.assertIn("20% less error than a simple guess", html(a))
