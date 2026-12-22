import uuid
from datetime import datetime
from decimal import Decimal

import ormar

from app.infrastructure.db.connection import base_ormar_config


class Bank(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="banks")

    id: uuid.UUID = ormar.UUID(primary_key=True, default=uuid.uuid4, uuid_format="string")
    bic: str = ormar.String(max_length=11, unique=True, nullable=False)
    name: str = ormar.String(max_length=255, nullable=False)
    country_code: str = ormar.String(max_length=2, nullable=False)
    is_active: bool = ormar.Boolean(default=True, nullable=False)
    created_at: datetime = ormar.DateTime(timezone=True, nullable=False)
    updated_at: datetime = ormar.DateTime(timezone=True, nullable=False)


class Currency(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="currencies")

    code: str = ormar.String(max_length=3, primary_key=True)
    minor_unit: int = ormar.SmallInteger(nullable=False)


class BankNode(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="bank_nodes")

    id: int = ormar.BigInteger(primary_key=True)
    bank: Bank = ormar.ForeignKey(Bank, related_name="nodes", nullable=False, name="bank_id")
    currency_code: str = ormar.String(max_length=3, nullable=False)


class Edge(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="edges")

    id: int = ormar.BigInteger(primary_key=True)
    from_node: BankNode = ormar.ForeignKey(
        BankNode, related_name="outbound_edges", nullable=False, name="from_node_id"
    )
    to_node: BankNode = ormar.ForeignKey(
        BankNode, related_name="inbound_edges", nullable=False, name="to_node_id"
    )
    kind: str = ormar.String(max_length=16, nullable=False)
    channel: str = ormar.String(max_length=64, nullable=False)
    created_at: datetime = ormar.DateTime(timezone=True, nullable=False)


class LiquidityPool(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="liquidity_pools")

    id: int = ormar.BigInteger(primary_key=True)
    node: BankNode = ormar.ForeignKey(
        BankNode, related_name="pools", nullable=False, name="node_id"
    )
    account_ref: str = ormar.String(max_length=128, nullable=False)


class EdgeTerm(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="edge_terms")

    id: int = ormar.BigInteger(primary_key=True)
    edge: Edge = ormar.ForeignKey(Edge, related_name="terms", nullable=False, name="edge_id")
    pool: LiquidityPool | None = ormar.ForeignKey(
        LiquidityPool, related_name="terms", nullable=True, name="pool_id"
    )
    valid_from: datetime = ormar.DateTime(timezone=True, nullable=False)
    valid_to: datetime | None = ormar.DateTime(timezone=True, nullable=True)
    fee_minor: int = ormar.BigInteger(nullable=False)
    fee_bps: int = ormar.Integer(nullable=False)
    min_minor: int = ormar.BigInteger(nullable=False)
    max_minor: int = ormar.BigInteger(nullable=False)
    base_eta_seconds: int = ormar.Integer(nullable=False)
    base_success_probability: Decimal = ormar.Decimal(
        max_digits=9, decimal_places=8, nullable=False
    )
    is_enabled: bool = ormar.Boolean(nullable=False)


class FxQuote(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="fx_quotes")

    id: int = ormar.BigInteger(primary_key=True)
    edge: Edge = ormar.ForeignKey(Edge, related_name="quotes", nullable=False, name="edge_id")
    rate: Decimal = ormar.Decimal(max_digits=38, decimal_places=18, nullable=False)
    as_of: datetime = ormar.DateTime(timezone=True, nullable=False)
    expires_at: datetime = ormar.DateTime(timezone=True, nullable=False)
    source_ref: str = ormar.String(max_length=128, nullable=False)


class LiquidityObservation(ormar.Model):
    ormar_config = base_ormar_config.copy(tablename="liquidity_observations")

    id: int = ormar.BigInteger(primary_key=True)
    pool: LiquidityPool = ormar.ForeignKey(
        LiquidityPool, related_name="observations", nullable=False, name="pool_id"
    )
    available_minor: int = ormar.BigInteger(nullable=False)
    observed_at: datetime = ormar.DateTime(timezone=True, nullable=False)
    source_ref: str = ormar.String(max_length=128, nullable=False)
