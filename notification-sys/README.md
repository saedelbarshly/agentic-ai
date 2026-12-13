# notification-sys

A notification service built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0 (ORM)** and **Alembic** (migrations).

**Phase 1 goal:** one endpoint, `POST /api/v1/notifications`. It validates the request, saves a row in the `notifications` table and returns the saved notification to the client with `201 Created`.

This README describes the design and the steps used to build it.

## Quick start

Run from `notification-sys/`:

```powershell
conda activate agentic-ai
```
```powershell
pip install -r requirements.txt
```
```powershell
Copy-Item .env.example .env   # then fill in real values (they must match docker-compose.yaml)
```
```powershell
docker compose up -d
```
```powershell
alembic upgrade head
```
```powershell
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try the endpoint.

---

## 1. Architecture

### 1.1 Layers

Each layer talks only to the layer directly below it:

```
 Client (curl / Postman)
        │  HTTP JSON
        ▼
┌──────────────────────────┐
│  API layer  (router)     │  app/api/v1/routes/notifications.py
│  - HTTP: path, status    │  - receives NotificationCreate (Pydantic)
│  - gets a DB session     │  - returns NotificationRead (Pydantic)
└────────────┬─────────────┘
             │ calls
             ▼
┌──────────────────────────┐
│  Service layer           │  app/services/notification_service.py
│  - business rules        │  - "a new notification starts as PENDING"
│  - no HTTP, no SQL       │  - later: send email/SMS, retries, queue
└────────────┬─────────────┘
             │ calls
             ▼
┌──────────────────────────┐
│  Repository layer        │  app/repositories/notification_repository.py
│  - only DB access        │  - add / commit / refresh / get by id
└────────────┬─────────────┘
             │ uses
             ▼
┌──────────────────────────┐
│  Database module         │  app/db/  (engine, session, Base)
│  + ORM models            │  app/models/notification.py
└────────────┬─────────────┘
             │ SQL (psycopg driver)
             ▼
      PostgreSQL  ◄──── Alembic migrations create/alter the tables
```

**Why the layers:**

| Layer | Knows about | Does NOT know about |
|---|---|---|
| Router | HTTP, Pydantic schemas, service | SQL, ORM queries |
| Service | Business rules, repository | HTTP status codes, `Request` |
| Repository | SQLAlchemy session and models | HTTP, business rules |
| Models | Table structure | Everything else |
| Schemas | Shape of API input/output | Database |

So you can swap one layer without touching the others. For example, adding "send the email" later only changes the service.

### 1.2 Schemas vs models

These two are easy to mix up:

- **Model** (`app/models/notification.py`) is a **SQLAlchemy** class that maps to a **database table**. Alembic reads it.
- **Schema** (`app/schemas/notification.py`) is a **Pydantic** class that describes the **JSON** going in and out of the API. FastAPI reads it.

The request flows `JSON → Schema → Service → Model → DB`, and the response flows back `DB → Model → Schema → JSON`.

### 1.3 Who owns the database

- **Alembic owns the schema.** Tables are created and changed only through migrations, never with `Base.metadata.create_all()`.
- **SQLAlchemy owns the data.** The app reads and writes rows through the ORM.
- `Base.metadata` connects them: your models register on it, and Alembic compares it with the real database to autogenerate migrations.

---

## 2. Folder structure (target for phase 1)

```
notification-sys/
├── app/
│   ├── __init__.py
│   ├── main.py                     # creates FastAPI app, includes routers
│   ├── core/
│   │   ├── __init__.py
│   │   └── config.py               # Settings (pydantic-settings) reads .env
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py                 # DeclarativeBase only (no model imports here)
│   │   └── session.py              # engine, SessionLocal, get_db() dependency
│   ├── models/
│   │   ├── __init__.py
│   │   └── notification.py         # Notification ORM model
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── notification.py         # NotificationCreate, NotificationRead
│   ├── repositories/
│   │   ├── __init__.py
│   │   └── notification_repository.py
│   ├── services/
│   │   ├── __init__.py
│   │   └── notification_service.py
│   └── api/
│       ├── __init__.py
│       └── v1/
│           ├── __init__.py
│           ├── router.py           # collects all v1 routers
│           └── routes/
│               ├── __init__.py
│               └── notifications.py
├── alembic/                        # created by `alembic init alembic`
│   ├── env.py                      # you edit this: URL + target_metadata
│   ├── script.py.mako
│   └── versions/                   # migration files live here
├── alembic.ini
├── docker-compose.yaml             # PostgreSQL only (for now)
├── .env                            # real values, NOT committed (.gitignore has it)
├── .env.example                    # same keys, fake values, committed
├── requirements.txt
└── README.md
```

---

## 3. The `notifications` table (v1)

| Column | Type | Rules | Why |
|---|---|---|---|
| `id` | `UUID` | primary key, generated by the app (`uuid4`) | safe to expose in URLs, can't be guessed |
| `recipient` | `VARCHAR(255)` | not null | email / phone / device token |
| `channel` | `VARCHAR(20)` | not null | `email`, `sms`, `push` |
| `title` | `VARCHAR(200)` | not null | subject / headline |
| `body` | `TEXT` | not null | message content |
| `status` | `VARCHAR(20)` | not null, default `pending` | `pending` → later `sent` / `failed` |
| `created_at` | `TIMESTAMPTZ` | not null, server default `now()` | set by PostgreSQL |
| `updated_at` | `TIMESTAMPTZ` | not null, server default `now()`, updated on change | |

Add an index on `status`, because later a worker will query "all pending notifications".

> **Tip:** Store `channel` and `status` as `VARCHAR`, and enforce the allowed values in Python with a `str` Enum in the schema. Native PostgreSQL `ENUM` types are harder to change with Alembic (adding a value needs special handling). You can switch later if you want to learn that.

---

## 4. The endpoint contract

**Request**

```
POST /api/v1/notifications
Content-Type: application/json

