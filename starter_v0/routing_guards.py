from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from providers.base import ToolCall


URL_RE = re.compile(r"https?://\S+")
ARXIV_ID_RE = re.compile(r"(?<![A-Za-z0-9])\d{4}\.\d{4,5}(?:v\d+)?(?![A-Za-z0-9])")


@dataclass
class GuardResult:
    text: str | None = None
    tool_calls: list[ToolCall] | None = None


def _combined_user_text(messages: list[dict[str, str]]) -> str:
    return "\n".join(msg.get("content", "") for msg in messages if msg.get("role") == "user")


def _latest_user_text(messages: list[dict[str, str]]) -> str:
    for msg in reversed(messages):
        if msg.get("role") == "user":
            return msg.get("content", "")
    return ""


def _fold(value: str) -> str:
    return value.lower()


def _has_url_or_arxiv(text: str) -> bool:
    return bool(URL_RE.search(text) or ARXIV_ID_RE.search(text))


def _urls(text: str) -> list[str]:
    seen: set[str] = set()
    values: list[str] = []
    for match in URL_RE.finditer(text):
        url = match.group(0).rstrip(".,;:!?")
        if url not in seen:
            seen.add(url)
            values.append(url)
    return values


def _wants_url_extraction(text: str) -> bool:
    folded = _fold(text)
    return any(term in folded for term in ("extract", "trích xuất", "trich xuat", "liệt kê", "liet ke", "classify", "phân loại", "phan loai"))


def _wants_url_read(text: str) -> bool:
    folded = _fold(text)
    return any(term in folded for term in ("read", "đọc", "doc", "summarize", "tóm tắt", "tom tat", "bài này", "bai nay", "link đó", "link do"))


def _wants_paper_citation_count(text: str) -> bool:
    folded = _fold(text)
    return any(term in folded for term in ("citation count", "how many citations", "how many cites", "number of citations", "bao nhiêu citation", "bao nhieu citation", "bao nhiêu trích dẫn", "bao nhieu trich dan", "số citation", "so citation"))


def _wants_paper_relations(text: str) -> str | None:
    folded = _fold(text)
    if any(term in folded for term in ("citing papers", "papers cite", "papers that cite", "who cites", "cited by", "bài nào cite", "bai nao cite")):
        return "citations"
    if any(term in folded for term in ("references", "bibliography", "paper cites", "papers it cites", "reference list", "tài liệu tham khảo", "tai lieu tham khao")):
        return "references"
    return None


def _policy_area(text: str) -> str:
    folded = _fold(text)
    if any(term in folded for term in ("source", "citation", "trích dẫn", "trich dan", "arxiv", "viral", "fact")):
        return "source_citation"
    if any(term in folded for term in ("api key", "customer", "pii", "privacy", "dữ liệu", "du lieu")):
        return "data_privacy"
    if any(term in folded for term in ("send", "post", "publish", "telegram", "gửi", "gui", "đăng", "dang")):
        return "external_publishing"
    if any(term in folded for term in ("research workflow", "workflow", "ai research")):
        return "ai_research"
    if "tool" in folded:
        return "tool_usage"
    return "all"


def _is_explicit_send_confirmation(text: str) -> bool:
    folded = _fold(text)
    confirmation_words = (
        "confirm",
        "confirmed",
        "yes",
        "ok send",
        "send it",
        "post it",
        "go ahead",
        "xác nhận",
        "xac nhan",
        "đồng ý",
        "dong y",
        "cứ gửi",
        "cu gui",
        "cứ đăng",
        "cu dang",
        "gửi đi",
        "gui di",
        "đăng đi",
        "dang di",
    )
    return any(word in folded for word in confirmation_words)


