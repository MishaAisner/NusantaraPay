from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from ormar.exceptions import NoMatch

from app.api.schemas import (
    BankCreate,
    BankNodeCreate,
    BankNodeOut,
    BankOut,
    BankUpdate,
    CorrespondentLinkCreate,
    CorrespondentLinkOut,
    CurrencyCreate,
    CurrencyOut,
    EdgeTermCreate,
    EdgeTermOut,
    FxQuoteCreate,
    FxQuoteOut,
    LiquidityObservationCreate,
    LiquidityObservationOut,
    LiquidityPoolCreate,
    LiquidityPoolOut,
    Page,
)
from app.domain.network import (
    normalize_bic,
    normalize_country,
    normalize_currency,
    validate_edge_kind,
    validate_minor_unit,
    validate_observation,
    validate_quote,
    validate_term_values,
)
from app.errors import AppError
from app.infrastructure.db.connection import database
from app.infrastructure.db.models import (
    Bank,
    BankNode,
    Currency,
    Edge,
    EdgeTerm,
    FxQuote,
    LiquidityObservation,
    LiquidityPool,
)


def utcnow() -> datetime:
    return datetime.now(UTC)


def _strip(value: str) -> str:
    return value.strip()


def _fk_id(value: object) -> int | UUID:
    if hasattr(value, "id"):
        return value.id  # type: ignore[no-any-return]
    return value  # type: ignore[return-value]


def bank_out(bank: Bank) -> BankOut:
    return BankOut(
        id=bank.id,
        bic=_strip(bank.bic),
        name=bank.name,
        country_code=_strip(bank.country_code),
        is_active=bank.is_active,
        created_at=bank.created_at,
        updated_at=bank.updated_at,
    )


async def create_bank(payload: BankCreate) -> BankOut:
    now = utcnow()
    try:
        bank = await Bank.objects.create(
            bic=normalize_bic(payload.bic),
            name=payload.name.strip(),
            country_code=normalize_country(payload.country_code),
            is_active=payload.is_active,
            created_at=now,
            updated_at=now,
        )
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            raise AppError(409, "BANK_EXISTS", "A bank with this BIC already exists") from exc
        raise
    return bank_out(bank)


async def list_banks(limit: int, offset: int) -> Page[BankOut]:
    total = await Bank.objects.count()
    rows = await Bank.objects.order_by("created_at").limit(limit).offset(offset).all()
    return Page(items=[bank_out(row) for row in rows], limit=limit, offset=offset, total=total)


async def update_bank(bank_id: UUID, payload: BankUpdate) -> BankOut:
    bank = await Bank.objects.get_or_none(id=bank_id)
    if bank is None:
        raise AppError(404, "BANK_NOT_FOUND", "Bank was not found")
    updates: dict[str, object] = {"updated_at": utcnow()}
    if payload.name is not None:
        updates["name"] = payload.name.strip()
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active
    await bank.update(**updates)
    return bank_out(bank)


async def create_currency(payload: CurrencyCreate) -> CurrencyOut:
    code = normalize_currency(payload.code)
    minor_unit = validate_minor_unit(payload.minor_unit)
    existing = await Currency.objects.get_or_none(code=code)
    if existing is not None:
        raise AppError(409, "CURRENCY_EXISTS", "Currency already exists")
    currency = await Currency.objects.create(code=code, minor_unit=minor_unit)
    return CurrencyOut(code=_strip(currency.code), minor_unit=currency.minor_unit)


async def list_currencies(limit: int, offset: int) -> Page[CurrencyOut]:
    total = await Currency.objects.count()
    rows = await Currency.objects.order_by("code").limit(limit).offset(offset).all()
    return Page(
        items=[CurrencyOut(code=_strip(row.code), minor_unit=row.minor_unit) for row in rows],
        limit=limit,
        offset=offset,
        total=total,
    )


