"""FastAPI API and static frontend server for ConceptBlocks."""

import argparse
import json
from pathlib import Path

import relate
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from conceptblocks.api import accounts, auth, learning
from conceptblocks.api.dependencies import verify_csrf
from conceptblocks.config import get_settings
from conceptblocks.database import engine
from graph_engine import (
    DATABASE_PATH,
    diagnose_mistake,
    export_graph_snapshot,
    get_project_readiness,
    recommend_next_concepts,
)


ROOT = Path(__file__).resolve().parent
FRONTEND_DIST = ROOT / "frontend" / "dist"

app = FastAPI(title="ConceptBlocks", version="0.1.0", docs_url=None)
settings = get_settings()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(learning.router)


@app.get("/healthz", include_in_schema=False)
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz", include_in_schema=False)
def readiness_check() -> JSONResponse:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        if not DATABASE_PATH.is_file():
            return JSONResponse({"status": "not_ready"}, status_code=503)
    except SQLAlchemyError:
        return JSONResponse({"status": "not_ready"}, status_code=503)
    return JSONResponse({"status": "ready"})


@app.get("/docs", include_in_schema=False, response_class=HTMLResponse)
def swagger_docs() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url=app.openapi_url or "/openapi.json",
        title=f"{app.title} - Swagger UI",
        swagger_favicon_url="/icons/scribby.png",
    )


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    content_length = request.headers.get("content-length", "")
    if content_length.isdigit() and int(content_length) > 20_000:
        response = JSONResponse(
            {"error": "Request body is too large."},
            status_code=413,
        )
    elif request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        try:
            verify_csrf(request)
        except HTTPException as error:
            response = JSONResponse({"error": error.detail}, status_code=error.status_code)
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)

    if request.url.path == "/docs":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' https://cdn.jsdelivr.net; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'"
        )
    else:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'"
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if settings.production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.exception_handler(HTTPException)
async def handle_http_error(_request: Request, error: HTTPException):
    return JSONResponse(
        {"error": error.detail},
        status_code=error.status_code,
        headers=error.headers,
    )


@app.exception_handler(ValueError)
async def handle_invalid_graph_request(_request: Request, error: ValueError):
    return JSONResponse({"error": str(error)}, status_code=400)


@app.exception_handler(FileNotFoundError)
async def handle_missing_graph(_request: Request, error: FileNotFoundError):
    return JSONResponse({"error": str(error)}, status_code=503)


@app.exception_handler(relate.Error)
async def handle_relate_error(_request: Request, error: relate.Error):
    return JSONResponse({"error": f"Relate graph error: {error}"}, status_code=500)


@app.exception_handler(RequestValidationError)
async def handle_invalid_request(_request: Request, error: RequestValidationError):
    return JSONResponse(
        {
            "error": "The request was not valid.",
            "details": [
                {
                    "location": item["loc"],
                    "message": item["msg"],
                    "type": item["type"],
                }
                for item in error.errors()
            ],
        },
        status_code=422,
    )


def print_demo() -> None:
    print("ConceptBlocks — project readiness")
    print(json.dumps(get_project_readiness("kid_1", "pet-mood-meter"), indent=2))
    print("\nConceptBlocks — next concepts")
    print(json.dumps(recommend_next_concepts("kid_1"), indent=2))
    print("\nConceptBlocks — bug diagnosis")
    print(json.dumps(diagnose_mistake("off-by-one-loop"), indent=2))
    graph = export_graph_snapshot()
    print(f"\nGraph snapshot: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges")


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline-first kids' programming tutor")
    parser.add_argument("--demo", action="store_true", help="print sample graph query results")
    parser.add_argument(
        "--api-only",
        action="store_true",
        help="serve the API without requiring a built frontend (for Astro development)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="bind address (default: 127.0.0.1; use 0.0.0.0 only on a trusted network)",
    )
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.demo:
        print_demo()
        return
    if not DATABASE_PATH.is_file():
        parser.error(f"Graph not found at {DATABASE_PATH}; run `uv run python seed.py` first.")
    if not args.api_only and not FRONTEND_DIST.is_dir():
        parser.error(
            f"Built frontend not found at {FRONTEND_DIST}; run "
            "`cd frontend && npm run build` first."
        )

    print(f"ConceptBlocks is running at http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port)


app.mount(
    "/",
    StaticFiles(directory=str(FRONTEND_DIST), html=True, check_dir=False),
    name="frontend",
)


if __name__ == "__main__":
    main()
