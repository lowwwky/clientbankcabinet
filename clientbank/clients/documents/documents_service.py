from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Document
from fastapi import HTTPException
from clients.schemas import DocumentIn
from datetime import date
import re
from core.models.clients import Client, DocumentType

FORMATS = {
    "Паспорт РФ": (r"[0-9]{4}", 6),
    "Загранпаспорт": (r"[0-9]{2}", 7),
    "СНИЛС": (None, 11),
    "ИНН": (None, 12),
    "Свидетельство о рождении": (r"[IVXLCDM]+-[А-ЯЁ]{2}", 6),
}


async def list_types(session: AsyncSession):
    return (
        await session.scalars(select(DocumentType).order_by(DocumentType.name))
    ).all()


async def main_documents(session: AsyncSession, client_id: UUID):
    return (
        await session.scalars(
            select(Document).where(
                Document.client_id == client_id,
                Document.document_type.in_(["Паспорт РФ", "СНИЛС"]),
            )
        )
    ).all()


async def validate_document(session: AsyncSession, doc: Document) -> None:
    name = doc.document_type
    if name not in FORMATS or not await session.get(DocumentType, name):
        raise HTTPException(422, "Выберите тип документа из справочника")
    pattern, length = FORMATS[name]
    if not re.fullmatch("[0-9]{%d}" % length, doc.number or ""):
        raise HTTPException(422, f"Номер должен содержать {length} цифр")
    if pattern and not re.fullmatch(pattern, doc.series or ""):
        raise HTTPException(422, "Проверьте серию документа")
    if not pattern and doc.series:
        raise HTTPException(422, "У этого типа документа нет серии")
    if pattern and not doc.issued_by:
        raise HTTPException(422, "Укажите, кем выдан документ")
    if doc.issued_by and not re.fullmatch(r"""[\w .,'"/()№–-]+""", doc.issued_by):
        raise HTTPException(422, "Недопустимые символы в названии органа выдачи")
    if not doc.issue_date or doc.issue_date > date.today():
        raise HTTPException(422, "Проверьте дату выдачи")
    if name == "Свидетельство о рождении":
        from clients.service import is_minor

        if not is_minor((await session.get(Client, doc.client_id)).birth_date):
            raise HTTPException(422, "Свидетельство доступно только несовершеннолетним")


async def list_documents(
    session: AsyncSession,
    client_id: UUID,
) -> list[Document]:
    result = await session.scalars(
        select(Document).where(Document.client_id == client_id)
    )
    return list(result.all())


async def get_document(
    session: AsyncSession,
    document_id: UUID,
    client_id: UUID,
) -> Document:
    document = await session.scalar(
        select(Document).where(
            Document.document_id == document_id,
            Document.client_id == client_id,
        )
    )

    if document is None:
        raise HTTPException(404, "Документ не найден")
    return document


async def add_document(
    session: AsyncSession,
    client_id: UUID,
    data: DocumentIn,
) -> Document:
    document = Document(client_id=client_id, **data.model_dump())
    await validate_document(session, document)
    session.add(document)
    await session.commit()
    await session.refresh(document)
    return document


async def update_document(
    session: AsyncSession,
    document: Document,
    update_data: dict,
) -> Document:
    current = {key: getattr(document, key) for key in DocumentIn.model_fields}
    candidate = Document(client_id=document.client_id, **(current | update_data))
    await validate_document(session, candidate)
    if candidate.document_type != document.document_type:
        document.legacy_type = None
    for key, value in update_data.items():
        setattr(document, key, value)
    await session.commit()
    await session.refresh(document)
    return document


async def delete_document(
    session: AsyncSession,
    document: Document,
):
    await session.delete(document)
    await session.commit()
