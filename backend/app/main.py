from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .db import connect
from .dependencies.auth import current_user_id
from .routes import auth, exports, history, images, jobs, results
from .services.storage import ImageStorage


def create_app(settings: Settings | None = None, core_runner=None) -> FastAPI:
    app = FastAPI(title="PixelForge API")
    app.state.settings = settings if settings is not None else Settings.from_env()
    app.state.storage = ImageStorage(app.state.settings)
    app.state.core_runner = core_runner
    app.include_router(auth.router)
    app.include_router(images.router)
    app.include_router(jobs.router)
    app.include_router(history.router)
    app.include_router(results.router)
    app.include_router(exports.router)
    app.mount("/gallery", StaticFiles(directory=Path(__file__).with_name("gallery"), html=True), name="gallery")
    app.dependency_overrides[history.current_user_id] = current_user_id

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        with connect() as db:
            db.execute("SELECT 1")
        return {"status": "ok"}

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        if request.url.path.startswith("/auth/"):
            # The default validation details can contain the submitted password.
            return JSONResponse(status_code=422, content={"detail": "Invalid request data"})
        return await request_validation_exception_handler(request, error)

    @app.exception_handler(Exception)
    async def server_error(_request: Request, _error: Exception):
        # Keep database diagnostics and private filesystem paths out of the API response.
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app
