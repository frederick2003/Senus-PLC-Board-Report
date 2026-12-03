# ADR-0004: Authenticate with app-managed JWTs in an httpOnly cookie, with seeded accounts

| | |
| --- | --- |
| **Status** | Accepted (3 Dec 2026) |
| **Date** | 3 Dec 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-23 |

## Context

A CEO "logs in" to the Board Report (brief, CLAUDE.md §1). The users are a handful of known people: management and the board. There is no public sign-up. The data is Senus's public investor-relations material, but the app should still behave like a private, production system.

On 3 Dec the founder chose simple app-managed auth over Amazon Cognito to fit the 21 Dec deadline (SEN-45). Spec 005 implements it in Sprint 4. This ADR fixes the design so the spec doesn't have to rethink it.

The frontend's existing rule (frontend/CLAUDE.md) is that reads are fetched on the server and writes go through server actions. So the browser can talk only to Next.js, and Next.js talks to FastAPI over the compose network.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **App-managed JWT, httpOnly cookie, seeded users (chosen)** | A few hundred lines we fully understand and can test offline. No extra AWS service, and no hosted UI to theme | We own password storage and token handling. No MFA or password reset out of the box |
| Amazon Cognito | Managed passwords, MFA, a hosted UI | A day or more of setup (user pool, app client, callback URLs, Terraform, local-dev story) that doesn't help the assessed pipeline |
| A third-party IdP (Auth0, Clerk) | Polished, MFA | A new vendor and account, plus another set of secrets. Not on AWS |
| No auth (a demo link) | Zero work | Not "a platform a CEO would log in to" |

## Decision

We will issue our own **JWTs** from FastAPI, keep them in an **httpOnly cookie** set by Next.js, and seed user accounts from the CLI.

- **Users:** a `users` table with `id`, `email` (unique, lower-cased), `display_name`, `password_hash`, `role` and `created_at`. Roles are `admin` and `board`:
  - `admin` may upload documents and start extraction runs;
  - `board` reads only.

  The demo CEO account is `admin`.
- **Provisioning:** there is no sign-up endpoint. `uv run python -m app.cli create-user --email … --role …` reads the password from an environment variable or a prompt, never from the command line. On EC2 it runs once through `docker compose exec`.
- **Passwords:** hashed with **Argon2id** (`argon2-cffi`), using the library's default parameters. A wrong email and a wrong password give the same 401.
- **Tokens:**
  - **Signing:** HS256 via **PyJWT**, signed with `JWT_SECRET` (at least 32 random bytes). It comes from `.env` locally and from SSM Parameter Store (`/senus/prod/jwt-secret`) on EC2.
  - **Claims:** `sub` (user id), `role`, `iat` and `exp`.
  - **Lifetime:** 8 hours.
  - **Refresh:** none. On expiry the user signs in again.
- **Session flow:**
  1. A Next.js server action posts the credentials to `POST /auth/login`, which returns the token.
  2. The server action stores the token in a cookie named `senus_session`: `HttpOnly`, `Secure` in prod, `SameSite=Lax`, `Path=/`, with `Max-Age` equal to the token's lifetime.
  3. Server-side fetches send it to FastAPI as `Authorization: Bearer …`.
  4. A Next.js `middleware.ts` redirects unauthenticated requests to `/login`.
  5. Logout deletes the cookie.
- **API side:**
  - a `CurrentUser` dependency validates the token, including signature, `exp` and the user still existing;
  - services check role permissions (backend/CLAUDE.md);
  - `/health` and `/auth/login` stay public.
- **Exposure:** Caddy routes public traffic only to Next.js. FastAPI listens only on the compose network and is not published on the host in prod (ADR-0009), so every browser request passes through Next.js.
- **Abuse:** `POST /auth/login` is rate-limited in-process to 5 attempts per minute per IP and email. Failed logins are logged without the password.
- **Tests:** a fixture mints tokens with a test secret. There is no real login in unit tests. The Playwright flow logs in with a seeded test user.

## Consequences

- **Easier:**
  - Auth works the same locally, in CI and on EC2, with no cloud dependency.
  - The whole flow is unit-testable.
- **Accepted risks:**
  - **No token revocation before expiry.** A stolen cookie works for up to 8 hours. This is bounded by the short lifetime, `HttpOnly`, `Secure` and the small user base.
  - **No MFA and no self-service password reset.** The admin resets passwords with the CLI.
  - **The in-process rate limit resets on restart and isn't shared across processes.** There is one API process (ADR-0005), so this is acceptable.
- **Follow-up:**
  - Spec 005 implements the users table and migration, `/auth/login`, `CurrentUser`, the CLI command, the login page, the middleware and the tests.
  - Spec 003 creates the SSM parameter.
  - `.env.example` gains `JWT_SECRET`.
- **Revisit** if the app ever has external users, needs MFA or SSO, or needs revocation. Cognito or an IdP behind the same `CurrentUser` dependency would then replace the token issuer, not the API.
