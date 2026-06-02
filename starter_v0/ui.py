from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

from chat import (
    ARTIFACTS_DIR,
    ROOT,
    now_iso,
    run_model_tool_loop,
    safe_slug,
    trim_history,
    write_transcript,
)
from env_loader import load_lab_env
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools
from versioning import artifact_version_dict, build_artifact_version


load_lab_env(ROOT)

DEFAULT_PROVIDER_MODELS = {
    "openrouter": "openai/gpt-4o-mini",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
    "gemini": "gemini-2.5-flash",
    "ollama": os.getenv("OLLAMA_MODEL", "qwen2:7b"),
}

PROVIDER_ENV = {
    "openrouter": "OPENROUTER_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "ollama": "OLLAMA_BASE_URL",
}

SAMPLE_PROMPTS = [
    "How many citations does arXiv 1706.03762 have?",
    "Show 3 papers that cite arXiv 1706.03762.",
    "Tìm paper arXiv mới về AI agent evaluation.",
    "Tóm tắt tweet mới nhất của Sam Altman.",
]

TOOL_ICONS: dict[str, str] = {
    "papers": "📄",
    "paper_text": "📝",
    "paper_citations": "🔗",
    "paper_relations": "🕸️",
    "fetch": "🌐",
    "social_search": "🐦",
    "lookup": "🔍",
    "policy": "📋",
    "timeline": "📅",
    "format": "✨",
    "send": "📤",
    "clarify": "💬",
    "url_extract": "🔗",
}

