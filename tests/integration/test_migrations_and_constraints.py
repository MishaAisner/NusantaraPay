import os
import subprocess
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

ALEMBIC_URL = os.environ["ALEMBIC_DATABASE_URL"]


def _alembic(*args: str) -> None:
    env = os.environ.copy()
    subprocess.run(["alembic", *args], check=True, env=env)


@pytest.fixture
def engine():
    engine = create_engine(ALEMBIC_URL)
    yield engine
    engine.dispose()


def test_migration_upgrade_downgrade_upgrade() -> None:
    _alembic("downgrade", "base")
    _alembic("upgrade", "head")
    _alembic("downgrade", "base")
    _alembic("upgrade", "head")


def test_transfer_trigger_and_term_exclusion(engine) -> None:
    _alembic("upgrade", "head")
    bank_a = str(uuid4())
    bank_b = str(uuid4())
    now = datetime.now(UTC)
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE liquidity_observations, fx_quotes, edge_terms, "
                "liquidity_pools, edges, bank_nodes, currencies, banks CASCADE"
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO banks (id, bic, name, country_code, is_active, created_at, updated_at)
                VALUES (:a, 'DEMOEU2A', 'DEMO-EU', 'DE', TRUE, :now, :now),
                       (:b, 'DEMOSG2A', 'DEMO-SG', 'SG', TRUE, :now, :now)
                """
            ),
            {"a": bank_a, "b": bank_b, "now": now},
        )
        connection.execute(
            text("INSERT INTO currencies (code, minor_unit) VALUES ('EUR', 2), ('IDR', 2)")
        )
        connection.execute(
            text(
                """
                INSERT INTO bank_nodes (bank_id, currency_code)
                VALUES (:a, 'EUR'), (:b, 'EUR'), (:b, 'IDR')
                """
            ),
            {"a": bank_a, "b": bank_b},
        )
        nodes = connection.execute(text("SELECT id FROM bank_nodes ORDER BY id")).all()
        eu_eur, sg_eur, sg_idr = nodes[0][0], nodes[1][0], nodes[2][0]

    with engine.begin() as connection:
        with pytest.raises((DBAPIError, IntegrityError)):
            connection.execute(
                text(
                    """
                    INSERT INTO edges (from_node_id, to_node_id, kind, channel, created_at)
                    VALUES (:src, :dst, 'TRANSFER', 'bad', :now)
                    """
                ),
                {"src": sg_eur, "dst": sg_idr, "now": now},
            )

    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO edges (from_node_id, to_node_id, kind, channel, created_at)
                VALUES (:src, :dst, 'TRANSFER', 'demo', :now)
                """
            ),
            {"src": eu_eur, "dst": sg_eur, "now": now},
        )
        edge_id = connection.execute(text("SELECT id FROM edges")).scalar_one()
        connection.execute(
            text(
                """
                INSERT INTO edge_terms (
                    edge_id, valid_from, valid_to, fee_minor, fee_bps, min_minor, max_minor,
                    base_eta_seconds, base_success_probability, is_enabled
                ) VALUES (
                    :edge_id, :valid_from, :valid_to, 100, 0, 1, 1000000, 400, 0.99, TRUE
                )
                """
            ),
            {
                "edge_id": edge_id,
                "valid_from": now,
                "valid_to": now + timedelta(days=1),
            },
        )
        with pytest.raises((DBAPIError, IntegrityError)):
            connection.execute(
                text(
                    """
                    INSERT INTO edge_terms (
                        edge_id, valid_from, valid_to, fee_minor, fee_bps, min_minor, max_minor,
                        base_eta_seconds, base_success_probability, is_enabled
                    ) VALUES (
                        :edge_id, :valid_from, :valid_to, 200, 0, 1, 1000000, 400, 0.99, TRUE
                    )
                    """
                ),
                {
                    "edge_id": edge_id,
                    "valid_from": now + timedelta(hours=1),
                    "valid_to": now + timedelta(days=2),
                },
            )
