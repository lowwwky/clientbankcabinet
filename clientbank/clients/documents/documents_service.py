from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Document
from fastapi import HTTPException
from clients.schemas import DocumentIn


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
    session.add(document)
    await session.commit()
    await session.refresh(document)
    return document


async def update_document(
    session: AsyncSession,
    document: Document,
    update_data: dict,
) -> Document:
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
