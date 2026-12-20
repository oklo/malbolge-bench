"""Sequential local chat completions. Never retry a possibly delivered request."""

import http.client
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

from . import VERSION
from .prompts import question
from .suite import encoded, load, responses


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
        "max_tokens": 4096,
        "stream": False,
    }
    if config["effort"] != "default":
        payload["reasoning_effort"] = config["effort"]
    # No proxy environment, credentials, redirects, file access or tool callbacks.
    conn = http.client.HTTPConnection(*endpoint(config["url"]), timeout=300)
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
    if text is None and finish == "length":
        text = ""
    if not isinstance(text, str):
        raise TypeError("Missing model content")
    return {"answer": text, "finish": finish, "usage": body.get("usage")}


def run(
    suite: Path, out: Path, *, model, revision, url, effort="default", resume=False, count=None
):
    endpoint(url)
    if count is not None and count < 1:
        raise ValueError("Positive count required")
    cases, commitment = load(suite)
    config = {
        "version": VERSION,
        "commitment": commitment,
        "model": model,
        "revision": revision,
        "url": url,
        "effort": effort,
        "temperature": 0,
        "max_tokens": 4096,
        "timeout_seconds": 300,
    }
    settings = out / "settings.json"
    answers = out / "answers.jsonl"
    pending = out / "in-flight"
    if not resume:
        out.mkdir(parents=True, mode=0o700, exist_ok=False)
        settings.write_text(encoded(config) + "\n", encoding="utf-8")
        answers.touch(mode=0o600, exist_ok=False)
    if json.loads(settings.read_bytes()) != config:
        raise ValueError("Run configuration changed")
    if pending.exists():
        raise RuntimeError("Unresolved request. Preserve this run and investigate before scoring.")
    # Exclusive ownership prevents concurrent resume attempts.
    lock = out / "active"
    lock.touch(mode=0o600, exist_ok=False)
    try:
        n = len(responses(answers, cases, commitment, partial=True))
        stop = len(cases) if count is None else min(len(cases), n + count)
        with answers.open("ab") as log:
            for index in range(n, stop):
                case = cases[index]
                with pending.open("x") as flag:
                    flag.write(case["id"])
                    flag.flush()
                    os.fsync(flag.fileno())
                start = time.monotonic()
                row = request(config, question(case))
                row.update(
                    id=case["id"], commitment=commitment, seconds=round(time.monotonic() - start, 3)
                )
                log.write((encoded(row) + "\n").encode())
                log.flush()
                os.fsync(log.fileno())
                pending.unlink()
                print(f"{index + 1}/{len(cases)} recorded", flush=True)
    finally:
        lock.unlink()
