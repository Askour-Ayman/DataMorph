import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import numpy as np
import pandas as pd
from schema import make_dataset, dates_of, alerts
from engine import read_csv, WEB_LIMIT, LOCAL_LIMIT, rank
from visuals import build, timeseries
from formatters import fmt
from reports import report_html, inspection
from listings import marked
from archive import store, history, local_mode, limit
from cleaning import clean, export_csv
import os


def dataset(raw):
    return make_dataset(raw, "<script>.csv", WEB_LIMIT)


class TestInput(unittest.TestCase):
    def test_bad_input(self):
        for raw in [
            b"",
            b"  ",
            b"header\n",
            b"x,y\n,\n",
            b"Col, Col\n1,2\n",
            b"a,b\n1,2,3",
            b"col\n\xff",
            b'col\n"unclosed',
            b"\x00header",
            (",".join(map(str, range(101))) + "\n1").encode(),
        ]:
            with self.subTest(raw=raw[:16]):
                with self.assertRaises(ValueError) as exc:
                    dataset(raw)
                self.assertGreater(len(str(exc.exception)), 15)

    def test_one_column(self):
        d = dataset(b"temperature\n1\n6\n2")
        self.assertEqual(
            list(build(d, d.df, "temperature", None, "Mean")[1]), ["Distribution"]
        )
        d = dataset(b"code\n0012\n0013")
        self.assertEqual(d.df.code.tolist(), ["0012", "0013"])
        self.assertFalse(build(d, d.df, None, None, "Count")[1])

    def test_text(self):
        d = dataset(b"Town,Kind\nA,x\nA,y\nB,x\nB,y")
        self.assertFalse(d.measures)
        self.assertEqual(
            set(build(d, d.df, None, "Town", "Count", cross="Kind")[1]),
            {"Group comparison", "Counts by category"},
        )

    def test_dates(self):
        raw = b"date,value\n2025-01-02,1\n03/01/2025,3\n5 Jan 2025,5\nwrong,6"
        d = dataset(raw)
        self.assertEqual(d.dates, ["date"])
        times = dates_of(d.df.date)
        self.assertEqual(times.dropna().dt.day.tolist(), [2, 3, 5])
        v, _, _, n = timeseries(d.df, "date", "value", "Sum", "Day")
        self.assertEqual((v.sum(), len(v), n), (9, 4, 1))
        self.assertTrue(pd.isna(v.iloc[2]))

    def test_utf8_and_duplicates(self):
        d = make_dataset(
            "﻿ville;prix\n Fès ;12,5\nFès;12,5\nRabat;15,3\n;\n".encode(),
            "cities",
            WEB_LIMIT,
            True,
        )
        self.assertEqual(d.df.iloc[0].tolist(), ["Fès", 12.5])
        self.assertEqual((d.log["spaces"], d.log["empty"], d.log["dropped"]), (1, 1, 1))
        self.assertEqual(read_csv(b"x\ty\n1\t3").shape, (1, 2))

    def test_name_and_english_report(self):
        d = dataset(b"id,net_sales_usd,city\n01,66770,X\n02,4500,Y")
        self.assertEqual(d.label("net_sales_usd"), "Net sales")
        self.assertEqual(d.value("net_sales_usd", 66770), "66,770 USD")
        d.update("net_sales_usd", "Sales <b>", "MAD", "Integer")
        with self.assertRaises(ValueError):
            d.update("city", "ID", "", "Category")
        self.assertIn("net_sales_usd", d.df)
        text = report_html(d, "<script>", "net_sales_usd", "city")
        self.assertIn("Sales &lt;b&gt;", text)
        self.assertIn("66,770 MAD", text)
        self.assertNotIn("<script>", text)
        self.assertIn('lang="en"', text)
        self.assertNotIn("e-", fmt(0.00000001234))
        self.assertIn("'=3", export_csv(pd.DataFrame({"field": ["=3"]})).decode())

    def test_rentals(self):
        d = dataset(
            b"listing_id,city,room_type,price_per_night,listed_date,log_price,number_of_reviews,rating\na,X,A,10,2024-01-01,2.303,0,\nb,Y,B,50,2024-03-01,3.912,1,4\nc,Y,B,15,2024-02-01,2.708,0,"
        )
        self.assertEqual(d.targets[0], "price_per_night")
        self.assertNotIn("log_price", d.predictors(d.targets[0])[0])
        self.assertEqual(marked(d.df).dm_no_reviews.sum(), 2)
        self.assertEqual(marked(d.df).rating.isna().sum(), 2)
        charts = build(d, d.df, d.targets[0], "city", "Median", date="listed_date")[1]
        self.assertIn("New listings", charts)
        self.assertEqual(pd.Series(charts["New listings"][0].data[0].y).sum(), 3)

    def test_alerts(self):
        d = pd.DataFrame({"g": ["A"] * 9 + ["B"], "v": [None] * 3 + [0] * 7})
        self.assertGreaterEqual(len(alerts(d, ["v"], "g")), 4)

    def test_ranking(self):
        self.assertEqual(
            rank("Overview", ["Trend", "Missing values"], {"Missing values": (2, 0)})[
                0
            ][0],
            "Missing values",
        )


class TestArchive(unittest.TestCase):
    def test_isolation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "exports"
            with (
                patch.dict(os.environ, {"DATAMORPH_LOCAL": "1"}),
                patch("archive.st.get_option", return_value="127.0.0.1"),
            ):
                self.assertTrue(local_mode())
                self.assertEqual(limit(), LOCAL_LIMIT)
                for _ in range(2):
                    store("report.csv", b"local", root)
                self.assertEqual(len(history(root)), 2)
            with (
                patch.dict(os.environ, {"DATAMORPH_LOCAL": "1"}),
                patch("archive.st.get_option", return_value="0.0.0.0"),
            ):
                self.assertFalse(local_mode())
                self.assertEqual(limit(), WEB_LIMIT)
                self.assertFalse(history(root))
                with self.assertRaises(PermissionError):
                    store("other.csv", b"no", root)
            with patch.dict(os.environ, {"DATAMORPH_LOCAL": "0"}):
                self.assertFalse(history(root))
                with self.assertRaises(PermissionError):
                    store("other.csv", b"no", root)
