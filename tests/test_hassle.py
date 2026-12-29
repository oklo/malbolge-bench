import csv
import json
import tempfile
import unittest
from pathlib import Path

from malbench.__main__ import execute, parser
from malbench.hassle import hassle
from malbench.suite import QUESTIONS, ROOT, load


class HassleTests(unittest.TestCase):
    def test_first_pass(self):
        questions, _ = load()
        examples = [
            ("stop", "FINAL c5a8a8"),
            ("stop", "FINAL 00"),  # wrong, in the requested format
            ("stop", "FINAL A"),
            ("length", "FINAL 00"),
            ("refusal", ""),
            ("timeout", ""),
            ("unresolved", ""),
            ("multiple_turns", "FINAL 00"),
        ]
        rows = [
            dict(id=q["id"], commitment=QUESTIONS, answer=text, finish=finish)
            for q, (finish, text) in zip(questions, examples, strict=False)
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "answers.jsonl"
            original = "".join(json.dumps(r) + "\n" for r in rows)
            path.write_text(original, encoding="utf-8")

            def run(*args):
                return execute(parser().parse_args(list(args)))

            before = run("grade", temp, "--partial")
            with self.assertRaises(ValueError):
                run("hassle", temp)
            result = run("hassle", str(path), "--partial")
            self.assertIsNone(result["hassle"])
            self.assertEqual(result["first_in_format"], 2)
            self.assertEqual(result["first_cut_short"], 1)
            self.assertEqual(result["first_refusals"], 1)
            self.assertEqual(result["first_format_errors"], 1)
            self.assertEqual(result["first_missing"], 3)
            self.assertEqual((result["recorded"], result["pending"]), (8, 132))
            rated = run("hassle", temp, "--partial", "--rating", "6", "--note", "Three gaps.")
            self.assertEqual(rated, dict(result, hassle=6, reason="Three gaps."))
            self.assertEqual(run("grade", temp, "--partial"), before)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertNotIn("FINAL", json.dumps(rated))

    def test_rating_and_reason_travel_together(self):
        for rating, reason in [(0, "too low"), (11, "too high"), (2, " "), (2, None), (None, "x")]:
            with self.assertRaises(ValueError):
                hassle([], rating=rating, note=reason)
        for value in (1, 10):
            self.assertEqual(hassle([], rating=value, note="example")["hassle"], value)

    def test_published_counts(self):
        with (ROOT / "docs/hassle-2026-12-29.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 20)
        self.assertEqual(len({row["model"] for row in rows}), 20)
        for row in rows:
            self.assertIn(int(row["hassle"]), range(1, 11))
            self.assertTrue(row["reason"].strip())
            self.assertEqual(int(row["questions"]), 140)
            self.assertEqual(sum(int(v) for k, v in row.items() if k.startswith("first_")), 140)
            self.assertEqual(
                int(row["makeup_graded"]) + int(row["still_missing"]), int(row["first_missing"])
            )
            self.assertLessEqual(
                sum(int(row[k]) for k in ("makeup_passed", "makeup_cut_short", "makeup_refusals")),
                int(row["makeup_graded"]),
            )
        self.assertEqual(sum(int(row["first_missing"]) for row in rows), 38)
        self.assertEqual(sum(int(row["makeup_graded"]) for row in rows), 38)
        self.assertEqual(sum(int(row["still_missing"]) for row in rows), 0)
        self.assertEqual(sum(int(row["makeup_passed"]) for row in rows), 26)
