"""Regression checks for foreground / background pairs in the UI palette."""

import unittest
from pathlib import Path


def luminance(color):
    c = [int(color[i : i + 2], 16) / 255 for i in [0, 2, 4]]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return sum(a * b for a, b in zip(linear, [0.2126, 0.7152, 0.0722]))


class Contrast(unittest.TestCase):
    def test_text_colors(self):
        palette = (
            Path("style.css").read_text().lower()
            + Path(".streamlit/config.toml").read_text().lower()
            + Path("visuals.py").read_text().lower()
        )
        for fg, bg in [
            ("ffffff", "5140bd"),
            ("91eddf", "343071"),
            ("eef0ff", "343071"),
            ("394868", "f2efff"),
            ("424c68", "ebedf6"),
            ("e5e7fe", "30276a"),
            ("a1eadd", "30276a"),
            ("374563", "f6f7fb"),
            ("19213a", "f6f7fb"),
            ("ffffff", "06756f"),
            ("ffffff", "5241bf"),
            ("6d4200", "fff8e1"),
        ]:
            with self.subTest(fg=fg, bg=bg):
                for val in (fg, bg):
                    if val not in ("ffffff", "fff8e1"):
                        self.assertIn("#" + val, palette)
                a, b = sorted([luminance(fg), luminance(bg)])
                self.assertGreaterEqual((b + 0.05) / (a + 0.05), 4.5)
