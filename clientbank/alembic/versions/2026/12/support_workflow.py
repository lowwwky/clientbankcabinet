"""Ответственный, решение по спору и привязка чата."""

from alembic import op
import sqlalchemy as sa

revision = "c10000000003"
down_revision = "c10000000002"


def upgrade():
    for name in ("assigned_employee_name", "dispute_result", "decision_text"):
        op.add_column("support_requests", sa.Column(name, sa.Text()))
    op.add_column(
        "support_requests", sa.Column("decided_at", sa.DateTime(timezone=True))
    )
    op.execute(
        """UPDATE support_requests r SET assigned_employee_name=concat_ws(' ',c.first_name,c.last_name)
        FROM client_credentials u JOIN clients c ON c.client_id=u.client_id WHERE r.assigned_employee_id=u.id"""
    )
    op.execute(
        "UPDATE support_requests SET dispute_result='На рассмотрении' WHERE operation_id IS NOT NULL AND status!='Закрыто'"
    )
    op.add_column(
        "chats",
        sa.Column(
            "request_id",
            sa.Uuid(),
            sa.ForeignKey("support_requests.request_id", ondelete="SET NULL"),
        ),
    )


def downgrade():
    op.drop_column("chats", "request_id")
    for name in (
        "assigned_employee_name",
        "dispute_result",
        "decision_text",
        "decided_at",
    ):
        op.drop_column("support_requests", name)
