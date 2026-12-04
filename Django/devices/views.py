from django.db.models import Q
from django.shortcuts import render

from .models import Device


def dashboard(request):
    total_devices = Device.objects.count()
    online_count = Device.objects.filter(status=Device.Status.ONLINE).count()
    offline_count = Device.objects.filter(status=Device.Status.OFFLINE).count()
    location_count = Device.objects.exclude(location="").values("location").distinct().count()

    return render(request, "devices/dashboard.html", {
        "total_devices": total_devices,
        "online_count": online_count,
        "offline_count": offline_count,
        "location_count": location_count,
    })


def device_list(request):
    devices = Device.objects.all()

    search = request.GET.get("search", "").strip()
    device_type = request.GET.get("device_type", "").strip()
    status = request.GET.get("status", "").strip()

    if search:
        devices = devices.filter(
            Q(device_name__icontains=search)
            | Q(device_id__icontains=search)
            | Q(ip_address__icontains=search)
            | Q(location__icontains=search)
        )
    if device_type:
        devices = devices.filter(device_type=device_type)
    if status:
        devices = devices.filter(status=status)

    return render(request, "devices/device_list.html", {
        "devices": devices,
        "search": search,
        "device_type": device_type,
        "status": status,
        "device_types": Device.DeviceType.choices,
        "statuses": Device.Status.choices,
    })
