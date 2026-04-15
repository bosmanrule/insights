"""Smoke test — hit BigQuery and Gemini once to confirm wiring.

Run::

    python scripts/smoke_test.py

Exits with a non-zero status on the first failure so it can be chained into
a ``make`` target or a pre-deploy sanity check.
"""

from __future__ import annotations

import sys

from dotenv import load_dotenv

from src.agent.llm import get_agent_llm
from src.bq.client import get_bq_client
from src.config import get_settings
from src.utils.logging import get_logger

load_dotenv()
logger = get_logger("smoke")


def check_bigquery() -> None:
    client = get_bq_client()
    settings = get_settings()
    sql = f"SELECT 1 AS ok, CURRENT_TIMESTAMP() AS ts, '{settings.master_view_fqn}' AS target"
    result = client.run_query(sql)
    logger.info("BigQuery OK — job=%s row=%s", result.job_id, result.dataframe.iloc[0].to_dict())


def check_gemini() -> None:
    llm = get_agent_llm()
    reply = llm.invoke("Say the word PONG and nothing else.")
    text = getattr(reply, "content", str(reply))
    logger.info("Gemini OK — reply=%r", text.strip()[:120])


def main() -> int:
    try:
        check_bigquery()
        check_gemini()
    except Exception:  # noqa: BLE001
        logger.exception("Smoke test failed")
        return 1
    logger.info("All checks passed ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
