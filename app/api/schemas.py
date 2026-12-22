from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class Page[T](BaseModel):
    items: list[T]
    limit: int
    offset: int
    total: int


class BankCreate(BaseModel):
    bic: str = Field(..., examples=["DEMOEU2A"])
    name: str = Field(..., examples=["DEMO-EU"])
    country_code: str = Field(..., examples=["DE"])
    is_active: bool = True


class BankUpdate(BaseModel):
    name: str | None = None
    is_active: bool | None = None


class BankOut(BaseModel):
    id: UUID
    bic: str
    name: str
    country_code: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CurrencyCreate(BaseModel):
    code: str = Field(..., examples=["EUR"])
    minor_unit: int = Field(..., examples=[2])


class CurrencyOut(BaseModel):
    code: str
    minor_unit: int


class BankNodeCreate(BaseModel):
    bank_id: UUID
    currency_code: str = Field(..., examples=["EUR"])


class BankNodeOut(BaseModel):
    id: int
    bank_id: UUID
    currency_code: str


class CorrespondentLinkCreate(BaseModel):
    from_node_id: int
    to_node_id: int
    kind: str = Field(..., examples=["TRANSFER"])
    channel: str = Field(..., examples=["demo-sepa"])


class CorrespondentLinkOut(BaseModel):
    id: int
    from_node_id: int
    to_node_id: int
    kind: str
    channel: str
    created_at: datetime


class EdgeTermCreate(BaseModel):
    edge_id: int
    pool_id: int | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    fee_minor: int
    fee_bps: int = 0
    min_minor: int
    max_minor: int
    base_eta_seconds: int
    base_success_probability: Decimal
    is_enabled: bool = True


class EdgeTermOut(BaseModel):
    id: int
    edge_id: int
    pool_id: int | None
    valid_from: datetime
    valid_to: datetime | None
    fee_minor: int
    fee_bps: int
    min_minor: int
    max_minor: int
    base_eta_seconds: int
    base_success_probability: str
    is_enabled: bool


class FxQuoteCreate(BaseModel):
    edge_id: int
    rate: Decimal
    as_of: datetime | None = None
    expires_at: datetime
    source_ref: str


class FxQuoteOut(BaseModel):
    id: int
    edge_id: int
    rate: str
    as_of: datetime
    expires_at: datetime
    source_ref: str


class LiquidityPoolCreate(BaseModel):
    node_id: int
    account_ref: str


class LiquidityPoolOut(BaseModel):
    id: int
    node_id: int
    account_ref: str


class LiquidityObservationCreate(BaseModel):
    pool_id: int
    available_minor: int
    observed_at: datetime | None = None
    source_ref: str


class LiquidityObservationOut(BaseModel):
    id: int
    pool_id: int
    available_minor: int
    observed_at: datetime
    source_ref: str
