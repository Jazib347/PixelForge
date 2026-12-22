"""Run explicitly with pytest, PostgreSQL, Playwright, and Chromium installed."""
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager

import httpx
import pytest
from PIL import Image
from playwright.sync_api import expect, sync_playwright

from backend.app import repositories as repo
from backend.app.db import connect, migrate


@contextmanager
def serve(port, env):
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:create_app",
                                "--factory", "--port", str(port)], env=env)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("API exited early")
            try:
                if httpx.get(base + "/gallery/", trust_env=False).is_success:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(.05)
        else:
            raise RuntimeError("API did not start")
        yield base
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.parametrize("width", [390, 1280])
def test_gallery_after_api_restart(tmp_path, width):
    migrate()
    credentials = {"email": secrets.token_hex(8) + "@example.com", "password": secrets.token_hex(16)}
    env = dict(os.environ, JWT_SECRET=secrets.token_hex(32), PIXELFORGE_OUTPUT_ROOT=str(tmp_path))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or shutil.which("chromium"))
        page = browser.new_page(viewport={"width": width, "height": 850})
        try:
            with serve(port, env) as base:
                account = httpx.post(base + "/auth/register", json=credentials, trust_env=False)
                account.raise_for_status()
                owner = account.json()["id"]
                page.goto(base + "/gallery/")
                page.get_by_label("Email").fill(credentials["email"])
                page.get_by_label("Password").fill(credentials["password"])
                page.get_by_role("button", name="Sign in", exact=True).click()
                expect(page.get_by_role("status")).to_contain_text("No saved results")
                Image.new("RGB", (4, 2), "blue").save(tmp_path / "owned.png")
                with connect() as db:
                    image = repo.create_image(db, owner, "test.png", "test.png")
                    for _ in range(12):
                        repo.create_job(db, owner, image.id, "blur", 2, 16)
                    job = repo.create_job(db, owner, image.id, "blur", 2, 16)
                    repo.start_job(db, owner, job.id)
                    repo.complete_job(db, owner, job.id, output_path="owned.png",
                                      processing_ms=1, tiles_total=1, tiles_completed=1)
                    failed = repo.create_job(db, owner, image.id, "blur", 2, 16)
                    repo.fail_job(db, owner, failed.id, error="CORE_ERROR")
            with serve(port, env):
                page.reload()
                expect(page.get_by_text("No completed result").first).to_be_visible()
                expect(page.get_by_role("checkbox")).to_have_count(1)
                page.get_by_role("checkbox").check()
                assert page.evaluate("PixelForgeGallery.getSelectedJobIds()") == [job.id]
                page.get_by_role("button", name="Next page").click()
                expect(page.get_by_role("checkbox")).to_have_count(0)
                expect(page.locator("#count")).to_have_text("1 selected for ZIP")
                page.get_by_role("button", name="Previous page").click()
                expect(page.get_by_role("checkbox")).to_be_checked()
                page.get_by_role("button", name="Open result").click()
                expect(page.get_by_role("dialog")).to_be_visible()
                assert page.locator("#full").evaluate("(img) => img.decode().then(() => img.naturalWidth)") == 4
                page.get_by_role("button", name="Close").click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                held = []
                page.route("**/jobs?*", lambda route: held.append(route))
                page.get_by_role("button", name="Refresh history").click()
                expect(page.get_by_role("status")).to_have_text("Loading history…")
                page.wait_for_function("document.querySelector('#cards').children.length === 0")
                assert held
                held.pop().fulfill(status=503)
                expect(page.get_by_role("status")).to_contain_text("Couldn’t load history")
                page.unroute("**/jobs?*")
                page.get_by_role("button", name="Refresh history").click()
                expect(page.get_by_role("checkbox")).to_be_checked()
                page.route("**/jobs?*", lambda route: route.fulfill(status=401))
                page.get_by_role("button", name="Refresh history").click()
                expect(page.get_by_role("status")).to_contain_text("session expired")
                expect(page.get_by_role("checkbox")).to_have_count(0)
                assert page.evaluate("PixelForgeGallery.getSelectedJobIds()") == []
        finally:
            browser.close()
            with connect() as db:
                for table in ("jobs", "images"):
                    db.execute(f"DELETE FROM {table} WHERE user_id = (SELECT id FROM users WHERE email=%s)",
                               (credentials["email"],))
                db.execute("DELETE FROM users WHERE email=%s", (credentials["email"],))
