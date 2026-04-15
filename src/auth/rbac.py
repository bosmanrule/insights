"""Role-based access control backed by the ``dev_customers`` table.

Three tiers are recognised, each with a monthly question quota:

======== ===============
Tier     Monthly quota
======== ===============
free     25
pro      500
admin    unlimited (−1)
======== ===============

``authenticate`` is the entry point used by the Streamlit app. The companion
:func:`increment_usage` records one usage row after each *successful* agent
invocation — we do not bill users for malformed or failed queries.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from src.bq.client import BigQueryClient, get_bq_client
from src.config import get_settings
from src.utils.logging import get_logger

logger = get_logger(__name__)

TIER_QUOTAS: dict[str, int] = {
    "free": 25,
    "pro": 500,
    "admin": -1,  # -1 == unlimited
}


class AuthError(Exception):
    """Raised when a user cannot be authenticated."""


class QuotaExceededError(AuthError):
    """Raised when a user has exceeded their monthly question quota."""


@dataclass(frozen=True)
class Customer:
    """Authenticated customer principal passed into the agent."""

    user_id: str
    tier: str
    questions_this_month: int

    @property
    def quota(self) -> int:
        return TIER_QUOTAS.get(self.tier, 0)

    @property
    def has_quota_remaining(self) -> bool:
        return self.quota == -1 or self.questions_this_month < self.quota

    @property
    def questions_remaining(self) -> int | None:
        if self.quota == -1:
            return None
        return max(0, self.quota - self.questions_this_month)


def authenticate(user_id: str, client: BigQueryClient | None = None) -> Customer:
    """Look up ``user_id`` in ``dev_customers`` and enforce the monthly quota.

    Raises:
        AuthError: unknown user.
        QuotaExceededError: user exists but has no quota left this month.
    """
    if not user_id or not user_id.strip():
        raise AuthError("user_id is required")

    client = client or get_bq_client()
    settings = get_settings()
    sql = f"""
        WITH usage AS (
          SELECT COUNT(*) AS n
          FROM `{settings.usage_fqn}`
          WHERE user_id = @user_id
            AND DATE_TRUNC(ts, MONTH) = DATE_TRUNC(CURRENT_DATE(), MONTH)
        )
        SELECT c.user_id, c.tier, IFNULL(u.n, 0) AS questions_this_month
        FROM `{settings.customers_fqn}` AS c
        LEFT JOIN usage AS u ON TRUE
        WHERE c.user_id = @user_id
    """
    # Use parameterized queries to avoid SQL injection on `user_id`.
    from google.cloud import bigquery

    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("user_id", "STRING", user_id)]
    )
    job = client.client.query(sql, job_config=job_config)
    rows = list(job.result())
    if not rows:
        logger.warning("Unknown user_id attempted login: %s", user_id)
        raise AuthError(f"Unknown user_id: {user_id}")

    row = rows[0]
    customer = Customer(
        user_id=row["user_id"],
        tier=(row["tier"] or "free").lower(),
        questions_this_month=int(row["questions_this_month"]),
    )
    if not customer.has_quota_remaining:
        raise QuotaExceededError(
            f"Monthly quota of {customer.quota} reached for tier '{customer.tier}'."
        )
    logger.info(
        "Authenticated user=%s tier=%s remaining=%s",
        customer.user_id,
        customer.tier,
        customer.questions_remaining,
    )
    return customer


def increment_usage(
    customer: Customer,
    question: str,
    *,
    client: BigQueryClient | None = None,
) -> None:
    """Record one usage event for ``customer``.

    Rows are appended with a streaming insert; failures are logged but not
    re-raised so that billing hiccups never break the user experience.
    """
    client = client or get_bq_client()
    settings = get_settings()
    row = {
        "user_id": customer.user_id,
        "tier": customer.tier,
        "question": question[:1000],  # truncate to keep the row small
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    errors = client.client.insert_rows_json(settings.usage_fqn, [row])
    if errors:
        logger.error("Failed to log usage for user=%s: %s", customer.user_id, errors)
