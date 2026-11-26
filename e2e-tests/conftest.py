"""Pytest configuration, fixtures, diagnostics, and isolated E2E cleanup."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Generator

import pytest
import requests
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from helpers.auth import (
    http_delete_button,
    http_delete_slide,
    http_login_admin,
    resolve_effective_base_url,
    ui_login_admin,
)
from helpers.browser import (
    PageDiagnostics,
    assert_no_runtime_errors,
    attach_error_monitors,
    launch_chromium_browser,
)
from helpers.config import E2EConfig, load_config_from_env
from helpers.db import SqlDbClient


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("e2e", "Web_ChuongTrinh E2E test options")
    group.addoption("--base-url", action="store", default=None, help="Base URL of running Web_ChuongTrinh app")
    group.addoption("--browser-path", action="store", default=None, help="Path to local chrome.exe or msedge.exe")
    group.addoption("--headed", action="store_true", default=False, help="Run browser visibly (non-headless)")
    group.addoption("--capture-screenshots", action="store_true", default=False, help="Save Agent-as-Judge screenshots")
    group.addoption("--screenshot-dir", action="store", default=None, help="Output directory for screenshots")
    group.addoption("--all-viewports", action="store_true", default=False, help="Capture all 4 landscape viewports")


@pytest.fixture(scope="session")
def e2e_config(request: pytest.FixtureRequest) -> E2EConfig:
    overrides: dict[str, object] = {}
    for opt, key in (
        ("--base-url", "base_url"),
        ("--browser-path", "browser_path"),
        ("--headed", "headed"),
        ("--capture-screenshots", "capture_screenshots"),
        ("--screenshot-dir", "screenshot_dir"),
        ("--all-viewports", "all_viewports"),
    ):
        val = request.config.getoption(opt)
        if val is not None and val is not False:
            overrides[key] = val
    return load_config_from_env(**overrides)


@pytest.fixture(scope="session")
def effective_base_url(e2e_config: E2EConfig) -> str:
    """Verify server reachability once per session and resolve HTTPS redirect if configured."""
    return resolve_effective_base_url(e2e_config.base_url)


@pytest.fixture(scope="session")
def db(e2e_config: E2EConfig) -> SqlDbClient:
    return SqlDbClient(server=e2e_config.sql_server, database=e2e_config.sql_db)


@pytest.fixture(scope="session")
def pw_instance() -> Generator[Playwright, None, None]:
    pw = sync_playwright().start()
    try:
        yield pw
    finally:
        pw.stop()


@pytest.fixture(scope="session")
def browser_instance(pw_instance: Playwright, e2e_config: E2EConfig) -> Generator[Browser, None, None]:
    browser = launch_chromium_browser(pw_instance, e2e_config)
    try:
        yield browser
    finally:
        browser.close()


@pytest.fixture()
def guest_context(browser_instance: Browser) -> Generator[BrowserContext, None, None]:
    ctx = browser_instance.new_context(
        viewport={"width": 1280, "height": 800},
        ignore_https_errors=True,
    )
    try:
        yield ctx
    finally:
        ctx.close()


@pytest.fixture()
def guest_page(guest_context: BrowserContext) -> Generator[Page, None, None]:
    page = guest_context.new_page()
    diag = attach_error_monitors(page)
    page._e2e_diag = diag  # type: ignore[attr-defined]
    try:
        yield page
        assert_no_runtime_errors(diag)
    finally:
        page.close()


@pytest.fixture()
def admin_context(
    browser_instance: Browser,
    effective_base_url: str,
    e2e_config: E2EConfig,
) -> Generator[BrowserContext, None, None]:
    ctx = browser_instance.new_context(
        viewport={"width": 1280, "height": 800},
        ignore_https_errors=True,
    )
    page = ctx.new_page()
    ui_login_admin(page, effective_base_url, e2e_config.admin_user, e2e_config.admin_pass)
    page.close()
    try:
        yield ctx
    finally:
        ctx.close()


@pytest.fixture()
def admin_page(admin_context: BrowserContext) -> Generator[Page, None, None]:
    page = admin_context.new_page()
    diag = attach_error_monitors(page)
    page._e2e_diag = diag  # type: ignore[attr-defined]
    try:
        yield page
        assert_no_runtime_errors(diag)
    finally:
        page.close()


@pytest.fixture()
def http_session() -> Generator[requests.Session, None, None]:
    sess = requests.Session()
    sess.verify = False
    try:
        yield sess
    finally:
        sess.close()


@pytest.fixture()
def admin_http_session(effective_base_url: str, e2e_config: E2EConfig) -> Generator[requests.Session, None, None]:
    sess = requests.Session()
    sess.verify = False
    http_login_admin(sess, effective_base_url, e2e_config.admin_user, e2e_config.admin_pass)
    try:
        yield sess
    finally:
        sess.close()


@pytest.fixture()
def unique_prefix() -> str:
    return f"E2E_{uuid.uuid4().hex[:8]}_"


@dataclass
class CleanupRegistry:
    base_url: str
    admin_user: str
    admin_pass: str
    db: SqlDbClient
    button_ids: list[int] = field(default_factory=list)
    slide_ids: list[int] = field(default_factory=list)
    prefixes: list[str] = field(default_factory=list)

    def register_prefix(self, prefix: str) -> None:
        if prefix not in self.prefixes:
            self.prefixes.append(prefix)

    def register_button(self, button_id: int) -> None:
        if button_id not in self.button_ids:
            self.button_ids.append(button_id)

    def register_slide(self, slide_id: int) -> None:
        if slide_id not in self.slide_ids:
            self.slide_ids.append(slide_id)

    def cleanup_all(self) -> None:
        if self.button_ids or self.slide_ids:
            sess = requests.Session()
            sess.verify = False
            try:
                http_login_admin(sess, self.base_url, self.admin_user, self.admin_pass)
                for bid in list(self.button_ids):
                    try:
                        http_delete_button(sess, self.base_url, bid, allow_redirects=True)
                    except Exception:  # noqa: BLE001
                        pass
                for sid in list(self.slide_ids):
                    try:
                        http_delete_slide(sess, self.base_url, sid, allow_redirects=True)
                    except Exception:  # noqa: BLE001
                        pass
            finally:
                sess.close()

        for pfx in self.prefixes:
            self.db.cleanup_prefixed_entities(pfx)
            # Verify DB absence
            rem_btn = self.db.scalar("SELECT COUNT(*) AS Cnt FROM dbo.HubButtons WHERE Label LIKE ?", (f"{pfx}%",))
            rem_sld = self.db.scalar("SELECT COUNT(*) AS Cnt FROM dbo.HomeSlides WHERE Title LIKE ?", (f"{pfx}%",))
            assert int(rem_btn or 0) == 0, f"Cleanup failed: HubButtons still has {rem_btn} rows for {pfx}"
            assert int(rem_sld or 0) == 0, f"Cleanup failed: HomeSlides still has {rem_sld} rows for {pfx}"


@pytest.fixture()
def cleanup_registry(
    effective_base_url: str,
    e2e_config: E2EConfig,
    db: SqlDbClient,
    unique_prefix: str,
) -> Generator[CleanupRegistry, None, None]:
    reg = CleanupRegistry(
        base_url=effective_base_url,
        admin_user=e2e_config.admin_user,
        admin_pass=e2e_config.admin_pass,
        db=db,
    )
    reg.register_prefix(unique_prefix)
    try:
        yield reg
    finally:
        reg.cleanup_all()
