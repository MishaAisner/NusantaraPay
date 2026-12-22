"""Milestone 1 network administration schema.

Revision ID: 0001_m1_network
Revises:
Create Date: 2026-12-22
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_m1_network"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        """
        CREATE TABLE banks (
            id CHAR(36) PRIMARY KEY,
            bic VARCHAR(11) NOT NULL UNIQUE,
            name TEXT NOT NULL,
            country_code CHAR(2) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT ck_banks_bic_len CHECK (char_length(bic) IN (8, 11)),
            CONSTRAINT ck_banks_country CHECK (country_code ~ '^[A-Z]{2}$')
        )
        """
    )
    op.execute(
        """
        CREATE TABLE currencies (
            code CHAR(3) PRIMARY KEY,
            minor_unit SMALLINT NOT NULL,
            CONSTRAINT ck_currencies_code CHECK (code ~ '^[A-Z]{3}$'),
            CONSTRAINT ck_currencies_minor_unit CHECK (minor_unit BETWEEN 0 AND 6)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE bank_nodes (
            id BIGSERIAL PRIMARY KEY,
            bank_id CHAR(36) NOT NULL REFERENCES banks(id),
            currency_code CHAR(3) NOT NULL REFERENCES currencies(code),
            CONSTRAINT uq_bank_nodes_bank_currency UNIQUE (bank_id, currency_code)
        )
        """
    )
    op.execute("CREATE INDEX ix_bank_nodes_bank_id ON bank_nodes (bank_id)")
    op.execute("CREATE INDEX ix_bank_nodes_currency_code ON bank_nodes (currency_code)")
    op.execute(
        """
        CREATE TABLE edges (
            id BIGSERIAL PRIMARY KEY,
            from_node_id BIGINT NOT NULL REFERENCES bank_nodes(id),
            to_node_id BIGINT NOT NULL REFERENCES bank_nodes(id),
            kind TEXT NOT NULL,
            channel TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL,
            CONSTRAINT ck_edges_distinct_nodes CHECK (from_node_id <> to_node_id),
            CONSTRAINT ck_edges_kind CHECK (kind IN ('TRANSFER', 'FX')),
            CONSTRAINT uq_edges_nodes_kind_channel UNIQUE (from_node_id, to_node_id, kind, channel)
        )
        """
    )
    op.execute("CREATE INDEX ix_edges_from_node_kind ON edges (from_node_id, kind)")
    op.execute("CREATE INDEX ix_edges_to_node_id ON edges (to_node_id)")
    op.execute(
        """
        CREATE TABLE liquidity_pools (
            id BIGSERIAL PRIMARY KEY,
            node_id BIGINT NOT NULL REFERENCES bank_nodes(id),
            account_ref TEXT NOT NULL,
            CONSTRAINT uq_liquidity_pools_node_account UNIQUE (node_id, account_ref)
        )
        """
    )
    op.execute("CREATE INDEX ix_liquidity_pools_node_id ON liquidity_pools (node_id)")
    op.execute(
        """
        CREATE TABLE edge_terms (
            id BIGSERIAL PRIMARY KEY,
            edge_id BIGINT NOT NULL REFERENCES edges(id),
            pool_id BIGINT REFERENCES liquidity_pools(id),
            valid_from TIMESTAMPTZ NOT NULL,
            valid_to TIMESTAMPTZ,
            fee_minor BIGINT NOT NULL,
            fee_bps INTEGER NOT NULL,
            min_minor BIGINT NOT NULL,
            max_minor BIGINT NOT NULL,
            base_eta_seconds INTEGER NOT NULL,
            base_success_probability NUMERIC(9, 8) NOT NULL,
            is_enabled BOOLEAN NOT NULL,
            CONSTRAINT ck_edge_terms_fee_minor CHECK (fee_minor >= 0),
            CONSTRAINT ck_edge_terms_fee_bps CHECK (fee_bps BETWEEN 0 AND 10000),
            CONSTRAINT ck_edge_terms_limits CHECK (min_minor >= 0 AND max_minor >= min_minor),
            CONSTRAINT ck_edge_terms_eta CHECK (base_eta_seconds > 0),
            CONSTRAINT ck_edge_terms_probability CHECK (
                base_success_probability >= 0 AND base_success_probability <= 1
            ),
            CONSTRAINT ck_edge_terms_validity CHECK (valid_to IS NULL OR valid_to > valid_from),
            CONSTRAINT ex_edge_terms_validity EXCLUDE USING gist (
                edge_id WITH =,
                tstzrange(valid_from, valid_to, '[)') WITH &&
            )
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_edge_terms_edge_valid_from ON edge_terms (edge_id, valid_from DESC)"
    )
    op.execute("CREATE INDEX ix_edge_terms_pool_id ON edge_terms (pool_id)")
    op.execute(
        """
        CREATE TABLE fx_quotes (
            id BIGSERIAL PRIMARY KEY,
            edge_id BIGINT NOT NULL REFERENCES edges(id),
            rate NUMERIC(38, 18) NOT NULL,
            as_of TIMESTAMPTZ NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            source_ref TEXT NOT NULL,
            CONSTRAINT ck_fx_quotes_rate CHECK (rate > 0),
            CONSTRAINT ck_fx_quotes_window CHECK (expires_at > as_of),
            CONSTRAINT uq_fx_quotes_edge_as_of_source UNIQUE (edge_id, as_of, source_ref)
        )
        """
    )
    op.execute("CREATE INDEX ix_fx_quotes_edge_as_of ON fx_quotes (edge_id, as_of DESC, id DESC)")
    op.execute(
        """
        CREATE TABLE liquidity_observations (
            id BIGSERIAL PRIMARY KEY,
            pool_id BIGINT NOT NULL REFERENCES liquidity_pools(id),
            available_minor BIGINT NOT NULL,
            observed_at TIMESTAMPTZ NOT NULL,
            source_ref TEXT NOT NULL,
            CONSTRAINT ck_liquidity_available CHECK (available_minor >= 0),
            CONSTRAINT uq_liquidity_obs_pool_time_source UNIQUE (pool_id, observed_at, source_ref)
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_liquidity_obs_pool_observed
        ON liquidity_observations (pool_id, observed_at DESC, id DESC)
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_node_identity_change()
        RETURNS trigger AS $$
        BEGIN
            IF NEW.bank_id IS DISTINCT FROM OLD.bank_id
               OR NEW.currency_code IS DISTINCT FROM OLD.currency_code THEN
                RAISE EXCEPTION 'bank node identity is immutable';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_bank_nodes_immutable
        BEFORE UPDATE ON bank_nodes
        FOR EACH ROW EXECUTE FUNCTION forbid_node_identity_change()
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION validate_edge_kind()
        RETURNS trigger AS $$
        DECLARE
            from_bank CHAR(36);
            to_bank CHAR(36);
            from_ccy CHAR(3);
            to_ccy CHAR(3);
        BEGIN
            SELECT bank_id, currency_code INTO from_bank, from_ccy
            FROM bank_nodes WHERE id = NEW.from_node_id;
            SELECT bank_id, currency_code INTO to_bank, to_ccy
            FROM bank_nodes WHERE id = NEW.to_node_id;
            IF NEW.kind = 'TRANSFER' THEN
                IF from_ccy <> to_ccy OR from_bank = to_bank THEN
                    RAISE EXCEPTION 'TRANSFER requires identical currencies and different banks';
                END IF;
            ELSIF NEW.kind = 'FX' THEN
                IF from_bank <> to_bank OR from_ccy = to_ccy THEN
                    RAISE EXCEPTION 'FX requires the same bank and different currencies';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_edges_validate_kind
        BEFORE INSERT OR UPDATE ON edges
        FOR EACH ROW EXECUTE FUNCTION validate_edge_kind()
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION validate_term_pool_destination()
        RETURNS trigger AS $$
        DECLARE
            pool_node BIGINT;
            dest_node BIGINT;
        BEGIN
            IF NEW.pool_id IS NULL THEN
                RETURN NEW;
            END IF;
            SELECT node_id INTO pool_node FROM liquidity_pools WHERE id = NEW.pool_id;
            SELECT to_node_id INTO dest_node FROM edges WHERE id = NEW.edge_id;
            IF pool_node IS DISTINCT FROM dest_node THEN
                RAISE EXCEPTION 'liquidity pool must belong to the destination node';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_edge_terms_pool_destination
        BEFORE INSERT OR UPDATE ON edge_terms
        FOR EACH ROW EXECUTE FUNCTION validate_term_pool_destination()
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_currency_minor_unit_change()
        RETURNS trigger AS $$
        BEGIN
            IF NEW.minor_unit IS DISTINCT FROM OLD.minor_unit
               AND EXISTS (SELECT 1 FROM bank_nodes WHERE currency_code = OLD.code) THEN
                RAISE EXCEPTION 'currency minor_unit is immutable after use';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_currencies_minor_unit_immutable
        BEFORE UPDATE ON currencies
        FOR EACH ROW EXECUTE FUNCTION forbid_currency_minor_unit_change()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_currencies_minor_unit_immutable ON currencies")
    op.execute("DROP TRIGGER IF EXISTS trg_edge_terms_pool_destination ON edge_terms")
    op.execute("DROP TRIGGER IF EXISTS trg_edges_validate_kind ON edges")
    op.execute("DROP TRIGGER IF EXISTS trg_bank_nodes_immutable ON bank_nodes")
    op.execute("DROP FUNCTION IF EXISTS forbid_currency_minor_unit_change()")
    op.execute("DROP FUNCTION IF EXISTS validate_term_pool_destination()")
    op.execute("DROP FUNCTION IF EXISTS validate_edge_kind()")
    op.execute("DROP FUNCTION IF EXISTS forbid_node_identity_change()")
    op.execute("DROP TABLE IF EXISTS liquidity_observations")
    op.execute("DROP TABLE IF EXISTS fx_quotes")
    op.execute("DROP TABLE IF EXISTS edge_terms")
    op.execute("DROP TABLE IF EXISTS liquidity_pools")
    op.execute("DROP TABLE IF EXISTS edges")
    op.execute("DROP TABLE IF EXISTS bank_nodes")
    op.execute("DROP TABLE IF EXISTS currencies")
    op.execute("DROP TABLE IF EXISTS banks")
