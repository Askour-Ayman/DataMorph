import unittest
from engine import WEB_LIMIT, LOCAL_LIMIT, read_csv
from schema import make_dataset
from compare import scan, prepare


class TestSizes(unittest.TestCase):
    def test_both_limits(self):
        for limit in (WEB_LIMIT, LOCAL_LIMIT):
            with self.subTest(limit=limit):
                header = b"Option,Segment,Score,Notes\n"
                block = b"".join(
                    f"{a},{b},{i%2},".encode() + b"x" * 120 + b"\n"
                    for i, (a, b) in enumerate(
                        [("A", "X"), ("B", "X"), ("A", "Y"), ("B", "Y")]
                    )
                )
                n = (limit - len(header)) // len(block)
                raw = header + block * n
                raw = raw[:-1] + b"x" * (limit - len(raw)) + b"\n"
                self.assertEqual(len(raw), limit)
                with self.assertRaises(ValueError):
                    read_csv(raw + b" ", limit)
                if limit == WEB_LIMIT:
                    df = make_dataset(raw, "large", limit).df
                else:
                    df = read_csv(raw, limit)
                self.assertEqual(len(df), 4 * n)
                sub, _ = prepare(df, "Option", "Score", ("A", "B"))
                self.assertEqual(
                    scan(sub, "Option", "Score", ("A", "B"), ["Segment"])[0][0].raw,
                    (0.0, 1.0),
                )
                del df, sub, raw