CSS = """
<style>
/* ── tokens ─────────────────────────────────────────── */
:root {
  --bg:           #f9fafb;
  --surface:      #ffffff;
  --border:       #e5e7eb;
  --border-soft:  #f0f4f8;
  --ink:          #111827;
  --ink-soft:     #374151;
  --muted:        #6b7280;
  --accent:       #0d9488;
  --accent-dim:   #f0fdfa;
  --ok-bg:        #dcfce7; --ok-fg: #15803d;
  --warn-bg:      #fef9c3; --warn-fg: #854d0e;
  --err-bg:       #fee2e2; --err-fg: #991b1b;
  --trace-bg:     #f8fafd;
  --trace-border: #dde5f0;
  --round-bg:     #eef2f7;
}

/* ── global ──────────────────────────────────────────── */
html, body, [class*="css"] { font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif; }
.block-container { padding-top: 3.5rem !important; max-width: 1080px !important; }
[data-testid="stSidebar"] { background: #fafbfc; border-right: 1px solid var(--border); }
code { white-space: pre-wrap !important; }

/* ── header ──────────────────────────────────────────── */
.app-header {
  display: flex; align-items: center; gap: 0.75rem;
  padding: 0.65rem 1rem;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  margin-bottom: 1rem;
}
.app-logo {
  width: 34px; height: 34px; border-radius: 8px;
  background: linear-gradient(135deg, #0d9488 0%, #0f766e 100%);
  display: flex; align-items: center; justify-content: center;
  font-size: 1.1rem; flex-shrink: 0;
}
.app-name {
  font-size: 1rem; font-weight: 700; color: var(--ink); line-height: 1.2;
}
.app-desc {
  font-size: 0.78rem; color: var(--muted); margin-top: 0.1rem;
}
.header-pills {
  display: flex; flex-wrap: wrap; gap: 0.35rem; margin-left: auto;
}
.h-pill {
  display: inline-flex; align-items: center; gap: 0.25rem;
  padding: 0.22rem 0.6rem;
  border-radius: 999px; border: 1px solid var(--border);
  background: var(--surface); color: var(--ink-soft);
  font-size: 0.74rem; font-weight: 600; white-space: nowrap;
}
.h-pill-dot { width: 6px; height: 6px; border-radius: 50%; background: #10b981; }
.h-pill-dot.warn { background: #f59e0b; }

/* ── welcome ─────────────────────────────────────────── */
.welcome-wrap { text-align: center; padding: 2.5rem 1rem 1.5rem; }
.welcome-icon { font-size: 2.2rem; margin-bottom: 0.5rem; }
.welcome-title { font-size: 1.4rem; font-weight: 700; color: var(--ink); margin-bottom: 0.3rem; }
.welcome-sub { font-size: 0.92rem; color: var(--muted); margin-bottom: 1.4rem; }
.sample-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; max-width: 560px; margin: 0 auto; }
.sample-card {
  padding: 0.65rem 0.85rem; border-radius: 8px;
  border: 1px solid var(--border); background: var(--surface);
  cursor: pointer; text-align: left;
  font-size: 0.82rem; color: var(--ink-soft); line-height: 1.35;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.sample-card:hover { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-dim); }

/* ── chat messages ───────────────────────────────────── */
div[data-testid="stChatMessage"] {
  border-bottom: 1px solid var(--border-soft);
  padding: 0.8rem 0 1rem;
}

/* ── thought trace section ───────────────────────────── */
.trace-section {
  margin: 0.6rem 0 0.25rem;
  border: 1px solid var(--trace-border);
  border-radius: 10px;
  background: var(--trace-bg);
  overflow: hidden;
}
.trace-header {
  display: flex; align-items: center; gap: 0.5rem;
  padding: 0.5rem 0.85rem;
  background: linear-gradient(90deg, #eef2f7 0%, #f5f8fc 100%);
  border-bottom: 1px solid var(--trace-border);
  font-size: 0.8rem; font-weight: 700; color: #334155;
  cursor: default; user-select: none;
}
.trace-header-icon { font-size: 0.9rem; }
.trace-round-sep {
  display: flex; align-items: center; gap: 0.6rem;
  padding: 0.45rem 0.85rem 0.2rem;
  font-size: 0.73rem; font-weight: 700; color: var(--muted);
  text-transform: uppercase; letter-spacing: 0.05em;
}
.trace-round-line { flex: 1; height: 1px; background: var(--trace-border); }

/* ── tool card ───────────────────────────────────────── */
.tool-card {
  margin: 0.3rem 0.7rem 0.3rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: var(--surface);
  overflow: hidden;
}
.tool-card-top {
  display: flex; align-items: center; gap: 0.55rem;
  padding: 0.45rem 0.7rem;
}
.tool-icon {
  width: 26px; height: 26px; border-radius: 6px;
  background: var(--accent-dim); border: 1px solid #b2f0e8;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.78rem; flex-shrink: 0;
}
.tool-name {
  font-size: 0.85rem; font-weight: 700; color: var(--ink);
  font-family: ui-monospace, "SFMono-Regular", "Fira Code", monospace;
}
.tool-badge {
  margin-left: auto;
  display: inline-block; padding: 0.15rem 0.5rem;
  border-radius: 999px; font-size: 0.71rem; font-weight: 700;
}
.badge-ok   { background: var(--ok-bg);   color: var(--ok-fg); }
.badge-warn { background: var(--warn-bg); color: var(--warn-fg); }
.badge-err  { background: var(--err-bg);  color: var(--err-fg); }

/* ── sidebar ─────────────────────────────────────────── */
[data-testid="stSidebar"] .stButton > button {
  border-radius: 7px; border: 1px solid #cbd5e1;
  font-weight: 600; font-size: 0.88rem;
}
.sidebar-section-label {
  font-size: 0.73rem; font-weight: 700;
  text-transform: uppercase; letter-spacing: 0.06em;
  color: var(--muted); margin: 0.75rem 0 0.35rem;
}
.tool-chip {
  display: inline-block; margin: 0.12rem;
  padding: 0.15rem 0.45rem;
  border-radius: 999px; border: 1px solid #dde3ec;
  background: var(--surface); color: #334155;
  font-size: 0.73rem; font-weight: 600;
}

/* ── history list ────────────────────────────────────── */
.hist-item {
  display: flex; align-items: flex-start; gap: 0.5rem;
  padding: 0.45rem 0.5rem;
  border-radius: 7px;
  margin-bottom: 0.2rem;
  background: var(--surface);
  border: 1px solid var(--border);
  cursor: default;
}
.hist-idx {
  flex-shrink: 0;
  width: 18px; height: 18px; border-radius: 50%;
  background: var(--accent-dim); border: 1px solid #b2f0e8;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.65rem; font-weight: 800; color: var(--accent);
  margin-top: 1px;
}
.hist-text {
  font-size: 0.78rem; color: var(--ink-soft);
  line-height: 1.35; word-break: break-word;
  overflow: hidden; display: -webkit-box;
  -webkit-line-clamp: 2; -webkit-box-orient: vertical;
}
.hist-empty {
  font-size: 0.78rem; color: var(--muted);
  font-style: italic; padding: 0.3rem 0.5rem;
}
</style>
"""


def json_block(value: Any, *, max_chars: int = 12000) -> str:
    text = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    if len(text) > max_chars:
        return text[:max_chars] + "\n...<truncated>"
    return text


