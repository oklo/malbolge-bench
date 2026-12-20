"""No device, model, provider credentials or network required."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from malbench import runner
from malbench.generate import FAMILIES, PRACTICE, generate
from malbench.grading import grade, paired, reference, score, summarize, verify
from malbench.machine import DOMAIN, TABLE, compile_ops, native, simulate
from malbench.prompts import question
from malbench.suite import build, jsonl, load, public, responses

GOLDEN = "0a7bddf70bdc0dc76d38bfffdab73440018f1b6db4506f352261c2228584b903"


class Benchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "practice"
        cls.stats = build(cls.path, practice=True)
        cls.cases, cls.commitment = load(cls.path)
        cls.answers = [
            {
                "commitment": cls.commitment,
                "id": c["id"],
                "finish": "stop",
                "answer": "FINAL " + reference(c).hex(),
            }
            for c in cls.cases
        ]

    def test_frozen_practice(self):
        self.assertEqual(self.commitment, GOLDEN)
        self.assertEqual(self.stats["verified"], 100)
        self.assertEqual(self.stats["observable_rewrites"], 50)
        self.assertEqual(self.stats["construction_inputs"], 40 * 257)
        self.assertEqual(len(DOMAIN), len(set(DOMAIN)))
        for i in range(0, 100, 5):
            self.assertEqual(tuple(c["family"] for c in self.cases[i : i + 5]), FAMILIES)
        self.assertEqual(self.cases, generate(PRACTICE))

    def test_separate_seeds_and_private_files(self):
        rows = public(self.cases)
        self.assertTrue(all(set(row) == {"id", "prompt"} for row in rows))
        self.assertNotIn(PRACTICE, jsonl(rows))
        reserved = {q["prompt"] for q in rows}
        for seed in ("fresh-1", "fresh-2"):
            cases = generate(seed, 1)
            self.assertTrue(reserved.isdisjoint(question(c) for c in cases))
            self.assertEqual(verify(cases)["verified"], 20)
        with self.assertRaises(FileExistsError):
            build(self.path)

    def test_trace_and_counterfactual(self):
        self.assertEqual(len(TABLE), 94)
        for case in self.cases:
            if case["family"] != "reentry":
                continue
            source = bytes.fromhex(case["source"])
            x = bytes.fromhex(case["input"])
            actual = native(source, [x], trace=True)[0]
            static = native(source, [x], trace=True, rewrite=False)[0]
            self.assertGreater(actual["changed"], 0)
            self.assertEqual(static["changed"], 0)
            self.assertNotEqual(static["output"], actual["output"])
            self.assertEqual(simulate(source, x, rewrite=False)[1], static["trace"])
        demo = self.cases[2]
        self.assertEqual(reference(demo).hex(), "b0374b")
        self.assertEqual(
            simulate(bytes.fromhex(demo["source"]), b"\xb0", rewrite=False)[0].hex(), "b0374b9822"
        )

    def test_alternate_program_and_bad_source(self):
        case = self.cases[4]
        ops = [(b + i) % 94 for i, b in enumerate(reference(case))]
        alternative = compile_ops([68] + ops)
        self.assertNotEqual(alternative, reference(case))
        self.assertEqual(grade(case, "FINAL " + alternative.hex(), "stop"), "pass")
        self.assertEqual(grade(case, "FINAL 0000", "stop"), "source")
        self.assertEqual(grade(case, "FINAL 5143", "stop"), "wrong_output")
        self.assertEqual(grade(case, "FINAL " + "aa" * 21, "stop"), "size")
        self.assertEqual(grade(self.cases[3], "FINAL 00", "stop"), "size")
        self.assertEqual(grade(self.cases[3], "FINAL 0000", "stop"), "source")

    def test_final_line_and_length_stop(self):
        case = self.cases[0]
        good = self.answers[0]["answer"]
        self.assertEqual(grade(case, "FINAL 01\n " + good.upper() + " \n", "stop"), "pass")
        self.assertEqual(grade(case, good, "length"), "truncated")
        self.assertEqual(grade(case, good + "\nFINAL aa", "stop"), "wrong_output")
        for s in ("", "FINAL a", "final aa", "FINAL  aa", "FINAL 0xaa", "FINAL aa\nnotes"):
            self.assertEqual(grade(case, s, "stop"), "format")
        with self.assertRaises(ValueError):
            grade(case, good, "timeout")

    def test_domain_and_reentry_diagnostics(self):
        c = self.cases[4]
        good = self.answers[4]["answer"]
        self.assertEqual(grade(dict(c, changes=1), good, "stop"), "missing_reentry")
        with patch("malbench.grading.native", side_effect=lambda s, x, rewrite=True: native(s, x)):
            self.assertEqual(
                grade(self.cases[3], self.answers[3]["answer"], "stop"), "ineffective_rewrite"
            )
        # A program that succeeds on EOF but fails on byte 255 must fail.
        calls = []

        def bad_last(source, inputs):
            calls.extend(inputs)
            rows = native(source, inputs)
            rows[-1]["output"] = "ff"
            return rows

        with patch("malbench.grading.native", side_effect=bad_last):
            self.assertEqual(grade(c, good, "stop"), "wrong_output")
        self.assertEqual(calls, [b""] + [bytes([x]) for x in range(256)])

    def test_alignment_and_scoring(self):
        left = score(self.cases, self.answers)
        self.assertEqual(summarize(self.cases, left)["passed"], 100)
        right = {c["id"]: ("format" if c["family"] == "trace" else "pass") for c in self.cases}
        result = paired(self.cases, left, right)
        self.assertEqual(result["left_only"], 20)
        self.assertEqual(result["paired_95pct_pp"], [20, 20])
        self.assertIsNone(paired(self.cases[:20], left, right)["paired_95pct_pp"])
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "answers"
            for invalid in (
                self.answers[:-1],
                self.answers[::-1],
                [dict(self.answers[0], commitment="wrong")] + self.answers[1:],
            ):
                file.write_text(jsonl(invalid))
                with self.assertRaises(ValueError):
                    responses(file, self.cases, self.commitment)


class Runner(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.suite = Path(tmp.name) / "bank"
        self.out = Path(tmp.name) / "run"
        build(self.suite, practice=True, repeats=1)
        self.cases, self.key = load(self.suite)
        self.settings = {"model": "toy", "revision": "toy-1", "url": "http://127.0.0.1:8080/v1"}

    def test_request_boundary(self):
        for url in (
            "https://example.com/v1",
            "http://127.0.0.1:456/v1?a=3",
            "http://user@127.0.0.1:456/v1",
            "http://localhost:8080/v1",
        ):
            with self.assertRaises(ValueError):
                runner.endpoint(url)
        with patch.object(runner.http.client, "HTTPConnection") as conn:
            reply = conn.return_value.getresponse.return_value
            reply.status = 200
            body = {
                "model": "toy",
                "choices": [{"finish_reason": "stop", "message": {"content": "FINAL aa"}}],
            }
            reply.read.return_value = json.dumps(body).encode()
            prompt = question(self.cases[0])
            runner.request(dict(self.settings, effort="none"), prompt)
            payload = json.loads(conn.return_value.request.call_args.args[2])
            self.assertEqual(
                payload,
                {
                    "model": "toy",
                    "temperature": 0,
                    "max_tokens": 4096,
                    "stream": False,
                    "reasoning_effort": "none",
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            body["choices"][0]["message"]["tool_calls"] = ["no"]
            reply.read.return_value = json.dumps(body).encode()
            with self.assertRaises(RuntimeError):
                runner.request(dict(self.settings, effort="none"), prompt)
            reply.status = 302
            with self.assertRaises(RuntimeError):
                runner.request(dict(self.settings, effort="none"), prompt)

    def test_clean_pause_resume(self):
        with patch.object(
            runner, "request", side_effect=lambda *_: {"answer": "FINAL aa", "finish": "stop"}
        ) as ask:
            runner.run(self.suite, self.out, **self.settings, count=3)
            with self.assertRaises(ValueError):
                runner.run(
                    self.suite, self.out, **dict(self.settings, revision="different"), resume=True
                )
            runner.run(self.suite, self.out, **self.settings, resume=True)
            self.assertEqual(ask.call_count, 20)
            self.assertEqual(
                [c.args[1] for c in ask.call_args_list], [question(c) for c in self.cases]
            )
        self.assertEqual(len(responses(self.out / "answers.jsonl", self.cases, self.key)), 20)

    def test_ambiguous_delivery(self):
        with patch.object(runner, "request", side_effect=TimeoutError) as ask:
            with self.assertRaises(TimeoutError):
                runner.run(self.suite, self.out, **self.settings)
            with self.assertRaisesRegex(RuntimeError, "Unresolved"):
                runner.run(self.suite, self.out, **self.settings, resume=True)
            self.assertEqual(ask.call_count, 1)

    def test_manifest_and_questions_are_checked(self):
        for name in ("manifest.json", "questions.jsonl"):
            file = self.suite / name
            previous = file.read_bytes()
            if name == "manifest.json":
                obj = json.loads(previous)
                obj["case_digest"] = "changed"
                file.write_text(json.dumps(obj))
            else:
                file.write_bytes(previous + b" ")
            with self.assertRaises(ValueError):
                load(self.suite)
            file.write_bytes(previous)
