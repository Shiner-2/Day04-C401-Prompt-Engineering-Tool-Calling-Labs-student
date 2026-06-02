---
name: url_extract
implementation: extract_urls
category: local
---

# url_extract

Extracts URLs and standalone arXiv IDs from user-provided text, then classifies
each match so the agent can decide whether to call `fetch` or `paper_text`.

Use this tool only when the user asks to list, extract, or classify links/IDs.
If the user asks to read, summarize, or analyze a supplied URL, call `fetch` or
`paper_text` directly instead.

## Arguments

- `text` (string, required): text to scan.
- `include_arxiv_ids` (boolean, default `true`): include standalone arXiv IDs.

## Returns

- `items`: extracted matches with `kind`, `value`, `url`, `source`, and `suggested_tool`.
