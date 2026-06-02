---
name: paper_relations
track: team
kind: live_api
provider: Semantic Scholar Graph API
requires_env: []
inputs: [paper, relation, id_type, limit]
outputs: [items, item_count]
side_effect: false
---
# paper_relations

Lists papers that cite a known paper, or papers referenced by it. Use this for
questions like "who cites this paper?", "show citing papers", or "what papers
does it reference?"
