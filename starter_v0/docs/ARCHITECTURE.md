# Research Agent Architecture And Flow

## Architecture◊

```mermaid
%%{init: {"theme": "base", "flowchart": {"nodeSpacing": 70, "rankSpacing": 95, "curve": "basis"}, "themeVariables": {"fontSize": "18px", "fontFamily": "Arial", "primaryBorderColor": "#334155", "lineColor": "#475569"}}}%%
flowchart TB
    subgraph entry["Entry Points"]
        user[User]
        cli[chat.py<br/>CLI chat]
        ui[ui.py<br/>Streamlit UI]
        evals[run_eval.py<br/>Eval runner]
    end

    subgraph orchestration["Agent Orchestration"]
        loop[run_model_tool_loop<br/>multi-round chat loop]
        agent[ResearchAgent<br/>one-shot eval path]
        guards[routing_guards.py<br/>deterministic safety + routing]
    end

    subgraph providers["Model Providers"]
        provider[Provider adapter<br/>normalized interface]
        ollama[OllamaProvider<br/>localhost:11434<br/>qwen2:7b]
        openrouter[OpenRouterProvider]
        openai[OpenAIProvider]
        anthropic[AnthropicProvider]
        gemini[GeminiProvider]
        model[ModelResponse<br/>text + tool_calls]
    end

    subgraph tools["Tool Layer"]
        calls[Normalized<br/>ToolCall objects]
        registry[tools.TOOL_FUNCTIONS<br/>registry]
        localcall[Local tool execution]
        core[Core tools<br/>clarify · timeline · social_search<br/>lookup · fetch · format]
        bonus[Bonus tools<br/>send · policy · papers · paper_text]
        custom[Team tools<br/>calculate · date_range · url_extract]
    end

    subgraph evidence["Outputs And Evidence"]
        results[Tool result JSON]
        answer[Assistant answer]
        transcript[transcripts/*.json]
        runs[runs/*.json]
    end

    user --> cli
    user --> ui
    evals --> agent
    cli --> loop
    ui --> loop
    loop --> guards
    agent --> guards

    guards -->|guard match| localcall
    guards -->|no guard match| provider

    provider --> ollama
    provider --> openrouter
    provider --> openai
    provider --> anthropic
    provider --> gemini
    ollama --> model
    openrouter --> model
    openai --> model
    anthropic --> model
    gemini --> model

    model --> calls
    calls --> registry
    registry --> localcall
    localcall --> core
    localcall --> bonus
    localcall --> custom

    core --> results
    bonus --> results
    custom --> results
    results --> transcript
    results --> runs
    results --> answer
    answer --> user

    classDef entryStyle fill:#e0f2fe,stroke:#0369a1,stroke-width:2px,color:#0f172a;
    classDef orchStyle fill:#fef3c7,stroke:#b45309,stroke-width:2px,color:#0f172a;
    classDef providerStyle fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#0f172a;
    classDef toolStyle fill:#dcfce7,stroke:#15803d,stroke-width:2px,color:#0f172a;
    classDef evidenceStyle fill:#fce7f3,stroke:#be185d,stroke-width:2px,color:#0f172a;

    class user,cli,ui,evals entryStyle;
    class loop,agent,guards orchStyle;
    class provider,ollama,openrouter,openai,anthropic,gemini,model providerStyle;
    class calls,registry,localcall,core,bonus,custom toolStyle;
    class results,answer,transcript,runs evidenceStyle;
```

## Agent Runtime Flow

```mermaid
%%{init: {"theme": "base", "sequence": {"diagramMarginX": 60, "diagramMarginY": 40, "actorMargin": 80, "messageMargin": 55, "boxMargin": 20, "boxTextMargin": 10, "noteMargin": 20}, "themeVariables": {"fontSize": "18px", "fontFamily": "Arial", "primaryBorderColor": "#334155", "lineColor": "#475569"}}}%%
sequenceDiagram
    autonumber
    participant U as User
    participant C as CLI / UI / Eval
    participant G as Routing Guards
    participant P as Provider Adapter
    participant M as Model
    participant R as Tool Registry
    participant T as Tool Code
    participant L as Logs

    U->>C: Request
    C->>C: Load system_prompt.md + tools.yaml
    C->>G: Check deterministic routing/safety guards

    alt Guard matches
        G-->>C: ToolCall or direct answer
    else No guard match
        C->>P: messages + tool declarations
        P->>M: Vendor/local model request
        M-->>P: text and/or structured tool_calls
        P-->>C: normalized ModelResponse
    end

    alt Tool calls exist
        C->>R: Look up tool name
        R->>T: Execute with JSON args
        T-->>C: Tool result JSON
        C->>L: Save run/transcript evidence
        C->>P: Send TOOL_RESULTS_JSON for final answer
        P->>M: Follow-up model request
        M-->>P: Final text or more tool_calls
        P-->>C: Final response
    else No tool needed
        C->>L: Save transcript/run text
    end

    C-->>U: Assistant response
```

## Eval And Evidence Loop

```mermaid
%%{init: {"theme": "base", "flowchart": {"nodeSpacing": 75, "rankSpacing": 85, "curve": "basis"}, "themeVariables": {"fontSize": "18px", "fontFamily": "Arial", "primaryBorderColor": "#334155", "lineColor": "#475569"}}}%%
flowchart LR
    baseline[1. Run base eval<br/>v0 baseline]
    inspect[2. Inspect run JSON<br/>failures + mismatches]
    hypothesis[3. Write one hypothesis<br/>why routing failed]
    edit[4. Edit artifacts<br/>system_prompt.md or tools.yaml]
    rerun[5. Run improved evals<br/>v1 · v2 · v3]
    log[6. Update evidence<br/>version_log.csv]
    group[7. Run team eval<br/>data/eval_group.json]
    report[8. Write report<br/>REPORT.md]
    submit[9. Submit<br/>starter_v0 deliverables]

    baseline --> inspect --> hypothesis --> edit --> rerun --> log --> group --> report --> submit
    rerun -->|failure remains| inspect

    classDef step fill:#e0f2fe,stroke:#0369a1,stroke-width:2px,color:#0f172a;
    classDef evidence fill:#dcfce7,stroke:#15803d,stroke-width:2px,color:#0f172a;
    classDef final fill:#fef3c7,stroke:#b45309,stroke-width:2px,color:#0f172a;

    class baseline,inspect,hypothesis,edit,rerun step;
    class log,group,report evidence;
    class submit final;
```

## Key Files

| Area | File |
|---|---|
| CLI chat | `chat.py` |
| Streamlit UI | `ui.py` |
| Eval runner | `run_eval.py` |
| Provider factory | `providers/__init__.py` |
| Local Ollama provider | `providers/ollama_provider.py` |
| Safety/routing guardrails | `routing_guards.py` |
| Tool declarations | `artifacts/tools.yaml` |
| System routing prompt | `artifacts/system_prompt.md` |
| Tool registry | `tools/__init__.py` |
| Version evidence | `artifacts/version_log.csv` |
| Final report | `artifacts/REPORT.md` |
