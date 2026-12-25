#!/usr/bin/env python3
"""Fast 4-gate quality & latency smoke test for local OpenAI-compatible servers.

Uses only the Python 3 standard library (no pip installs required). Runs:
  1. Math parity (`17 * 23` -> expects `391`, temperature=0)
  2. Short Needle-in-a-Haystack (exact recall of `BENCH-NEEDLE-7391` at 50%)
  3. SSE streaming check (measures wall TTFT in ms)
  4. Structured JSON output check (parses JSON and checks required keys)

Outputs a copy-pasteable Markdown summary table ready for GitHub issues.

License: MIT
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any

NEEDLE_CODE = "BENCH-NEEDLE-7391"
FILLER_LINE = (
    "Local inference benchmarks depend on memory bandwidth, driver stability, "
    "context length, cache residency, and careful verification of outputs. "
)


def _post_json(url: str, payload: dict[str, Any], api_key: str, timeout: float) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_content(resp: dict[str, Any]) -> str:
    choices = resp.get("choices") or []
    if not choices:
        return ""
    msg = choices[0].get("message") or {}
    return str(msg.get("content") or "").strip()


def run_math_gate(url: str, model: str, api_key: str, timeout: float) -> dict[str, Any]:
    t0 = time.perf_counter()
    resp = _post_json(
        url,
        {
            "model": model,
            "temperature": 0,
            "max_tokens": 64,
            "messages": [
                {"role": "user", "content": "What is 17 * 23? Reply with the number only."}
            ],
        },
        api_key,
        timeout,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    text = _extract_content(resp)
    usage = resp.get("usage") or {}
    ok = "391" in text
    return {
        "gate": "Math parity (`17 * 23`)",
        "passed": ok,
        "detail": f"`{text[:40]}` ({elapsed_ms:.0f} ms, out={usage.get('completion_tokens', '?')})",
    }


def run_niah_gate(
    url: str, model: str, api_key: str, timeout: float, repeats: int
) -> dict[str, Any]:
    half = max(10, repeats // 2)
    haystack = (
        (FILLER_LINE * half)
        + f"\nIMPORTANT RECORD: The verification code is {NEEDLE_CODE}.\n"
        + (FILLER_LINE * half)
    )
    prompt = (
        f"{haystack}\n\n"
        "Question: What is the exact verification code mentioned in the text above? "
        "Reply with the code only."
    )
    t0 = time.perf_counter()
    resp = _post_json(
        url,
        {
            "model": model,
            "temperature": 0,
            "max_tokens": 64,
            "messages": [{"role": "user", "content": prompt}],
        },
        api_key,
        timeout,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    text = _extract_content(resp)
    usage = resp.get("usage") or {}
    prompt_toks = usage.get("prompt_tokens", "?")
    ok = NEEDLE_CODE in text
    return {
        "gate": f"Short NIAH (`~{prompt_toks}` tok)",
        "passed": ok,
        "detail": f"`{text[:40]}` ({elapsed_ms:.0f} ms)",
    }


def run_sse_gate(url: str, model: str, api_key: str, timeout: float) -> dict[str, Any]:
    payload = {
        "model": model,
        "temperature": 0,
        "max_tokens": 48,
        "stream": True,
        "messages": [
            {"role": "user", "content": "Write one short sentence greeting the Arc B580 community."}
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Accept": "text/event-stream",
        },
    )
    t0 = time.perf_counter()
    ttft_ms: float | None = None
    chunks: list[str] = []
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            body = line[5:].strip()
            if body == "[DONE]":
                break
            try:
                evt = json.loads(body)
            except json.JSONDecodeError:
                continue
            delta = ((evt.get("choices") or [{}])[0]).get("delta") or {}
            piece = delta.get("content")
            if piece:
                if ttft_ms is None:
                    ttft_ms = (time.perf_counter() - t0) * 1000.0
                chunks.append(str(piece))
    total_ms = (time.perf_counter() - t0) * 1000.0
    text = "".join(chunks).strip()
    ok = ttft_ms is not None and bool(text)
    ttft_str = f"{ttft_ms:.1f} ms" if ttft_ms is not None else "none"
    return {
        "gate": "SSE streaming TTFT",
        "passed": ok,
        "detail": f"TTFT `{ttft_str}`, total `{total_ms:.0f} ms`",
    }


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.S | re.I)
    return match.group(1).strip() if match else cleaned


def run_json_gate(url: str, model: str, api_key: str, timeout: float) -> dict[str, Any]:
    t0 = time.perf_counter()
    resp = _post_json(
        url,
        {
            "model": model,
            "temperature": 0,
            "max_tokens": 128,
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Return ONLY a valid JSON object with keys "
                        '"status" (string "ok"), "gpu" (string "Arc B580"), '
                        'and "count" (integer 3). No prose.'
                    ),
                }
            ],
        },
        api_key,
        timeout,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    text = _strip_code_fences(_extract_content(resp))
    try:
        parsed = json.loads(text)
        required = {"status", "gpu", "count"}
        ok = isinstance(parsed, dict) and required.issubset(parsed.keys())
        detail = f"valid JSON ({elapsed_ms:.0f} ms)" if ok else f"missing keys ({elapsed_ms:.0f} ms)"
    except json.JSONDecodeError:
        ok = False
        detail = f"invalid JSON `{text[:40]}` ({elapsed_ms:.0f} ms)"
    return {
        "gate": "Structured JSON output",
        "passed": ok,
        "detail": detail,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fast 4-gate smoke test for local OpenAI-compatible LLM servers."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8080/v1",
        help="OpenAI-compatible base URL (default: http://127.0.0.1:8080/v1).",
    )
    parser.add_argument("--model", required=True, help="Model ID exposed by the server.")
    parser.add_argument(
        "--api-key",
        default="local",
        help="API key header value (default: local).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=180.0,
        help="Per-request timeout in seconds (default: 180).",
    )
    parser.add_argument(
        "--haystack-repeats",
        type=int,
        default=140,
        help="Number of filler sentence repetitions for the short NIAH check (default: 140).",
    )
    parser.add_argument(
        "--json-out",
        help="Optional path to save raw JSON results.",
    )
    args = parser.parse_args()

    url = args.base_url.rstrip("/") + "/chat/completions"
    checks = [
        lambda: run_math_gate(url, args.model, args.api_key, args.timeout),
        lambda: run_niah_gate(url, args.model, args.api_key, args.timeout, args.haystack_repeats),
        lambda: run_sse_gate(url, args.model, args.api_key, args.timeout),
        lambda: run_json_gate(url, args.model, args.api_key, args.timeout),
    ]

    results: list[dict[str, Any]] = []
    for fn in checks:
        try:
            results.append(fn())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            results.append({"gate": "Request error", "passed": False, "detail": str(exc)})

    passed_count = sum(1 for r in results if r["passed"])
    print(f"### Quick Quality Smoke Test — `{args.model}` ({passed_count}/{len(results)} passed)\n")
    print("| Gate | Result | Detail |")
    print("|---|---|---|")
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"| {r['gate']} | **{status}** | {r['detail']} |")

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"model": args.model, "passed": passed_count, "results": results}, fh, indent=2)

    return 0 if passed_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
