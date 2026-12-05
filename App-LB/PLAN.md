# App-LB — Plan

Goal: three small Python web services (FastAPI + Uvicorn), each serving one HTML page, running in Docker, with a round-robin load balancer in front of them.

## Architecture

```
                 http://localhost:8080
                          │
                ┌─────────▼─────────┐
                │   nginx  (LB)     │   upstream, round robin (default)
                └───┬─────┬─────┬───┘
                    │     │     │
               ┌────▼┐ ┌──▼──┐ ┌▼────┐
               │app1 │ │app2 │ │app3 │   FastAPI + Uvicorn, port 8000 (internal only)
               └─────┘ └─────┘ └─────┘
```

- One codebase, one image, three containers. Each container gets its own `APP_NAME` and `APP_COLOR` env vars, so you can see which instance answered.
- Only nginx is published to the host (port `8080`). The apps are reachable only on the internal Docker network, as they would be behind a real ALB.
- nginx `upstream` with no balancing directive = round robin: request 1 → app1, 2 → app2, 3 → app3, 4 → app1, …

## What each app serves

| Route      | Returns                                                          |
|------------|------------------------------------------------------------------|
| `/`        | One HTML page: instance name, container hostname, request count, coloured banner |
| `/health`  | `{"status": "ok", "instance": "app1"}` (used by Docker healthcheck / LB checks) |
| `/api/info`| JSON with the same data as the page (easy to test with curl)     |

## Files

```
App-LB/
├── PLAN.md               ← this file
├── README.md             ← how to run and test
├── app/
│   ├── main.py           ← FastAPI app (single page)
│   └── requirements.txt  ← fastapi, uvicorn
├── Dockerfile            ← python:3.12-slim, non-root user, uvicorn on :8000
├── nginx/
│   └── nginx.conf        ← upstream app1/app2/app3, round robin
└── docker-compose.yml    ← app1, app2, app3, lb
```

## Steps

1. Write the FastAPI app with the page, `/health` and `/api/info`.
2. Write the Dockerfile (slim image, non-root, healthcheck).
3. Write nginx.conf with an upstream of the three apps (round robin) and pass `X-Upstream` header so the responder is visible.
4. Write docker-compose.yml: three app services from the same build, one nginx service on port 8080, nginx waits for apps to be healthy.
5. Build and run, then call `/api/info` several times to confirm the order app1 → app2 → app3 → app1.
6. README with run/test/stop commands.

## Later: moving to a cloud ALB (e.g. AWS)

The nginx container plays the ALB role locally. On AWS you would push the image to ECR, run 3 tasks (ECS) or instances, register them in a target group with health check path `/health`, and put an Application Load Balancer in front — ALB target groups use round robin by default.
