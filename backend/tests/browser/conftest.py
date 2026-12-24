import os
import socket
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

import pytest
from playwright.sync_api import sync_playwright
from sqlalchemy import text

from app.core.config import BACKEND_DIR


@contextmanager
def server(args, cwd, env):
    process = subprocess.Popen(args, cwd=cwd, env=env)
    try:
        yield process
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def wait_ready(process, url):
    http = build_opener(ProxyHandler({}))
    for _ in range(300):
        if process.poll() is not None:
            raise RuntimeError("Процесс стенда завершился до запуска")
        try:
            with http.open(url, timeout=1) as reply:
                if reply.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(0.15)
    raise RuntimeError("Тестовый стенд не ответил")


@pytest.fixture
def ai_enabled():
    return False


@pytest.fixture
def site(db_engine, request, ai_enabled):
    with socket.socket() as backend_socket, socket.socket() as frontend_socket:
        backend_socket.bind(("127.0.0.1", 0))
        frontend_socket.bind(("127.0.0.1", 0))
        api_port = str(backend_socket.getsockname()[1])
        ui_port = str(frontend_socket.getsockname()[1])
    origin = "http://127.0.0.1:" + ui_port
    api = "http://127.0.0.1:" + api_port
    with db_engine.connect() as connection:
        schema = connection.scalar(text("SELECT current_schema()"))
    if not schema.startswith("gym_test_") or not schema.isidentifier():
        raise RuntimeError("Браузерные тесты требуют изолированную тестовую схему")
    old_options = db_engine.url.query.get("options", "")
    url = db_engine.url.update_query_dict({"options": (old_options + " -csearch_path=" + schema).strip()})
    features = getattr(request, "param", "")
    ai_flag = "true" if ai_enabled else "false"
    env = {**os.environ, "DATABASE_URL": url.render_as_string(hide_password=False), "FRONTEND_ORIGIN": origin,
           "FEATURES": features, "VITE_FEATURES": features, "AI_ENABLED": ai_flag, "VITE_AI_ENABLED": ai_flag,
           "AI_API_URL": "https://provider.invalid/chat/completions", "AI_API_KEY": "test-key", "AI_MODEL": "test",
           "SESSION_COOKIE_SECURE": "false", "GYMTRACKER_API_TARGET": api}
    application = "tests.browser.ai_provider:app" if ai_enabled else "app.main:app"
    frontend = BACKEND_DIR.parent / "frontend"
    with ExitStack() as processes:
        backend = processes.enter_context(server(
            [sys.executable, "-m", "uvicorn", application, "--host", "127.0.0.1", "--port", api_port, "--no-access-log"],
            BACKEND_DIR, env))
        wait_ready(backend, api + "/api/v1/health")
        vite = processes.enter_context(server(
            ["node", str(frontend / "node_modules/vite/bin/vite.js"), "--host", "127.0.0.1", "--port", ui_port, "--strictPort"],
            frontend, env))
        wait_ready(vite, origin)
        yield origin


@pytest.fixture(params=[("chromium", 1280), ("chromium", 390), ("firefox", 1280), ("firefox", 390)],
                ids=["chromium-wide", "chromium-mobile", "firefox-wide", "firefox-mobile"])
def browser_config(request):
    name, width = request.param
    with sync_playwright() as p:
        if name == "chromium":
            yield p.chromium, width, {
                "executable_path": os.environ.get("GYMTRACKER_CHROMIUM"),
                "args": ["--disable-dev-shm-usage", "--disable-gpu", "--no-proxy-server"],
            }
        else:
            yield p.firefox, width, {"firefox_user_prefs": {"network.proxy.type": 0}}


@pytest.fixture
def screen(browser_config):
    engine, width, options = browser_config
    with engine.launch(**options) as browser:
        with browser.new_context(viewport={"width": width, "height": 844}) as context:
            yield context.new_page(), width
