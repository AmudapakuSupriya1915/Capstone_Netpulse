# NetPulse Security Assessment

Scope: the FastAPI API, its SQLite persistence, and the React client in this repository. The
separate Django application under `Capstone_project/` is not part of this assessment or the
JWT authentication flow.

| Area | Status | Assessment |
| --- | --- | --- |
| Authentication | Already protected | JWT bearer access tokens expire after 30 minutes. Passwords use Argon2; login errors are generic, and unknown usernames use dummy hash verification. Public registration creates Viewer accounts only; admin accounts are provisioned locally. Tokens stay in browser memory and clear on logout/401. |
| Authorization | Already protected | Device and alert reads require an active user. Admin-only writes are enforced by FastAPI dependencies; role is reloaded from SQLite on each request. |
| Validation | Already protected | Pydantic validates request shapes, device types, statuses, IPv4 addresses, identifiers, and bounded login fields. The service rejects duplicate device IDs/IP addresses; database constraints enforce unique usernames and supported roles. |
| SQL queries | Already protected | SQLAlchemy expressions and bound parameters are used; untrusted values are not interpolated into SQL. The location compatibility update uses a fixed SQL statement. |
| XSS | Already protected | React renders API strings as text and does not use unsafe HTML injection. |
| Error handling | Already protected | Invalid credentials return a generic 401 with `WWW-Authenticate: Bearer`; insufficient role returns 403. Unexpected API errors return a generic 500 response. |
| Secrets | Protected locally; deployment requires review | JWT keys and demo passwords come from local environment configuration. `.env` is ignored; `.env.example` contains placeholders only. Without a configured key, a strong random in-memory key is generated and tokens expire across restarts. |
| Logging | Already protected | Request logs omit bodies, authorization headers, passwords, and token values. Existing request-ID and sanitized stack metadata behavior is retained. |
| CORS and headers | Protected locally; deployment requires review | CORS is restricted to configured frontend origins and required methods/headers. Responses set `nosniff`, `DENY`, and `strict-origin-when-cross-origin`. |

## Verification

- Backend: 71 tests passed, including required JWT claim/algorithm rejection, viewer-only public registration, and preservation of existing devices and alerts when the users table is added; the Starlette/httpx deprecation warning remains.
- Frontend: Django-compatible and FastAPI builds succeeded; frontend lint passed.
- Python tooling: changed-file Ruff checks passed; Bandit scanned 3,673 project lines with no medium- or high-severity findings. It counted 225 low-severity findings; this scan was configured to report medium/high findings only.
- Live checks: Admin login/profile returned 200, Viewer login returned 200, Viewer write returned 403, and the dashboard loaded 15 demo devices. Browser logout and refresh both returned to the login page.

## Remaining limitations

This is a local learning project, not a production identity service. It has no MFA, refresh-token
rotation, token revocation, password reset, account lockout, or production rate limiting. The
default CORS origins target local Vite development. Use HTTPS and a persistent high-entropy
`JWT_SECRET_KEY` outside local development. Review deployment settings and conduct an independent
security review before exposing the service.