# NetPulse

NetPulse is a small modular monolith for registering devices and recording offline transitions. It does not ping devices or use a database. All data is in memory and is lost when the application process restarts.

## Start

From the project root on Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for Swagger UI or http://127.0.0.1:8000/openapi.json for the API schema. In VS Code, select `.venv/bin/python` as the Python interpreter if it is not already selected.

## Swagger walkthrough

For a clean walkthrough, restart the server first. In `POST /devices`, select Try it out and submit:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect 201. In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status":"offline"}` twice. Both responses are 200. `GET /alerts` returns exactly one alert. Registering `RTR-101` again returns 409. A missing device returns 404; invalid fields return 422. Restart the process or use another ID to repeat the walkthrough.

## Tests

```bash
python -m pytest -q
```

Tests instantiate fresh repositories and do not require a database.

## Summary and simulated probes

`GET /devices/summary` reports total, online, offline, and sorted unique device types. `GET /devices/{device_id}/probe` returns a simulated result after a short asynchronous wait. It does not contact a real device, change status, create alerts, or persist data.

Compare sequential and concurrent waits:

```bash
python -m examples.async_probe_demo
```

## SQLite persistence and Python runtime

NetPulse now stores devices and alerts in `netpulse.db` in the project directory. The file is ignored by Git and persists across Uvicorn restarts. Device status and its offline alert are committed together by the request-scoped SQLAlchemy session.

Uvicorn is the ASGI server, FastAPI is the ASGI application, and ASGI supports async endpoints such as the simulated probe. Synchronous SQLAlchemy database operations run in sync route handlers in this beginner lab; WSGI is the older synchronous server interface used for traditional web frameworks. SQLite lookups should not be placed directly in async routes for a larger production application.

## Structured logging and request tracing

NetPulse emits application events as one JSON object per log line. Request tracing is provided by `X-Request-ID`: send a safe value containing 1-64 letters, numbers, underscores or hyphens, or let middleware generate one. The response always returns the same ID. Stable event fields include `event`, `level`, `timestamp`, `request_id`, and `device_id` where relevant.

Use `request_id` to correlate middleware, service, and alert events for one HTTP request. Use `device_id` to identify the target device; the two values are intentionally different. `INFO` records successful operations, `WARNING` records handled 404/409 domain errors, and `ERROR` records unexpected failures. Request completion includes method, path template, status code, and duration in milliseconds.

Log only safe fields. Do not log request bodies, credentials, passwords, tokens, authorization values, or connection URLs. A redaction processor masks exact sensitive keys such as `password`, `token`, `api_key`, `authorization`, and `secret`, but it is a last-resort safety net.

Example Bash trace:

```bash
curl -i -X PATCH "http://127.0.0.1:8000/devices/RTR-401/status" \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: lab-trace-401" \
  -d '{"status":"offline"}'
```

Run the standalone temporary-database CRUD demonstration:

```bash
python -m examples.sqlite_crud_demo
```

## Architecture

- Routes validate HTTP requests and translate service errors into HTTP responses.
- The service enforces duplicate and missing-device rules and detects online-to-offline transitions.
- The repository owns the device dictionary and alert list, returning copies to callers.
- The event creates a UTC-stamped offline alert and saves it through the repository.

These modules run together as one deployable application, so NetPulse is a modular monolith. A future database repository can implement the same `DeviceRepository` interface and be injected into `DeviceService` without changing the service's business rules. FastAPI generates `/openapi.json` from the route declarations and Pydantic models; Swagger UI displays that schema and its examples.