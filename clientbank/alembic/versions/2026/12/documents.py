"""Типы документов и сохранение старых названий."""

from alembic import op
import sqlalchemy as sa

revision = "c10000000002"
down_revision = "c10000000001"

TYPES = {
    "Паспорт РФ": "Удостоверения личности",
    "Загранпаспорт": "Удостоверения личности",
    "СНИЛС": "Госуслуги",
    "ИНН": "Госуслуги",
    "Свидетельство о рождении": "Удостоверения личности",
}


def upgrade():
    table = op.create_table(
        "document_types",
        sa.Column("name", sa.String(200), primary_key=True),
        sa.Column("category", sa.String(100), nullable=False),
    )
    op.bulk_insert(table, [dict(name=n, category=c) for n, c in TYPES.items()])
    op.add_column("documents", sa.Column("legacy_type", sa.String(200)))
    aliases = {n.lower(): n for n in TYPES}
    aliases.update(
        {
            "passport": "Паспорт РФ",
            "паспорт": "Паспорт РФ",
            "заграничный паспорт": "Загранпаспорт",
            "snils": "СНИЛС",
            "inn": "ИНН",
        }
    )
    op.execute("UPDATE documents SET legacy_type=document_type")
    for old, new in aliases.items():
        op.execute(
            sa.text(
                "UPDATE documents SET document_type=:new WHERE lower(trim(legacy_type))=:old"
            ).bindparams(new=new, old=old)
        )
    op.execute("""DO $$ DECLARE unknown_types text;
    BEGIN
      SELECT string_agg(DISTINCT quote_literal(document_type),', ') INTO unknown_types FROM documents
      WHERE document_type NOT IN (SELECT name FROM document_types);
      IF unknown_types IS NOT NULL THEN RAISE EXCEPTION 'Неизвестные типы документов %', unknown_types; END IF;
    END $$""")
    op.create_foreign_key(
        "fk_document_type", "documents", "document_types", ["document_type"], ["name"]
    )
    for col in ("series", "issued_by"):
        op.alter_column("documents", col, nullable=True)


def downgrade():
    op.drop_constraint("fk_document_type", "documents", type_="foreignkey")
    op.execute(
        "UPDATE documents SET document_type=coalesce(legacy_type,document_type),series=coalesce(series,''),issued_by=coalesce(issued_by,'')"
    )
    for col in ("series", "issued_by"):
        op.alter_column("documents", col, nullable=False)
    op.drop_column("documents", "legacy_type")
    op.drop_table("document_types")