def provider_options() -> list[str]:
    configured = [name for name, env_name in PROVIDER_ENV.items() if os.getenv(env_name)]
    return configured or list(PROVIDER_ENV)


def default_provider() -> str:
    for name in ("ollama", "openrouter", "gemini", "openai", "anthropic"):
        if os.getenv(PROVIDER_ENV[name]):
            return name
    return "ollama"


def make_transcript(
    provider: str, model: str | None, version: str, history_window: int, max_tool_rounds: int
) -> tuple[dict[str, Any], Path]:
    system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
    tools_path = ARTIFACTS_DIR / "tools.yaml"
    artifact_version = build_artifact_version(version, system_prompt_path, tools_path)
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    transcript_id = "_".join([safe_slug(version), safe_slug(provider), timestamp])
    transcript_path = ROOT / "transcripts" / f"{transcript_id}.transcript.json"
    selected_model = model or DEFAULT_PROVIDER_MODELS.get(provider)
    transcript = {
        "transcript_id": transcript_id,
        **artifact_version_dict(artifact_version),
        "provider": provider,
        "model": selected_model,
        "system_prompt": str(system_prompt_path),
        "tools": str(tools_path),
        "history_window": history_window,
        "max_tool_rounds": max_tool_rounds,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "turns": [],
    }
    return transcript, transcript_path


def reset_chat(
    provider: str, model: str | None, version: str, history_window: int, max_tool_rounds: int
) -> None:
    transcript, transcript_path = make_transcript(provider, model, version, history_window, max_tool_rounds)
    st.session_state.messages = []
    st.session_state.turns = []
    st.session_state.history = []
    st.session_state.turn_index = 0
    st.session_state.transcript = transcript
    st.session_state.transcript_path = transcript_path


def ensure_state(
    provider: str, model: str | None, version: str, history_window: int, max_tool_rounds: int
) -> None:
    if "messages" not in st.session_state:
        reset_chat(provider, model, version, history_window, max_tool_rounds)


def result_summary(event: dict[str, Any]) -> str:
    result = event.get("result")
    if isinstance(result, dict):
        if result.get("error"):
            return f"Error: {result.get('error')}"
        if result.get("citation_count") is not None:
            return f"{result.get('citation_count')} citations"
        items = result.get("items")
        if isinstance(items, list):
            return f"{len(items)} item(s)"
        if result.get("awaiting_user"):
            return "Awaiting user"
        if result.get("sent"):
            return "Sent"
    return "Done"


def badge_class(summary: str) -> str:
    if summary.startswith("Error"):
        return "badge-err"
    if summary in {"Awaiting user", "Sent"}:
        return "badge-warn"
    return "badge-ok"


