"""Оценки FAQ и ссылка из обращения."""

from alembic import op
import sqlalchemy as sa

revision = "58e651b71e13"
down_revision = "ef6bf3e31011"


def upgrade():
    op.create_table(
        "faq_votes",
        sa.Column(
            "client_id",
            sa.Uuid(),
            sa.ForeignKey("clients.client_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "faq_id",
            sa.Uuid(),
            sa.ForeignKey("faqs.faq_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("helpful", sa.Boolean(), nullable=False),
    )
    op.add_column(
        "support_requests",
        sa.Column(
            "faq_id", sa.Uuid(), sa.ForeignKey("faqs.faq_id", ondelete="SET NULL")
        ),
    )


def downgrade():
    op.drop_column("support_requests", "faq_id")
    op.drop_table("faq_votes")