{
  "recipient": "user@example.com",
  "channel": "email",
  "title": "Welcome",
  "body": "Thanks for signing up!"
}
```

**Response `201 Created`**

```json
{
  "id": "6f1c2c1e-...",
  "recipient": "user@example.com",
  "channel": "email",
  "title": "Welcome",
  "body": "Thanks for signing up!",
  "status": "pending",
  "created_at": "2026-12-12T16:30:00Z"
}
```

**Errors**

- `422` when validation fails (missing field, wrong channel). FastAPI does this for free from the schema.
- `500` when the database is down. Add a global handler later.

---

## 5. Request lifecycle (what happens on each call)

1. Uvicorn receives the HTTP request and hands it to FastAPI.
2. FastAPI matches `POST /api/v1/notifications` to your route function.
3. FastAPI **validates the body** against `NotificationCreate`. If it's invalid, it returns 422 and your code never runs.
4. FastAPI calls the **`get_db()` dependency**, which opens a SQLAlchemy `Session` from `SessionLocal`.
5. The route calls `notification_service.create_notification(db, payload)`.
6. The service applies the rules (status = pending) and builds a `Notification` **model** object.
7. The service calls the repository, which runs `session.add()`, `session.commit()` and `session.refresh()`, so PostgreSQL fills `created_at`.
8. The model goes back up. FastAPI converts it to `NotificationRead` (`response_model`, with `from_attributes=True`).
9. FastAPI returns JSON with status `201`.
10. `get_db()`'s `finally` block **closes the session**, so the connection goes back to the pool.

---

## 6. Step-by-step plan

Each step ends with a **✅ Checkpoint**. Don't move on until it passes.

### Step 0: Prerequisites
- Python 3.11+ and Docker Desktop.
- ✅ `python --version` and `docker --version` both work.

### Step 1: Virtual environment and dependencies
1. `cd notification-sys`, then create and activate a conda env (`conda create -n agentic-ai python=3.12`, then `conda activate agentic-ai`). A plain `python -m venv .venv` works too.
2. Add these to `requirements.txt` next to what's already there:
   - `sqlalchemy` (2.x)
   - `alembic`
   - `psycopg[binary]` (PostgreSQL driver v3. URL scheme: `postgresql+psycopg://`)
3. `pip install -r requirements.txt`, then pin the versions you got (`pip freeze`).
- ✅ `python -c "import sqlalchemy, alembic, psycopg; print(sqlalchemy.__version__)"` prints 2.x.

