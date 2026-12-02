# NetPulse

A small FastAPI modular monolith for registering devices and recording offline-transition alerts. It does not ping devices or use a database. All state is held in memory and is lost when the process restarts.

## Setup and run

From this directory, using Python 3.10 or later:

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

In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}`. Expect HTTP 200. Run `GET /alerts` to see one alert, then repeat the same PATCH and GET: the alert count remains one. Registering `RTR-101` again returns HTTP 409. An initially offline device does not generate an alert; a later online-to-offline transition does. Restarting clears all devices and alerts.

## Tests

```bash
python -m pytest -q
```

Each test uses a fresh in-memory repository. API tests also cover the contract, validation and HTTP responses.

## Architecture

- **Routes** validate requests through models, call the service and translate business errors into HTTP responses.
- **Service** enforces uniqueness, finds devices and detects online-to-offline transitions without HTTP or storage details.
- **Repository** owns the in-memory device dictionary and alert list, returning copies to protect stored state.
- **Events** create UTC-stamped offline alerts and save them through the repository.

All layers run together as one deployable application, making this a modular monolith. A future database-backed repository can implement the same methods and be injected into `DeviceService`, leaving its business rules unchanged. This exercise is not a production monitoring system.