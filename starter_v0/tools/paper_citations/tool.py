from __future__ import annotations

import os
import re
import time
from typing import Any
from urllib.parse import quote

import requests

from tools._shared import TIMEOUT, err


SEMANTIC_SCHOLAR_GRAPH_URL = "https://api.semanticscholar.org/graph/v1"
FIELDS = ",".join([
    "paperId",
    "externalIds",
    "title",
    "authors",
    "year",
    "venue",
    "url",
    "citationCount",
    "influentialCitationCount",
])


def _clean(value: str) -> str:
    return " ".join((value or "").strip().split())


def _arxiv_id(value: str) -> str:
    match = re.search(r"(?<![A-Za-z0-9])(\d{4}\.\d{4,5})(?:v\d+)?(?![A-Za-z0-9])", value or "")
    return match.group(1) if match else ""


def _doi(value: str) -> str:
    match = re.search(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", value or "")
    return match.group(1).rstrip(".,;") if match else ""


def _semantic_scholar_id(value: str) -> str:
    match = re.search(r"semanticscholar\.org/(?:paper|CorpusID:)?/([A-Fa-f0-9]{40}|CorpusID:\d+)", value or "")
    if match:
        return match.group(1)
    stripped = _clean(value)
    if re.fullmatch(r"[A-Fa-f0-9]{40}", stripped) or re.fullmatch(r"CorpusID:\d+", stripped):
        return stripped
    return ""


def _paper_lookup_id(paper: str, id_type: str) -> str | None:
    if id_type == "arxiv":
        arxiv_id = _arxiv_id(paper)
        return f"arXiv:{arxiv_id}" if arxiv_id else None
    if id_type == "doi":
        doi = _doi(paper)
        return f"DOI:{doi}" if doi else None
    if id_type == "semantic_scholar":
        return _semantic_scholar_id(paper) or None
    if id_type == "auto":
        arxiv_id = _arxiv_id(paper)
        if arxiv_id:
            return f"arXiv:{arxiv_id}"
        doi = _doi(paper)
        if doi:
            return f"DOI:{doi}"
        semantic_id = _semantic_scholar_id(paper)
        if semantic_id:
            return semantic_id
    return None


def _normalize_paper(data: dict[str, Any], *, matched_by: str) -> dict[str, Any]:
    authors = data.get("authors") or []
    external_ids = data.get("externalIds") or {}
    return {
        "paper_id": data.get("paperId"),
        "title": data.get("title"),
        "authors": [author.get("name") for author in authors if author.get("name")],
        "year": data.get("year"),
        "venue": data.get("venue"),
        "url": data.get("url"),
        "external_ids": external_ids,
        "citation_count": data.get("citationCount"),
        "influential_citation_count": data.get("influentialCitationCount"),
        "matched_by": matched_by,
    }


def _get_by_id(lookup_id: str) -> dict[str, Any]:
    url = f"{SEMANTIC_SCHOLAR_GRAPH_URL}/paper/{quote(lookup_id, safe=':')}"
    response = _semantic_scholar_get(url, params={"fields": FIELDS})
    return response.json()


def _search_by_title(title: str) -> dict[str, Any] | None:
    response = _semantic_scholar_get(
        f"{SEMANTIC_SCHOLAR_GRAPH_URL}/paper/search",
        params={"query": title, "limit": 1, "fields": FIELDS},
    )
    data = response.json()
    results = data.get("data") or []
    return results[0] if results else None


def _semantic_scholar_headers() -> dict[str, str]:
    headers = {"User-Agent": "AI20k-Day04-Research-Agent/1.0 (educational lab)"}
    api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
    if api_key:
        headers["x-api-key"] = api_key
    return headers


def _semantic_scholar_get(url: str, *, params: dict[str, Any]) -> requests.Response:
    last_response: requests.Response | None = None
    for attempt in range(5):
        response = requests.get(url, params=params, headers=_semantic_scholar_headers(), timeout=TIMEOUT)
        last_response = response
        if response.status_code != 429:
            response.raise_for_status()
            return response
        retry_after = response.headers.get("Retry-After")
        if retry_after and retry_after.isdigit():
            delay = min(int(retry_after), 60)
        else:
            delay = min(2 ** (attempt + 1), 30)  # 2, 4, 8, 16, 30s
        time.sleep(delay)
    raise RuntimeError(
        "Semantic Scholar rate limit (429) — too many requests. "
        "Add SEMANTIC_SCHOLAR_API_KEY to .env for a higher limit, or wait a minute and retry."
    )


def count_paper_citations(paper: str = "", id_type: str = "auto") -> dict[str, Any]:
    """Return citation counts for a paper using Semantic Scholar.

    `paper` may be an arXiv ID/URL, DOI/DOI URL, Semantic Scholar ID/URL, or title.
    Citation counts are provider snapshots and may differ from Google Scholar.
    """
    try:
        paper = _clean(paper)
        if not paper:
            raise ValueError("paper is required")
        if id_type not in {"auto", "arxiv", "doi", "semantic_scholar", "title"}:
            id_type = "auto"

        lookup_id = _paper_lookup_id(paper, id_type)
        if lookup_id:
            data = _get_by_id(lookup_id)
            item = _normalize_paper(data, matched_by=lookup_id)
        else:
            data = _search_by_title(paper)
            if data is None:
                return {
                    "tool": "paper_citations",
                    "paper": paper,
                    "items": [],
                    "citation_count": None,
                    "message": "No Semantic Scholar match found.",
                }
            item = _normalize_paper(data, matched_by="title_search")

        return {
            "tool": "paper_citations",
            "paper": paper,
            "source": "Semantic Scholar Graph API",
            "citation_count": item["citation_count"],
            "influential_citation_count": item["influential_citation_count"],
            "items": [item],
            "note": "Citation counts are snapshots from Semantic Scholar and may differ from other indexes.",
        }
    except Exception as exc:
        return err("paper_citations", exc)
