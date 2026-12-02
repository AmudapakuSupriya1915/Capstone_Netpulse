# NetPulse

A small FastAPI modular monolith for registering devices and recording offline-transition alerts. Devices and alerts are stored in the local SQLite file `netpulse.db` and survive server restarts. The probe is simulated and does not contact devices.

## Setup and run

From this directory, using Python 3.11 or later:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

In VS Code, open the `NetPulse` folder and use **Python: Select Interpreter** to select `.venv/bin/python`. Open <http://127.0.0.1:8000/docs> for Swagger UI, <http://127.0.0.1:8000/openapi.json> for the contract, or <http://127.0.0.1:8000/health> for the health check. FastAPI generates OpenAPI from the route declarations and Pydantic models; Swagger UI displays that generated contract.

## Swagger walkthrough

For exact counts, start with an empty lab database; otherwise use new device IDs and account for existing records. In `POST /devices`, select **Try it out**, enter the following and execute. Expect HTTP 201.

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Register a second device using `POST /devices`:

```json
{
  "device_id": "SW-102",
  "name": "Floor Switch",
  "device_type": "switch",
  "ip_address": "192.168.10.2",
  "status": "online"
}
```

`GET /devices/summary` now reports two online devices and the types `router` and `switch`. In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}`. The summary now reports one online and one offline device. Run `GET /alerts` to see one alert, then repeat the same PATCH and GET: the alert count remains one. `GET /devices/RTR-101/probe` returns a simulated reachable result without changing the saved status or alerts. Registering `RTR-101` again returns HTTP 409. An initially offline device does not generate an alert; a later online-to-offline transition does. Restarting preserves devices and alerts as long as the same database file is used. Do not delete that file unless its data is disposable.

## Async demo

From the project root, run `python -m examples.async_probe_demo` to compare sequential and concurrent simulated checks. The demo does not contact devices or access the API's data.

## CRUD demo

Run `python -m examples.sqlite_crud_demo` to see create, read, update and delete operations on a temporary database. The API itself has no delete endpoint, and the demo never touches `netpulse.db`.

## Tests

```bash
python -m pytest -q
```

Tests use fresh in-memory repositories or temporary SQLite files, never the live database. API tests cover the contract, validation and HTTP responses; database tests cover persistence and rollback.

## Architecture

- **Routes** validate requests through models and call the service; application-level handlers translate business errors into HTTP responses.
- **Service** enforces uniqueness, finds devices and detects online-to-offline transitions without HTTP or storage details.
- **Repository** implements a typed protocol with SQLite-backed and in-memory implementations.
- **Events** create UTC-stamped offline alerts and save them through the repository.
- **Database** creates the schema on startup and commits or rolls back each request as one transaction, including a status change and its alert.

All layers run together as one deployable application, making this a modular monolith. This exercise is not a production monitoring system.

## Python runtime

Uvicorn is the ASGI server that runs the FastAPI ASGI application. ASGI supports asynchronous endpoints such as the simulated probe; its database lookup runs in a synchronous dependency on a worker thread. The older WSGI interface is synchronous and does not directly support asynchronous request handling.