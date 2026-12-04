# NetPulse

**Secure coding capstone:** This repository contains the FastAPI API and React client. Use the React FastAPI mode for the JWT workflow; its default build mode remains compatible with the separate Django app under `Capstone_project`, which is documented in [Capstone_project/README.md](Capstone_project/README.md) and is not modified by the security workflow.

A small FastAPI modular monolith for registering devices and recording offline-transition alerts. Devices and alerts are stored in the local SQLite file `netpulse.db` and survive server restarts. The probe is simulated and does not contact devices.

## Secure coding guide

See the [NetPulse secure coding learner guide](docs/09_Capstone_Hands-on_9_NetPulse_Secure_Coding_Learner.docx) and the [verified security assessment](SECURITY_ASSESSMENT.md).

## Setup and run

From this directory, using Python 3.11 or later:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Set a high-entropy `JWT_SECRET_KEY` and local `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` values in `.env`. Use passwords of at least eight characters for the demo seeder. `.env` is ignored by Git; never put real credentials in source control. If `JWT_SECRET_KEY` is absent, a random in-memory key is generated and existing tokens become invalid after a restart.

In the first terminal, seed the two local accounts and run FastAPI:

```bash
python -m scripts.seed_users
python -m uvicorn app.main:app --reload --port 8001
```

In a second terminal, start the React dashboard:

```bash
cd frontend
npm ci
npm run dev:fastapi
```

Open <http://127.0.0.1:5173/>. Vite proxies API requests to FastAPI on port 8001. `npm run build:fastapi` builds this JWT mode; plain `npm run build` retains the Django-compatible static build. Swagger UI is at <http://127.0.0.1:8001/docs>, the generated contract at <http://127.0.0.1:8001/openapi.json>, and the public health check at <http://127.0.0.1:8001/health>.

Login returns a 30-minute bearer token held only in browser memory. Refreshing the page requires signing in again. Anyone can create an account from the sign-in page; public registration always creates a Viewer and cannot assign an admin role. Provision the Admin account with the local seeder. Admins can read and write inventory; viewers can read but receive HTTP 403 for writes. FastAPI enforces these rules regardless of which controls the React UI displays.

## Swagger walkthrough

Use `POST /auth/login` with the locally configured Admin credentials, then select **Authorize** in Swagger UI and enter the returned bearer token. A viewer token can read devices and alerts but cannot write. Start with an empty lab database for exact counts; otherwise use new device IDs and account for existing records. In `POST /devices`, select **Try it out**, enter the following and execute. Expect HTTP 201 with an Admin token.

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online",
  "location": "Chennai"
}
```

Register a second device using `POST /devices`:

```json
{
  "device_id": "SW-102",
  "name": "Floor Switch",
  "device_type": "switch",
  "ip_address": "192.168.10.2",
  "status": "online",
  "location": "Chennai"
}
```

`GET /devices/summary` now reports two online devices and the types `router` and `switch`. In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}` with an Admin token. The summary now reports one online and one offline device. Run `GET /alerts` to see one alert, then repeat the same PATCH and GET: the alert count remains one. `GET /devices/RTR-101/probe` returns a simulated reachable result without changing the saved status or alerts. Registering `RTR-101` again returns HTTP 409. An initially offline device does not generate an alert; a later online-to-offline transition does. Restarting preserves devices and alerts as long as the same database file is used. Do not delete that file unless its data is disposable.

## Async demo

From the project root, run `python -m examples.async_probe_demo` to compare sequential and concurrent simulated checks. The demo does not contact devices or access the API's data.

## CRUD demo

Run `python -m examples.sqlite_crud_demo` to see create, read, update and delete operations on a temporary database. The API itself has no delete endpoint, and the demo never touches `netpulse.db`.

## Inventory and demo data

Authenticated `GET /devices` returns all matching devices sorted by ID. Optional query parameters are `status`, `device_type`, `search` (case-insensitive name, ID, type, IP or location), `limit` (1-100) and `offset` (0 or more). If only `offset` is provided, the default page size is 10.

Run `python scripts/seed_devices.py` from the project root to add the 15 demo devices. Repeating the command skips devices whose names or IP addresses already exist; it does not overwrite existing records. Devices created offline do not generate alerts.

## Dashboard

The React dashboard signs in through FastAPI and keeps access tokens in memory only. Admin-only controls are hidden for viewers, while API dependencies enforce the same authorization on every write. Device and alert requests use bearer tokens; there are no browser cookies or local-storage tokens in this flow.

## Tests

```bash
python -m pytest -q
```

Tests use fresh in-memory repositories or temporary SQLite files, never the live database. They cover authentication, role enforcement, token errors, validation, headers, CORS, migration preservation, seeding, persistence and rollback. Validate the frontend with `cd frontend && npm run build:fastapi && npm run lint`; use plain `npm run build` for the Django-compatible static mode.

## Request tracing

NetPulse writes one JSON object per application event. Fields include `event`, `level`, `timestamp`, `request_id`, and, for device events, `device_id`. A request ID identifies one HTTP request; a device ID identifies a device across many requests. Send an `X-Request-ID` containing 1-64 ASCII letters, digits, underscores or hyphens, or let the server generate one. The response returns the accepted or generated ID.

```bash
curl -i -X PATCH http://127.0.0.1:8001/devices/RTR-401/status \
  -H 'Authorization: Bearer <admin-access-token>' \
  -H 'Content-Type: application/json' -H 'X-Request-ID: lab-trace-401' \
  -d '{"status":"offline"}'
```

Create the device first and use a fresh ID if it already exists. Search application logs for `lab-trace-401` to correlate `device_status_changed`, `offline_alert_created`, and `request_completed`. The completion event includes the method, route template, status code, and duration in milliseconds. Business events indicate work staged in the request; the completion status shows whether the transaction succeeded. INFO records normal work, WARNING records handled 404/409 errors, and ERROR records unexpected failures with a sanitized stack trace.

Never log request bodies, passwords, tokens, personal data, connection strings or untrusted exception messages. The case-insensitive redactor masks top-level `password`, `token`, `api_key`, `authorization`, and `secret` fields only; it is a last-resort safety net, not protection for nested structures or secrets embedded in other values. Use safe device identifiers and keep credentials out of URLs. Uvicorn's separate access and error logs are not processed by this redactor: use `--no-access-log` to disable access lines, and avoid putting secrets in exception messages that the server might report.

## Architecture

- **Routes** validate requests through models and call the service; application-level handlers translate business errors into HTTP responses.
- **Service** enforces uniqueness, finds devices and detects online-to-offline transitions without HTTP or storage details.
- **Repository** implements a typed protocol with SQLite-backed and in-memory implementations.
- **Events** create UTC-stamped offline alerts and save them through the repository.
- **Database** creates the schema on startup and commits or rolls back each request as one transaction, including a status change and its alert.

All layers run together as one deployable application, making this a modular monolith. This exercise is not a production monitoring system.

## Python runtime

Uvicorn is the ASGI server that runs the FastAPI ASGI application. ASGI supports asynchronous endpoints such as the simulated probe; its database lookup runs in a synchronous dependency on a worker thread. The older WSGI interface is synchronous and does not directly support asynchronous request handling.