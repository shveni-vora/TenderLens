# Security Design — TenderLens

**Version**: 1.0  
**Last Updated**: 2026-12-18  

---

## 1. Authentication & Authorization Flow

```mermaid
flowchart TD
    Req["Incoming HTTP Request"] --> Public{"Public Route? (/health, /auth/login, /auth/register)"}
    Public -- Yes --> Handler["Route Handler"]
    Public -- No --> Bearer["Extract Bearer JWT"]
    Bearer --> Valid{"Valid access JWT and active session?"}
    Valid -- No --> E401["401 Unauthorized"]
    Valid -- Yes --> Active{"User Exists & is_active=true?"}
    Active -- No --> E403
    Active -- Yes --> Role{"Matches require_role()?"}
    Role -- No --> E403["403 Forbidden"]
    Role -- Yes --> Handler
```

---

## 2. Security Controls

- **Password Hashing**: Argon2id via `argon2-cffi` (`PasswordHasher`). Plaintext passwords are never stored or logged.
- HS256 access and refresh JWTs have distinct audiences and types. Protected routes verify the token's purpose and resolve an unexpired, unrevoked MongoDB session. [JWT best practices](https://datatracker.ietf.org/doc/html/rfc8725)
- The browser holds access tokens in memory. The refresh JWT is in a host-only HttpOnly cookie with SameSite Strict and Secure in production. Auth mutations check browser origin, and TLS is required for production.
- MongoDB stores only the refresh token's SHA-256 digest. Refresh replaces it atomically, and replay revokes the session. Logout also revokes the session immediately. [Refresh token rotation](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2)
- **Role-Based Access Control (RBAC)**:
  - `POST /api/v1/auth/register` hardcodes `role = "customer"` — users cannot self-assign `admin`.
  - Admin endpoints check the current stored role. The operator CLI creates new admin accounts with an interactive password.
  - Business profile reads and writes are customer-only and always scoped to the owner identified by the access token.
- **Secret Management**: Zero hardcoded credentials. `.env` is gitignored; `.env.example` provides safe templates.
- **Portal Compliance**: Connectors never bypass CAPTCHAs, login walls, or rate limits; circuit breakers halt requests immediately upon `403`/`429` or CAPTCHA detection.
- **Auditability**: Structured request IDs and `processing_logs` / `collection_jobs` provide traceability without leaking sensitive tokens or PII.

Serve the frontend and API on the same site in production. Set an explicit HTTPS origin allowlist and a generated JWT secret. Configure login and signup rate limits at the ingress before public deployment.
