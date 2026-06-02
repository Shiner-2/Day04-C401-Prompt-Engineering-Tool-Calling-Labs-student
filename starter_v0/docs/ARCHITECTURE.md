# Research Agent — Architecture & Flow

---

## 1. Agent Architecture

> Kiến trúc phân tầng: UI → Orchestration → Providers → Tools → External APIs

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontSize": "15px", "fontFamily": "Inter, Arial", "primaryBorderColor": "#475569", "lineColor": "#64748b", "primaryColor": "#f8fafc", "primaryTextColor": "#0f172a"}}}%%
flowchart TB

    subgraph ENTRY["① Entry Layer"]
        direction LR
        UI["🖥️ ui.py\nStreamlit UI"]
        CLI["⌨️ chat.py\nCLI Chat"]
        EVAL["🧪 run_eval.py\nEval Runner"]
    end

    subgraph ORCH["② Orchestration Layer"]
        direction LR
        LOOP["🔄 run_model_tool_loop\nmulti-round tool loop"]
        AGENT["🤖 ResearchAgent\none-shot eval path"]
        GUARD["🛡️ routing_guards.py\ndeterministic routing & safety"]
    end

    subgraph PROV["③ Provider Layer  —  normalized interface"]
        direction LR
        OLLAMA["🦙 Ollama\nqwen2:7b (local)"]
        OAI["🟢 OpenAI\ngpt-4o-mini"]
        ANT["🔶 Anthropic\nclaude-haiku"]
        GEM["🔵 Gemini\n2.5-flash"]
        OR["🌐 OpenRouter\n(any model)"]
    end

    subgraph TOOLS["④ Tool Layer  —  15 tools"]
        direction LR
        ARXIV["📄 papers\npaper_text\npaper_citations\npaper_relations"]
        WEB["🌐 fetch\nlookup\nsocial_search\ntimeline"]
        UTIL["🔧 format\npolicy\nurl_extract\nclarify\ncalculate\ndate_range\nsend"]
    end

    subgraph EXT["⑤ External APIs"]
        direction LR
        S1["arXiv API"]
        S2["OpenAlex API"]
        S3["Semantic Scholar"]
        S4["Web / Twitter/X"]
        S5["Telegram"]
    end

    subgraph STORE["⑥ Storage"]
        direction LR
        TR["📝 transcripts/\n*.transcript.json"]
        ART["📦 artifacts/\nsystem_prompt.md\ntools.yaml"]
    end

    UI & CLI --> LOOP
    EVAL --> AGENT
    LOOP & AGENT --> GUARD
    GUARD -->|"no match → LLM"| OLLAMA & OAI & ANT & GEM & OR
    GUARD -->|"pattern match → direct"| ARXIV
    OLLAMA & OAI & ANT & GEM & OR -->|"tool_calls"| ARXIV & WEB & UTIL
    ARXIV --> S1 & S2 & S3
    WEB --> S4
    UTIL --> S5
    LOOP --> TR
    ART --> LOOP & AGENT

    classDef entry  fill:#dbeafe,stroke:#2563eb,stroke-width:1.5px,color:#1e3a8a;
    classDef orch   fill:#fef9c3,stroke:#ca8a04,stroke-width:1.5px,color:#713f12;
    classDef prov   fill:#ede9fe,stroke:#7c3aed,stroke-width:1.5px,color:#3b0764;
    classDef tool   fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d;
    classDef ext    fill:#fce7f3,stroke:#db2777,stroke-width:1.5px,color:#831843;
    classDef store  fill:#f1f5f9,stroke:#64748b,stroke-width:1.5px,color:#1e293b;

    class UI,CLI,EVAL entry;
    class LOOP,AGENT,GUARD orch;
    class OLLAMA,OAI,ANT,GEM,OR prov;
    class ARXIV,WEB,UTIL tool;
    class S1,S2,S3,S4,S5 ext;
    class TR,ART store;
```

---

## 2. Input → Tool → Output Flow

> Mỗi tin nhắn user đi qua 2 đường: Routing Guard (nhanh) hoặc LLM loop (linh hoạt)

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontSize": "15px", "fontFamily": "Inter, Arial", "primaryBorderColor": "#475569", "lineColor": "#64748b"}}}%%
flowchart LR

    INPUT(["💬 User\nInput"])

    subgraph GUARD_BOX["🛡️ Routing Guard\nrouting_guards.py"]
        PATTERN{"Pattern\nmatch?"}
        DIRECT["Direct ToolCall\nno LLM needed"]
    end

    subgraph LLM_BOX["🤖 LLM Loop  ·  chat.py"]
        LLM["Model\nCompletion"]
        TC{"Tool\ncalls?"}
        FINAL["Final text\nanswer"]
    end

    subgraph EXEC_BOX["🔧 Tool Execution\ntools/__init__.py"]
        RUN["Execute\ntool(args)"]
        RESULT["Tool Result\nJSON"]
        SYNTH["Synthesize\nanswer\n_synthesize_from_events"]
    end

    OUTPUT(["✅ UI Response\n+ Thought Trace"])
    LOG[("📝 Transcript\n.json")]

    INPUT --> PATTERN

    PATTERN -->|"Yes: arXiv ID, URL\ncitation, send…"| DIRECT
    PATTERN -->|"No: open query"| LLM

    DIRECT --> RUN
    LLM --> TC
    TC -->|"Yes"| RUN
    TC -->|"No"| FINAL

    RUN --> RESULT
    RESULT -->|"Feed back\nTOOL_RESULTS_JSON"| LLM
    RESULT -->|"Model still\nblank?"| SYNTH

    FINAL --> OUTPUT
    SYNTH --> OUTPUT
    OUTPUT --> LOG

    classDef io      fill:#0f172a,stroke:#0f172a,color:#f8fafc,rx:20;
    classDef guard   fill:#fef9c3,stroke:#ca8a04,stroke-width:1.5px,color:#713f12;
    classDef llm     fill:#ede9fe,stroke:#7c3aed,stroke-width:1.5px,color:#3b0764;
    classDef exec    fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d;
    classDef storage fill:#f1f5f9,stroke:#64748b,stroke-width:1.5px,color:#1e293b;

    class INPUT,OUTPUT io;
    class PATTERN,DIRECT guard;
    class LLM,TC,FINAL llm;
    class RUN,RESULT,SYNTH exec;
    class LOG storage;
```

---

## Key Files

| Layer | File | Vai trò |
|---|---|---|
| Entry | `ui.py` | Streamlit chat UI |
| Entry | `chat.py` | CLI + `run_model_tool_loop` |
| Entry | `run_eval.py` | Eval runner |
| Orchestration | `routing_guards.py` | Deterministic routing & safety |
| Orchestration | `agent.py` | One-shot eval agent |
| Providers | `providers/` | Ollama, OpenAI, Anthropic, Gemini, OpenRouter |
| Tools | `tools/` | 15 tool implementations |
| Artifacts | `artifacts/system_prompt.md` | LLM system prompt |
| Artifacts | `artifacts/tools.yaml` | Tool declarations |
| Storage | `transcripts/` | Per-session transcript JSON |
