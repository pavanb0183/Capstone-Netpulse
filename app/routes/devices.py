from fastapi import APIRouter, Depends, Query, status
import structlog
from app.auth import get_current_user, require_admin

from sqlalchemy.orm import Session

from app.db.database import get_session
from app.models import AlertResponse, DeviceAnalyticsResponse, DeviceCreate, DeviceResponse, DeviceSummary, ProbeResponse, StatusUpdate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter()
route_logger = structlog.get_logger("netpulse.routes")


def get_service(session: Session = Depends(get_session, scope="function")) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(session))


def get_repository(session: Session = Depends(get_session, scope="function")) -> SQLAlchemyDeviceRepository:
    return SQLAlchemyDeviceRepository(session)


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device ID already exists"}},
    dependencies=[Depends(require_admin)],
)
def register_device(device: DeviceCreate, device_service: DeviceService = Depends(get_service)):
    route_logger.info("device_registration_requested", device_id=device.device_id)
    return device_service.register(device)


DEFAULT_PAGE_SIZE = 50


@router.get("/devices", response_model=list[DeviceResponse], dependencies=[Depends(get_current_user)])
def list_devices(
    status_filter: str | None = Query(default=None, alias="status"),
    device_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    device_service: DeviceService = Depends(get_service),
):
    effective_limit = limit
    if effective_limit is None and offset:
        effective_limit = DEFAULT_PAGE_SIZE
    return device_service.list(status_filter, device_type, search, effective_limit, offset)


@router.get("/devices/summary", response_model=DeviceSummary, dependencies=[Depends(get_current_user)])
def device_summary(device_service: DeviceService = Depends(get_service)):
    return device_service.get_device_summary()


@router.get("/analytics/devices", response_model=DeviceAnalyticsResponse, dependencies=[Depends(get_current_user)])
def device_analytics(device_repository: SQLAlchemyDeviceRepository = Depends(get_repository)):
    return device_repository.get_device_analytics()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(get_current_user)],
)
def get_device(device_id: str, device_service: DeviceService = Depends(get_service)):
    return device_service.get(device_id)


@router.get(
    "/devices/{device_id}/probe",
    response_model=ProbeResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(get_current_user)],
)
async def probe_device(device_id: str, device_service: DeviceService = Depends(get_service)):
    device_service.get(device_id)
    return await simulate_device_probe(device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(require_admin)],
)
def update_device_status(
    device_id: str, update: StatusUpdate, device_service: DeviceService = Depends(get_service)
):
    return device_service.update_status(device_id, update.status)


@router.get("/alerts", response_model=list[AlertResponse], dependencies=[Depends(get_current_user)])
def list_alerts(device_repository: SQLAlchemyDeviceRepository = Depends(get_repository)):
    return device_repository.list_alerts()


@router.get("/health", response_model=dict[str, str])
def health():
    return {"status": "ok"}