### Step 2: Run PostgreSQL with Docker
1. Write `docker-compose.yaml` with one `postgres` service (image `postgres:16` or newer). It needs:
   - env vars `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
   - port `5432:5432` (use `5433:5432` if 5432 is already taken on your machine)
   - a **named volume** for `/var/lib/postgresql/data`, so data survives restarts
   - a `healthcheck` using `pg_isready`
2. `docker compose up -d`
- ✅ `docker compose exec postgres psql -U <user> -d <db> -c "select 1;"` returns `1`.

### Step 3: Configuration (`app/core/config.py`)
1. Create `.env` with `DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/notifications`, plus `APP_NAME` and `DEBUG` if you want them.
2. Copy it to `.env.example` with fake values.
3. In `config.py`, create a `Settings(BaseSettings)` class that reads `.env` (`model_config = SettingsConfigDict(env_file=".env")`) and expose **one** instance, `settings`.
- ✅ `python -c "from app.core.config import settings; print(settings.DATABASE_URL)"` prints your URL.

### Step 4: Database module (`app/db/`)
1. `base.py`: define `class Base(DeclarativeBase)`. Every model inherits from it.
2. `session.py`:
   - `engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)`
   - `SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)`
   - `get_db()`: a **generator** that yields a session and closes it in `finally`. This is the FastAPI dependency.
- ✅ In a Python shell, open a session and run `session.execute(text("select 1"))`. It works.

> Learn here: what an **engine** is (connection pool + dialect), what a **session** is (a unit of work), and why each request gets its own session.

### Step 5: ORM model (`app/models/notification.py`)
1. Write the `Notification(Base)` class, `__tablename__ = "notifications"`, using SQLAlchemy 2.0 style: `Mapped[...]` and `mapped_column(...)`.
2. Follow the columns in [section 3](#3-the-notifications-table-v1). For timestamps use `DateTime(timezone=True)` with `server_default=func.now()`. For `updated_at` also add `onupdate=func.now()`.
3. Import the model in `app/models/__init__.py`. `alembic/env.py` runs `import app.models`, which registers every model on `Base.metadata`. Don't import models in `app/db/base.py`, because that creates a circular import.
- ✅ `python -c "from app.db.base import Base; print(Base.metadata.tables.keys())"` shows `notifications`.

### Step 6: Set up Alembic
1. From inside `notification-sys/`, run `alembic init alembic`.
2. Edit `alembic/env.py`:
   - import `settings`, and set the URL from it: `config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)`. Don't hard-code the password in `alembic.ini`.
   - import `Base` **and make sure the models get imported**, then set `target_metadata = Base.metadata`.
   - optional: `compare_type=True` in `context.configure(...)`, so Alembic notices column type changes.
3. Optional: in `alembic.ini`, set `file_template` so migration files are named with a date and are easier to read.
- ✅ `alembic current` runs with no error (it shows nothing yet).

### Step 7: First migration
1. `alembic revision --autogenerate -m "create notifications table"`
2. **Open the generated file in `alembic/versions/` and read it.** Check `upgrade()` (create_table + index) and `downgrade()` (drop). Autogenerate isn't perfect, so always review.
3. `alembic upgrade head`
- ✅ In psql, `\dt` shows `notifications` **and** `alembic_version`, and `\d notifications` shows your columns.
- ✅ `alembic downgrade -1` removes the table, and `alembic upgrade head` brings it back. Try both once, so you know how migrations move.

### Step 8: Pydantic schemas (`app/schemas/notification.py`)
1. `NotificationChannel(str, Enum)` with the values `email`, `sms`, `push`.
2. `NotificationCreate`: the fields the **client** sends (recipient, channel, title, body) with limits (`Field(min_length=1, max_length=...)`). The client does **not** send `id`, `status` or `created_at`.
3. `NotificationRead`: what you **return**. Add `model_config = ConfigDict(from_attributes=True)` so it can be built from an ORM object.
- ✅ In a shell, `NotificationCreate(channel="fax", ...)` raises a ValidationError.

### Step 9: Repository (`app/repositories/notification_repository.py`)
1. A class (or plain functions) that takes the `Session`.
2. `create(notification) -> Notification`: add, commit, refresh, return.
3. Optional now, useful soon: `get_by_id(id)`.
- Rule: **only** DB code here. No Pydantic, no HTTPException.

### Step 10: Service (`app/services/notification_service.py`)
1. `create_notification(db, payload: NotificationCreate) -> Notification`
2. Turn the schema into a model (`Notification(**payload.model_dump(), status="pending")`), then call the repository.
3. This is where future logic goes: dispatch to a sender, put a job on a queue, deduplicate.
- Rule: no `Request`, no status codes.

### Step 11: Router (`app/api/v1/routes/notifications.py` + `app/api/v1/router.py`)
1. `router = APIRouter(prefix="/notifications", tags=["notifications"])`
2. `@router.post("", response_model=NotificationRead, status_code=201)`. The function takes `payload: NotificationCreate` and `db: Session = Depends(get_db)` (or the `Annotated[...]` form), and calls the service.
3. In `api/v1/router.py`, create an `api_router` and `include_router(notifications.router)`.
- Rule: keep the route function **thin**, two or three lines.

### Step 12: Wire everything in `app/main.py`
1. **Fix the existing typo:** `from fastapi import FASTAPI` should be `FastAPI`, or the import fails.
2. Create `app = FastAPI(title=settings.APP_NAME)`.
3. `app.include_router(api_router, prefix="/api/v1")`.
4. Add a simple `GET /health` (it can also run `select 1` against the DB).
5. Do **not** call `create_all()`. Alembic handles tables.
- ✅ `uvicorn app.main:app --reload` starts, and http://localhost:8000/docs shows the endpoint.

### Step 13: Test end to end
```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/notifications `
  -ContentType "application/json" `
  -Body '{"recipient":"user@example.com","channel":"email","title":"Welcome","body":"Hi!"}'
