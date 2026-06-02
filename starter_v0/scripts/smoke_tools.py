from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from env_loader import load_lab_env
from tools import TOOL_FUNCTIONS


def compact(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    result = dict(value)
    for key in ("items", "results"):
        if key in result:
            values = result.get(key) or []
            result[f"{key}_count"] = len(values)
            result[key] = values[:1]
    return result


def run_smoke_tests(include_expensive: bool) -> dict[str, Any]:
    tests: list[tuple[str, Callable[[], Any]]] = [
        ("clarify", lambda: TOOL_FUNCTIONS["clarify"]("Which account?", response_type="text")),
        (
            "format",
            lambda: TOOL_FUNCTIONS["format"](
                [{"title": "A", "summary": "Example item", "url": "https://example.com", "source": "example.com"}],
                template="brief",
                headline="Smoke",
            ),
        ),
        ("send_unconfirmed", lambda: TOOL_FUNCTIONS["send"]("Smoke test only", confirmed=False)),
        ("policy", lambda: TOOL_FUNCTIONS["policy"]("API key customer data prompt", policy_area="data_privacy", top_k=2)),
        ("lookup", lambda: TOOL_FUNCTIONS["lookup"]("OpenAI", topic="general", timeframe="week", max_results=1)),
        ("fetch", lambda: TOOL_FUNCTIONS["fetch"]("https://example.com")),
        ("timeline", lambda: TOOL_FUNCTIONS["timeline"]("sama", limit=1)),
        ("social_search", lambda: TOOL_FUNCTIONS["social_search"]("OpenAI", limit=1)),
        ("papers", lambda: TOOL_FUNCTIONS["papers"]("AI agent evaluation", max_results=1)),
        ("paper_citations", lambda: TOOL_FUNCTIONS["paper_citations"]("1706.03762", id_type="arxiv")),
        ("paper_relations", lambda: TOOL_FUNCTIONS["paper_relations"]("1706.03762", relation="citations", limit=1)),
        ("calculate", lambda: TOOL_FUNCTIONS["calculate"]("(120 - 95) / 95 * 100", operation="expression")),
        ("date_range", lambda: TOOL_FUNCTIONS["date_range"]("last_7_days", current_date="2026-06-02")),
        (
            "url_extract",
            lambda: TOOL_FUNCTIONS["url_extract"](
                "Read https://openai.com/research/ and arXiv 1706.03762 plus https://arxiv.org/abs/2503.12687v1"
            ),
        ),
    ]
    if include_expensive:
        tests.append(("paper_text", lambda: TOOL_FUNCTIONS["paper_text"]("1706.03762", max_pages=1, max_chars=1500)))

    results: dict[str, Any] = {}
    for name, fn in tests:
        print(f"RUN {name}", file=sys.stderr, flush=True)
        try:
            results[name] = compact(fn())
        except Exception as exc:
            results[name] = {"error": type(exc).__name__, "message": str(exc)}
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test all registered local tools.")
    parser.add_argument("--include-expensive", action="store_true", help="Also download and parse an arXiv PDF.")
    args = parser.parse_args()

    load_lab_env(ROOT)
    print(json.dumps(run_smoke_tests(args.include_expensive), ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
