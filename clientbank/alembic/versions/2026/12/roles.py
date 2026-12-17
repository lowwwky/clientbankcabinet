"""Роли учётных записей."""

from alembic import op
import sqlalchemy as sa

revision = "c10000000001"
down_revision = "37d60d2e673a"


def upgrade():
    op.add_column(
        "client_credentials",
        sa.Column("role", sa.String(16), nullable=False, server_default="client"),
    )
    op.execute("UPDATE client_credentials SET role='admin' WHERE is_superuser")
    op.create_check_constraint(
        "role_allowed",
        "client_credentials",
        "role IN ('client','support_operator','bank_employee','admin')",
    )


def downgrade():
    op.drop_column("client_credentials", "role")
