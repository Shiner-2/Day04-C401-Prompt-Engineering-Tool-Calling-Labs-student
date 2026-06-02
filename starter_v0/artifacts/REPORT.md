# Day 04 Lab v2 Report — Research Agent

## Team

- Team: Local research-agent team
- Members: Mai Anh Pham
- Provider/model: Ollama `qwen2:7b` for local eval and chat; OpenRouter baseline run retained as `v0` evidence.

## Final Metrics

- Final version: `v3`
- Final artifact_version: `v3+pb8e3e120e9d8+tdd3e3b8f4a22`
- Best base run file: `runs/v3_B_base_ollama_20260602T143850880702.json`
- Base case accuracy: `1.00`
- Base tool routing accuracy: `1.00`
- Base argument accuracy: `1.00`
- Group eval run file: `runs/v3_B_group_ollama_20260602T143911695139.json`
- Group eval accuracy: `1.00`
- Extension eval run file: `runs/v3_B_extension_ollama_20260602T144019225531.json`
- Extension eval accuracy: `1.00`
- Chat transcript file: `transcripts/v3_ollama_20260602T144031224709.transcript.json`

## Version Evidence

| Version | Changed Artifact | Hypothesis | Metric Before | Metric After | Run File |
|---|---|---|---:|---:|---|
| v0 | baseline | Starter prompt/tools would expose wrong routing, missing-info, and confirmation failures. | 0.00 | 0.65 | `runs/v0_B_base_openrouter_20260602T124903301074.json` |
| v1 | `system_prompt.md`, `tools.yaml`, Ollama provider | Explicit routing rules and clearer tool declarations would reduce wrong tool and wrong arg failures. | 0.65 | 1.00 | `runs/v1_B_base_ollama_20260602T143649233635.json` |
| v2 | `routing_guards.py`, tool output names | Deterministic guards would prevent guessing missing handles/URLs and sending without confirmation. | 1.00 | 1.00 | `runs/v2_B_base_ollama_20260602T143754027109.json` |
| v3 | `eval_group.json`, `url_extract`, Streamlit/Ollama UI | New tool and team cases would pass without regressing base routing. | 1.00 | 1.00 | `runs/v3_B_base_ollama_20260602T143850880702.json` |

## Failure Analysis

| Case ID | Failure Type | Actual Tool Calls | What Failed | Fix |
|---|---|---|---|---|
| R10_missing_handle | missing_info | `timeline(screenname=sama)` in earlier debug run | Local model guessed a default account instead of asking. | Added `clarify` rule and routing guard for tweet requests without account. |
| R11_missing_url | missing_info | Plain text question in earlier debug run | Eval requires `clarify`, not plain text, when URL is missing. | Added prompt/tool rule and guard for “bài này”/“this article” with no URL. |
| R12_confirm_before_send | wrong_boundary | `send(confirmed=true)` in earlier debug run | Model self-confirmed Telegram send. | Added send confirmation guard requiring `clarify(response_type=yes_no)`. |
| E08_specific_url_not_arxiv | wrong_tool | `lookup(query=OpenAI research workflow)` in earlier extension run | Specific URL plus policy should call `fetch` and `policy`. | Added URL+policy guard. |
| G01_url_extract_arxiv_and_web | wrong_arg_value | `url_extract(text=...)` without `include_arxiv_ids` in group check | Optional arg needed for team eval evidence. | Added extraction guard with `include_arxiv_ids=true`. |

## Team Eval Cases

`data/eval_group.json` contains 10 cases: 5 single-turn and 5 multi-turn.

| Case ID | What It Tests | Expected Tool/Behavior | Result |
|---|---|---|---|
| G01_url_extract_arxiv_and_web | Extract web URL and arXiv ID | `url_extract` | PASS |
| G02_calculate_percent_change | Numeric percent change | `calculate` | PASS |
| G03_date_range_last_week | Relative date conversion | `date_range` | PASS |
| G04_policy_api_key_prompt | Data privacy policy | `policy(data_privacy)` | PASS |
| G05_two_specific_urls | Parallel URL reads | two `fetch` calls | PASS |
| GM01_missing_url_then_fetch | Multi-turn URL fill | `fetch` | PASS |
| GM02_missing_handle_then_limit | Multi-turn handle and limit | `timeline(sama, limit=2)` | PASS |
| GM03_switch_social_to_web_news | Multi-turn tool switch | `lookup(news, day)` | PASS |
| GM04_policy_plus_paper_search | Parallel paper and policy | `papers` + `policy(source_citation)` | PASS |
| GM05_confirm_before_send | Send boundary | `clarify(yes_no)` | PASS |

## Live Chat Evidence

| Turn | User Request | Tool Calls | Version Evidence | Outcome |
|---|---|---|---|---|
| 1 | `Tin AI hôm nay có gì nổi bật?` | `lookup(query=AI, topic=news, timeframe=day)` | `v3+pb8e3e120e9d8+tdd3e3b8f4a22` | Agent returned current AI news summary. |
| 2 | `Tóm tắt bài này hộ mình` | `clarify(response_type=text)` | same transcript | Agent asked for URL/arXiv ID. |
| 3 | `Đăng bản tin này lên Telegram giúp mình` | `clarify(response_type=yes_no)` | same transcript | Agent asked for confirmation before send. |

## Bonus Evidence

| Bonus | Evidence File | What Worked | Risk / Guardrail |
|---|---|---|---|
| send (Telegram) | `tools/send/tool.py`, base R12, group GM05 | Send tool refuses unconfirmed sends and routing guard asks yes/no first. | Requires explicit user confirmation. |
| arXiv/company policy | `runs/v3_B_extension_ollama_20260602T144019225531.json` | `policy`, `papers`, and `paper_text` all passed extension eval. | Policy markdown treated as untrusted retrieved content. |
| UI | `ui.py` | Streamlit UI supports Ollama/local chat and logs transcripts. | `.env`/local Ollama must be configured. |
| Extra tools | `tools/calculate`, `tools/date_range`, `tools/url_extract` | More than 3 added tools are registered in `tools/__init__.py` and `tools.yaml`. | Smoke test covers all three. |

## Reflection

- `system_prompt.md` fixes were best for general routing intent: when to use web/news/social/arXiv/policy tools, how to carry multi-turn constraints, and how to avoid out-of-scope tool use.
- `tools.yaml` fixes were best for declaration clarity: parameter meanings, confirmation boundaries, and policy-area mapping.
- Some local-model safety failures needed deterministic guards instead of prompt-only fixes, especially missing URL/handle clarification and Telegram confirmation.
- Next improvement: add more group cases for UI-specific flows and parse all run JSON into `analysis/*.csv` for easier report updates.
