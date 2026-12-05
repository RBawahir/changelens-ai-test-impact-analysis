"""Session-scoped real backend + real built frontend, served on dedicated
test ports, reset to the fixed seed before every test function."""
import os
import pathlib
import shutil
import subprocess
import sys
import time

import httpx
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "app" / "backend"
FRONTEND_DIR = ROOT / "app" / "frontend"
TEST_DB = pathlib.Path(__file__).resolve().parent / "ui_test_books_tracker.db"
LOG_DIR = pathlib.Path(__file__).resolve().parent

BACKEND_PORT = 8899
FRONTEND_PORT = 4899
BASE_URL = f"http://localhost:{FRONTEND_PORT}"
API_URL = f"http://localhost:{BACKEND_PORT}"


def _wait_for(url, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url, timeout=1).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.3)
    raise RuntimeError(f"{url} did not become ready in {timeout}s")


def _node_and_vite():
    """Run Vite through node directly (no npx): works the same on Windows,
    macOS and Linux, and terminate() stops the real server process."""
    node = shutil.which("node")
    vite = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
    if not node:
        raise RuntimeError("Node.js is not on PATH; install it to run the UI tests.")
    if not vite.exists():
        raise RuntimeError(f"{vite} not found; run 'npm install' in {FRONTEND_DIR} first.")
    return node, str(vite)


def _stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


@pytest.fixture(scope="session", autouse=True)
def servers():
    TEST_DB.unlink(missing_ok=True)
    env = {**os.environ, "JWT_SECRET": "ui-test-secret-at-least-32-bytes-long", "ENV": "development",
           "DATABASE_URL": f"sqlite:///{TEST_DB}"}
    # Server output goes to log files: an unread pipe can fill up and stall the server.
    backend_log = open(LOG_DIR / "ui_backend.log", "w")
    frontend_log = open(LOG_DIR / "ui_frontend.log", "w")
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(BACKEND_PORT)],
        cwd=BACKEND_DIR, env=env, stdout=backend_log, stderr=subprocess.STDOUT,
    )
    frontend = None
    try:
        _wait_for(f"{API_URL}/health")
        if backend.poll() is not None:
            raise RuntimeError(f"Test backend exited; is port {BACKEND_PORT} already in use? See tests/ui/ui_backend.log")

        # The frontend bakes VITE_API_BASE_URL in at build time (plain static
        # files, no runtime config) -- rebuild it pointed at this test run's
        # backend port so a stale dist/ (built against the dev .env's port
        # 8000) can never silently point tests at the wrong, unreachable server.
        node, vite = _node_and_vite()
        build_env = {**os.environ, "VITE_API_BASE_URL": API_URL}
        subprocess.run([node, vite, "build"], cwd=FRONTEND_DIR, env=build_env, check=True,
                       stdout=frontend_log, stderr=subprocess.STDOUT)

        frontend = subprocess.Popen(
            [node, vite, "preview", "--port", str(FRONTEND_PORT), "--strictPort"],
            cwd=FRONTEND_DIR, stdout=frontend_log, stderr=subprocess.STDOUT,
        )
        _wait_for(BASE_URL)
        if frontend.poll() is not None:
            raise RuntimeError(f"Test frontend exited; is port {FRONTEND_PORT} already in use? See tests/ui/ui_frontend.log")
        yield
    finally:
        if frontend is not None:
            _stop(frontend)
        _stop(backend)
        backend_log.close()
        frontend_log.close()


@pytest.fixture(autouse=True)
def reset_seed():
    httpx.post(f"{API_URL}/api/dev/reset-seed", timeout=10)
    yield


@pytest.fixture()
def base_url_fixture():
    return BASE_URL


@pytest.fixture()
def login_as(page):
    def _login(email, password):
        page.goto(f"{BASE_URL}/login")
        page.get_by_test_id("login-email").fill(email)
        page.get_by_test_id("login-password").fill(password)
        page.get_by_test_id("login-submit").click()
        page.wait_for_selector('[data-testid="library-page"]')
    return _login