def render_tool_card(event: dict[str, Any]) -> None:
    tool_name = event.get("tool", "<unknown>")
    args = event.get("args", {})
    result = event.get("result", {})
    summary = result_summary(event)
    icon = TOOL_ICONS.get(tool_name, "🔧")

    st.markdown(
        f"""
        <div class="tool-card">
          <div class="tool-card-top">
            <div class="tool-icon">{icon}</div>
            <span class="tool-name">{tool_name}</span>
            <span class="tool-badge {badge_class(summary)}">{summary}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander(f"Args / Result — {tool_name}", expanded=False):
        arg_tab, result_tab = st.tabs(["Arguments", "Result"])
        with arg_tab:
            st.code(json_block(args), language="json")
        with result_tab:
            st.code(json_block(result), language="json")


def render_turn_tools(turn: dict[str, Any]) -> None:
    rounds = turn.get("rounds") or []
    if not rounds:
        if turn.get("status") == "provider_error":
            st.error(turn.get("error", "Provider error"))
        return

    total_calls = sum(len(r.get("tool_calls") or []) for r in rounds)
    if total_calls == 0:
        return

    label = f"{total_calls} tool call{'s' if total_calls != 1 else ''} across {len(rounds)} round{'s' if len(rounds) != 1 else ''}"

    with st.expander(f"⚙️ Thought trace · {label}", expanded=False):
        st.markdown('<div class="trace-section">', unsafe_allow_html=True)
        for round_record in rounds:
            round_no = round_record.get("round")
            calls = round_record.get("tool_calls") or []
            events = round_record.get("tool_results") or []
            if not calls:
                continue
            st.markdown(
                f"""
                <div class="trace-round-sep">
                  <span>Round {round_no}</span>
                  <div class="trace-round-line"></div>
                  <span>{len(calls)} call{'s' if len(calls) != 1 else ''}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            for event in events:
                render_tool_card(event)
        st.markdown("</div>", unsafe_allow_html=True)


def render_chat() -> None:
    focused = st.session_state.get("focused_turn")
    if focused is not None:
        # collect pairs: [(user_msg, assistant_msg|None), ...]
        pairs: list[tuple[dict, dict | None]] = []
        i = 0
        msgs = st.session_state.messages
        while i < len(msgs):
            if msgs[i]["role"] == "user":
                assistant = msgs[i + 1] if i + 1 < len(msgs) and msgs[i + 1]["role"] == "assistant" else None
                pairs.append((msgs[i], assistant))
                i += 2 if assistant else 1
            else:
                i += 1
        if focused < len(pairs):
            user_msg, asst_msg = pairs[focused]
            with st.chat_message("user"):
                st.markdown(user_msg["content"])
            if asst_msg:
                with st.chat_message("assistant"):
                    st.markdown(asst_msg["content"])
                    if asst_msg.get("turn"):
                        render_turn_tools(asst_msg["turn"])
        return

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and message.get("turn"):
                render_turn_tools(message["turn"])


def run_turn(
    user_text: str,
    provider_name: str,
    model: str | None,
    history_window: int,
    max_tool_rounds: int,
) -> None:
    system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
    tools_path = ARTIFACTS_DIR / "tools.yaml"
    system_prompt = system_prompt_path.read_text(encoding="utf-8")
    tool_declarations = load_tool_declarations(tools_path)
    openai_tools = to_openai_tools(tool_declarations)
    provider = make_provider(provider_name)

    st.session_state.turn_index += 1
    messages = [
        {"role": "system", "content": system_prompt},
        *trim_history(st.session_state.history, history_window),
        {"role": "user", "content": user_text},
    ]

    turn_record: dict[str, Any] = {
        "turn_index": st.session_state.turn_index,
        "started_at": now_iso(),
        "user": user_text,
        "status": "started",
        "assistant_text": None,
        "rounds": [],
        "tool_events": [],
    }

    try:
        result = run_model_tool_loop(
            provider=provider,
            messages=messages,
            tools=openai_tools,
            model=model or DEFAULT_PROVIDER_MODELS.get(provider_name),
            max_tool_rounds=max_tool_rounds,
        )
        turn_record.update(result)
        assistant_text = result["assistant_text"]
        st.session_state.history.append({"role": "user", "content": user_text})
        st.session_state.history.append({"role": "assistant", "content": assistant_text})
    except Exception as exc:
        assistant_text = "Provider error — check the trace below."
        turn_record.update({
            "status": "provider_error",
            "assistant_text": assistant_text,
            "error": f"{type(exc).__name__}: {str(exc)}",
        })

    turn_record["ended_at"] = now_iso()
    st.session_state.turns.append(turn_record)
    st.session_state.transcript["turns"].append(turn_record)
    write_transcript(st.session_state.transcript_path, st.session_state.transcript)
    st.session_state.messages.append({"role": "assistant", "content": assistant_text, "turn": turn_record})


def main() -> None:
    st.set_page_config(page_title="Research Agent", page_icon="🔬", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)

    options = provider_options()
    initial_provider = default_provider()
    initial_index = options.index(initial_provider) if initial_provider in options else 0

    with st.sidebar:
        st.markdown("### Research Agent")
        st.markdown('<div class="sidebar-caption" style="color:#6b7280;font-size:0.82rem">Configure model, inspect transcripts, manage tools.</div>', unsafe_allow_html=True)
        st.divider()

        provider_name = st.selectbox("Provider", options, index=initial_index)
        default_model_value = DEFAULT_PROVIDER_MODELS.get(provider_name, "")
        model = st.text_input("Model", value=default_model_value)
        version = st.text_input("Version", value="v0")

        history_window = 5
        max_tool_rounds = 4

        missing_env = provider_name != "ollama" and not os.getenv(PROVIDER_ENV[provider_name])
        if missing_env:
            st.warning(f"Missing `{PROVIDER_ENV[provider_name]}` in `.env`.")

        if st.button("New chat", use_container_width=True):
            reset_chat(provider_name, model, version, int(history_window), int(max_tool_rounds))
            st.rerun()

        ensure_state(provider_name, model, version, int(history_window), int(max_tool_rounds))

        # ── chat history ───────────────────────────────────────────────────────
        st.divider()
        st.markdown('<div class="sidebar-section-label">Chat history</div>', unsafe_allow_html=True)

        user_msgs = [m for m in st.session_state.messages if m["role"] == "user"]
        if not user_msgs:
            st.markdown('<div class="hist-empty">No messages yet.</div>', unsafe_allow_html=True)
        else:
            if st.session_state.get("focused_turn") is not None:
                if st.button("← All messages", use_container_width=True):
                    st.session_state.focused_turn = None
                    st.rerun()
            for i, msg in enumerate(user_msgs):
                label = msg["content"][:72] + ("…" if len(msg["content"]) > 72 else "")
                active = st.session_state.get("focused_turn") == i
                btn_type = "primary" if active else "secondary"
                if st.button(label, key=f"hist_{i}", use_container_width=True, type=btn_type):
                    st.session_state.focused_turn = i
                    st.rerun()

        st.divider()
        st.markdown('<div class="sidebar-section-label">Transcript</div>', unsafe_allow_html=True)
        st.code(str(st.session_state.transcript_path), language=None)
        st.divider()

        st.markdown('<div class="sidebar-section-label">Available tools</div>', unsafe_allow_html=True)
        tool_names = [tool["name"] for tool in load_tool_declarations(ARTIFACTS_DIR / "tools.yaml")]
        st.markdown(
            " ".join(f'<span class="tool-chip">{name}</span>' for name in tool_names),
            unsafe_allow_html=True,
        )

    # ── header ────────────────────────────────────────────────────────────────
    env_label = "key missing" if missing_env else "ready"
    dot_color = "#f59e0b" if missing_env else "#10b981"
    active_model = model or DEFAULT_PROVIDER_MODELS.get(provider_name, "default")
    pill = (
        "display:inline-flex;align-items:center;gap:5px;padding:3px 10px;"
        "border-radius:999px;border:1px solid #e5e7eb;background:#fff;"
        "color:#374151;font-size:12px;font-weight:600;white-space:nowrap;"
    )
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:12px;padding:10px 16px;
                    background:#ffffff;border:1px solid #e5e7eb;border-radius:10px;
                    margin-bottom:14px;">
          <div style="width:36px;height:36px;border-radius:8px;flex-shrink:0;
                      background:linear-gradient(135deg,#0d9488 0%,#0f766e 100%);
                      display:flex;align-items:center;justify-content:center;font-size:18px;">
            🔬
          </div>
          <div style="flex:1;min-width:0;">
            <div style="font-size:15px;font-weight:700;color:#111827;line-height:1.2;">Research Agent</div>
            <div style="font-size:12px;color:#6b7280;margin-top:2px;">Web · arXiv · X/Twitter · Policy · Citations</div>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-left:auto;">
            <span style="{pill}">
              <span style="width:7px;height:7px;border-radius:50%;background:{dot_color};flex-shrink:0;"></span>
              {provider_name}
            </span>
            <span style="{pill}">{active_model}</span>
            <span style="{pill}">{version}</span>
            <span style="{pill}">{env_label}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_chat()

    # ── welcome screen ─────────────────────────────────────────────────────────
    queued_prompt = None
    if not st.session_state.messages:
        st.markdown(
            """
            <div class="welcome-wrap">
              <div class="welcome-icon">🔬</div>
              <div class="welcome-title">What do you want to research?</div>
              <div class="welcome-sub">Citations, arXiv papers, tweets, policy checks, web lookups, formatted digests — all in one agent.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        cols = st.columns(2)
        for i, sample in enumerate(SAMPLE_PROMPTS):
            with cols[i % 2]:
                if st.button(sample, use_container_width=True, key=f"sample_{i}"):
                    queued_prompt = sample

    # ── input (disabled when viewing a focused turn) ───────────────────────────
    if st.session_state.get("focused_turn") is not None:
        return
    typed_prompt = st.chat_input("Ask about papers, tweets, web sources, policy, citations…")
    user_text = queued_prompt or typed_prompt

    if user_text:
        st.session_state.messages.append({"role": "user", "content": user_text})
        with st.chat_message("user"):
            st.markdown(user_text)
        with st.chat_message("assistant"):
            with st.spinner("Thinking…"):
                run_turn(user_text, provider_name, model, int(history_window), int(max_tool_rounds))
            latest = st.session_state.messages[-1]
            st.markdown(latest["content"])
            render_turn_tools(latest["turn"])


if __name__ == "__main__":
    main()
