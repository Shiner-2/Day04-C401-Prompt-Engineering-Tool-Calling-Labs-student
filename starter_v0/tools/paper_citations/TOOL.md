---
name: paper_citations
track: team
kind: live_api
provider: Semantic Scholar Graph API
requires_env: []
inputs: [paper, id_type]
outputs: [citation_count, influential_citation_count, items]
side_effect: false
---
# paper_citations

Counts citations for a known paper using Semantic Scholar. Accepts an arXiv ID
or URL, DOI, Semantic Scholar ID/URL, or exact-ish paper title.
