from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness check: answers 200 if the application process is up and serving requests.

    It does not touch the database or RabbitMQ, so it stays fast and only says
    "the app is alive". Dependency checks (readiness) can be a separate route later.
    """
    return {"status": "ok", "app": settings.APP_NAME}
