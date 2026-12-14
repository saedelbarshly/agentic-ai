from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.db.session import engine

setup_logging()  # Uvicorn only configures its own loggers, not ours (app.*)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- startup: fail fast if the database is not reachable ---
    with engine.connect() as conn:
        conn.execute(text("select 1"))
    yield
    # --- shutdown: close every connection in the pool ---
    engine.dispose()


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.include_router(api_router, prefix="/api/v1")
