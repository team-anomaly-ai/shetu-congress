"""FastAPI application factory."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel
from scalar_fastapi import AgentScalarConfig, get_scalar_api_reference

from shetu_api import __version__
from shetu_api.ai.gateway import ANSWERS, AIError, Answered, get_gateway
from shetu_api.config import get_settings
from shetu_api.db import Base, get_engine, get_sessionmaker
from shetu_api.health import Check, run_checks, uptime_seconds
from shetu_api.routes import router
from shetu_api.seed import ensure_people, seed
from shetu_api.status_page import DOCS_CSS, FAVICON, render_health, render_status

log = structlog.get_logger()


class HealthCheck(BaseModel):
    name: str
    ok: bool
    detail: str
    latency_ms: float | None = None


class Health(BaseModel):
    status: str
    version: str
    ai_provider: str
    uptime_seconds: int
    checks: list[HealthCheck]


def _wants_html(request: Request) -> bool:
    return "text/html" in request.headers.get("accept", "")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if (
        settings.environment == "production"
        and not settings.demo_mode
        and not settings.session_secret
    ):
        # SECURITY: without its own secret, tokens are signed with a key derived from the database
        # address, which is not a secret worth relying on outside a demo.
        raise RuntimeError("Set SHETU_SESSION_SECRET before running with SHETU_DEMO_MODE=false.")
    if settings.environment != "production":
        # Local and test databases are created directly; production uses Alembic migrations.
        Base.metadata.create_all(get_engine())
    if settings.seed_on_startup:
        with get_sessionmaker()() as session:
            if seed(session):
                log.info("seed.inserted")
            elif added := ensure_people(session):
                log.info("seed.people_added", count=added)
    # AI NOTE: build the model clients now. Built lazily, their libraries loaded on the first AI
    # request after a restart, and that person waited seconds (longer on the free host). A new
    # deploy takes traffic only once startup has finished, so nobody pays for it here.
    try:
        get_gateway()
    except AIError as exc:
        log.warning("ai.not_ready", error=str(exc))
    log.info("startup", provider=settings.ai_provider, environment=settings.environment)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Shetu API",
        version=__version__,
        summary="Hidden-work discovery, checked cover plans and return checks for planned leave.",
        description=(
            "Shetu keeps a job safe while its owner is on leave. Sign in with "
            "`POST /api/v1/session` and send the token as `Authorization: Bearer <token>` on every "
            "other route under `/api/v1`, except the signed cover links (`/api/v1/cover/{token}`). "
            "Permissions are checked on the server for every request. All data is synthetic."
        ),
        lifespan=lifespan,
        openapi_tags=[
            {
                "name": "Leaves",
                "description": "Planned leaves and their full state, including rule findings.",
            },
            {
                "name": "Interview",
                "description": "The AI interview that builds the Role Map (employee).",
            },
            {
                "name": "Cover plan",
                "description": "AI cover proposals, availability, assignments and approval (manager).",
            },
            {
                "name": "Changes",
                "description": "Changes reported during leave and the manager's decisions.",
            },
            {
                "name": "Return",
                "description": "The return check, the return guard (R8) and closing a leave.",
            },
            {"name": "People", "description": "Demo accounts."},
            {"name": "Operations", "description": "Health and dependency checks."},
        ],
        docs_url=None,
        redoc_url=None,
    )

    @app.middleware("http")
    async def safe_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        """SECURITY: a cover link carries its secret in the address, so it must not be cached or
        sent on as a referrer; no response may be sniffed or framed."""
        answers: list[Answered] = []
        asked = ANSWERS.set(answers)
        try:
            response = await call_next(request)
        finally:
            ANSWERS.reset(asked)
        if answers:  # who wrote the reply, so that a prepared one is never taken for a live one
            last = answers[-1]
            response.headers["X-Shetu-AI"] = last.provider + ("; backup" if last.backup else "")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith(("/api/v1/cover/", "/api/v1/session")):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Shetu-AI"],
    )

    def health(checks: list[Check]) -> Health:
        return Health(
            status="ok" if all(c.ok for c in checks) else "degraded",
            version=__version__,
            ai_provider=settings.ai_provider,
            uptime_seconds=uptime_seconds(),
            checks=[HealthCheck(**c.__dict__) for c in checks],
        )

    @app.get("/", include_in_schema=False, response_class=HTMLResponse)
    def status_page() -> str:
        return render_status(
            version=__version__,
            checks=run_checks(settings),
            uptime=uptime_seconds(),
            app_url=settings.app_url,
        )

    @app.api_route("/livez", methods=["GET", "HEAD"], include_in_schema=False)
    def livez() -> dict[str, str]:
        """The process is up. Never opens the database: monitors call this all day, and a query
        each time stops a serverless database from sleeping and uses up its compute hours."""
        return {"status": "ok"}

    @app.get("/healthz", tags=["Operations"], response_model=Health)
    def healthz(request: Request) -> Response:
        """Liveness and dependency checks. Browsers get a page; everything else gets JSON."""
        checks = run_checks(settings)
        result = health(checks)
        if _wants_html(request):
            return HTMLResponse(
                render_health(
                    payload_json=json.dumps(result.model_dump(), indent=2),
                    checks=checks,
                    uptime=result.uptime_seconds,
                )
            )
        return JSONResponse(result.model_dump(), status_code=200 if result.status == "ok" else 503)

    @app.get("/docs", include_in_schema=False)
    def docs() -> HTMLResponse:
        return get_scalar_api_reference(
            openapi_url=app.openapi_url,
            title="Shetu API reference",
            scalar_favicon_url=FAVICON,
            force_dark_mode_state="light",
            hide_dark_mode_toggle=True,
            custom_css=DOCS_CSS,
            telemetry=False,
            show_developer_tools="never",
            agent=AgentScalarConfig(disabled=True),
        )

    app.include_router(router)
    return app


app = create_app()
