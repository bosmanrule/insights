# Architecture

```mermaid
flowchart LR
    User([User]) -->|chat| Streamlit[Streamlit UI\napp/main.py]
    Streamlit -->|authenticate| RBAC[RBAC\nsrc/auth/rbac.py]
    RBAC -->|lookup| BQCustomers[(dev_customers)]
    Streamlit -->|ask| Agent[InsightsAgent\nsrc/agent/sql_agent.py]
    Agent -->|prompt| Gemini[Gemini 2.5 Pro]
    Agent -->|tool: query_sql_db| BQMaster[(a_master_view)]
    Agent -->|trace| LangSmith[LangSmith]
    Streamlit -->|usage row| BQUsage[(dev_usage)]
    Evals[LangSmith Evaluate\nsrc/evals/run_eval.py] --> Agent
    Evals -->|judge| GeminiJudge[Gemini 2.5 Flash]
```

## Request flow

1. User types a question in the Streamlit chat input.
2. The app looks up the `user_id` in `dev_customers`, loads tier + monthly
   usage, and blocks the request if the quota is exhausted.
3. `InsightsAgent.ask` invokes the LangChain tool-calling SQL agent. The agent
   has access to exactly one table (`a_master_view`) via `SQLDatabaseToolkit`.
4. Gemini 2.5 Pro emits SQL → the toolkit runs it on BigQuery → observation
   is fed back until the model produces a final answer.
5. The app echoes the answer, the SQL used, the raw result table, and an
   optional Plotly chart inferred from the result shape.
6. One row is appended to `dev_usage` so the quota stays accurate.
7. Every step is traced to LangSmith under the `insights` project.

## Quality gates

* **Golden dataset** (`src/evals/golden.jsonl`) — 10 curated Q→SQL examples
  covering easy / medium / hard difficulty.
* **LLM-as-judge** (`src/evals/judge.py`) — Gemini 2.5 Flash scores each run
  on *correctness* (answer substrings) and *faithfulness* (SQL substrings).
* **CI** — `.github/workflows/ci.yml` runs unit tests + lint on every PR;
  the eval job is gated by a repo secret so it only runs when credentials
  are present.
