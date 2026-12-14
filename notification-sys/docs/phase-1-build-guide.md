# Phase 1 build guide

The steps used to build phase 1 (one endpoint that saves a notification), each with a checkpoint. Kept as a learning record; the [README](../README.md) describes how the system works today.

Each step ends with a **✅ Checkpoint**. Don't move on until it passes.

## Step 0: Prerequisites
- Python 3.11+ and Docker Desktop.
- ✅ `python --version` and `docker --version` both work.

## Step 1: Virtual environment and dependencies
1. `cd notification-sys`, then create and activate a conda env (`conda create -n agentic-ai python=3.12`, then `conda activate agentic-ai`). A plain `python -m venv .venv` works too.
2. Add these to `requirements.txt` next to what's already there:
   - `sqlalchemy` (2.x)
   - `alembic`
   - `psycopg[binary]` (PostgreSQL driver v3. URL scheme: `postgresql+psycopg://`)
3. `pip install -r requirements.txt`, then pin the versions you got (`pip freeze`).
- ✅ `python -c "import sqlalchemy, alembic, psycopg; print(sqlalchemy.__version__)"` prints 2.x.

## Step 2: Run PostgreSQL with Docker
1. Write `docker-compose.yaml` with one `postgres` service (image `postgres:16` or newer). It needs:
   - env vars `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
   - port `5432:5432` (use `5433:5432` if 5432 is already taken on your machine)
   - a **named volume** for `/var/lib/postgresql/data`, so data survives restarts
   - a `healthcheck` using `pg_isready`
2. `docker compose up -d`
- ✅ `docker compose exec postgres psql -U <user> -d <db> -c "select 1;"` returns `1`.

## Step 3: Configuration (`app/core/config.py`)
1. Create `.env` with `DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/notifications`, plus `APP_NAME` and `DEBUG` if you want them.
2. Copy it to `.env.example` with fake values.
3. In `config.py`, create a `Settings(BaseSettings)` class that reads `.env` (`model_config = SettingsConfigDict(env_file=".env")`) and expose **one** instance, `settings`.
- ✅ `python -c "from app.core.config import settings; print(settings.DATABASE_URL)"` prints your URL.

## Step 4: Database module (`app/db/`)
1. `base.py`: define `class Base(DeclarativeBase)`. Every model inherits from it.
2. `session.py`:
   - `engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)`
   - `SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)`
   - `get_db()`: a **generator** that yields a session and closes it in `finally`. This is the FastAPI dependency.
- ✅ In a Python shell, open a session and run `session.execute(text("select 1"))`. It works.

> Learn here: what an **engine** is (connection pool + dialect), what a **session** is (a unit of work), and why each request gets its own session.

## Step 5: ORM model (`app/models/notification.py`)
1. Write the `Notification(Base)` class, `__tablename__ = "notifications"`, using SQLAlchemy 2.0 style: `Mapped[...]` and `mapped_column(...)`.
2. Follow the columns in [section 3](../README.md#the-notifications-table). For timestamps use `DateTime(timezone=True)` with `server_default=func.now()`. For `updated_at` also add `onupdate=func.now()`.
3. Import the model in `app/models/__init__.py`. `alembic/env.py` runs `import app.models`, which registers every model on `Base.metadata`. Don't import models in `app/db/base.py`, because that creates a circular import.
- ✅ `python -c "from app.db.base import Base; print(Base.metadata.tables.keys())"` shows `notifications`.

## Step 6: Set up Alembic
1. From inside `notification-sys/`, run `alembic init alembic`.
2. Edit `alembic/env.py`:
   - import `settings`, and set the URL from it: `config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)`. Don't hard-code the password in `alembic.ini`.
   - import `Base` **and make sure the models get imported**, then set `target_metadata = Base.metadata`.
   - optional: `compare_type=True` in `context.configure(...)`, so Alembic notices column type changes.
3. Optional: in `alembic.ini`, set `file_template` so migration files are named with a date and are easier to read.
- ✅ `alembic current` runs with no error (it shows nothing yet).

## Step 7: First migration
1. `alembic revision --autogenerate -m "create notifications table"`
2. **Open the generated file in `alembic/versions/` and read it.** Check `upgrade()` (create_table + index) and `downgrade()` (drop). Autogenerate isn't perfect, so always review.
3. `alembic upgrade head`
- ✅ In psql, `\dt` shows `notifications` **and** `alembic_version`, and `\d notifications` shows your columns.
- ✅ `alembic downgrade -1` removes the table, and `alembic upgrade head` brings it back. Try both once, so you know how migrations move.

## Step 8: Pydantic schemas (`app/schemas/notification.py`)
1. `NotificationChannel(str, Enum)` with the values `email`, `sms`, `push`.
2. `NotificationCreate`: the fields the **client** sends (recipient, channel, title, body) with limits (`Field(min_length=1, max_length=...)`). The client does **not** send `id`, `status` or `created_at`.
3. `NotificationRead`: what you **return**. Add `model_config = ConfigDict(from_attributes=True)` so it can be built from an ORM object.
- ✅ In a shell, `NotificationCreate(channel="fax", ...)` raises a ValidationError.

## Step 9: Repository (`app/repositories/notification_repository.py`)
1. A class (or plain functions) that takes the `Session`.
2. `create(notification) -> Notification`: add, commit, refresh, return.
3. Optional now, useful soon: `get_by_id(id)`.
- Rule: **only** DB code here. No Pydantic, no HTTPException.

## Step 10: Service (`app/services/notification_service.py`)
1. `create_notification(db, payload: NotificationCreate) -> Notification`
2. Turn the schema into a model (`Notification(**payload.model_dump(), status="pending")`), then call the repository.
3. This is where future logic goes: dispatch to a sender, put a job on a queue, deduplicate.
- Rule: no `Request`, no status codes.

## Step 11: Router (`app/api/v1/routes/notifications.py` + `app/api/v1/router.py`)
1. `router = APIRouter(prefix="/notifications", tags=["notifications"])`
2. `@router.post("", response_model=NotificationRead, status_code=201)`. The function takes `payload: NotificationCreate` and `db: Session = Depends(get_db)` (or the `Annotated[...]` form), and calls the service.
3. In `api/v1/router.py`, create an `api_router` and `include_router(notifications.router)`.
- Rule: keep the route function **thin**, two or three lines.

## Step 12: Wire everything in `app/main.py`
1. **Fix the existing typo:** `from fastapi import FASTAPI` should be `FastAPI`, or the import fails.
2. Create `app = FastAPI(title=settings.APP_NAME)`.
3. `app.include_router(api_router, prefix="/api/v1")`.
4. Add a `GET /health` route in `app/api/v1/routes/health.py` and register it in `api/v1/router.py`, so it is served at `/api/v1/health`.
5. Do **not** call `create_all()`. Alembic handles tables.
- ✅ `uvicorn app.main:app --reload` starts, and http://localhost:8000/docs shows the endpoint.

## Step 13: Test end to end
```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/notifications `
  -ContentType "application/json" `
  -Body '{"recipient":"user@example.com","channel":"email","title":"Welcome","body":"Hi!"}'
```
- ✅ You get 201 with an `id` and `status: "pending"`.
- ✅ `select * from notifications;` in psql shows the row.
- ✅ Sending `"channel": "fax"` returns 422, and no row is inserted.

## Step 14 (practice Alembic evolution): second migration
This is why you use Alembic. Change the table **without losing data**:
1. Add a column to the model, for example `read_at: Mapped[datetime | None]` (nullable), or `priority` with a server default.
2. `alembic revision --autogenerate -m "add read_at to notifications"`, then review the file and run `alembic upgrade head`.
3. ✅ Your old rows are still there, with the new column set to NULL or the default.
4. Run `alembic history` to see the chain of revisions (`down_revision` links them).

> **Rule for later:** adding a **NOT NULL** column to a table that already has rows needs a `server_default`, or a 3-step migration (add as nullable → backfill → set NOT NULL).
