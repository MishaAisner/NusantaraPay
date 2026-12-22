from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.network import (
    normalize_bic,
    validate_edge_kind,
    validate_quote,
    validate_term_values,
)
from app.errors import AppError


def test_bic_accepts_8_and_11_characters() -> None:
    assert normalize_bic("demoeu2a") == "DEMOEU2A"
    assert normalize_bic("DEMOEU2AXXX") == "DEMOEU2AXXX"


def test_bic_rejects_invalid_length() -> None:
    with pytest.raises(AppError) as exc:
        normalize_bic("SHORT")
    assert exc.value.code == "INVALID_BIC"


def test_transfer_and_fx_edge_rules() -> None:
    assert (
        validate_edge_kind("TRANSFER", "bank-a", "bank-b", "EUR", "EUR", 1, 2) == "TRANSFER"
    )
    assert validate_edge_kind("FX", "bank-a", "bank-a", "EUR", "IDR", 1, 3) == "FX"
    with pytest.raises(AppError):
        validate_edge_kind("TRANSFER", "bank-a", "bank-a", "EUR", "EUR", 1, 2)
    with pytest.raises(AppError):
        validate_edge_kind("FX", "bank-a", "bank-b", "EUR", "IDR", 1, 3)


def test_term_and_quote_boundaries() -> None:
    now = datetime.now(UTC)
    validate_term_values(100, 0, 1, 1000, 400, Decimal("0.99"), now, None)
    with pytest.raises(AppError):
        validate_term_values(100, 0, 10, 1, 400, Decimal("0.99"), now, None)
    validate_quote(Decimal("17000"), now, now + timedelta(hours=1))
    with pytest.raises(AppError):
        validate_quote(Decimal("0"), now, now + timedelta(hours=1))
