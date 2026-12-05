"""Single-page FastAPI service. Run three copies behind a load balancer."""

import os
import socket
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

APP_NAME = os.getenv("APP_NAME", "app")
APP_COLOR = os.getenv("APP_COLOR", "#2563eb")
HOSTNAME = socket.gethostname()

app = FastAPI(title=APP_NAME)
request_count = 0


def info() -> dict:
    return {
        "instance": APP_NAME,
        "hostname": HOSTNAME,
        "requests_served": request_count,
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    global request_count
    request_count += 1
    d = info()
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{d['instance']}</title>
  <style>
    body {{ margin: 0; font-family: system-ui, sans-serif; background: #f4f4f5;
           display: grid; place-items: center; min-height: 100vh; }}
    .card {{ background: #fff; border-radius: 12px; overflow: hidden; width: 360px;
            box-shadow: 0 4px 20px rgba(0,0,0,.08); }}
    .banner {{ background: {APP_COLOR}; color: #fff; padding: 28px; text-align: center; }}
    .banner h1 {{ margin: 0; font-size: 2.4rem; }}
    dl {{ margin: 0; padding: 20px 28px; display: grid; grid-template-columns: auto 1fr; gap: 8px 16px; }}
    dt {{ color: #71717a; }} dd {{ margin: 0; font-family: ui-monospace, monospace; }}
    p {{ margin: 0 28px 24px; color: #71717a; font-size: .9rem; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="banner"><h1>{d['instance']}</h1>served this request</div>
    <dl>
      <dt>Container</dt><dd>{d['hostname']}</dd>
      <dt>Requests</dt><dd>{d['requests_served']}</dd>
      <dt>Time (UTC)</dt><dd>{d['time']}</dd>
    </dl>
    <p>Refresh the page: the load balancer sends each request to the next app (round robin).</p>
  </div>
</body>
</html>"""


@app.get("/api/info")
def api_info() -> dict:
    global request_count
    request_count += 1
    return info()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "instance": APP_NAME}
