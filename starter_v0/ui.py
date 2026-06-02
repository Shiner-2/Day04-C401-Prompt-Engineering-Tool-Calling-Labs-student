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
}

PROVIDER_ENV = {
    "openrouter": "OPENROUTER_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


def json_block(value: Any, *, max_chars: int = 12000) -> str:
    text = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    if len(text) > max_chars:
        return text[:max_chars] + "\n...<truncated>"
    return text


def provider_options() -> list[str]:
    configured = [name for name, env_name in PROVIDER_ENV.items() if os.getenv(env_name)]
    return configured or list(PROVIDER_ENV)


def default_provider() -> str:
    for name in ("openrouter", "gemini", "openai", "anthropic"):
        if os.getenv(PROVIDER_ENV[name]):
            return name
    return "gemini"


def make_transcript(provider: str, model: str | None, version: str, history_window: int, max_tool_rounds: int) -> tuple[dict[str, Any], Path]:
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


def reset_chat(provider: str, model: str | None, version: str, history_window: int, max_tool_rounds: int) -> None:
    transcript, transcript_path = make_transcript(provider, model, version, history_window, max_tool_rounds)
    st.session_state.messages = []
    st.session_state.turns = []
    st.session_state.history = []
    st.session_state.turn_index = 0
    st.session_state.transcript = transcript
    st.session_state.transcript_path = transcript_path


def ensure_state(provider: str, model: str | None, version: str, history_window: int, max_tool_rounds: int) -> None:
    if "messages" not in st.session_state:
        reset_chat(provider, model, version, history_window, max_tool_rounds)


def result_summary(event: dict[str, Any]) -> str:
    result = event.get("result")
    if isinstance(result, dict):
        if result.get("error"):
            return f"Error: {result.get('error')}"
        items = result.get("items")
        if isinstance(items, list):
            return f"{len(items)} item(s)"
        if result.get("awaiting_user"):
            return "Waiting for user"
        if result.get("sent"):
            return "Sent"
    return "Completed"


def render_tool_event(event: dict[str, Any], index: int) -> None:
    tool_name = event.get("tool", "<unknown>")
    args = event.get("args", {})
    result = event.get("result", {})
    summary = result_summary(event)

    with st.container(border=True):
        left, right = st.columns([2, 5])
        with left:
            st.markdown(f"**Tool {index}: `{tool_name}`**")
            st.caption(summary)
        with right:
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

    with st.expander("Tool calls", expanded=True):
        for round_record in rounds:
            round_no = round_record.get("round")
            calls = round_record.get("tool_calls") or []
            events = round_record.get("tool_results") or []
            if calls:
                st.markdown(f"**Round {round_no}: {len(calls)} tool call(s)**")
                for event_index, event in enumerate(events, start=1):
                    render_tool_event(event, event_index)
            else:
                st.markdown(f"**Round {round_no}: no tool call**")
                assistant_text = round_record.get("assistant_text")
                if assistant_text:
                    st.caption(assistant_text)


def render_chat() -> None:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and message.get("turn"):
                render_turn_tools(message["turn"])


def run_turn(user_text: str, provider_name: str, model: str | None, version: str, history_window: int, max_tool_rounds: int) -> None:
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
        assistant_text = "Provider error. Check the details below."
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
    st.set_page_config(page_title="Research Agent Chat", page_icon=None, layout="wide")
    st.markdown(
        """
        <style>
        .block-container { padding-top: 1.5rem; max-width: 1180px; }
        [data-testid="stSidebar"] { border-right: 1px solid #e5e7eb; }
        div[data-testid="stChatMessage"] { border-bottom: 1px solid #eef0f3; padding-bottom: 0.75rem; }
        .stTabs [data-baseweb="tab-list"] { gap: 0.25rem; }
        .stTabs [data-baseweb="tab"] { height: 2rem; padding: 0 0.75rem; }
        code { white-space: pre-wrap; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    options = provider_options()
    initial_provider = default_provider()
    initial_index = options.index(initial_provider) if initial_provider in options else 0

    with st.sidebar:
        st.title("Research Agent")
        provider_name = st.selectbox("Provider", options, index=initial_index)
        default_model_value = DEFAULT_PROVIDER_MODELS.get(provider_name, "")
        model = st.text_input("Model", value=default_model_value)
        version = st.text_input("Version", value="v0")
        history_window = st.number_input("History window", min_value=0, max_value=20, value=5, step=1)
        max_tool_rounds = st.number_input("Max tool rounds", min_value=1, max_value=10, value=4, step=1)

        missing_env = not os.getenv(PROVIDER_ENV[provider_name])
        if missing_env:
            st.warning(f"Missing `{PROVIDER_ENV[provider_name]}` in `.env`.")

        if st.button("New chat", use_container_width=True):
            reset_chat(provider_name, model, version, int(history_window), int(max_tool_rounds))
            st.rerun()

        ensure_state(provider_name, model, version, int(history_window), int(max_tool_rounds))
        st.divider()
        st.caption("Transcript")
        st.code(str(st.session_state.transcript_path), language=None)

    st.title("Research Agent Chat")
    st.caption("Each assistant turn expands into the exact tool calls, arguments, and local tool results.")

    render_chat()

    user_text = st.chat_input("Ask for tweets, web lookup, URL fetch, policy search, paper search, or a digest")
    if user_text:
        st.session_state.messages.append({"role": "user", "content": user_text})
        with st.chat_message("user"):
            st.markdown(user_text)
        with st.chat_message("assistant"):
            with st.spinner("Running model and tools"):
                run_turn(user_text, provider_name, model, version, int(history_window), int(max_tool_rounds))
            latest = st.session_state.messages[-1]
            st.markdown(latest["content"])
            render_turn_tools(latest["turn"])


if __name__ == "__main__":
    main()
