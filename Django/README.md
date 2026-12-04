# NetPulse Django

Independent Django implementation of the NetPulse network-monitoring scenario. This workspace does not use FastAPI, React, or the earlier NetPulse SQLite database.

## Setup

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8085
```

## Admin

Create an interactive superuser:

```powershell
python manage.py createsuperuser
```

Open `http://127.0.0.1:8085/admin/` and use Device Add/Change/List actions. Do not store credentials in source files.

## Dashboard

- `/` - dynamic device totals and location count
- `/devices/` - inventory and server-side search/type/status filters
- `/admin/` - Django Admin CRUD

Add Device links use Django URL reversing to the Admin device creation page.

## Seed data

Run twice to verify idempotency:

```powershell
python manage.py seed_devices
python manage.py seed_devices
```

A fresh database produces 15 devices: 11 online, 4 offline and 5 locations. Existing learner records are preserved; the seed uses `get_or_create(device_id=...)`.

## Django ORM examples

```powershell
python manage.py shell
```

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status="Online")
Device.objects.filter(device_type="Router")
Device.objects.filter(location="Chennai")
Device.objects.filter(device_name__icontains="Router")
```

These ORM calls map to SQL `SELECT` queries against the independent `db.sqlite3` database.

## MTV flow

Browser request -> Django URL configuration -> view -> Device ORM/model -> SQLite -> template -> HTML response.

## Validation

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```
