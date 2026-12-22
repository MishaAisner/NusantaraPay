import os
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import create_engine, text


async def _reset_db() -> None:
    engine = create_engine(os.environ["ALEMBIC_DATABASE_URL"])
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE liquidity_observations, fx_quotes, edge_terms, "
                "liquidity_pools, edges, bank_nodes, currencies, banks CASCADE"
            )
        )
    engine.dispose()


@pytest.fixture
async def clean_client(client: AsyncClient) -> AsyncClient:
    await _reset_db()
    return client


async def test_health(clean_client: AsyncClient) -> None:
    live = await clean_client.get("/health/live")
    ready = await clean_client.get("/health/ready")
    assert live.status_code == 200
    assert ready.status_code == 200


async def test_create_entire_network_via_api(clean_client: AsyncClient) -> None:
    eu = (
        await clean_client.post(
            "/api/v1/banks",
            json={"bic": "DEMOEU2A", "name": "DEMO-EU", "country_code": "DE"},
        )
    ).json()
    sg = (
        await clean_client.post(
            "/api/v1/banks",
            json={"bic": "DEMOSG2A", "name": "DEMO-SG", "country_code": "SG"},
        )
    ).json()
    id_bank = (
        await clean_client.post(
            "/api/v1/banks",
            json={"bic": "DEMOID2A", "name": "DEMO-ID", "country_code": "ID"},
        )
    ).json()
    eur = await clean_client.post("/api/v1/currencies", json={"code": "EUR", "minor_unit": 2})
    idr = await clean_client.post("/api/v1/currencies", json={"code": "IDR", "minor_unit": 2})
    assert eur.status_code == 201
    assert idr.status_code == 201

    eu_eur = (
        await clean_client.post(
            "/api/v1/bank-nodes", json={"bank_id": eu["id"], "currency_code": "EUR"}
        )
    ).json()
    sg_eur = (
        await clean_client.post(
            "/api/v1/bank-nodes", json={"bank_id": sg["id"], "currency_code": "EUR"}
        )
    ).json()
    sg_idr = (
        await clean_client.post(
            "/api/v1/bank-nodes", json={"bank_id": sg["id"], "currency_code": "IDR"}
        )
    ).json()
    id_idr = (
        await clean_client.post(
            "/api/v1/bank-nodes", json={"bank_id": id_bank["id"], "currency_code": "IDR"}
        )
    ).json()

    transfer = await clean_client.post(
        "/api/v1/correspondent-links",
        json={
            "from_node_id": eu_eur["id"],
            "to_node_id": sg_eur["id"],
            "kind": "TRANSFER",
            "channel": "demo-eur",
        },
    )
    fx = await clean_client.post(
        "/api/v1/correspondent-links",
        json={
            "from_node_id": sg_eur["id"],
            "to_node_id": sg_idr["id"],
            "kind": "FX",
            "channel": "demo-fx",
        },
    )
    payout = await clean_client.post(
        "/api/v1/correspondent-links",
        json={
            "from_node_id": sg_idr["id"],
            "to_node_id": id_idr["id"],
            "kind": "TRANSFER",
            "channel": "demo-idr",
        },
    )
    assert transfer.status_code == 201, transfer.text
    assert fx.status_code == 201, fx.text
    assert payout.status_code == 201, payout.text

    invalid = await clean_client.post(
        "/api/v1/correspondent-links",
        json={
            "from_node_id": sg_eur["id"],
            "to_node_id": sg_idr["id"],
            "kind": "TRANSFER",
            "channel": "invalid",
        },
    )
    assert invalid.status_code == 422

    pool = (
        await clean_client.post(
            "/api/v1/liquidity-pools",
            json={"node_id": sg_idr["id"], "account_ref": "SG-IDR-POOL"},
        )
    ).json()
    now = datetime.now(UTC)
    term = await clean_client.post(
        "/api/v1/edge-terms",
        json={
            "edge_id": fx.json()["id"],
            "pool_id": pool["id"],
            "valid_from": now.isoformat(),
            "fee_minor": 100,
            "fee_bps": 0,
            "min_minor": 1,
            "max_minor": 10_000_000,
            "base_eta_seconds": 400,
            "base_success_probability": "0.99",
            "is_enabled": True,
        },
    )
    assert term.status_code == 201, term.text

    later = now + timedelta(minutes=5)
    disabled = await clean_client.post(
        "/api/v1/edge-terms",
        json={
            "edge_id": fx.json()["id"],
            "pool_id": pool["id"],
            "valid_from": later.isoformat(),
            "fee_minor": 100,
            "fee_bps": 0,
            "min_minor": 1,
            "max_minor": 10_000_000,
            "base_eta_seconds": 400,
            "base_success_probability": "0.99",
            "is_enabled": False,
        },
    )
    assert disabled.status_code == 201, disabled.text

    quote = await clean_client.post(
        "/api/v1/fx-quotes",
        json={
            "edge_id": fx.json()["id"],
            "rate": "17000",
            "as_of": now.isoformat(),
            "expires_at": (now + timedelta(hours=1)).isoformat(),
            "source_ref": "synthetic-demo",
        },
    )
    assert quote.status_code == 201, quote.text
    assert quote.json()["rate"].startswith("17000")

    observation = await clean_client.post(
        "/api/v1/liquidity",
        json={
            "pool_id": pool["id"],
            "available_minor": 2_000_000_000,
            "observed_at": now.isoformat(),
            "source_ref": "synthetic-demo",
        },
    )
    assert observation.status_code == 201, observation.text

    listed = await clean_client.get("/api/v1/bank-nodes")
    assert listed.status_code == 200
    assert listed.json()["total"] == 4

    patched = await clean_client.patch(
        f"/api/v1/banks/{eu['id']}", json={"name": "DEMO-EU-UPDATED"}
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "DEMO-EU-UPDATED"


async def test_admin_api_key_boundary(
    clean_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import get_settings

    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("ADMIN_API_KEY", "local-test-key")
    get_settings.cache_clear()
    denied = await clean_client.get("/api/v1/banks")
    allowed = await clean_client.get("/api/v1/banks", headers={"X-API-Key": "local-test-key"})
    get_settings.cache_clear()
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("ADMIN_API_KEY", "")
    get_settings.cache_clear()
    assert denied.status_code == 401
    assert allowed.status_code == 200


async def test_missing_reference_returns_404(clean_client: AsyncClient) -> None:
    response = await clean_client.post(
        "/api/v1/bank-nodes",
        json={"bank_id": "00000000-0000-4000-8000-000000000099", "currency_code": "EUR"},
    )
    assert response.status_code == 404
