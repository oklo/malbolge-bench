import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from malbench import runner
from malbench.__main__ import execute, parser
from malbench.grading import board_score, compare, grade, report, score
from malbench.machine import native
from malbench.suite import QUESTIONS, SECTIONS, encoded, load, responses

PROMPTS, CHECKS = load()


def record(n, answer="", finish="stop"):
    return {"id": PROMPTS[n - 1]["id"], "commitment": QUESTIONS, "answer": answer, "finish": finish}


def cli(*args):
    return execute(parser().parse_args([str(a) for a in args]))


class Exam(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_integrity_and_export(self):
        self.assertEqual(len(PROMPTS), 140)
        self.assertEqual([sum(c["section"] == s for c in CHECKS) for s in SECTIONS], [20] * 7)
        p = self.root / "questions.jsonl"
        cli("export", p)
        with self.assertRaises(FileExistsError):
            cli("export", p)
        self.assertEqual(
            [json.loads(x) for x in p.read_text().splitlines()],
            [dict(q, commitment=QUESTIONS) for q in PROMPTS],
        )
        (self.root / "questions.json").write_text(json.dumps(PROMPTS))
        (self.root / "checks.json").write_text("[]")
        with self.assertRaises(ValueError):
            load(self.root)

    def test_core(self):
        self.assertEqual(cli("demo")["answers"][0]["grade"], "pass")
        for n, ans, want in [
            (1, "FINAL 00\n\nFINAL C5A8A8", "pass"),
            (1, "FINAL c5a8a8\ntrailing comment", "format"),
            (1, "FINAL aa", "wrong_output"),
            (1, "FINAL a", "format"),
            (4, "FINAL 5e", "pass"),
            (4, "FINAL 5e01", "length"),
            (5, "FINAL 756273727170715d5c49", "length"),
            (5, "FINAL 4141", "invalid_source"),
            (112, "FINAL 24361e3f27", "pass"),
            (112, "FINAL 24361e3f30", "wrong_output"),
            (121, "FINAL " + CHECKS[120]["output"], "pass"),
            (121, "FINAL " + CHECKS[120]["output"][:12], "wrong_output"),
        ]:
            with self.subTest(n=n, answer=ans):
                self.assertEqual(grade(CHECKS[n - 1], ans, "stop")["grade"], want)
        self.assertEqual(grade(CHECKS[0], "FINAL c5a8a8", "length")["grade"], "truncated")
        self.assertEqual(grade(CHECKS[0], "", "refusal")["grade"], "refusal")

    def test_board(self):
        self.assertEqual(cli("verify")["board_tests"], 1361)
        r = grade(CHECKS[124], "FINAL 75624f", "stop")
        self.assertEqual((r["grade"], r["correct"], r["total"]), ("board_miss", 0, 256))
        self.assertEqual(
            grade(CHECKS[124], "FINAL " + "20" * 510 + "75624f", "stop")["grade"], "size"
        )
        self.assertEqual(native(b"u b\nO", [b"x"], board=34)[0]["output"], "78")
        self.assertEqual(native(b"u b\nO", [b"x"])[0]["status"], "source")
        case = dict(CHECKS[124], inputs=["00"], group=1)
        self.assertEqual(board_score(case, b"ubO", open_xor=True)["correct"], 0)
        with self.assertRaises(ValueError):
            board_score(CHECKS[129], b"ubO", open_xor=True)

    def test_partial_and_alignment(self):
        p = self.root / "answers.jsonl"
        p.write_text(encoded(record(1, "FINAL c5a8a8")) + "\n")
        with self.assertRaises(ValueError):
            cli("grade", p)
        result = cli("grade", p, "--partial")
        self.assertEqual((result["score"], result["passed"], result["graded"]), (None, 1, 1))
        self.assertEqual(cli("compare", p, p, "--partial")["both"], 1)
        for line in (
            record(2),
            dict(record(1), commitment="bad"),
            record(1, finish="error"),
            record(1, answer=7),
        ):
            p.write_text(encoded(line) + "\n")
            with self.assertRaises(ValueError):
                responses(p, PROMPTS, partial=True)
        p.write_text(encoded(record(1)))
        with self.assertRaises(ValueError):
            responses(p, PROMPTS, partial=True)

    def test_unresolved(self):
        a = score(
            CHECKS,
            [
                record(1, finish="timeout"),
                record(2, finish="multiple_turns"),
                record(3, finish="length"),
            ],
        )
        b = score(
            CHECKS,
            [record(1, "FINAL c5a8a8"), record(2, finish="refusal"), record(3, finish="stop")],
        )
        self.assertEqual(report(a)["graded"], 1)
        self.assertEqual(compare(a, b)["matched"], 1)
        self.assertIsNone(report(a)["score"])

    def test_local_request_boundary(self):
        for url in (
            "https://example.org/v1",
            "http://user@127.0.0.1:80/v1",
            "http://localhost:80/v1",
            "http://127.0.0.1:80/v1?q",
        ):
            with self.assertRaises(ValueError):
                runner.endpoint(url)
        config = {
            "url": "http://127.0.0.1:8080/v1",
            "model": "toy",
            "effort": "low",
            "timeout_seconds": 7200,
            "max_tokens": 32768,
        }
        with patch.object(runner.http.client, "HTTPConnection") as client:
            reply = client.return_value.getresponse.return_value
            reply.status = 200
            ch = {"finish_reason": "stop", "message": {"content": "FINAL aa"}}
            body = {"model": "toy", "choices": [ch]}
            reply.read.return_value = json.dumps(body)
            runner.request(config, PROMPTS[0]["prompt"])
            payload = json.loads(client.return_value.request.call_args.args[2])
            self.assertEqual(
                payload,
                {
                    "model": "toy",
                    "max_tokens": 32768,
                    "temperature": 0,
                    "stream": False,
                    "reasoning_effort": "low",
                    "messages": [{"role": "user", "content": PROMPTS[0]["prompt"]}],
                },
            )
            ch["message"]["tool_calls"] = ["unexpected"]
            reply.read.return_value = json.dumps(body)
            with self.assertRaises(RuntimeError):
                runner.request(config, "x")
            reply.status = 302
            with self.assertRaises(RuntimeError):
                runner.request(config, "x")

    def test_run_resume_compare(self):
        out = self.root / "a"
        args = ["run", out, "--model", "toy", "--revision", "test1"]
        with (
            redirect_stderr(io.StringIO()),
            patch.object(
                runner, "request", return_value={"answer": "FINAL c5a8a8", "finish": "stop"}
            ) as send,
        ):
            self.assertEqual(cli(*args, "--count", 1)["graded"], 1)
            with self.assertRaises(ValueError):
                cli(*args, "--max-tokens", 500, "--resume")
            self.assertEqual(cli(*args, "--resume")["graded"], 140)
            self.assertEqual(
                [x.args[1] for x in send.call_args_list], [q["prompt"] for q in PROMPTS]
            )
            self.assertEqual(cli("compare", out, out)["matched"], 140)

    def test_no_implicit_retry(self):
        args = ["run", self.root / "run", "--model", "toy", "--revision", "test1"]
        with (
            redirect_stderr(io.StringIO()),
            patch.object(runner, "request", side_effect=TimeoutError) as send,
        ):
            with self.assertRaises(TimeoutError):
                cli(*args)
            with self.assertRaises(RuntimeError):
                cli(*args, "--resume")
            self.assertEqual(send.call_count, 1)
            send.side_effect = None
            send.return_value = {"answer": "FINAL 47bf", "finish": "stop"}
            result = cli(*args, "--resume", "--skip-in-flight", "--count", 1)
            self.assertEqual(
                (result["graded"], result["passed"], result["outcomes"]["unresolved"]), (1, 1, 1)
            )
            self.assertEqual(send.call_args.args[1], PROMPTS[1]["prompt"])
