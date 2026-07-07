# SaaS Starter Kit

![Python](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-c9422b)
![Tests](https://img.shields.io/badge/tests-30%20passing-brightgreen)
![Docker](https://img.shields.io/badge/docker--compose-ready-2496ed)
![License](https://img.shields.io/badge/license-MIT-green)

A production-style, **multi-tenant SaaS foundation** you can build a real product
on top of. It ships the parts every B2B SaaS needs on day one — authentication,
organizations (tenants), roles, invitations, strict per-tenant data isolation,
and a working example resource — behind a typed FastAPI backend and a
dependency-free JavaScript dashboard. The whole stack runs with a single
`docker compose up`.

> The point of a starter kit is that the *hard, easy-to-get-wrong* parts are
> already correct. Tenant isolation and role checks here are enforced
> structurally in the dependency layer and covered by tests that actively try to
> break them.

---

## Why this project is interesting

- **Tenant isolation is structural, not incidental.** Every tenant-scoped route
  depends on `get_current_membership`, which only ever returns a membership the
  caller actually holds. There is no code path that hands a handler an
  organization the user does not belong to, and every data query is filtered by
  `organization_id`. A valid resource id from another tenant resolves to `404`,
  not someone else's data.
- **Existence is not disclosed to outsiders.** A non-member receives `404` (not
  `403`) for another organization, so the app never leaks which tenants exist.
- **RBAC as composable dependencies.** `require_role(Role.ADMIN)` is a dependency
  factory; protecting an endpoint is a one-line declaration, and roles are
  ordered (`owner > admin > member`) so privilege checks read naturally.
- **Clean layering.** Pydantic schemas (the wire contract) are separate from ORM
  models (storage), and business logic lives in a `services/` layer that takes an
  explicit `Session` — so it is trivial to unit-test and reuse.
- **Runs anywhere, offline.** Defaults to SQLite with zero external services; the
  same code targets Postgres by changing one environment variable.

---

## Features

**Backend (FastAPI + SQLAlchemy 2.0)**

- JWT authentication — register & login, bcrypt-hashed passwords, bearer tokens.
- Organizations (tenants); a new user is bootstrapped into their first workspace.
- Membership with roles: **owner**, **admin**, **member** (ordered privileges).
- Email invitations with opaque tokens: create, re-issue, revoke, accept.
- Per-organization data isolation on every read and write.
- Projects — a tenant-scoped sample CRUD resource with role-gated writes.
- Role-based access-control dependencies (`require_role`).
- Guardrails: cannot demote/remove the last owner; only owners manage owners.
- Auto-generated OpenAPI docs at `/docs`.

**Frontend (vanilla JS SPA — no build step)**

- Auth screens (sign in / create account) with inline validation.
- Organization switcher that reflects your role per tenant.
- Member management: change roles, remove members (admin/owner only).
- Invitations: send, copy token link, revoke.
- Project CRUD with modals, empty states, and toast notifications.
- Stores the JWT in `localStorage`; talks to a single same-origin API via nginx.

**Ops**

- Dockerized: `docker-compose` runs the backend and an nginx-served frontend.
- `.env.example`, an idempotent seed script, and a full pytest suite.

---

## Dashboard at a glance

```
┌───────────────────────────────────────────────────────────────────────┐
│  S  Starter Kit                                                         │
│                                                                         │
│  ORGANIZATION                     Projects                              │
│  ┌───────────────────┐            ─────────────────────  [ + New ]      │
│  │ Acme Inc      ▾   │            ┌───────────────┐ ┌───────────────┐   │
│  └───────────────────┘            │ Website        │ │ Mobile App v2 │   │
│  [ owner ]                        │ Redesign       │ │               │   │
│                                   │ Ship the new…  │ │ Native rewri… │   │
│  ▦ Projects        (active)       │ [Edit][Delete] │ │ [Edit][Delete]│   │
│  ◐ Members                        └───────────────┘ └───────────────┘   │
│  ✦ Invitations                                                          │
│                                                                         │
│  ┌─────────────────┐                                                    │
│  │ AO  Ada Owner   │                                                    │
│  │     owner@acme… │              [ Sign out ]                          │
│  └─────────────────┘                                                    │
└───────────────────────────────────────────────────────────────────────┘
```

---

## Tech stack

| Layer      | Technology                                             |
| ---------- | ------------------------------------------------------ |
| API        | FastAPI, Uvicorn, Pydantic v2                          |
| Data       | SQLAlchemy 2.0 (typed ORM), SQLite (Postgres-ready)    |
| Auth       | python-jose (JWT), passlib + bcrypt                    |
| Frontend   | Vanilla JavaScript, HTML, CSS (no framework, no build) |
| Testing    | pytest, Starlette `TestClient`                         |
| Deployment | Docker, docker-compose, nginx                          |

---

## Quick start

### Option A — Docker (backend + frontend together)

```bash
cp .env.example .env          # optional: set a real JWT_SECRET
docker compose up --build     # (docker-compose up --build on Compose v1)
```

Then open **http://localhost:8080**. The backend is seeded automatically on
first boot. Sign in with any demo account below.

### Option B — Local backend + static frontend

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.seed                       # create demo data
uvicorn app.main:app --reload                # API on http://localhost:8000
```

Serve the SPA from another terminal (any static server works):

```bash
cd frontend && python -m http.server 8080
```

Because the API defaults to permissive CORS in development, open
`http://localhost:8080` and point the SPA at the backend by adding
`<script>window.API_BASE_URL="http://localhost:8000";</script>` before the app
scripts in `index.html`, or simply run everything through Docker (Option A),
where requests are same-origin.

### Demo accounts

All demo accounts use the password **`Password123!`**:

| Email             | Organization | Role   |
| ----------------- | ------------ | ------ |
| `owner@acme.io`   | Acme Inc     | owner  |
| `admin@acme.io`   | Acme Inc     | admin  |
| `member@acme.io`  | Acme Inc     | member |
| `owner@globex.io` | Globex Corp  | owner  |

Log in as an Acme user and you will never see Globex's data — that is the
multi-tenancy guarantee in action.

---

## API overview

| Method   | Path                                          | Auth       | Notes                              |
| -------- | --------------------------------------------- | ---------- | ---------------------------------- |
| `POST`   | `/api/auth/register`                          | –          | Creates user + first organization  |
| `POST`   | `/api/auth/login`                             | –          | Returns a JWT                       |
| `GET`    | `/api/auth/me`                                | user       | Current user                        |
| `GET`    | `/api/orgs`                                   | user       | Organizations you belong to         |
| `POST`   | `/api/orgs`                                    | user       | Create org (you become owner)       |
| `GET`    | `/api/orgs/{slug}/members`                     | member     | List members                        |
| `PATCH`  | `/api/orgs/{slug}/members/{id}`                | admin+     | Change a member's role              |
| `DELETE` | `/api/orgs/{slug}/members/{id}`                | admin+     | Remove a member                     |
| `GET`    | `/api/orgs/{slug}/invitations`                 | admin+     | List invitations                    |
| `POST`   | `/api/orgs/{slug}/invitations`                 | admin+     | Invite by email                     |
| `DELETE` | `/api/orgs/{slug}/invitations/{id}`            | admin+     | Revoke an invitation                |
| `POST`   | `/api/invitations/accept`                      | user       | Accept via token                    |
| `GET`    | `/api/orgs/{slug}/projects`                     | member     | List projects                       |
| `POST`   | `/api/orgs/{slug}/projects`                     | admin+     | Create a project                    |
| `GET`    | `/api/orgs/{slug}/projects/{id}`                | member     | Read a project                      |
| `PATCH`  | `/api/orgs/{slug}/projects/{id}`                | admin+     | Update a project                    |
| `DELETE` | `/api/orgs/{slug}/projects/{id}`                | admin+     | Delete a project                    |

Interactive documentation is available at **`/docs`** when the backend is running.

---

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

The suite (30 tests) is grouped by concern and each test runs against a fresh,
isolated in-memory database:

- **`test_auth.py`** — registration, login, token validation, protected routes.
- **`test_tenant_isolation.py`** — a user in one org cannot read, fetch, or
  delete another org's data, and cannot confirm that another tenant exists.
- **`test_rbac.py`** — members cannot create projects or invite; admins can;
  only owners manage owners; the last owner cannot be demoted.
- **`test_projects_crud.py`** — the full create/read/update/delete lifecycle.
- **`test_invitations.py`** — accept, email-match enforcement, revoke, re-issue.

---

## Project structure

```
saas-starter-kit/
├── app/
│   ├── main.py                # FastAPI app, CORS, router wiring, /health
│   ├── core/
│   │   ├── config.py          # Pydantic settings from env / .env
│   │   ├── database.py        # Engine, session factory, Base, get_db
│   │   └── security.py        # Password hashing + JWT encode/decode
│   ├── models/
│   │   ├── entities.py        # User, Organization, Membership, Invitation, Project
│   │   └── enums.py           # Role (ordered) and InvitationStatus
│   ├── schemas/schemas.py     # Pydantic request/response contracts
│   ├── services/              # Business logic (users, orgs, invitations, projects)
│   └── api/
│       ├── deps.py            # Auth, tenant resolution, require_role (RBAC)
│       ├── auth.py            # /api/auth/*
│       ├── organizations.py   # orgs, members, invitations
│       └── projects.py        # tenant-scoped project CRUD
├── frontend/
│   ├── index.html             # SPA shell (auth + dashboard)
│   ├── css/styles.css         # Design system, responsive layout
│   └── js/
│       ├── api.js             # Fetch wrapper + JWT session
│       ├── ui.js              # DOM helpers, toasts, modal
│       └── app.js             # Application controller
├── scripts/seed.py            # Idempotent demo-data seeder
├── tests/                     # pytest suite (auth, isolation, RBAC, CRUD)
├── docker/                    # frontend Dockerfile + nginx config
├── Dockerfile                 # Backend image
├── docker-compose.yml         # backend + nginx frontend
├── requirements.txt / requirements-dev.txt
├── .env.example
└── README.md
```

---

## Configuration

All settings are read from the environment (see `.env.example`):

| Variable                      | Default                | Purpose                              |
| ----------------------------- | ---------------------- | ------------------------------------ |
| `DATABASE_URL`                | `sqlite:///./saas.db`  | SQLAlchemy URL (SQLite or Postgres)  |
| `JWT_SECRET`                  | dev placeholder        | **Set a strong value in production** |
| `JWT_ALGORITHM`               | `HS256`                | JWT signing algorithm                |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440`                 | Token lifetime                       |
| `CORS_ORIGINS`                | `*`                    | Comma-separated allowed origins      |
| `ENVIRONMENT` / `DEBUG`       | `development` / `false`| Runtime metadata / SQL echo          |

### Moving to Postgres

Point `DATABASE_URL` at your database and install a driver
(`pip install "psycopg[binary]"`), e.g.
`DATABASE_URL=postgresql+psycopg://user:pass@host:5432/db`. The schema is created
on startup for convenience; for real deployments, manage it with a migration
tool such as Alembic instead.

---

## Design notes

- **Why `404` for another tenant?** Returning `403` would confirm the resource
  exists. Outsiders get `404` so the system never leaks tenant existence.
- **Why a service layer?** Handlers stay thin and HTTP-focused; the domain logic
  is pure and independently testable, and the same functions power the seed
  script.
- **Why bcrypt is pinned?** `passlib` 1.7.4's backend detection is incompatible
  with newer `bcrypt` releases; the pinned version keeps hashing clean and warning-free.

---

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 mooceanstudio.
