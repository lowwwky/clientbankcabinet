from uuid import UUID
from fastapi import APIRouter, status

from core.dependencies import SESSION_DEPENDENCY, CURRENT_CLIENT_ID
from clients.schemas import DocumentIn, DocumentOut, DocumentUpdate, DocumentTypeOut
from clients.documents import documents_service as service

router = APIRouter(prefix="/documents", tags=["Документы"])


@router.get("/all/", response_model=list[DocumentOut])
async def get_documents(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
):
    return await service.list_documents(session=session, client_id=client_id)


@router.post("/add/", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def add_new_document(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    data: DocumentIn,
):
    return await service.add_document(session, client_id, data)


@router.patch("/update/", response_model=DocumentOut)
async def update_document(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    document_id: UUID,
    data: DocumentUpdate,
):
    document = await service.get_document(
        session=session, client_id=client_id, document_id=document_id
    )
    return await service.update_document(
        session=session,
        document=document,
        update_data=data.model_dump(exclude_unset=True),
    )


@router.delete("/delete/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    document_id: UUID,
) -> None:
    document = await service.get_document(session, document_id, client_id)
    await service.delete_document(session=session, document=document)


@router.get("/types/", response_model=list[DocumentTypeOut])
async def types(session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID):
    return await service.list_types(session)


@router.get("/main/", response_model=list[DocumentOut])
async def main_documents(session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID):
    return await service.main_documents(session, client_id)


@router.get("/{document_id}", response_model=DocumentOut)
async def detail(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, document_id: UUID
):
    return await service.get_document(session, document_id, client_id)
