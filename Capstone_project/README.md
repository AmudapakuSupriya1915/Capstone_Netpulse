# NetPulse

The unified NetPulse uses Django for authentication, administration and the single SQLite inventory, and the React dashboard from the sibling `frontend` directory. The old FastAPI application remains available separately for reference; do not run it as the backend for the unified dashboard.

## Setup

From the repository root:

```bash
cd Capstone_project
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
```

Build the dashboard and start Django:

```bash
cd ../frontend
npm ci
npm run build
cd ../Capstone_project
python manage.py runserver 127.0.0.1:8085
```

Open <http://127.0.0.1:8085/> and select **Create an account**. On a fresh local development database with no accounts, the first account becomes the administrator. Later sign-ups are read-only; administrators can grant access through Django admin. If using the existing `.venv`, run `source .venv/bin/activate` from `Capstone_project` first. The Django server serves the built dashboard and API on the same origin. Rebuild the frontend after changing its source. Without a frontend build, the original Django overview is displayed.

The database and user accounts are not stored in Git. To continue using an existing Django database outside the repository, set `NETPULSE_DB_PATH` to its absolute path before running management commands or the server. Back up the database before applying migrations.

## URLs

- `/` - React dashboard with inventory, location, manual status updates and recent alerts
- `/overview/` and `/devices/` - original Django views
- `/admin/` - Django Admin CRUD and user management
- `/accounts/login/` - sign in; use the dashboard's sign-out button to end the session
- `/accounts/signup/` - register an account

All inventory views and API reads require a login. Only superusers can access Django admin. Other users can request device editing access from the dashboard. A superuser can approve or deny requests under **Access requests** in Django admin; approved editors can add and edit devices and update status but cannot access admin. Admins can revoke access using the same request list. New or changed device IDs use `LOCATION-TYPE-NUMBER`, for example `CHN-RTR-101`, with type codes `RTR`, `SW`, and `SRV`. IDs are checked case-insensitively. Existing IDs are preserved unless edited; if a structured ID's location or type changes, update its ID as well. Alert references follow an ID change. IP addresses must be unique IPv4 addresses. Offline alerts are created when a saved device changes from online to offline, including changes in admin. The probe is **simulated** and does not contact a device or update its status. Statuses are manual, not live monitoring or security scans.

Device names are ordinary labels and do not have to be unique. For IDs, Chennai, Bangalore/Bengaluru, Mumbai, Hyderabad, and Coimbatore use `CHN`, `BGL`, `MMB`, `HYD`, and `CBE`; other locations use their first three letters. Location codes for other cities may collide, so the complete ID must still be unique.

Existing installations may contain duplicate IP addresses. The dashboard identifies them and an administrator or approved editor can edit one device to resolve each conflict. Migration `0004` protects against new duplicate assignments in SQLite without changing existing records. After resolving all conflicts, run `python manage.py migrate` to apply migration `0005` and add a database-wide unique constraint. Migration `0005` cannot be applied until the existing duplicates are resolved; back up the database before migrating.

## Import the previous FastAPI database

Back up both databases first. With the Django virtual environment active and migrations applied, run from `Capstone_project`:

```bash
python manage.py import_netpulse ../netpulse.db --location "Unspecified"
```

The source is opened read-only. Existing device IDs are skipped, not overwritten; imported records get the supplied location. Invalid devices are skipped, and alerts are imported without duplicating identical events on repeated runs. Review conflicts and skipped records before relying on the combined inventory. The original databases are not deleted.

## Seed devices

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The first run creates 15 demo devices. The second run reports zero new devices. Existing records are never overwritten.

## Validation

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
cd ../frontend
npm run build
npm run lint
```

## Security and deployment

Local development defaults to Django debug mode with a development-only secret. Do not expose the development server to the internet: anyone able to reach it locally can claim the first administrator account. Automatic admin setup is disabled when debug is off; create a production administrator with `python manage.py createsuperuser` before accepting sign-ups. Public sign-ups create read-only accounts. For deployment, set `NETPULSE_DEBUG=0`, a strong random `NETPULSE_SECRET_KEY`, and comma-separated `NETPULSE_ALLOWED_HOSTS`. Set `NETPULSE_CSRF_TRUSTED_ORIGINS` to any trusted HTTPS origins when needed. Use HTTPS, a production ASGI/WSGI server and a properly configured reverse proxy; run `python manage.py collectstatic` and serve `staticfiles` at `/static/`. Review `python manage.py check --deploy`, backups, access control, account lockout/rate limiting, security updates, and monitoring before public deployment. This project has not undergone an independent security audit.
