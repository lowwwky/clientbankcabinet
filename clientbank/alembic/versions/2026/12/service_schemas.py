"""Перенос без копирования данных. Локальные ключи переезжают вместе с таблицами."""

from alembic import op
import sqlalchemy as sa

revision = "c10000000006"
down_revision = "c10000000005"

TABLES = {
    "auth": ["client_credentials", "refresh_sessions"],
    "clients": ["clients", "client_relations", "documents", "document_types"],
    "products": ["accounts", "cards"],
    "payments": ["operations", "transfers", "favorites", "recent_recipients"],
    "faq": ["faqs", "faq_votes"],
    "support": ["chats", "messages", "support_requests"],
}

LINKS = [
    *(
        (
            t,
            "client_id",
            "clients",
            "client_id",
            "CASCADE" if t == "faq_votes" else None,
        )
        for t in (
            "accounts",
            "chats",
            "client_credentials",
            "favorites",
            "recent_recipients",
            "support_requests",
            "faq_votes",
        )
    ),
    ("operations", "source_account_id", "accounts", "account_id", None),
    ("support_requests", "operation_id", "operations", "operation_id", None),
    ("support_requests", "faq_id", "faqs", "faq_id", "SET NULL"),
]


def upgrade():
    for table, col, target, _, _ in LINKS:
        op.drop_constraint(
            op.f(f"fk_{table}_{col}_{target}"),
            table,
            schema="public",
            type_="foreignkey",
        )
    for service, tables in TABLES.items():
        op.execute(sa.schema.CreateSchema(service))
        for table in tables:
            op.execute(f"ALTER TABLE public.{table} SET SCHEMA {service}")
    op.create_table(
        "movement_receipts",
        sa.Column("operation_id", sa.Uuid(), primary_key=True),
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("cancelled", sa.Boolean(), nullable=False),
        schema="products",
    )


def downgrade():
    op.drop_table("movement_receipts", schema="products")
    for service, tables in TABLES.items():
        for table in tables:
            op.execute(f"ALTER TABLE {service}.{table} SET SCHEMA public")
        op.execute(sa.schema.DropSchema(service))
    for table, col, target, key, action in LINKS:
        op.create_foreign_key(
            op.f(f"fk_{table}_{col}_{target}"),
            table,
            target,
            [col],
            [key],
            ondelete=action,
        )
