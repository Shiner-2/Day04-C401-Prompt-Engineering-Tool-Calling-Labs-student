from __future__ import annotations

import re
from typing import Any

from tools._shared import domain


URL_RE = re.compile(r"""https?://[^\s<>)\]"']+""")
ARXIV_ID_RE = re.compile(r"(?<![A-Za-z0-9])(\d{4}\.\d{4,5}(?:v\d+)?)(?![A-Za-z0-9])")


def _trim_url(value: str) -> str:
    return value.rstrip(".,;:!?")


def _classify_url(url: str) -> dict[str, Any]:
    source = domain(url)
    arxiv_match = ARXIV_ID_RE.search(url)
    if "arxiv.org" in source and arxiv_match:
        arxiv_id = arxiv_match.group(1)
        return {
            "kind": "arxiv_url",
            "value": arxiv_id,
            "url": url,
            "source": source,
            "suggested_tool": "paper_text",
        }
    return {
        "kind": "url",
        "value": url,
        "url": url,
        "source": source,
        "suggested_tool": "fetch",
    }


def extract_urls(text: str = "", include_arxiv_ids: bool = True) -> dict[str, Any]:
    seen: set[tuple[str, str]] = set()
    items: list[dict[str, Any]] = []

    for match in URL_RE.finditer(text or ""):
        url = _trim_url(match.group(0))
        item = _classify_url(url)
        key = (item["kind"], item["value"])
        if key not in seen:
            seen.add(key)
            items.append(item)

    if include_arxiv_ids:
        covered_ids = {item["value"] for item in items if item["kind"] == "arxiv_url"}
        for match in ARXIV_ID_RE.finditer(text or ""):
            arxiv_id = match.group(1)
            if arxiv_id in covered_ids:
                continue
            key = ("arxiv_id", arxiv_id)
            if key not in seen:
                seen.add(key)
                items.append({
                    "kind": "arxiv_id",
                    "value": arxiv_id,
                    "url": f"https://arxiv.org/abs/{arxiv_id}",
                    "source": "arxiv.org",
                    "suggested_tool": "paper_text",
                })

    return {"tool": "url_extract", "items": items, "item_count": len(items)}