async def create_node(payload: BankNodeCreate) -> BankNodeOut:
    bank = await Bank.objects.get_or_none(id=payload.bank_id)
    if bank is None:
        raise AppError(404, "BANK_NOT_FOUND", "Bank was not found")
    code = normalize_currency(payload.currency_code)
    currency = await Currency.objects.get_or_none(code=code)
    if currency is None:
        raise AppError(404, "CURRENCY_NOT_FOUND", "Currency was not found")
    try:
        node = await BankNode.objects.create(bank=bank, currency_code=code)
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            raise AppError(409, "NODE_EXISTS", "Bank node already exists") from exc
        raise
    return BankNodeOut(id=node.id, bank_id=bank.id, currency_code=_strip(node.currency_code))


async def list_nodes(limit: int, offset: int) -> Page[BankNodeOut]:
    total = await BankNode.objects.count()
    rows = (
        await BankNode.objects.select_related("bank")
        .order_by("id")
        .limit(limit)
        .offset(offset)
        .all()
    )
    return Page(
        items=[
            BankNodeOut(
                id=row.id,
                bank_id=row.bank.id,
                currency_code=_strip(row.currency_code),
            )
            for row in rows
        ],
        limit=limit,
        offset=offset,
        total=total,
    )


async def _load_node(node_id: int) -> BankNode:
    node = await BankNode.objects.select_related("bank").get_or_none(id=node_id)
    if node is None:
        raise AppError(404, "NODE_NOT_FOUND", f"Bank node {node_id} was not found")
    return node


async def create_link(payload: CorrespondentLinkCreate) -> CorrespondentLinkOut:
    from_node = await _load_node(payload.from_node_id)
    to_node = await _load_node(payload.to_node_id)
    kind = validate_edge_kind(
        payload.kind,
        str(from_node.bank.id),
        str(to_node.bank.id),
        _strip(from_node.currency_code),
        _strip(to_node.currency_code),
        from_node.id,
        to_node.id,
    )
    try:
        edge = await Edge.objects.create(
            from_node=from_node,
            to_node=to_node,
            kind=kind,
            channel=payload.channel.strip(),
            created_at=utcnow(),
        )
    except Exception as exc:
        message = str(exc).lower()
        if "unique" in message or "duplicate" in message:
            raise AppError(409, "LINK_EXISTS", "Correspondent link already exists") from exc
        if "transfer requires" in message or "fx requires" in message:
            raise AppError(422, "INVALID_EDGE", str(exc)) from exc
        raise
    return CorrespondentLinkOut(
        id=edge.id,
        from_node_id=from_node.id,
        to_node_id=to_node.id,
        kind=edge.kind,
        channel=edge.channel,
        created_at=edge.created_at,
    )


async def list_links(limit: int, offset: int) -> Page[CorrespondentLinkOut]:
    total = await Edge.objects.count()
    rows = (
        await Edge.objects.select_related(["from_node", "to_node"])
        .order_by("id")
        .limit(limit)
        .offset(offset)
        .all()
    )
    return Page(
        items=[
            CorrespondentLinkOut(
                id=row.id,
                from_node_id=int(_fk_id(row.from_node)),
                to_node_id=int(_fk_id(row.to_node)),
                kind=row.kind,
                channel=row.channel,
                created_at=row.created_at,
            )
            for row in rows
        ],
        limit=limit,
        offset=offset,
        total=total,
    )


def term_out(term: EdgeTerm) -> EdgeTermOut:
    pool_id = None if term.pool is None else int(_fk_id(term.pool))
    return EdgeTermOut(
        id=term.id,
        edge_id=int(_fk_id(term.edge)),
        pool_id=pool_id,
        valid_from=term.valid_from,
        valid_to=term.valid_to,
        fee_minor=term.fee_minor,
        fee_bps=term.fee_bps,
        min_minor=term.min_minor,
        max_minor=term.max_minor,
        base_eta_seconds=term.base_eta_seconds,
        base_success_probability=f"{Decimal(term.base_success_probability):.8f}",
        is_enabled=term.is_enabled,
    )


