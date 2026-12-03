"""FastAPI application entrypoint, middleware, and startup initialization."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.execution import (
    agents_router,
    approvals_router,
    artifacts_router,
    tasks_router,
)
from app.api.routes.platform import (
    github_router,
    health_router,
    metrics_router,
    settings_router,
)
from app.api.routes.projects import router as projects_router
from app.api.routes.workflows import router as workflows_router
from app.config import get_settings
from app.database import engine
from app.models import Base
from app.observability.logging import configure_logging
from app.security.rate_limit import enforce_rate_limit

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Production-oriented Multi-Agent AI Software Engineering Platform",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    prefix = settings.api_v1_prefix
    rate_dep = [Depends(enforce_rate_limit)]
    app.include_router(health_router, prefix=prefix)
    app.include_router(auth_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(projects_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(workflows_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(agents_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(tasks_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(artifacts_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(approvals_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(github_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(settings_router, prefix=prefix, dependencies=rate_dep)
    app.include_router(metrics_router, prefix=prefix, dependencies=rate_dep)
    return app


app = create_app()
