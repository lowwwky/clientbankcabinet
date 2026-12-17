from uuid import UUID
from fastapi import APIRouter
from core.dependencies import SESSION_DEPENDENCY, Operator
from support.schemas import EmployeeRequestOut, StatusIn, RequestStatus, DisputeIn
from . import employees_service as service

router = APIRouter(prefix="/employees/requests", tags=["Оператор"])


@router.get("/", response_model=list[EmployeeRequestOut])
async def all_requests(
    session: SESSION_DEPENDENCY, actor: Operator, status: RequestStatus | None = None
):
    return await service.requests(session, status)


@router.get("/new/", response_model=list[EmployeeRequestOut])
async def new_requests(session: SESSION_DEPENDENCY, actor: Operator):
    return await service.requests(session, "Создано")


@router.get("/my/", response_model=list[EmployeeRequestOut])
async def assigned(session: SESSION_DEPENDENCY, actor: Operator):
    return await service.requests(session, employee_id=actor.id)


@router.get("/{request_id}", response_model=EmployeeRequestOut)
async def detail(session: SESSION_DEPENDENCY, actor: Operator, request_id: UUID):
    return await service.get_request(session, request_id)


@router.patch("/{request_id}/assign", response_model=EmployeeRequestOut)
async def assign(session: SESSION_DEPENDENCY, actor: Operator, request_id: UUID):
    return await service.assign(session, request_id, actor)


@router.patch("/{request_id}/status", response_model=EmployeeRequestOut)
async def status(
    session: SESSION_DEPENDENCY, actor: Operator, request_id: UUID, data: StatusIn
):
    return await service.change_status(session, request_id, actor, data.status)


@router.patch("/{request_id}/dispute", response_model=EmployeeRequestOut)
async def decide(
    session: SESSION_DEPENDENCY, actor: Operator, request_id: UUID, data: DisputeIn
):
    return await service.decide(session, request_id, actor, data)
