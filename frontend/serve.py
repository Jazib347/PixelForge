"""Serve the editor and the integrated PixelForge API on one origin."""
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def create_app():
    from backend.app.main import create_app as create_api
    app = create_api()
    frontend = Path(__file__).resolve().parent
    app.mount('/src', StaticFiles(directory=frontend / 'src'), name='editor-source')

    @app.get('/', include_in_schema=False)
    def editor_entry():
        return FileResponse(frontend / 'index.html')

    @app.get('/style.css', include_in_schema=False)
    def editor_style():
        return FileResponse(frontend / 'style.css', media_type='text/css')

    return app
