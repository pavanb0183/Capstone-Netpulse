from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
    AlertResponse,
    DeviceAlertAnalytics,
    DeviceAnalyticsResponse,
    DeviceResponse,
    DeviceStatus,
    DeviceTypeAnalytics,
    LatestAlertAnalytics,
)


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

    def get_device_analytics(self) -> DeviceAnalyticsResponse:
        supported_types = ("router", "switch", "server")
        valid_device = and_(
            or_(DeviceRow.status == "online", DeviceRow.status == "offline"),
            or_(*(DeviceRow.device_type == device_type for device_type in supported_types)),
        )
        totals = self._session.execute(
            select(
                func.count(DeviceRow.device_id),
                func.coalesce(func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0),
                func.coalesce(func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0),
            ).where(valid_device)
        ).one()

        grouped_rows = self._session.execute(
            select(
                DeviceRow.device_type,
                func.sum(case((DeviceRow.status == "online", 1), else_=0)).label("online_count"),
                func.sum(case((DeviceRow.status == "offline", 1), else_=0)).label("offline_count"),
                func.count(DeviceRow.device_id).label("total_count"),
            )
            .where(valid_device)
            .group_by(DeviceRow.device_type)
            .order_by(DeviceRow.device_type)
        ).all()
        grouped_by_type = {
            row.device_type: DeviceTypeAnalytics(
                device_type=row.device_type,
                online_count=row.online_count,
                offline_count=row.offline_count,
                total_count=row.total_count,
            )
            for row in grouped_rows
        }
        devices_by_type = [
            grouped_by_type.get(
                device_type,
                DeviceTypeAnalytics(
                    device_type=device_type,
                    online_count=0,
                    offline_count=0,
                    total_count=0,
                ),
            )
            for device_type in supported_types
        ]

        alert_count = func.count(AlertRow.id)
        alert_counts_rows = self._session.execute(
            select(DeviceRow.device_id, DeviceRow.name, alert_count.label("alert_count"))
            .select_from(DeviceRow)
            .outerjoin(AlertRow, DeviceRow.device_id == AlertRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .order_by(alert_count.desc(), DeviceRow.device_id)
        ).all()
        alert_counts_per_device = [
            DeviceAlertAnalytics(
                device_id=row.device_id,
                device_name=row.name,
                alert_count=row.alert_count,
            )
            for row in alert_counts_rows
        ]

        repeated_rows = self._session.execute(
            select(DeviceRow.device_id, DeviceRow.name, alert_count.label("alert_count"))
            .select_from(DeviceRow)
            .join(AlertRow, DeviceRow.device_id == AlertRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(alert_count > 1)
            .order_by(alert_count.desc(), DeviceRow.device_id)
        ).all()
        repeated_alert_devices = [
            DeviceAlertAnalytics(
                device_id=row.device_id,
                device_name=row.name,
                alert_count=row.alert_count,
            )
            for row in repeated_rows
        ]

        latest_per_device = (
            select(
                AlertRow.device_id,
                func.max(AlertRow.id).label("latest_alert_id"),
            )
            .group_by(AlertRow.device_id)
            .subquery()
        )
        latest_rows = self._session.execute(
            select(
                AlertRow.id,
                AlertRow.device_id,
                DeviceRow.name,
                AlertRow.message,
                AlertRow.timestamp,
            )
            .join(latest_per_device, AlertRow.id == latest_per_device.c.latest_alert_id)
            .join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
            .limit(10)
        ).all()
        latest_alerts = [
            LatestAlertAnalytics(
                alert_id=row.id,
                device_id=row.device_id,
                device_name=row.name,
                message=row.message,
                timestamp=row.timestamp,
            )
            for row in latest_rows
        ]
        total_alerts = self._session.scalar(select(func.count(AlertRow.id))) or 0

        return DeviceAnalyticsResponse(
            total_devices=totals[0],
            online_count=totals[1],
            offline_count=totals[2],
            devices_by_type=devices_by_type,
            total_alerts=total_alerts or 0,
            alert_counts_per_device=alert_counts_per_device,
            repeated_alert_devices=repeated_alert_devices,
            latest_alerts=latest_alerts,
        )

    @staticmethod
    def _device_to_response(row: DeviceRow) -> DeviceResponse:
        return DeviceResponse(
            device_id=row.device_id,
            name=row.name,
            device_type=row.device_type,
            ip_address=row.ip_address,
            status=row.status,
        )
