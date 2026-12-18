"""Уникальный номер банковской карты."""

from alembic import op

revision = "c10000000005"
down_revision = "c10000000004"


def upgrade():
    op.create_unique_constraint(op.f("uq_cards_card_number"), "cards", ["card_number"])


def downgrade():
    op.drop_constraint(op.f("uq_cards_card_number"), "cards", type_="unique")