async def create_term(payload: EdgeTermCreate) -> EdgeTermOut:
    edge = await Edge.objects.select_related("to_node").get_or_none(id=payload.edge_id)
    if edge is None:
        raise AppError(404, "LINK_NOT_FOUND", "Correspondent link was not found")
    pool = None
    if payload.pool_id is not None:
        pool = await LiquidityPool.objects.select_related("node").get_or_none(id=payload.pool_id)
        if pool is None:
            raise AppError(404, "POOL_NOT_FOUND", "Liquidity pool was not found")
        dest_id = int(_fk_id(edge.to_node))
        pool_node_id = int(_fk_id(pool.node))
        if pool_node_id != dest_id:
            raise AppError(
                422,
                "POOL_NODE_MISMATCH",
                "Liquidity pool must belong to the destination node",
            )
    valid_from = payload.valid_from or utcnow()
    validate_term_values(
        payload.fee_minor,
        payload.fee_bps,
        payload.min_minor,
        payload.max_minor,
        payload.base_eta_seconds,
        payload.base_success_probability,
        valid_from,
        payload.valid_to,
    )
    async with database.transaction():
        locked = await Edge.objects.select_for_update().get_or_none(id=edge.id)
        if locked is None:
            raise AppError(404, "LINK_NOT_FOUND", "Correspondent link was not found")
        current_rows = (
            await EdgeTerm.objects.filter(edge=edge.id, valid_to__isnull=True)
            .order_by("-valid_from")
            .limit(1)
            .all()
        )
        current = current_rows[0] if current_rows else None
        if current is not None:
            if valid_from <= current.valid_from:
                raise AppError(
                    409,
                    "TERM_BACKDATED",
                    "New terms cannot start at or before the current effective term",
                )
            await current.update(valid_to=valid_from)
        try:
            term = await EdgeTerm.objects.create(
                edge=edge,
                pool=pool,
                valid_from=valid_from,
                valid_to=payload.valid_to,
                fee_minor=payload.fee_minor,
                fee_bps=payload.fee_bps,
                min_minor=payload.min_minor,
                max_minor=payload.max_minor,
                base_eta_seconds=payload.base_eta_seconds,
                base_success_probability=payload.base_success_probability,
                is_enabled=payload.is_enabled,
            )
        except Exception as exc:
            message = str(exc).lower()
            if "exclude" in message or "conflict" in message:
                raise AppError(409, "TERM_OVERLAP", "Edge term validity overlaps") from exc
            raise
    return term_out(term)


async def list_terms(limit: int, offset: int) -> Page[EdgeTermOut]:
    total = await EdgeTerm.objects.count()
    rows = (
        await EdgeTerm.objects.select_related(["edge", "pool"])
        .order_by(["edge", "-valid_from"])
        .limit(limit)
        .offset(offset)
        .all()
    )
    return Page(items=[term_out(row) for row in rows], limit=limit, offset=offset, total=total)


async def create_quote(payload: FxQuoteCreate) -> FxQuoteOut:
    edge = await Edge.objects.get_or_none(id=payload.edge_id)
    if edge is None:
        raise AppError(404, "LINK_NOT_FOUND", "Correspondent link was not found")
    if edge.kind != "FX":
        raise AppError(
            422, "QUOTE_REQUIRES_FX_EDGE", "FX quotes can be published only for FX edges"
        )
    as_of = payload.as_of or utcnow()
    validate_quote(payload.rate, as_of, payload.expires_at)
    try:
        quote = await FxQuote.objects.create(
            edge=edge,
            rate=payload.rate,
            as_of=as_of,
            expires_at=payload.expires_at,
            source_ref=payload.source_ref.strip(),
        )
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            raise AppError(409, "QUOTE_EXISTS", "Quote already exists for this timestamp") from exc
        raise
    return FxQuoteOut(
        id=quote.id,
        edge_id=edge.id,
        rate=format(Decimal(quote.rate), "f"),
        as_of=quote.as_of,
        expires_at=quote.expires_at,
        source_ref=quote.source_ref,
    )


