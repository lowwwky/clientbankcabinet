"""Хеш ПИН-кода учебной банковской карты."""

from alembic import op
import sqlalchemy as sa

revision = "c10000000004"
down_revision = "c10000000003"


def upgrade():
    op.add_column("cards", sa.Column("pin_hash", sa.String(1024), nullable=True))


def downgrade():
    op.drop_column("cards", "pin_hash")
