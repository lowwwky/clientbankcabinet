"""Сессии обновления токенов."""

from alembic import op
import sqlalchemy as sa

revision = "37d60d2e673a"
down_revision = "58e651b71e13"


def upgrade():
    op.create_table(
        "refresh_sessions",
        sa.Column("digest", sa.String(), primary_key=True),
        sa.Column(
            "credential_id",
            sa.Uuid(),
            sa.ForeignKey("client_credentials.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
    )


def downgrade():
    op.drop_table("refresh_sessions")
