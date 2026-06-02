from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote

import requests

from tools._shared import TIMEOUT, err


OPENALEX_BASE = "https://api.openalex.org"
ARXIV_API = "https://export.arxiv.org/api/query"
ARXIV_ID_RE = re.compile(r"(?<![A-Za-z0-9])(\d{4}\.\d{4,5})(?:v\d+)?(?![A-Za-z0-9])")
DOI_RE = re.compile(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)")


def _clean(value: str) -> str:
    return " ".join((value or "").strip().split())


def _arxiv_id(value: str) -> str:
    m = ARXIV_ID_RE.search(value or "")
    return m.group(1) if m else ""


def _doi(value: str) -> str:
    m = DOI_RE.search(value or "")
    return m.group(1).rstrip(".,;") if m else ""


def _openalex_headers() -> dict[str, str]:
    headers = {"User-Agent": "AI20k-Day04-Research-Agent/1.0 (educational lab)"}
    email = os.getenv("OPENALEX_EMAIL", "")
    if email:
        headers["From"] = email          # polite pool → 10 req/s
    return headers


def _openalex_get(path: str, params: dict[str, Any]) -> requests.Response:
    resp = requests.get(
        f"{OPENALEX_BASE}/{path}",
        params=params,
        headers=_openalex_headers(),
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp


def _title_from_arxiv(arxiv_id: str) -> str | None:
    """Fetch paper title from the arXiv Atom API."""
    resp = requests.get(ARXIV_API, params={"id_list": arxiv_id, "max_results": 1}, timeout=TIMEOUT)
    if not resp.ok:
        return None
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(resp.text)
    entry = root.find("a:entry", ns)
    if entry is None:
        return None
    title_el = entry.find("a:title", ns)
    return _clean(title_el.text) if title_el is not None and title_el.text else None


_FIELDS = "id,title,cited_by_count,referenced_works_count,authorships,publication_year,doi,ids"


def _search_openalex_by_title(title: str) -> dict[str, Any] | None:
    resp = _openalex_get(
        "works",
        {"filter": f"title.search:{title}", "select": _FIELDS, "per_page": 1},
    )
    results = resp.json().get("results") or []
    return results[0] if results else None


def _get_openalex_by_doi(doi: str) -> dict[str, Any] | None:
    encoded = quote(f"https://doi.org/{doi}", safe="")
    resp = _openalex_get(f"works/{encoded}", {"select": _FIELDS})
    if resp.status_code == 404:
        return None
    return resp.json()


def _normalize(data: dict[str, Any], *, matched_by: str) -> dict[str, Any]:
    authors = [
        a.get("author", {}).get("display_name")
        for a in (data.get("authorships") or [])
    ]
    ids = data.get("ids") or {}
    return {
        "paper_id": data.get("id"),
        "title": data.get("title"),
        "authors": [a for a in authors if a],
        "year": data.get("publication_year"),
        "doi": data.get("doi"),
        "external_ids": ids,
        "citation_count": data.get("cited_by_count"),
        "referenced_works_count": data.get("referenced_works_count"),
        "matched_by": matched_by,
        "source": "OpenAlex",
    }


def count_paper_citations(paper: str = "", id_type: str = "auto") -> dict[str, Any]:
    """Return citation counts for a paper using OpenAlex.

    `paper` may be an arXiv ID/URL, DOI, or title.
    Citation counts are OpenAlex snapshots and may differ from Google Scholar.
    """
    try:
        paper = _clean(paper)
        if not paper:
            raise ValueError("paper is required")

        item: dict[str, Any] | None = None

        # ── arXiv ID path ──────────────────────────────────────────────────────
        arxiv_id = _arxiv_id(paper)
        if arxiv_id:
            title = _title_from_arxiv(arxiv_id)
            if title:
                item_data = _search_openalex_by_title(title)
                if item_data:
                    item = _normalize(item_data, matched_by=f"arxiv:{arxiv_id}→title")

        # ── DOI path ───────────────────────────────────────────────────────────
        if item is None:
            doi = _doi(paper)
            if doi:
                item_data = _get_openalex_by_doi(doi)
                if item_data:
                    item = _normalize(item_data, matched_by=f"doi:{doi}")

        # ── title search fallback ──────────────────────────────────────────────
        if item is None:
            item_data = _search_openalex_by_title(paper)
            if item_data:
                item = _normalize(item_data, matched_by="title_search")

        if item is None:
            return {
                "tool": "paper_citations",
                "paper": paper,
                "items": [],
                "citation_count": None,
                "message": "No OpenAlex match found.",
            }

        return {
            "tool": "paper_citations",
            "paper": paper,
            "source": "OpenAlex",
            "citation_count": item["citation_count"],
            "items": [item],
            "note": "Citation counts are snapshots from OpenAlex and may differ from other indexes.",
        }
    except Exception as exc:
        return err("paper_citations", exc)
