# Schema Notes — `a_master_view`

Canonical reference for the view powering the Insights assistant. Keep this in
sync with `prompts/few_shots.yaml` — the two files together form the contract
the LLM sees at prompt time.

## Grain

One row per **(customer, report_date)**. `report_date` is the daily partition
column.

## Columns

| Column                | Type      | Notes |
|-----------------------|-----------|-------|
| `customer_id`         | STRING    | FK → `dev_customers.user_id` |
| `tier`                | STRING    | `free` / `pro` / `admin` |
| `report_date`         | DATE      | Partition column, UTC |
| `kpi_1_val`           | NUMERIC   | **monthly_revenue_usd** |
| `kpi_2_val`           | INT64     | **active_customers** (snapshot) |
| `kpi_3_val`           | FLOAT64   | **churn_rate_pct** (0–100) |
| `kpi_4_val`           | FLOAT64   | **nps_score** (-100–100) |
| `kpi_5_val`           | NUMERIC   | **avg_order_value_usd** |
| `kpi_6_val`           | NUMERIC   | **customer_lifetime_value_usd** |
| `kpi_7_val`           | INT64     | **support_tickets_open** |
| `kpi_8_val`           | NUMERIC   | **marketing_spend_usd** |
| `kpi_9_val`           | INT64     | **signup_count** |
| `kpi_10_val`          | INT64     | **dau_count** |

## Null patterns

- `kpi_4_val` (NPS): null for ~12% of days — survey isn't daily.
- `kpi_7_val` (support tickets): null before 2023-06-01 (system launch).
- All other KPI columns are dense post-2022-01-01.

## Usage & access

| Table               | Purpose                                    |
|---------------------|--------------------------------------------|
| `a_master_view`     | Read-only source of truth for the agent    |
| `dev_customers`     | RBAC: `user_id`, `tier`                    |
| `dev_usage`         | Append-only: one row per answered question |

The service account has `BigQuery Data Viewer` on the dataset and
`BigQuery Job User` on the project.
