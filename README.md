# NetPulse

A small FastAPI modular monolith for registering devices and recording offline-transition alerts. It does not ping devices or use a database. All devices and alerts are held in memory and reset when the server process restarts.

## Setup and run

From this directory, using Python 3.11 or later:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

In VS Code, open the `NetPulse` folder and use **Python: Select Interpreter** to select `.venv/bin/python`. Open <http://127.0.0.1:8000/docs> for Swagger UI, <http://127.0.0.1:8000/openapi.json> for the contract, or <http://127.0.0.1:8000/health> for the health check. FastAPI generates OpenAPI from the route declarations and Pydantic models; Swagger UI displays that generated contract.

## Swagger walkthrough

For a clean walkthrough, restart the server first. In `POST /devices`, select **Try it out**, enter the following and execute. Expect HTTP 201.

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

`GET /devices/summary` now reports two online devices and the types `router` and `switch`. In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}`. The summary now reports one online and one offline device. Run `GET /alerts` to see one alert, then repeat the same PATCH and GET: the alert count remains one. `GET /devices/RTR-101/probe` returns a simulated reachable result without changing the saved status or alerts. Registering `RTR-101` again returns HTTP 409. An initially offline device does not generate an alert; a later online-to-offline transition does. Restarting clears all devices and alerts.

## Async demo

From the project root, run `python -m examples.async_probe_demo` to compare sequential and concurrent simulated checks. The demo does not contact devices or access the API's data.

## Tests

```bash
python -m pytest -q
```

Each test uses a fresh in-memory repository. API tests also cover the contract, validation and HTTP responses.

## Architecture

- **Routes** validate requests through models and call the service; application-level handlers translate business errors into HTTP responses.
- **Service** enforces uniqueness, finds devices and detects online-to-offline transitions without HTTP or storage details.
- **Repository** implements a typed protocol and owns the in-memory device dictionary and alert list, returning copies to protect stored state.
- **Events** create UTC-stamped offline alerts and save them through the repository.

All layers run together as one deployable application, making this a modular monolith. A future database-backed repository can implement the same methods and be injected into `DeviceService`, leaving its business rules unchanged. This exercise is not a production monitoring system.