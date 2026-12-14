# notification-sys

A small notification service. A client asks it to send a notification (email, SMS or push), the service saves the request, puts it in a queue, and a separate **worker** picks it up and sends it.

Built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0**, **Alembic** and **RabbitMQ**.

> **Senders are simulated.** Email, SMS and push senders only write a log line. No real email or SMS is sent. The point is the flow around them.

## Contents

- [The idea in one minute](#the-idea-in-one-minute)
- [Quick start](#quick-start)
- [The big picture](#the-big-picture)
- [The journey of one notification](#the-journey-of-one-notification)
- [Notification statuses](#notification-statuses)
- [Why messages don't get lost](#why-messages-dont-get-lost)
- [What happens when something fails](#what-happens-when-something-fails)
- [How to trace a notification](#how-to-trace-a-notification)
- [Project structure](#project-structure)
- [The notifications table](#the-notifications-table)
- [API reference](#api-reference)
- [Configuration](#configuration)
- [Database migrations](#database-migrations)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)

---

## The idea in one minute

Think of a restaurant:

| Restaurant | This project |
|---|---|
| The **waiter** takes your order, writes it in the order book, pins a ticket on the kitchen rail, and tells you "your order is in". | The **API** receives the request, saves it in **PostgreSQL**, puts a message in **RabbitMQ**, and answers `201`. |
| The **ticket rail** holds tickets until a cook is free. Tickets wait there even if every cook is busy. | The **RabbitMQ queue** holds messages until a worker is free. |
| The **cook** takes one ticket, cooks, marks it done in the order book, then throws the ticket away. | The **worker** takes one message, sends the notification, sets the status to `sent`, then **acknowledges** the message so RabbitMQ deletes it. |

Why split the work like this? The client doesn't wait for the slow part (sending). The API answers in milliseconds even if sending takes seconds, and if the worker is down, messages simply wait in the queue until it comes back.

---

## Quick start

You need Docker Desktop and a Python environment (conda) with the packages from `requirements.txt`. All commands run from the `notification-sys/` folder.

**1. One-time setup**

```bash
conda activate notif                 # your conda env
pip install -r requirements.txt
cp .env.example .env                 # then put real values in .env (they must match docker-compose.yaml)
```

**2. Start PostgreSQL and RabbitMQ**

```bash
docker compose up -d
docker compose ps                    # both should say "healthy"
```

**3. Create the tables**

```bash
alembic upgrade head
```

**4. Terminal 1: start the API**

```bash
uvicorn app.main:app --reload
```

**5. Terminal 2: start the worker** (activate the same conda env first)

```bash
python -m app.workers.notification_worker
```

**6. Send a notification**

```bash
curl -X POST http://localhost:8000/api/v1/notifications \
  -H "Content-Type: application/json" \
  -d '{"recipient":"user@example.com","channel":"email","title":"Welcome","body":"Thanks for signing up!"}'
```

You get `201` back, and the worker terminal prints `[EMAIL] to=user@example.com ...` then `Notification ... sent`.

| Tool | Address | Login |
|---|---|---|
| API docs (Swagger) | http://localhost:8000/docs | none |
| RabbitMQ UI | http://localhost:15672 | `notif_user` / `notif_pass` |
| PostgreSQL (DBeaver, psql) | `localhost:5432`, database `notifications` | `notif_user` / `notif_pass` |

> The API and the worker must run in the **same** Python environment. If one terminal is WSL and the other is Windows PowerShell, they use different Pythons, and you'll get `No module named 'pika'`.

---

## The big picture

Two programs share the same code but run as separate processes:

```mermaid
flowchart LR
    Client([Client<br/>Postman / curl])

    subgraph API["API process (uvicorn)"]
        Router[Router] --> Service[Service]
        Service --> Repo1[Repository]
        Service --> Publisher[Publisher]
    end

    subgraph Worker["Worker process (python -m app.workers...)"]
        Consumer[on_message] --> Process[process_message]
        Process --> Repo2[Repository]
        Process --> Senders[Senders<br/>email / sms / push]
    end

    DB[(PostgreSQL<br/>notifications table)]
    MQ[[RabbitMQ<br/>queue: notifications]]

    Client -- "1. POST JSON" --> Router
    Repo1 -- "2. INSERT" --> DB
    Publisher -- "3. publish id" --> MQ
    Router -- "4. 201 JSON" --> Client
    MQ -- "5. deliver" --> Consumer
    Repo2 -- "6. read row, UPDATE status" --> DB
    Consumer -- "7. ack" --> MQ
```

Three rules hold the design together:

1. **The database is the source of truth.** The message in the queue carries only the notification `id` and `channel`. The worker always reads the full, current row from the database.
2. **The API never sends anything.** It saves and queues. Sending belongs to the worker.
3. **Each layer only talks to the layer below it.** The router doesn't know RabbitMQ exists. The service doesn't know about HTTP or pika. The worker doesn't know which email provider is behind a sender.

---

## The journey of one notification

### Part 1: the API receives the request

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as FastAPI
    participant R as Router
    participant S as Service
    participant DB as PostgreSQL
    participant P as Publisher
    participant MQ as RabbitMQ

    C->>F: POST /api/v1/notifications (JSON)
    F->>F: Validate body with NotificationCreate
    Note over F: Invalid body: 422 returned here,<br/>nothing is saved
    F->>R: create_notification(payload, db)
    R->>S: create_notification(payload)
    S->>DB: INSERT row, status = pending, COMMIT
    DB-->>S: row with id and created_at
    S->>P: publish(id, channel)
    P->>MQ: basic_publish (persistent message)
    MQ-->>P: confirm: stored
    S->>DB: UPDATE status = queued WHERE status = pending
    S-->>R: Notification (fresh from DB)
    R-->>C: 201 Created, JSON with id and status
```

Step by step, with the code that does it:

| # | What happens | Where |
|---|---|---|
| 1 | The client sends JSON. | Postman / curl |
| 2 | FastAPI checks the JSON against `NotificationCreate`: required fields, lengths, and `channel` must be `email`, `sms` or `push`. If anything is wrong it answers **422** and none of our code runs. | [schemas/notification.py](app/schemas/notification.py) |
| 3 | FastAPI calls `get_db()`, which opens a database session for this request. | [db/session.py](app/db/session.py) `get_db` |
| 4 | The route function runs. It only hands the work to the service. | [routes/notifications.py](app/api/v1/routes/notifications.py) `create_notification` |
| 5 | The service builds a `Notification` with `status = pending` and the repository saves it (INSERT + COMMIT). PostgreSQL fills `created_at`. | [notification_service.py](app/services/notification_service.py) `create_notification` → [notification_repository.py](app/repositories/notification_repository.py) `create` |
| 6 | The service creates a small message, `{"notification_id": "...", "channel": "email"}`, and asks the publisher to send it. | [notification_service.py](app/services/notification_service.py) `_enqueue` |
| 7 | The publisher opens a RabbitMQ connection, makes sure the queue exists, publishes the message as **persistent** (kept on disk), and waits for RabbitMQ to **confirm** it was stored. | [messaging/publisher.py](app/messaging/publisher.py) `publish` |
| 8 | The service sets `status = queued`, but **only if it is still `pending`** (see [race condition](#the-race-condition-queued-vs-sent)). | [notification_repository.py](app/repositories/notification_repository.py) `update_status` |
| 9 | FastAPI turns the model into `NotificationRead` JSON and answers **201**. The session from step 3 is closed. | [routes/notifications.py](app/api/v1/routes/notifications.py) |

If step 7 fails (RabbitMQ is down), the service logs the error and skips step 8. The client still gets **201** with `status: "pending"`, because the notification **is** saved. See [What happens when something fails](#what-happens-when-something-fails).

### Part 2: the message waits in the queue

The message now sits in the RabbitMQ queue called `notifications`. In the RabbitMQ UI (**Queues and Streams → notifications**) it counts as **Ready**.

- The queue is **durable** (`D` in the UI), so it survives a RabbitMQ restart.
- The message is **persistent**, so it survives a restart too.
- If no worker is running, messages just pile up here. Nothing is lost; they're processed when a worker starts.

All channels (email, SMS, push) share this one queue. The worker reads `channel` to pick a sender.

### Part 3: the worker sends it

```mermaid
sequenceDiagram
    autonumber
    participant MQ as RabbitMQ
    participant W as Worker (on_message)
    participant PM as process_message
    participant DB as PostgreSQL
    participant SD as Sender

    MQ->>W: deliver message (now counted as Unacked)
    W->>W: Parse JSON into NotificationMessage
    Note over W: Bad JSON: reject, message dropped
    W->>PM: process_message(message)
    PM->>DB: SELECT row by id
    Note over PM: Not found, or already sent:<br/>skip and go to ack
    PM->>SD: get_sender(channel).send(notification)
    SD-->>PM: done (log line)
    PM->>DB: UPDATE status = sent, COMMIT
    PM-->>W: return
    W->>MQ: basic_ack
    Note over MQ: Message deleted from the queue
```

| # | What happens | Where |
|---|---|---|
| 1 | RabbitMQ delivers one message to the worker. In the UI it moves from **Ready** to **Unacked**. The worker gets only one at a time (`prefetch_count=1`). | [notification_worker.py](app/workers/notification_worker.py) `main` |
| 2 | `on_message` parses the body into `NotificationMessage`. Broken JSON is **rejected** and dropped, because retrying would never fix it. | `on_message` |
| 3 | `process_message` opens its own DB session and loads the row by id. | `process_message` |
| 4 | If the row is missing, or its status is already `sent` (a duplicate delivery), it stops here and the message is acknowledged. | `process_message` |
| 5 | The registry returns the sender for the channel, and the sender "sends" (writes a log line). | [senders/registry.py](app/senders/registry.py) `get_sender`, [senders/](app/senders/) |
| 6 | The status becomes `sent`. If the sender raised an error, it becomes `failed` instead. | [notification_repository.py](app/repositories/notification_repository.py) `update_status` |
| 7 | Only now does the worker **acknowledge** the message, and RabbitMQ deletes it. | `on_message` → `basic_ack` |

### The whole journey in the logs

What you see in the two terminals for one email notification:

```text
# Terminal 1 (API)
INFO app.messaging.publisher: Published notification 7f7e...9ebe (email) to queue notifications
INFO:     127.0.0.1:54321 - "POST /api/v1/notifications HTTP/1.1" 201 Created

# Terminal 2 (worker)
INFO app.senders.email_sender: [EMAIL] to=user@example.com subject='Welcome' body='Thanks for signing up!' (id=7f7e...9ebe)
INFO __main__: Notification 7f7e...9ebe sent
```

The same id appears in every line. That's what lets you [trace a notification](#how-to-trace-a-notification).

---

## Notification statuses

```mermaid
stateDiagram-v2
    [*] --> pending: API saved the row
    pending --> queued: published to RabbitMQ
    pending --> pending: publish failed, stays pending
    queued --> sent: worker sent it
    queued --> failed: sender raised an error
    pending --> sent: worker was faster than the API
    sent --> [*]
    failed --> [*]
```

| Status | Meaning | Who sets it |
|---|---|---|
| `pending` | Saved in the database, not in the queue (yet). | API, when the row is created |
| `queued` | In RabbitMQ, waiting for the worker. | API, after RabbitMQ confirms the publish |
| `sent` | The worker sent it. | Worker |
| `failed` | The worker tried and the sender raised an error. | Worker |

The values live in one place, [core/enums.py](app/core/enums.py) (`NotificationStatus`). The column is a plain `VARCHAR`, so adding a status needs no migration.

### The race condition: queued vs sent

The worker can be faster than the API:

```text
API:     publish ✓ ──────────────────────────────► UPDATE status = 'queued'
Worker:            receive ─► send ─► 'sent' ─────┘   (would overwrite 'sent'!)
```

That's why the API's update is conditional: `UPDATE ... SET status = 'queued' WHERE id = ... AND status = 'pending'`. If the worker already wrote `sent`, the update changes nothing, and the API returns the real status. So the `201` response usually says `queued`, but can say `sent`.

---

## Why messages don't get lost

Two confirmations protect each message, one on each side of RabbitMQ:

```text
API ──publish──► RabbitMQ           ◄── publisher confirm: "I stored it"
                 RabbitMQ ──► Worker ◄── consumer ack:     "I finished it, delete it"
```

| | Publisher confirm | Consumer ack |
|---|---|---|
| Who sends it | RabbitMQ → API | Worker → RabbitMQ |
| Code | `channel.confirm_delivery()` in [publisher.py](app/messaging/publisher.py) | `channel.basic_ack(...)` in [notification_worker.py](app/workers/notification_worker.py) |
| Protects against | The API thinking a message was queued when it wasn't | Losing a message if the worker crashes mid-work |

**The ack is sent last**, after the database COMMIT. The worker uses `auto_ack=False`, so RabbitMQ keeps the message until it hears back:

| If the worker crashes… | Result |
|---|---|
| before the ack (while sending) | RabbitMQ redelivers the message to the next worker. Nothing is lost. |
| after the COMMIT but before the ack | The message is redelivered, the worker sees `sent`, and skips it. Nothing is sent twice. |

The worker can answer a message in three ways:

| Answer | Meaning | When |
|---|---|---|
| `basic_ack` | "Done, delete it." | Work finished, as `sent` or `failed` |
| `basic_nack(requeue=True)` | "Couldn't do it, put it back." | Temporary error, like the database being down |
| `basic_reject(requeue=False)` | "This is broken, drop it." | The message isn't valid JSON |

---

## What happens when something fails

| Situation | What the client gets | Status in DB | Message | Where to look |
|---|---|---|---|---|
| Invalid JSON body (missing field, `channel: "fax"`) | `422` | no row | none | Response body says which field |
| PostgreSQL down | `500` (and the API won't start) | none | none | API terminal |
| RabbitMQ down | `201` | `pending` | not created | API log: `saved but not queued; it stays pending` |
| Worker not running | `201` | `queued` | waits as **Ready** | RabbitMQ UI: Ready count grows |
| Sender raises an error | `201` | `failed` | acked, deleted | Worker log: `Sending notification ... failed` |
| Database down while the worker runs | `201` | stays `queued` | put back (nack), retried every ~1 s | Worker log: `requeueing` |
| Worker crashes mid-message | `201` | stays `queued` | redelivered when a worker connects | RabbitMQ UI: Unacked goes back to Ready |

**Known gap:** a notification left `pending` (RabbitMQ was down) or `failed` is never retried automatically yet. See the [roadmap](#roadmap).

---

## How to trace a notification

Follow one notification through every step using its `id`.

**1. Get the id.** It's in the `201` response:

```json
{ "id": "7f7eb02a-ba36-4a70-9f47-5ddbd6da9ebe", "status": "queued", ... }
```

**2. API terminal.** Look for the publish line with that id:

```text
INFO app.messaging.publisher: Published notification 7f7eb02a-... (email) to queue notifications
```

No line, but `saved but not queued` instead? Publishing failed, and the status stays `pending`.

**3. RabbitMQ UI.** http://localhost:15672 → **Queues and Streams** → `notifications`:

| Column | What it tells you |
|---|---|
| **Ready** | Messages waiting for a worker. Grows while no worker runs. |
| **Unacked** | Messages a worker has taken but not finished. |
| **Consumers** (open the queue) | Number of workers connected. `0` means no worker is running. |

To peek at a waiting message without removing it: open the queue → **Get messages** → set **Ack mode** to *Nack message requeue true* → **Get Message(s)**. You'll see the payload `{"notification_id": "...", "channel": "..."}`.

Every message's `message_id` property is the notification id, so you can match it.

**4. Worker terminal.** Look for the id:

```text
INFO app.senders.email_sender: [EMAIL] to=... (id=7f7eb02a-...)
INFO __main__: Notification 7f7eb02a-... sent
```

**5. Database.** The final state:

```sql
select id, channel, status, created_at, updated_at
from notifications
where id = '7f7eb02a-ba36-4a70-9f47-5ddbd6da9ebe';
```

`updated_at` changes every time the status changes, so `updated_at - created_at` is roughly how long the whole journey took.

Useful overview queries:

```sql
-- how many notifications in each status
select status, count(*) from notifications group by status;

-- stuck ones: saved but never queued
select id, channel, created_at from notifications where status = 'pending' order by created_at;
```

**Want to see every SQL statement?** Set `SQL_ECHO=true` in `.env` and restart the API and worker. Turn it off again afterwards; it's very noisy.

**Want to watch Unacked?** Temporarily add `time.sleep(15)` at the start of `process_message`, send a message, and watch **Unacked = 1** in the UI for 15 seconds. Press `Ctrl+C` on the worker during the sleep, and the message goes back to **Ready**: proof it wasn't lost. Remove the sleep afterwards.

---

## Project structure

```
notification-sys/
├── app/
│   ├── main.py                       # creates the FastAPI app, registers routes, checks the DB on startup
│   ├── api/v1/
│   │   ├── router.py                 # collects every v1 route (add new route files here)
│   │   └── routes/
│   │       ├── health.py             # GET  /api/v1/health
│   │       └── notifications.py      # POST /api/v1/notifications
│   ├── core/
│   │   ├── config.py                 # settings, read from .env
│   │   ├── enums.py                  # NotificationChannel, NotificationStatus (shared by every layer)
│   │   └── logging.py                # log format, used by the API and the worker
│   ├── db/
│   │   ├── base.py                   # SQLAlchemy Base (models inherit from it)
│   │   └── session.py                # engine (connection pool), SessionLocal, get_db()
│   ├── models/
│   │   └── notification.py           # the notifications table as a Python class
│   ├── schemas/
│   │   └── notification.py           # JSON in (NotificationCreate) and out (NotificationRead)
│   ├── repositories/
│   │   └── notification_repository.py  # every SQL query: create, get_by_id, update_status
│   ├── services/
│   │   └── notification_service.py   # business rules: save → publish → mark queued
│   ├── messaging/
│   │   ├── connection.py             # connect to RabbitMQ, declare the durable queue
│   │   ├── messages.py               # NotificationMessage: the API ↔ worker contract
│   │   └── publisher.py              # publish a persistent message with confirms
│   ├── senders/
│   │   ├── base.py                   # Sender interface + errors
│   │   ├── email_sender.py           # logs only (simulated)
│   │   ├── sms_sender.py             # logs only (simulated)
│   │   ├── push_sender.py            # logs only (simulated)
│   │   └── registry.py               # channel → sender
│   └── workers/
│       └── notification_worker.py    # consume → send → update status → ack
├── alembic/                          # database migrations
│   ├── env.py                        # reads DATABASE_URL and the models
│   └── versions/                     # one file per migration
├── docs/
│   └── phase-1-build-guide.md        # how phase 1 was built, step by step
├── docker-compose.yaml               # PostgreSQL + RabbitMQ
├── .env.example                      # settings template (copy to .env)
└── requirements.txt
```

### Who knows what

| Layer | Knows about | Doesn't know about |
|---|---|---|
| Router | HTTP, schemas, the service | SQL, RabbitMQ |
| Service | Business rules, repository, publisher | HTTP, pika |
| Repository | SQLAlchemy session and models | HTTP, business rules, RabbitMQ |
| Publisher | pika, the message contract | The database, HTTP |
| Worker | pika, repository, senders | HTTP, which provider is behind a sender |
| Senders | How to deliver one channel | RabbitMQ, where the notification came from |

**Where does a change go?**

| You want to… | Edit |
|---|---|
| Add a field to the request or response | `schemas/` |
| Add a column | `models/`, then a migration (see [Database migrations](#database-migrations)) |
| Add a query | `repositories/` |
| Add a business rule | `services/` |
| Add an endpoint | a file in `api/v1/routes/` + one line in `api/v1/router.py` |
| Add a channel or a real provider | a file in `senders/` + one line in `senders/registry.py` |
| Add a setting | `core/config.py` + `.env` + `.env.example` |

---

## The notifications table

| Column | Type | Notes |
|---|---|---|
| `id` | `UUID` | primary key, generated by the app |
| `recipient` | `VARCHAR(255)` | email address, phone number or device token |
| `channel` | `VARCHAR(20)` | `email`, `sms`, `push` |
| `title` | `VARCHAR(200)` | subject / headline |
| `body` | `TEXT` | message content |
| `status` | `VARCHAR(20)` | `pending`, `queued`, `sent`, `failed`. Default `pending`. Indexed. |
| `created_at` | `TIMESTAMPTZ` | set by PostgreSQL on insert |
| `updated_at` | `TIMESTAMPTZ` | set by PostgreSQL, updated on every change |

`channel` and `status` are stored as `VARCHAR`, not native PostgreSQL `ENUM`s, because enums are hard to change with migrations. Python enforces the allowed values.

---

## API reference

### `POST /api/v1/notifications`

```json
{
  "recipient": "user@example.com",
  "channel": "email",
  "title": "Welcome",
  "body": "Thanks for signing up!"
}
```

| Field | Rules |
|---|---|
| `recipient` | required, 1–255 characters |
| `channel` | required, one of `email`, `sms`, `push` |
| `title` | required, 1–200 characters |
| `body` | required, at least 1 character |

**`201 Created`**

```json
{
  "id": "7f7eb02a-ba36-4a70-9f47-5ddbd6da9ebe",
  "recipient": "user@example.com",
  "channel": "email",
  "title": "Welcome",
  "body": "Thanks for signing up!",
  "status": "queued",
  "created_at": "2026-12-14T15:00:00Z"
}
```

`status` is usually `queued`, `pending` if RabbitMQ was down, or occasionally already `sent`.

**`422 Unprocessable Entity`**: the body failed validation. The response lists the fields.

### `GET /api/v1/health`

Answers `{"status": "ok", "app": "notification-sys"}` when the API process is up. It doesn't check PostgreSQL or RabbitMQ.

---

## Configuration

All settings come from `.env` (see [core/config.py](app/core/config.py)). Copy `.env.example` to start.

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` | yes | | `postgresql+psycopg://user:pass@localhost:5432/notifications` |
| `RABBITMQ_URL` | yes | | `amqp://user:pass@localhost:5672/` (5672, not the UI port 15672) |
| `RABBITMQ_QUEUE` | no | `notifications` | queue used by the publisher and the worker |
| `APP_NAME` | no | `notification-sys` | shown in `/docs` and `/health` |
| `DEBUG` | no | `false` | |
| `SQL_ECHO` | no | `false` | `true` logs every SQL statement |

The user names and passwords must match `docker-compose.yaml`. Those values are for local development only.

---

## Database migrations

Alembic owns the table structure. Never create or change tables by hand (not in DBeaver, not with `create_all()`).

```bash
alembic upgrade head          # apply every migration not applied yet (safe to run any time)
alembic current               # which migration the database is on
alembic history               # all migrations, in order
alembic check                 # do the models and the database differ?
```

To change a table: edit the model in `app/models/`, then

```bash
alembic revision --autogenerate -m "describe the change"
# open the new file in alembic/versions/ and read it before applying
alembic upgrade head
```

A new model must be imported in `app/models/__init__.py`, or Alembic won't see it.

---

## Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `ECONNREFUSED 127.0.0.1:8000` in Postman | The API isn't running | Start `uvicorn`, keep that terminal open |
| `No module named 'pika'` (or `sqlalchemy`) | Wrong Python: env not activated, or WSL vs Windows terminal | Activate the same conda env in every terminal; check with `python -c "import sys; print(sys.executable)"` |
| `No module named 'app'` | Not running from `notification-sys/`, or ran the worker by file path | `cd notification-sys`, run `python -m app.workers.notification_worker` |
| API won't start: connection refused | PostgreSQL not running | `docker compose up -d` |
| Status stays `pending` | RabbitMQ was down at publish time | Check the API log, `docker compose ps` |
| Status stays `queued`, Ready keeps growing | No worker running | Start the worker; check **Consumers** in the UI |
| Status `failed`, `No sender registered for channel` | Channel missing from the registry | Add it in `senders/registry.py` |
| Worker doesn't pick up code changes | The worker has no auto-reload | `Ctrl+C` and start it again |
| `password authentication failed` | `.env` and `docker-compose.yaml` disagree, or another PostgreSQL uses port 5432 | Make them match; or map `5433:5432` and update `.env` |
| Table not visible in DBeaver | Wrong database, or stale view | Open database `notifications` (not `postgres`), press F5 |

---

## Roadmap

Done:

- [x] Phase 1: save a notification through one endpoint ([build guide](docs/phase-1-build-guide.md))
- [x] Phase 2: RabbitMQ queue + worker, simulated senders for every channel

Next:

- [ ] Retry: `POST /api/v1/notifications/{id}/retry` for `failed` and stuck `pending` notifications
- [ ] Automatic retries with an `attempts` column, backoff, and a dead-letter queue
- [ ] Transactional outbox, so a notification can never be saved without being queued
- [ ] `GET /api/v1/notifications/{id}` and a paginated list
- [ ] Tests with `pytest`
- [ ] A queue per channel
- [ ] Real providers (SMTP, SMS gateway, FCM)
- [ ] Run the API and the worker in Docker
