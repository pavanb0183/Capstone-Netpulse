from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceResponse, DeviceStatus


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_device(self, device: DeviceResponse) -> DeviceResponse:
        row = DeviceRow(
            device_id=device.device_id,
            name=device.name,
            device_type=device.device_type,
            ip_address=str(device.ip_address),
            status=device.status,
        )
        self._session.add(row)
        self._session.flush()
        return self._device_to_response(row)

    def list_devices(
        self,
        status: str | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        statement = select(DeviceRow).order_by(DeviceRow.device_id)
        if status:
            statement = statement.where(DeviceRow.status == status)
        if device_type:
            statement = statement.where(DeviceRow.device_type == device_type)
        if search:
            needle = f"%{search}%"
            statement = statement.where(
                DeviceRow.name.ilike(needle)
                | DeviceRow.device_id.ilike(needle)
                | DeviceRow.ip_address.ilike(needle)
            )
        if limit is not None:
            statement = statement.limit(limit).offset(offset)
        elif offset:
            statement = statement.offset(offset)
        rows = self._session.scalars(statement).all()
        return [self._device_to_response(row) for row in rows]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        row = self._session.get(DeviceRow, device_id)
        return self._device_to_response(row) if row else None

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse | None:
        row = self._session.get(DeviceRow, device_id)
        if row is None:
            return None
        row.status = status
        self._session.flush()
        return self._device_to_response(row)

    def save_alert(self, alert: AlertResponse) -> None:
        self._session.add(
            AlertRow(
                device_id=alert.device_id,
                message=alert.message,
                timestamp=alert.timestamp,
            )
        )
        self._session.flush()

    def list_alerts(self) -> list[AlertResponse]:
        rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
        return [
            AlertResponse(
                device_id=row.device_id,
                message=row.message,
                timestamp=row.timestamp,
            )
            for row in rows
        ]

    @staticmethod
    def _device_to_response(row: DeviceRow) -> DeviceResponse:
        return DeviceResponse(
            device_id=row.device_id,
            name=row.name,
            device_type=row.device_type,
            ip_address=row.ip_address,
            status=row.status,
        )
