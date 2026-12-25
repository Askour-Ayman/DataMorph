"""The explanation must track the same selection and results as the workspace."""

from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

from engine import WEB_LIMIT
from schema import make_dataset


def start():
    return AppTest.from_file(str(Path("app.py").resolve()), default_timeout=30).run()


def click(app, text):
    next(b for b in app.button if b.label == text).click().run()
    if app.exception or app.error:
        raise AssertionError((app.exception, app.error))


def labels(app):
    return [b.label for b in app.button]


def supplied(app, data):
    ds = make_dataset(data.encode(), "custom.csv", WEB_LIMIT)
    ds.confirmed = True
    app.session_state.dataset = ds
    app.switch_page("explorer.py").run()
    return ds


class ExperienceTests(unittest.TestCase):
    def test_demo_switching_and_restore(self):
        a = start()
        click(a, "Try the example")
        prior = a.session_state.dataset
        a.session_state._adaptations.append(
            ("00:00:00", "Personal file", "Custom column")
        )
        a.switch_page("home.py").run()
        click(a, "See adaptation in action")
        self.assertEqual(a.session_state._live[0], "Compare")
        self.assertNotIn("Custom column", str(a.session_state._adaptations))
        self.assertEqual(a.session_state._live[2], "Show the reversal")
        click(a, "Daily sales")
        self.assertEqual(a.session_state._live[0], "Predict")
        self.assertIn("120 consecutive days", a.session_state._live[1])
        click(a, "Course completion")
        self.assertIn("Handout leads", a.session_state._live[2])
        a.slider[0].set_value(20.0).run()
        self.assertFalse(a.exception)
        self.assertIn("Video leads", a.session_state._live[2])
        scenario = " ".join(
            str(node.proto)
            for node in a.get("html")
            if "statgrid" in str(node.proto) and "<style" not in str(node.proto)
        )
        self.assertIn("58%", scenario)
        self.assertIn("74%", scenario)
        self.assertEqual(len(a.get("plotly_chart")), 1)
        click(a, "End demo")
        self.assertIs(a.session_state.dataset, prior)
        self.assertIn("Custom column", str(a.session_state._adaptations))
        self.assertFalse(a.session_state.dataset.confirmed)

    def test_small_filter_disables_prediction_and_undo(self):
        a = start()
        raw = "class,score\n" + "\n".join(
            f"{'Rare' if i<35 else 'Common'},{i%17}" for i in range(80)
        )
        supplied(a, raw)
        select = lambda: next(s for s in a.multiselect if s.label == "Keep groups")
        select().set_value(["Rare"]).run()
        self.assertFalse(a.exception)
        self.assertEqual(a.session_state._live[0], "Review")
        self.assertEqual(a.session_state._live[1], "80 → 35 rows")
        self.assertTrue(
            all(
                x.proto.disabled
                for x in a.get("page_link")
                if x.proto.label in {"Predict", "Compare"}
            )
        )
        click(a, "Restore previous filters")
        self.assertFalse(select().value)
        self.assertNotIn("Restore previous filters", labels(a))
        self.assertTrue(
            all(
                not x.proto.disabled
                for x in a.get("page_link")
                if x.proto.label in {"Predict", "Compare"}
            )
        )
        self.assertNotEqual(a.session_state._live[0], "Review")

    def test_restore_group_after_change(self):
        a = start()
        click(a, "Try the example")
        click(a, "Confirm columns and analyze")
        next(s for s in a.multiselect if s.label == "Keep groups").set_value(
            ["Email"]
        ).run()
        next(s for s in a.selectbox if s.label == "Group by").select("audience").run()
        click(a, "Restore previous filters")
        self.assertEqual(a.session_state._filter[1:3], ("reminder", ["Email"]))

    def test_preferences_are_optional(self):
        a = start()
        for _ in range(2):
            click(a, "Try the example")
            a.radio[0].set_value("Compare").run()
            click(a, "Confirm columns and compare")
            a.switch_page("home.py").run()
        click(a, "Course completion")
        self.assertEqual(a.radio[0].value, "Understand")
        click(a, "Use Compare again")
        self.assertEqual(a.radio[0].value, "Compare")
        click(a, "Reset preferences")
        self.assertNotIn("Use Compare again", labels(a))
        self.assertEqual(a.radio[0].value, "Compare")

    def test_history_is_private_bounded_and_stable(self):
        a = start()
        click(a, "Try the example")
        count = len(a.session_state._adaptations)
        a.run()
        self.assertEqual(len(a.session_state._adaptations), count)
        for i in range(21):
            a.radio[0].set_value("Compare" if i % 2 == 0 else "Predict").run()
        self.assertEqual(len(a.session_state._adaptations), 20)
        b = start()
        self.assertNotIn("_adaptations", b.session_state)
        click(a, "Clear adaptation history")
        self.assertEqual(len(a.session_state._adaptations), 1)

    def test_view_suggestion_requires_a_click(self):
        a = start()
        click(a, "Try the example")
        click(a, "Confirm columns and analyze")
        click(a, "See why it flipped")
        click(a, "Test a prediction")
        self.assertEqual(a.session_state._view, "Full Analysis")
        click(a, "Try Guided (Simple)")
        self.assertEqual(a.session_state._view, "Guided (Simple)")
        self.assertIn("Train and check", labels(a))

    def test_chart_votes_follow_session(self):
        a = start()
        click(a, "Try the example")
        click(a, "Confirm columns and analyze")
        click(a, "Useful")
        self.assertTrue(a.session_state._votes)
        a.switch_page("home.py").run()
        click(a, "Course completion")
        self.assertTrue(a.session_state._votes)
        click(a, "Reset preferences")
        self.assertNotIn("_votes", a.session_state)
