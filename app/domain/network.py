import re
from datetime import datetime
from decimal import Decimal

from app.errors import AppError

BIC_PATTERN = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
COUNTRY_PATTERN = re.compile(r"^[A-Z]{2}$")
EDGE_KINDS = frozenset({"TRANSFER", "FX"})


def normalize_bic(bic: str) -> str:
    value = bic.strip().upper()
    if not BIC_PATTERN.fullmatch(value):
        raise AppError(422, "INVALID_BIC", "BIC must be 8 or 11 format-valid characters")
    return value


def normalize_currency(code: str) -> str:
    value = code.strip().upper()
    if not CURRENCY_PATTERN.fullmatch(value):
        raise AppError(422, "INVALID_CURRENCY", "Currency code must be ISO 4217 alpha-3")
    return value


def normalize_country(code: str) -> str:
    value = code.strip().upper()
    if not COUNTRY_PATTERN.fullmatch(value):
        raise AppError(422, "INVALID_COUNTRY", "Country code must be ISO 3166-1 alpha-2")
    return value


def validate_minor_unit(minor_unit: int) -> int:
    if minor_unit < 0 or minor_unit > 6:
        raise AppError(422, "INVALID_MINOR_UNIT", "Currency minor_unit must be between 0 and 6")
    return minor_unit


def validate_edge_kind(
    kind: str,
    from_bank_id: str,
    to_bank_id: str,
    from_currency: str,
    to_currency: str,
    from_node_id: int,
    to_node_id: int,
) -> str:
    normalized = kind.strip().upper()
    if normalized not in EDGE_KINDS:
        raise AppError(422, "INVALID_EDGE_KIND", "Edge kind must be TRANSFER or FX")
    if from_node_id == to_node_id:
        raise AppError(422, "INVALID_EDGE", "Edge source and target must differ")
    if normalized == "TRANSFER":
        if from_currency != to_currency or from_bank_id == to_bank_id:
            raise AppError(
                422,
                "INVALID_TRANSFER_EDGE",
                "TRANSFER requires identical currencies and different banks",
            )
    if normalized == "FX":
        if from_bank_id != to_bank_id or from_currency == to_currency:
            raise AppError(
                422,
                "INVALID_FX_EDGE",
                "FX requires the same bank and different currencies",
            )
    return normalized


def validate_term_values(
    fee_minor: int,
    fee_bps: int,
    min_minor: int,
    max_minor: int,
    base_eta_seconds: int,
    base_success_probability: Decimal,
    valid_from: datetime,
    valid_to: datetime | None,
) -> None:
    if fee_minor < 0 or min_minor < 0 or max_minor < 0:
        raise AppError(422, "INVALID_TERM", "Fee and amount limits must be nonnegative")
    if fee_bps < 0 or fee_bps > 10000:
        raise AppError(422, "INVALID_TERM", "fee_bps must be between 0 and 10000")
    if min_minor > max_minor:
        raise AppError(422, "INVALID_TERM", "min_minor must be less than or equal to max_minor")
    if base_eta_seconds <= 0:
        raise AppError(422, "INVALID_TERM", "base_eta_seconds must be positive")
    if base_success_probability < 0 or base_success_probability > 1:
        raise AppError(422, "INVALID_TERM", "base_success_probability must be between 0 and 1")
    if valid_to is not None and valid_to <= valid_from:
        raise AppError(422, "INVALID_TERM", "valid_to must be later than valid_from")


def validate_quote(rate: Decimal, as_of: datetime, expires_at: datetime) -> None:
    if rate <= 0:
        raise AppError(422, "INVALID_QUOTE", "FX rate must be greater than 0")
    if expires_at <= as_of:
        raise AppError(422, "INVALID_QUOTE", "expires_at must be later than as_of")


def validate_observation(available_minor: int) -> None:
    if available_minor < 0:
        raise AppError(422, "INVALID_LIQUIDITY", "available_minor must be nonnegative")
