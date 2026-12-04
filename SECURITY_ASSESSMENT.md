# NetPulse Security Assessment

Assessment date: 2026-12-04. Scope: the local FastAPI, SQLite, and React learning application. This is a classroom security review, not a production audit.

| Area | Finding | Current evidence / follow-up |
| --- | --- | --- |
| Authentication | **Confirmed issue before Hands-on 9; addressed locally.** | Bearer JWT login at `/auth/login`, profile at `/auth/me`; 30-minute HS256 tokens, required `sub`, `iat`, `exp`, `iss`; active user looked up on every request. Tokens are held in browser memory only. |
| Authorization | **Confirmed issue before Hands-on 9; addressed locally.** | Device, alert and analytics reads require a valid user. Device registration and status changes require the current database role `admin`; `viewer` receives 403. Frontend hiding is only convenience; API dependencies enforce access. |
| Password storage | **Protected.** | Passwords use pwdlib Argon2 hashes; malformed hashes fail closed. Unknown usernames trigger dummy Argon2 verification. Hashes are excluded from response schemas. |
| Token signing | **Protected for local use.** | HS256 is fixed in code; secret is generated locally when missing and stored only in ignored `.env`. No hardcoded signing fallback. Local secret and account passwords must not be shared or committed. |
| Validation | **Protected, continue reviewing changes.** | Pydantic validates login fields and existing device schemas. FastAPI returns 422 for invalid payloads. Password length is enforced by the demo seed script. |
| SQL queries | **Protected against raw interpolation in application paths.** | SQLAlchemy expressions and bound values are used. SQLite lives locally; user lookup is parameterized by the ORM. |
| XSS | **Protected in current React rendering.** | React renders API strings as text; no unsafe HTML insertion is used. Continue reviewing new UI code. |
| Error handling | **Protected for authentication boundary.** | Invalid credentials/tokens use generic 401 and `WWW-Authenticate: Bearer`; insufficient role is 403. Unexpected exception details are not returned intentionally. |
| Secrets | **Requires local operational care.** | `.env` is ignored; `.env.example` contains placeholders only. Do not copy real values into chat, screenshots, logs, or source control. |
| Logging | **Protected with limitations.** | Existing JSON logging redacts configured exact sensitive keys and does not log request bodies. Redaction is not recursive and is only a safety net. Never log credentials, tokens, hashes, or bodies. |
| CORS | **Restricted for local development.** | Only `http://localhost:5173` and `http://127.0.0.1:5173` are allowed by default; required methods/headers are explicit. Reconfigure to exact origins before deployment. |
| Security headers | **Implemented.** | Responses set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`. |
| Transport and session lifecycle | **Known limitation.** | Local HTTP only; use HTTPS in deployment. Access tokens are memory-only and expire after 30 minutes. No refresh, server-side revocation, MFA, password reset, or production rate limiting. |

## Verification

Automated security tests use temporary SQLite databases and cover valid/invalid login, safe profile shape, missing/expired/tampered tokens, inactive/deleted users, viewer/admin permissions, input validation, CORS, security headers, malformed hashes, and username uniqueness. Check the latest `python -m pytest -q` result for the actual test count.
