"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-10 00:00:00.000000

"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("siren", sa.String(length=14), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("legal_name", sa.String(length=255), nullable=True),
        sa.Column("market", sa.String(length=40), nullable=False),
        sa.Column("sector", sa.String(length=100), nullable=True),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("isin", sa.String(length=12), nullable=True),
        sa.Column("lei", sa.String(length=20), nullable=True),
        sa.Column("naf_code", sa.String(length=10), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("ipo_date", sa.Date(), nullable=True),
        sa.Column("is_delisted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("delisted_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_companies")),
        sa.UniqueConstraint("isin", name=op.f("uq_companies_isin")),
        sa.UniqueConstraint("siren", name=op.f("uq_companies_siren")),
        sa.CheckConstraint("char_length(coalesce(siren, '')) <= 14", name=op.f("ck_companies_siren_len")),
    )
    op.create_index(op.f("ix_companies_market"), "companies", ["market"], unique=False)
    op.create_index(op.f("ix_companies_sector"), "companies", ["sector"], unique=False)

    op.create_table(
        "securities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("isin", sa.String(length=12), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default=sa.text("'EUR'")),
        sa.Column("market", sa.String(length=40), nullable=True),
        sa.Column("listing_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name=op.f("fk_securities_company_id_companies"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_securities")),
        sa.UniqueConstraint("isin", name=op.f("uq_securities_isin")),
        sa.UniqueConstraint("company_id", "symbol", name=op.f("uq_securities_company_symbol")),
    )
    op.create_index(op.f("ix_securities_company_id"), "securities", ["company_id"], unique=False)
    op.create_index(op.f("ix_securities_symbol"), "securities", ["symbol"], unique=False)

    op.create_table(
        "financial_periods",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("period_type", sa.String(length=20), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("fiscal_year", sa.Integer(), nullable=True),
        sa.Column("is_consolidated", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default=sa.text("'EUR'")),
        sa.Column("period_label", sa.String(length=60), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name=op.f("fk_financial_periods_company_id_companies"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_periods")),
        sa.UniqueConstraint(
            "company_id", "period_type", "period_start", "period_end", "is_consolidated",
            name=op.f("uq_financial_periods_company"),
        ),
    )
    op.create_index(op.f("ix_financial_periods_company_id"), "financial_periods", ["company_id"], unique=False)
    op.create_index(op.f("ix_financial_periods_fiscal_year"), "financial_periods", ["fiscal_year"], unique=False)

    op.create_table(
        "data_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("base_url", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("reuse_policy", sa.Text(), nullable=True),
        sa.Column("reliability", sa.String(length=20), nullable=True),
        sa.Column("last_collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_sources")),
        sa.UniqueConstraint("name", name=op.f("uq_data_sources_name")),
    )
    op.create_index(op.f("ix_data_sources_name"), "data_sources", ["name"], unique=False)

    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_processed", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("records_inserted", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("records_updated", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_runs")),
    )
    op.create_index(op.f("ix_ingestion_runs_source"), "ingestion_runs", ["source"], unique=False)

    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("document_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("document_url", sa.Text(), nullable=True),
        sa.Column("published_at", sa.Date(), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("raw_path", sa.Text(), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("file_format", sa.String(length=20), nullable=True),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name=op.f("fk_documents_company_id_companies"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
        sa.UniqueConstraint("sha256", name=op.f("uq_documents_sha256")),
        sa.CheckConstraint("char_length(sha256) = 64", name=op.f("ck_documents_sha256_len")),
    )
    op.create_index(op.f("ix_documents_company_id"), "documents", ["company_id"], unique=False)
    op.create_index(op.f("ix_documents_source"), "documents", ["source"], unique=False)

    op.create_table(
        "financial_facts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("concept", sa.String(length=255), nullable=False),
        sa.Column("value", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("unit", sa.String(length=40), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default=sa.text("'EUR'")),
        sa.Column("context", sa.String(length=100), nullable=True),
        sa.Column("dimensions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("fiscal_year", sa.Integer(), nullable=True),
        sa.Column("period_type", sa.String(length=20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name=op.f("fk_financial_facts_company_id_companies"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], name=op.f("fk_financial_facts_document_id_documents"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["period_id"], ["financial_periods.id"], name=op.f("fk_financial_facts_period_id_financial_periods"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_facts")),
        sa.UniqueConstraint(
            "company_id", "period_id", "document_id", "concept", name=op.f("uq_financial_facts_unique"),
        ),
        sa.CheckConstraint("value IS NOT NULL OR unit IS NOT NULL OR TRUE", name=op.f("ck_financial_facts_value_or_unit")),
    )
    op.create_index(op.f("ix_financial_facts_company_id"), "financial_facts", ["company_id"], unique=False)
    op.create_index(op.f("ix_financial_facts_concept"), "financial_facts", ["concept"], unique=False)
    op.create_index(op.f("ix_financial_facts_document_id"), "financial_facts", ["document_id"], unique=False)
    op.create_index(op.f("ix_financial_facts_fiscal_year"), "financial_facts", ["fiscal_year"], unique=False)
    op.create_index(op.f("ix_financial_facts_period_id"), "financial_facts", ["period_id"], unique=False)

    op.create_table(
        "daily_prices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("security_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("open", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("high", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("low", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("close", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("adjusted_close", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("volume", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["security_id"], ["securities.id"], name=op.f("fk_daily_prices_security_id_securities"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_daily_prices")),
        sa.UniqueConstraint("security_id", "date", name=op.f("uq_daily_prices_security_date")),
    )
    op.create_index(op.f("ix_daily_prices_date"), "daily_prices", ["date"], unique=False)
    op.create_index(op.f("ix_daily_prices_security_id"), "daily_prices", ["security_id"], unique=False)

    op.create_table(
        "company_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name=op.f("fk_company_events_company_id_companies"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_company_events")),
    )
    op.create_index(op.f("ix_company_events_company_id"), "company_events", ["company_id"], unique=False)
    op.create_index(op.f("ix_company_events_event_date"), "company_events", ["event_date"], unique=False)

    op.create_table(
        "computed_metrics",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("metric_name", sa.String(length=100), nullable=False),
        sa.Column("value", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("unit", sa.String(length=20), nullable=True),
        sa.Column("formula", sa.String(length=255), nullable=True),
        sa.Column("inputs", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name=op.f("fk_computed_metrics_company_id_companies"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["period_id"], ["financial_periods.id"], name=op.f("fk_computed_metrics_period_id_financial_periods"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_computed_metrics")),
        sa.UniqueConstraint("company_id", "period_id", "metric_name", name=op.f("uq_computed_metrics_unique")),
        sa.CheckConstraint("metric_name IS NOT NULL AND metric_name <> ''", name=op.f("ck_computed_metrics_name_nonempty")),
    )
    op.create_index(op.f("ix_computed_metrics_company_id"), "computed_metrics", ["company_id"], unique=False)
    op.create_index(op.f("ix_computed_metrics_metric_name"), "computed_metrics", ["metric_name"], unique=False)
    op.create_index(op.f("ix_computed_metrics_period_id"), "computed_metrics", ["period_id"], unique=False)

    op.create_table(
        "watchlists",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_watchlists")),
    )

    op.create_table(
        "watchlist_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("watchlist_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name=op.f("fk_watchlist_items_company_id_companies"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["watchlist_id"], ["watchlists.id"], name=op.f("fk_watchlist_items_watchlist_id_watchlists"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_watchlist_items")),
        sa.UniqueConstraint("watchlist_id", "company_id", name=op.f("uq_watchlist_items_unique")),
    )

    op.create_table(
        "portfolios",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolios")),
    )

    op.create_table(
        "portfolio_positions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("portfolio_id", sa.Uuid(), nullable=False),
        sa.Column("security_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("cost_basis", sa.Numeric(precision=38, scale=10), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], name=op.f("fk_portfolio_positions_portfolio_id_portfolios"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["security_id"], ["securities.id"], name=op.f("fk_portfolio_positions_security_id_securities"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolio_positions")),
        sa.UniqueConstraint("portfolio_id", "security_id", name=op.f("uq_portfolio_positions_unique")),
    )


def downgrade() -> None:
    op.drop_table("portfolio_positions")
    op.drop_table("portfolios")
    op.drop_table("watchlist_items")
    op.drop_table("watchlists")
    op.drop_table("computed_metrics")
    op.drop_table("company_events")
    op.drop_table("daily_prices")
    op.drop_table("financial_facts")
    op.drop_table("documents")
    op.drop_table("ingestion_runs")
    op.drop_table("data_sources")
    op.drop_table("financial_periods")
    op.drop_table("securities")
    op.drop_table("companies")
