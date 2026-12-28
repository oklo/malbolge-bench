"""Sequential local chat completions. Never retry a possibly delivered request."""

import http.client
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from . import VERSION
from .suite import QUESTIONS, encoded, load, responses


def endpoint(url):
    loc = urlsplit(url)
    if (
        loc.scheme != "http"
        or loc.hostname not in ("127.0.0.1", "::1")
        or loc.username is not None
        or loc.password is not None
        or loc.query
        or loc.fragment
        or loc.path.rstrip("/") != "/v1"
        or not loc.port
    ):
        raise ValueError("Use http://127.0.0.1:PORT/v1 or http://[::1]:PORT/v1")
    return loc.hostname, loc.port


def request(config, prompt):
    payload = {
        "model": config["model"],
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": config["max_tokens"],
        "stream": False,
    }
    if config["effort"] != "default":
        payload["reasoning_effort"] = config["effort"]
    # No proxy environment, credentials, redirects, file access or tool callbacks.
    conn = http.client.HTTPConnection(*endpoint(config["url"]), timeout=config["timeout_seconds"])
    try:
        conn.request(
            "POST",
            "/v1/chat/completions",
            encoded(payload).encode(),
            {"Content-Type": "application/json"},
        )
        reply = conn.getresponse()
        if reply.status != 200:
            raise RuntimeError(f"Model endpoint returned HTTP {reply.status}")
        raw = reply.read(2_000_001)
        if len(raw) > 2_000_000:
            raise RuntimeError("Oversized server response")
        body = json.loads(raw)
    finally:
        conn.close()
    if body.get("model") != config["model"] or len(body["choices"]) != 1:
        raise RuntimeError("Model identity or sample count mismatch")
    choice = body["choices"][0]
    msg = choice["message"]
    finish = choice["finish_reason"]
    if msg.get("tool_calls") or msg.get("function_call") or finish not in ("stop", "length"):
        raise RuntimeError("Unexpected model activity or termination")
    text = msg.get("content")
    if msg.get("refusal") and finish == "stop":
        text, finish = msg["refusal"], "refusal"
    if text is None and finish == "length":
        text = ""
    if not isinstance(text, str):
        raise ValueError("Missing model content")
    return {"answer": text, "finish": finish, "usage": body.get("usage")}


def run(
    out: Path,
    *,
    model,
    revision,
    url,
    effort="default",
    resume=False,
    count=None,
    max_tokens=32768,
    timeout=7200,
    skip_in_flight=False,
):
    endpoint(url)
    if count is not None and count < 1:
        raise ValueError("Positive count required")
    if not 1 <= max_tokens <= 1048576 or timeout <= 0 or not model.strip() or not revision.strip():
        raise ValueError("Check model, revision, token limit and timeout")
    cases, _ = load()
    commitment = QUESTIONS
    config = {
        "version": VERSION,
        "commitment": commitment,
        "model": model,
        "revision": revision,
        "url": url,
        "effort": effort,
        "temperature": 0,
        "max_tokens": max_tokens,
        "timeout_seconds": timeout,
    }
    settings = out / "settings.json"
    answers = out / "answers.jsonl"
    pending = out / "in-flight"
    if skip_in_flight and not resume:
        raise ValueError("--skip-in-flight requires --resume")
    if not resume:
        out.mkdir(parents=True, mode=0o700, exist_ok=False)
        settings.write_text(encoded(config) + "\n", encoding="utf-8")
        answers.touch(mode=0o600, exist_ok=False)
    if json.loads(settings.read_bytes()) != config:
        raise ValueError("Run configuration changed")
    # Exclusive ownership prevents concurrent resume attempts.
    lock = out / "active"
    lock.touch(mode=0o600, exist_ok=False)
    try:
        n = len(responses(answers, cases, partial=True))
        if skip_in_flight:
            if n == len(cases) or not pending.exists() or pending.read_text() != cases[n]["id"]:
                raise ValueError("No matching unanswered request. Check the saved run.")
            row = {
                "id": cases[n]["id"],
                "commitment": commitment,
                "answer": "",
                "finish": "unresolved",
            }
            with answers.open("ab") as log:
                append(log, row)
            pending.unlink()
            n += 1
        if pending.exists():
            raise RuntimeError("Unresolved request. Read docs/running.md before resuming.")
        stop = len(cases) if count is None else min(len(cases), n + count)
        with answers.open("ab") as log:
            for index in range(n, stop):
                case = cases[index]
                with pending.open("x") as flag:
                    flag.write(case["id"])
                    flag.flush()
                    os.fsync(flag.fileno())
                start = time.monotonic()
                row = request(config, case["prompt"])
                row.update(
                    id=case["id"], commitment=commitment, seconds=round(time.monotonic() - start, 3)
                )
                append(log, row)
                pending.unlink()
                print(f"{index + 1}/{len(cases)} recorded", file=sys.stderr, flush=True)
    finally:
        lock.unlink()


def append(log, row):
    log.write((encoded(row) + "\n").encode())
    log.flush()
    os.fsync(log.fileno())
