from __future__ import annotations

import os
import re
import time
from typing import Any
from urllib.parse import quote

import requests

from tools._shared import TIMEOUT, err


SEMANTIC_SCHOLAR_GRAPH_URL = "https://api.semanticscholar.org/graph/v1"
_ARXIV_ID_RE = re.compile(r"(?<![A-Za-z0-9])(\d{4}\.\d{4,5})(?:v\d+)?(?![A-Za-z0-9])")
_DOI_RE = re.compile(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)")


def _semantic_scholar_headers() -> dict[str, str]:
    headers = {"User-Agent": "AI20k-Day04-Research-Agent/1.0 (educational lab)"}
    api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
    if api_key:
        headers["x-api-key"] = api_key
    return headers


def _semantic_scholar_get(url: str, *, params: dict[str, Any]) -> requests.Response:
    for attempt in range(5):
        response = requests.get(url, params=params, headers=_semantic_scholar_headers(), timeout=TIMEOUT)
        if response.status_code != 429:
            response.raise_for_status()
            return response
        retry_after = response.headers.get("Retry-After")
        delay = min(int(retry_after), 60) if (retry_after and retry_after.isdigit()) else min(2 ** (attempt + 1), 30)
        time.sleep(delay)
    raise RuntimeError(
        "Semantic Scholar rate limit (429). Add SEMANTIC_SCHOLAR_API_KEY to .env for higher limits."
    )


def _paper_lookup_id(paper: str, id_type: str) -> str | None:
    if id_type == "arxiv":
        m = _ARXIV_ID_RE.search(paper)
        return f"arXiv:{m.group(1)}" if m else None
    if id_type == "doi":
        m = _DOI_RE.search(paper)
        return f"DOI:{m.group(1).rstrip('.,;')}" if m else None
    if id_type == "auto":
        m = _ARXIV_ID_RE.search(paper)
        if m:
            return f"arXiv:{m.group(1)}"
        m = _DOI_RE.search(paper)
        if m:
            return f"DOI:{m.group(1).rstrip('.,;')}"
    return None


COMMON_PAPER_FIELDS = ",".join([
    "paperId",
    "externalIds",
    "title",
    "authors",
    "year",
    "venue",
    "url",
    "citationCount",
])


def _paper_item(data: dict[str, Any]) -> dict[str, Any]:
    authors = data.get("authors") or []
    return {
        "paper_id": data.get("paperId"),
        "title": data.get("title"),
        "authors": [author.get("name") for author in authors if author.get("name")],
        "year": data.get("year"),
        "venue": data.get("venue"),
        "url": data.get("url"),
        "external_ids": data.get("externalIds") or {},
        "citation_count": data.get("citationCount"),
    }


def _relation_fields(relation: str) -> str:
    prefix = "citingPaper" if relation == "citations" else "citedPaper"
    return ",".join([
        "contexts",
        "intents",
        "isInfluential",
        *(f"{prefix}.{field}" for field in COMMON_PAPER_FIELDS.split(",")),
    ])


def paper_relations(
    paper: str = "",
    relation: str = "citations",
    id_type: str = "auto",
    limit: int = 5,
) -> dict[str, Any]:
    """List citing papers or referenced papers for one known paper."""
    try:
        if not paper or not paper.strip():
            raise ValueError("paper is required")
        relation = relation if relation in {"citations", "references"} else "citations"
        id_type = id_type if id_type in {"auto", "arxiv", "doi", "semantic_scholar"} else "auto"
        limit = max(1, min(int(limit or 5), 20))
        lookup_id = _paper_lookup_id(paper, id_type)
        if not lookup_id:
            raise ValueError("Use an arXiv ID/URL, DOI, or Semantic Scholar ID/URL for paper_relations.")

        endpoint = "citations" if relation == "citations" else "references"
        response = _semantic_scholar_get(
            f"{SEMANTIC_SCHOLAR_GRAPH_URL}/paper/{quote(lookup_id, safe=':')}/{endpoint}",
            params={"fields": _relation_fields(relation), "limit": limit},
        )
        data = response.json()
        source_key = "citingPaper" if relation == "citations" else "citedPaper"
        items = []
        for row in data.get("data") or []:
            paper_data = row.get(source_key) or {}
            if not paper_data:
                continue
            item = _paper_item(paper_data)
            item.update({
                "contexts": row.get("contexts") or [],
                "intents": row.get("intents") or [],
                "is_influential": row.get("isInfluential"),
            })
            items.append(item)

        return {
            "tool": "paper_relations",
            "paper": paper,
            "relation": relation,
            "source": "Semantic Scholar Graph API",
            "items": items,
            "item_count": len(items),
            "next": data.get("next"),
            "note": "Semantic Scholar relation lists are sampled/paginated snapshots.",
        }
    except Exception as exc:
        return err("paper_relations", exc)
