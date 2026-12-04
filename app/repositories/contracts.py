from typing import Protocol

from app.models import AlertResponse, DeviceResponse, DeviceStatus


class DeviceRepository(Protocol):
    def add_device(self, device: DeviceResponse) -> DeviceResponse: ...

    def list_devices(
        self,
        status: str | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]: ...

    def get_device(self, device_id: str) -> DeviceResponse | None: ...

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse | None: ...

    def save_alert(self, alert: AlertResponse) -> None: ...

    def list_alerts(self) -> list[AlertResponse]: ...
