from app.models import AlertResponse, DeviceResponse, DeviceStatus


class InMemoryDeviceRepository:
    def __init__(self) -> None:
        self._devices: dict[str, DeviceResponse] = {}
        self._alerts: list[AlertResponse] = []

    def add_device(self, device: DeviceResponse) -> DeviceResponse:
        self._devices[device.device_id] = device.model_copy(deep=True)
        return device.model_copy(deep=True)

    def list_devices(
        self,
        status: str | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        devices = list(self._devices.values())
        if status:
            devices = [device for device in devices if device.status == status]
        if device_type:
            devices = [device for device in devices if device.device_type == device_type]
        if search:
            needle = search.casefold()
            devices = [
                device for device in devices
                if needle in device.name.casefold()
                or needle in device.device_id.casefold()
                or needle in str(device.ip_address).casefold()
            ]
        devices = sorted(devices, key=lambda device: device.device_id)
        if limit is not None:
            return [device.model_copy(deep=True) for device in devices[offset:offset + limit]]
        return [device.model_copy(deep=True) for device in devices[offset:]]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        return device.model_copy(deep=True) if device else None

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        if device is None:
            return None
        updated = device.model_copy(update={"status": status}, deep=True)
        self._devices[device_id] = updated
        return updated.model_copy(deep=True)

    def save_alert(self, alert: AlertResponse) -> None:
        self._alerts.append(alert.model_copy(deep=True))

    def list_alerts(self) -> list[AlertResponse]:
        return [alert.model_copy(deep=True) for alert in self._alerts]