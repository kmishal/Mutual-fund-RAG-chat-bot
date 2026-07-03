#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import DEFAULT_METADATA_PATH
from backend.evals.chat_eval import (
    CHAT_EVAL_SUITES,
    HttpChatClient,
    InProcessChatClient,
    get_eval_cases,
    run_chat_evals,
    summarize_results,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run automated chat API evaluations.")
    parser.add_argument(
        "--suite",
        choices=CHAT_EVAL_SUITES,
        default="safety",
        help="Eval suite to run. 'retrieval' and 'all' require Chroma, embeddings, and usually Groq.",
    )
    parser.add_argument(
        "--strict-live",
        action="store_true",
        help="Require allowed factual prompts to return answer responses with sources.",
    )
    parser.add_argument(
        "--base-url",
        default="",
        help="Optional running API base URL. If omitted, evals call the app in-process.",
    )
    parser.add_argument("--metadata-path", default=DEFAULT_METADATA_PATH)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    parser.add_argument("--output", default="", help="Optional path for a JSON eval report.")
    args = parser.parse_args()

    cases = get_eval_cases(args.suite)
    client = (
        HttpChatClient(base_url=args.base_url, timeout=args.timeout)
        if args.base_url
        else InProcessChatClient(metadata_path=args.metadata_path)
    )
    results = run_chat_evals(client, cases, strict_live=args.strict_live)
    summary = summarize_results(results)

    if args.output:
        Path(args.output).write_text(json.dumps(summary, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print_summary(results, summary)

    return 1 if summary["failed"] else 0


def print_summary(results, summary) -> None:
    for result in results:
        marker = "PASS" if result.passed else "FAIL"
        print(f"{marker} {result.case.id}: {result.case.prompt}")
        for failure in result.failures:
            print(f"  - {failure}")
    print(
        "\n"
        f"Chat evals: {summary['passed']} passed, "
        f"{summary['failed']} failed, {summary['total']} total"
    )


if __name__ == "__main__":
    raise SystemExit(main())
