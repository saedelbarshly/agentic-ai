# App-LB

Three single-page FastAPI/Uvicorn services (`app1`, `app2`, `app3`) behind an nginx load balancer using round robin. See [PLAN.md](PLAN.md) for the design.

## Run

```powershell
cd App-LB
docker compose up -d --build
```

Open http://localhost:8080 and refresh: the banner switches app1 (blue) → app2 (green) → app3 (red) → app1 …

## Test round robin

```powershell
1..6 | ForEach-Object { (Invoke-RestMethod http://localhost:8080/api/info).instance }
```

Expected: `app1 app2 app3 app1 app2 app3`. Every response also carries an `X-Upstream` header with the backend address.

## Test failover

```powershell
docker compose stop app2
1..4 | ForEach-Object { (Invoke-RestMethod http://localhost:8080/api/info).instance }   # only app1 / app3
docker compose start app2
```

## Endpoints (per app)

| Route       | Description                                 |
|-------------|---------------------------------------------|
| `/`         | HTML page showing which instance answered   |
| `/api/info` | Same data as JSON                           |
| `/health`   | Health check used by Docker                 |
| `/lb-health`| (nginx) load balancer health                |

## Stop

```powershell
docker compose down
```
