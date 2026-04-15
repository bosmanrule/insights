# Demografy Insights

Conversational BigQuery analytics over Demografy's KPI master view, powered by
**Gemini 2.5** + **LangChain** + **Streamlit**, with tracing and evals in
**LangSmith**.

Ask questions in plain English ("What was revenue last quarter?", "Show me
NPS month-over-month"), get grounded answers backed by real SQL against
`a_master_view`, complete with charts and per-user quota enforcement.

---

## Architecture

```
┌──────────────┐   auth   ┌──────────────────┐   ┌──────────────────┐
│  Streamlit   │─────────▶│ RBAC             │──▶│ dev_customers    │
│  app/main.py │          │ src/auth/rbac.py │   │ dev_usage        │
└──────┬───────┘          └──────────────────┘   └──────────────────┘
       │ question
       ▼
┌──────────────────────────────┐   tool   ┌──────────────────┐
│ InsightsAgent                │─────────▶│ a_master_view    │
│ src/agent/sql_agent.py       │          │ (BigQuery)       │
│   • Gemini 2.5 Pro           │          └──────────────────┘
│   • Few-shot prompt          │
│   • SQL toolkit (view-only)  │─── trace ──▶ LangSmith
└──────────────────────────────┘
                │
                ▼
      ┌────────────────────┐
      │ LangSmith evaluate │ ← golden dataset (src/evals/golden.jsonl)
      │   correctness      │ ← LLM-as-judge: Gemini 2.5 Flash
      │   faithfulness     │
      └────────────────────┘
```

See [`docs/architecture.md`](docs/architecture.md) for the Mermaid version and
[`docs/schema.md`](docs/schema.md) for the master-view column dictionary.

---

## Quick start

```bash
# 1. Install
python -m pip install --upgrade pip
pip install -e ".[dev]"

# 2. Configure
cp .env.example .env
# …then fill in GOOGLE_APPLICATION_CREDENTIALS, GOOGLE_API_KEY, LANGCHAIN_API_KEY

# 3. Smoke-test BQ + Gemini wiring
python scripts/smoke_test.py

# 4. Launch
streamlit run app/main.py
```

Sign in with any row from `dev_customers` (e.g. `alice`, `demo_free`).

---

## Tech stack

| Concern           | Choice                                       |
|-------------------|----------------------------------------------|
| Data warehouse    | BigQuery (`a_master_view`, `dev_customers`, `dev_usage`) |
| LLM (agent)       | Gemini 2.5 Pro (`langchain-google-genai`)    |
| LLM (judge)       | Gemini 2.5 Flash                             |
| Agent framework   | LangChain tool-calling SQL agent             |
| Frontend          | Streamlit 1.37+                              |
| Tracing / evals   | LangSmith                                    |
| Source control    | GitHub + Actions CI                          |
| Language          | Python 3.11                                  |

---

## Project layout

```
insights/
├── app/                  Streamlit UI
│   └── main.py
├── src/
│   ├── agent/            LangChain agent, prompts, LLM factories, chart tool
│   ├── auth/             RBAC (tier + quota)
│   ├── bq/               BigQuery client + schema explorer
│   ├── evals/            Golden dataset, LLM-as-judge, eval runner
│   ├── utils/            Logging helpers
│   └── config.py         Pydantic settings
├── prompts/              system.md + few_shots.yaml
├── notebooks/            Schema exploration
├── tests/                Unit tests (offline, mocked)
├── scripts/              smoke_test.py, demo_script.md
├── docs/                 architecture.md, schema.md
├── .github/workflows/    CI + eval
├── .streamlit/           Branded theme
├── pyproject.toml
├── requirements.txt
├── Makefile
└── README.md
```

---

## Environment variables

Copy `.env.example` → `.env`. The important ones:

| Var                              | Purpose                                    |
|----------------------------------|--------------------------------------------|
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to a GCP service-account JSON         |
| `GCP_PROJECT_ID`                 | BigQuery project                           |
| `GOOGLE_API_KEY`                 | Gemini API key                             |
| `LANGCHAIN_API_KEY`              | LangSmith key                              |
| `LANGCHAIN_PROJECT`              | LangSmith project name (default `insights`) |
| `BQ_QUERY_TIMEOUT_MS`            | BigQuery job timeout (default 30 s)        |

The service account needs `BigQuery Data Viewer` on the dataset and
`BigQuery Job User` on the project.

---

## Evaluation

Ten-question golden set at `src/evals/golden.jsonl`. Each row specifies:

- `expected_sql_contains` — substrings that must appear in the emitted SQL
- `expected_answer_contains` — substrings that must appear in the final answer
- `tags` — difficulty and topic labels

Run the eval locally:

```bash
python -m src.evals.run_eval --experiment my-run
```

CI also runs it on pushes to `main` when the `LANGCHAIN_API_KEY` secret is
present — results appear under the `insights-ci` LangSmith project.

---

## RBAC & quotas

| Tier   | Monthly quota |
|--------|---------------|
| free   | 25            |
| pro    | 500           |
| admin  | unlimited     |

Quota state lives in `dev_usage` (one row per answered question) and is
re-read on every login. Failed queries do **not** count against the quota.

---

## Testing

```bash
make test           # unit tests, no network calls
make lint           # ruff
make smoke          # end-to-end BQ + Gemini ping
```

Tests marked `@pytest.mark.integration` require real credentials and are
skipped in CI by default.

---

## Demo

See [`scripts/demo_script.md`](scripts/demo_script.md) for the 3-minute walk-
through script used for the submission video.

---

## License

Proprietary — © Demografy. Internal use only.
