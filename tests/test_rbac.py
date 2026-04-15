"""Tests for :mod:`src.auth.rbac`."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.auth.rbac import (
    TIER_QUOTAS,
    AuthError,
    Customer,
    QuotaExceededError,
    authenticate,
)


def _fake_client(rows: list[dict]) -> MagicMock:
    bq_client = MagicMock()
    job = MagicMock()
    job.result.return_value = [MagicMock(**{"__getitem__": lambda _, k: row[k]}) for row in rows]
    # Each fake row must behave like a Mapping for `row["user_id"]` access.
    job.result.return_value = [_Row(r) for r in rows]
    bq_client.client.query.return_value = job
    return bq_client


class _Row(dict):
    """Tiny dict subclass that behaves like a ``bigquery.Row``."""


def test_authenticate_unknown_user_raises() -> None:
    client = _fake_client([])
    with pytest.raises(AuthError):
        authenticate("ghost", client=client)


def test_authenticate_empty_user_id_raises() -> None:
    client = _fake_client([])
    with pytest.raises(AuthError):
        authenticate("   ", client=client)


def test_authenticate_happy_path() -> None:
    client = _fake_client(
        [{"user_id": "alice", "tier": "pro", "questions_this_month": 3}]
    )
    customer = authenticate("alice", client=client)
    assert customer.user_id == "alice"
    assert customer.tier == "pro"
    assert customer.questions_this_month == 3
    assert customer.has_quota_remaining
    assert customer.questions_remaining == TIER_QUOTAS["pro"] - 3


def test_authenticate_quota_exceeded() -> None:
    client = _fake_client(
        [{"user_id": "bob", "tier": "free", "questions_this_month": TIER_QUOTAS["free"]}]
    )
    with pytest.raises(QuotaExceededError):
        authenticate("bob", client=client)


def test_admin_tier_is_unlimited() -> None:
    customer = Customer(user_id="root", tier="admin", questions_this_month=9_999_999)
    assert customer.has_quota_remaining
    assert customer.questions_remaining is None