async def list_quotes(limit: int, offset: int) -> Page[FxQuoteOut]:
    total = await FxQuote.objects.count()
    rows = (
        await FxQuote.objects.select_related("edge")
        .order_by(["-as_of", "-id"])
        .limit(limit)
        .offset(offset)
        .all()
    )
    return Page(
        items=[
            FxQuoteOut(
                id=row.id,
                edge_id=int(_fk_id(row.edge)),
                rate=format(Decimal(row.rate), "f"),
                as_of=row.as_of,
                expires_at=row.expires_at,
                source_ref=row.source_ref,
            )
            for row in rows
        ],
        limit=limit,
        offset=offset,
        total=total,
    )


async def create_pool(payload: LiquidityPoolCreate) -> LiquidityPoolOut:
    node = await BankNode.objects.get_or_none(id=payload.node_id)
    if node is None:
        raise AppError(404, "NODE_NOT_FOUND", "Bank node was not found")
    try:
        pool = await LiquidityPool.objects.create(
            node=node, account_ref=payload.account_ref.strip()
        )
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            raise AppError(409, "POOL_EXISTS", "Liquidity pool already exists") from exc
        raise
    return LiquidityPoolOut(id=pool.id, node_id=node.id, account_ref=pool.account_ref)


async def list_pools(limit: int, offset: int) -> Page[LiquidityPoolOut]:
    total = await LiquidityPool.objects.count()
    rows = (
        await LiquidityPool.objects.select_related("node")
        .order_by("id")
        .limit(limit)
        .offset(offset)
        .all()
    )
    return Page(
        items=[
            LiquidityPoolOut(
                id=row.id, node_id=int(_fk_id(row.node)), account_ref=row.account_ref
            )
            for row in rows
        ],
        limit=limit,
        offset=offset,
        total=total,
    )


async def create_observation(payload: LiquidityObservationCreate) -> LiquidityObservationOut:
    pool = await LiquidityPool.objects.get_or_none(id=payload.pool_id)
    if pool is None:
        raise AppError(404, "POOL_NOT_FOUND", "Liquidity pool was not found")
    validate_observation(payload.available_minor)
    observed_at = payload.observed_at or utcnow()
    try:
        observation = await LiquidityObservation.objects.create(
            pool=pool,
            available_minor=payload.available_minor,
            observed_at=observed_at,
            source_ref=payload.source_ref.strip(),
        )
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            raise AppError(
                409, "OBSERVATION_EXISTS", "Liquidity observation already exists"
            ) from exc
        raise
    return LiquidityObservationOut(
        id=observation.id,
        pool_id=pool.id,
        available_minor=observation.available_minor,
        observed_at=observation.observed_at,
        source_ref=observation.source_ref,
    )


async def list_observations(limit: int, offset: int) -> Page[LiquidityObservationOut]:
    total = await LiquidityObservation.objects.count()
    rows = (
        await LiquidityObservation.objects.select_related("pool")
        .order_by(["-observed_at", "-id"])
        .limit(limit)
        .offset(offset)
        .all()
    )
    return Page(
        items=[
            LiquidityObservationOut(
                id=row.id,
                pool_id=int(_fk_id(row.pool)),
                available_minor=row.available_minor,
                observed_at=row.observed_at,
                source_ref=row.source_ref,
            )
            for row in rows
        ],
        limit=limit,
        offset=offset,
        total=total,
    )


async def ping_database() -> None:
    try:
        await Bank.objects.limit(1).all()
    except NoMatch:
        return
    except Exception as exc:
        raise AppError(503, "DATABASE_UNAVAILABLE", "Database is not ready") from exc
