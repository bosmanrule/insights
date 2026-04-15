# Demo Script (3 min)

Hit each beat in ~30 seconds. Pause briefly between beats to let the UI catch up.

## 0:00 — Intro (15s)
> "This is **Demografy Insights** — a chat interface over our KPI warehouse.
> Gemini 2.5 writes BigQuery SQL on the fly, LangChain drives the agent loop,
> Streamlit is the front-end, and every call is traced in LangSmith."

## 0:15 — Sign in (20s)
- Sidebar → user_id `alice` → **Sign in**.
- Point out: "We hit `dev_customers`, look up her tier — `pro`, 500 questions
  a month — and show her usage progress bar."

## 0:35 — Easy question (25s)
- Ask: *"How many active customers do we have right now?"*
- Show: answer, SQL expander (``ORDER BY report_date DESC LIMIT 1``), one-row
  result table.

## 1:00 — Medium question with chart (30s)
- Ask: *"What's the NPS trend month-over-month this year?"*
- Show: line chart renders automatically, plus the SQL uses `DATE_TRUNC(..., MONTH)`.

## 1:30 — Hard question (25s)
- Ask: *"What's the ratio of marketing spend to revenue this month?"*
- Show: Gemini uses `SAFE_DIVIDE` on the right KPI columns.

## 1:55 — RBAC denial (15s)
- Sign out, sign back in as `demo_free`.
- Ask one question past the quota. Show the red quota-exceeded toast.

## 2:10 — LangSmith trace walkthrough (30s)
- Switch to the LangSmith tab.
- Pick the most recent trace, expand it: system prompt, tool call, SQL,
  observation, final answer, token counts, latency.

## 2:40 — Eval dashboard (15s)
- In LangSmith → Experiments → `insights-eval`.
- Show the correctness + faithfulness scores across the 10-question golden set.

## 2:55 — Close (5s)
> "That's Insights. Repo: github.com/bosmanrule/insights. Questions?"
