from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import os

from .routes import ai, products


app = FastAPI(
    title="AI-Powered E-Commerce API",
    version="1.0.0",
    docs_url="/api/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv(
            "FRONTEND_ORIGIN",
            "http://127.0.0.1:5500",
        ).split(",")
        if origin.strip()
    ] + ["http://localhost:5500", "http://127.0.0.1:8000"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def limit_request_body(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > 64_000:
        return JSONResponse(
            status_code=413,
            content={
                "success": False,
                "error": {
                    "code": "REQUEST_TOO_LARGE",
                    "message": "Request body exceeds 64 KB.",
                },
            },
        )
    return await call_next(request)


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    codes = {
        400: "BAD_REQUEST",
        404: "PRODUCT_NOT_FOUND",
        413: "REQUEST_TOO_LARGE",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMIT_EXCEEDED",
        503: "AI_SERVICE_UNAVAILABLE",
        504: "AI_REQUEST_TIMEOUT",
        502: "AI_RESPONSE_ERROR",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": codes.get(exc.status_code, "REQUEST_FAILED"),
                "message": detail,
            },
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid request data.",
            },
        },
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "ecommerce-api"}


app.include_router(products.router)
app.include_router(ai.router)

frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")