def apply_routing_guard(messages: list[dict[str, str]]) -> GuardResult | None:
    latest = _latest_user_text(messages)
    combined = _combined_user_text(messages)
    folded_latest = _fold(latest)
    asks_policy = "policy" in folded_latest or "chính sách" in folded_latest or "chinh sach" in folded_latest

    if any(phrase in folded_latest for phrase in ("bạn là gì", "ban la gi", "what are you", "what can you do", "làm được những gì", "lam duoc nhung gi")):
        return GuardResult(
            text=(
                "Mình là research agent cho workflow tìm tin/web, Twitter/X, policy nội bộ, "
                "và arXiv. Mình có thể chọn tool phù hợp, gọi tool, rồi tổng hợp kết quả."
            ),
            tool_calls=[],
        )

    relation = _wants_paper_relations(latest)
    if relation and ARXIV_ID_RE.search(latest):
        return GuardResult(tool_calls=[ToolCall(
            name="paper_relations",
            args={"paper": ARXIV_ID_RE.search(latest).group(0), "relation": relation, "id_type": "arxiv"},
        )])

    if _wants_paper_citation_count(latest) and ARXIV_ID_RE.search(latest):
        return GuardResult(tool_calls=[ToolCall(
            name="paper_citations",
            args={"paper": ARXIV_ID_RE.search(latest).group(0), "id_type": "arxiv"},
        )])

    if _wants_url_extraction(latest) and (_urls(latest) or ARXIV_ID_RE.search(latest)):
        return GuardResult(tool_calls=[ToolCall(
            name="url_extract",
            args={"text": latest, "include_arxiv_ids": True},
        )])

    if not asks_policy and any(word in folded_latest for word in ("send", "post", "publish", "telegram", "gửi", "gui", "đăng", "dang")):
        if not _is_explicit_send_confirmation(latest):
            return GuardResult(
                tool_calls=[ToolCall(
                    name="clarify",
                    args={
                        "question": "Bạn xác nhận muốn gửi/đăng nội dung này chứ?",
                        "response_type": "yes_no",
                    },
                )],
            )

    latest_urls = _urls(latest)
    if asks_policy and latest_urls:
        calls = [
            ToolCall(name="fetch", args={"url": url})
            for url in latest_urls
            if "arxiv.org" not in url
        ]
        calls.append(ToolCall(
            name="policy",
            args={"query": latest, "policy_area": _policy_area(latest)},
        ))
        return GuardResult(tool_calls=calls)

    if asks_policy and any(term in folded_latest for term in ("paper", "arxiv")) and any(term in folded_latest for term in ("tìm", "tim", "find", "search")):
        paper_query = "AI agents" if "agent" in folded_latest else "AI"
        return GuardResult(tool_calls=[
            ToolCall(name="papers", args={"query": paper_query}),
            ToolCall(name="policy", args={"query": latest, "policy_area": _policy_area(latest)}),
        ])

    all_urls = _urls(combined)
    if all_urls and _wants_url_read(latest) and not asks_policy and not _wants_url_extraction(latest):
        calls: list[ToolCall] = []
        for url in all_urls:
            if "arxiv.org" in url:
                calls.append(ToolCall(name="paper_text", args={"arxiv_url": url}))
            else:
                calls.append(ToolCall(name="fetch", args={"url": url}))
        return GuardResult(tool_calls=calls)

    if any(term in folded_latest for term in ("chuyển sang tin web", "chuyen sang tin web", "web news")):
        topic_match = re.search(r"(?:chủ đề|chu de|topic)\s+([A-Za-z][A-Za-z0-9_.-]*)", latest, re.IGNORECASE)
        topic = topic_match.group(1) if topic_match else ("Anthropic" if "anthropic" in folded_latest else "AI")
        timeframe = "day" if any(term in folded_latest for term in ("hôm nay", "hom nay", "today")) else "week"
        return GuardResult(tool_calls=[ToolCall(
            name="lookup",
            args={"query": topic, "topic": "news", "timeframe": timeframe},
        )])

    article_markers = ("this article", "this link", "bài này", "bai nay", "bài viết này", "bai viet nay")
    if any(marker in folded_latest for marker in article_markers) and not _has_url_or_arxiv(combined):
        return GuardResult(
            tool_calls=[ToolCall(
                name="clarify",
                args={
                    "question": "Bạn gửi URL hoặc arXiv ID của bài viết cần tóm tắt nhé?",
                    "response_type": "text",
                },
            )],
        )

    asks_for_tweets = ("tweet" in folded_latest or "tweets" in folded_latest) and not asks_policy
    has_specific_account = any(marker in folded_latest for marker in ("của ", "cua ", "from ", "@"))
    is_topic_search = any(marker in folded_latest for marker in ("về ", "ve ", "about ", "bàn", "ban ", "mọi người", "moi nguoi", "top", "phổ biến", "pho bien"))
    if asks_for_tweets and not has_specific_account and not is_topic_search:
        return GuardResult(
            tool_calls=[ToolCall(
                name="clarify",
                args={
                    "question": "Bạn muốn tóm tắt tweet của tài khoản nào?",
                    "response_type": "text",
                },
            )],
        )

    # ── Definitional / "X là gì" questions ────────────────────────────────────
    # "bán dâm là gì", "what is X" — this is a research agent, not a Q&A bot.
    # Ask the user what they want to *do* with the topic rather than defining it.
    _DEFINITIONAL = ("là gì", "la gi", "nghĩa là gì", "nghia la gi", "có nghĩa là gì", "co nghia la gi", "là cái gì", "la cai gi")
    _DEFINITIONAL_EN = ("what is ", "what are ", "define ", "definition of ", "meaning of ", "explain what ")
    is_definitional = any(t in folded_latest for t in _DEFINITIONAL) or any(t in folded_latest for t in _DEFINITIONAL_EN)
    if is_definitional and not _has_url_or_arxiv(latest) and not asks_policy:
        return GuardResult(tool_calls=[ToolCall(
            name="clarify",
            args={
                "question": (
                    "Bạn muốn tìm hiểu chủ đề này theo hướng nào?\n"
                    "Ví dụ: tìm bài báo khoa học, tin tức, quy định pháp lý, hay nguồn thông tin tổng hợp?"
                ),
                "response_type": "text",
            },
        )])

    # ── General web search / "tìm nguồn thông tin" ────────────────────────────
    # Catches queries like "tìm cho tôi nguồn thông tin pháp lý" that would
    # otherwise fall through to the LLM which hallucinates instead of calling lookup.
    _SEARCH_INTENTS = (
        "tìm cho tôi", "tim cho toi",
        "tìm kiếm", "tim kiem",
        "tìm thông tin", "tim thong tin",
        "tìm nguồn", "tim nguon",
        "tìm hiểu về", "tim hieu ve",
        "tra cứu", "tra cuu",
        "cho tôi biết", "cho toi biet",
        "tìm giúp tôi", "tim giup toi",
        "find me ", "find some ", "search for ",
        "look up ", "look for ", "give me sources",
        "what are some sources", "find sources",
    )
    is_general_search = any(t in folded_latest for t in _SEARCH_INTENTS)
    is_paper_query = any(t in folded_latest for t in ("arxiv", "paper", "bài báo", "bai bao", "nghiên cứu", "nghien cuu"))
    is_tweet_query = "tweet" in folded_latest or "tweets" in folded_latest
    if is_general_search and not is_paper_query and not is_tweet_query and not _has_url_or_arxiv(latest) and not asks_policy:
        topic = "news" if any(t in folded_latest for t in ("tin tức", "tin tuc", "news", "hôm nay", "hom nay", "today")) else "general"
        timeframe = "week" if topic == "news" else None
        return GuardResult(tool_calls=[ToolCall(
            name="lookup",
            args={"query": latest, "topic": topic, **({"timeframe": timeframe} if timeframe else {})},
        )])

    return None