```
- ✅ You get 201 with an `id` and `status: "pending"`.
- ✅ `select * from notifications;` in psql shows the row.
- ✅ Sending `"channel": "fax"` returns 422, and no row is inserted.

### Step 14 (practice Alembic evolution): second migration
This is why you use Alembic. Change the table **without losing data**:
1. Add a column to the model, for example `read_at: Mapped[datetime | None]` (nullable), or `priority` with a server default.
2. `alembic revision --autogenerate -m "add read_at to notifications"`, then review the file and run `alembic upgrade head`.
3. ✅ Your old rows are still there, with the new column set to NULL or the default.
4. Run `alembic history` to see the chain of revisions (`down_revision` links them).

> **Rule for later:** adding a **NOT NULL** column to a table that already has rows needs a `server_default`, or a 3-step migration (add as nullable → backfill → set NOT NULL).

---

## 7. Common pitfalls

| Problem | Cause | Fix |
|---|---|---|
| Autogenerate produces an **empty** migration | Alembic never imported your model | Import models in `env.py` (through `app/db/base.py`) |
| `ModuleNotFoundError: app` when running alembic | Running from the wrong folder | Run `alembic` from `notification-sys/`, and check `prepend_sys_path = .` in `alembic.ini` |
| `created_at` is `None` in the response | Object not refreshed after commit | `session.refresh(obj)` in the repository |
| Response fails to serialize the model | Missing `from_attributes=True` | Add it to `NotificationRead.model_config` |
| `connection refused` | Postgres not running, or wrong port | `docker compose ps`, then check the port in `DATABASE_URL` |
| Table exists, but Alembic wants to create it again | Created with `create_all()` before | Drop it and let Alembic own it (or `alembic stamp head`) |

---

## 8. Roadmap (after phase 1)

1. `GET /api/v1/notifications/{id}` and a paginated list endpoint.
2. Tests with `pytest` + `TestClient`, against a separate test database.
3. A sender abstraction (an `EmailSender` / `SmsSender` interface) called by the service.
4. Background processing: FastAPI `BackgroundTasks`, then a real queue (Redis/RabbitMQ + worker) that moves `pending` → `sent`/`failed`.
5. Retries + an `attempts` column, with an Alembic migration to add it.
6. Async SQLAlchemy (`create_async_engine`, `AsyncSession`), once you're comfortable with the sync version.
7. Dockerfile for the app + add it to `docker-compose.yaml`, with `alembic upgrade head` run on startup.
