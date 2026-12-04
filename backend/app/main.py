from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import parse_allowed_origins, settings
from app.authentication.router import router as auth_router
from app.departments.router import router as departments_router
from app.users.router import router as users_router
from app.cases.router import admin_cases_router, router as cases_router
from app.dashboard.router import router as dashboard_router
from app.legal_library.router import router as legal_library_router
from app.audit.router import router as audit_router
from app.audit import service as audit_service  # noqa: F401 - installs domain-history mirroring
from app.audit import models as audit_models  # noqa: F401 - registers audit metadata

app = FastAPI(title="UMURAGE Prototype", version="0.1.0")


@app.middleware("http")
async def disable_api_caching(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store, no-cache, max-age=0, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


@app.exception_handler(RequestValidationError)
async def sanitized_validation_error(request: Request, exc: RequestValidationError):
    # Pydantic errors can include submitted values in `input`; never echo those
    # back in API error responses for confidential case data.
    del request
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
                for error in exc.errors()
            ]
        },
    )

app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(departments_router, prefix="/api")
app.include_router(cases_router, prefix="/api")
app.include_router(admin_cases_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(legal_library_router, prefix="/api")
app.include_router(audit_router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}


# Wrap the complete FastAPI application so even unhandled server errors receive
# CORS headers. Middleware added with add_middleware sits inside Starlette's
# server-error handler, whose generated 500 response otherwise bypasses CORS.
app = CORSMiddleware(
    app=app,
    allow_origins=parse_allowed_origins(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
