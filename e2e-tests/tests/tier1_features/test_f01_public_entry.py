"""Tier 1 — F1: Default Public Entry `/` (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_request, is_login_redirect
from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_canva_r5_theme,
    assert_no_runtime_errors,
    goto_ok,
)

pytestmark = pytest.mark.tier1


def test_f01_01_root_returns_200_without_login(http_session, effective_base_url):
    resp = http_request(http_session, "GET", f"{effective_base_url}/", allow_redirects=False)
    assert not is_login_redirect(resp), f"Guest GET / redirected to login: {resp.headers.get('Location')}"
    assert resp.status_code == 200, f"Expected HTTP 200 on /, got {resp.status_code}"
    assert "/account/login" not in resp.url.lower()


def test_f01_02_root_renders_showcase_shell_not_template(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    body_text = guest_page.locator("body").inner_text()
    assert "Learn about building Web apps with ASP.NET Core" not in body_text
    assert_canva_r5_theme(guest_page)


def test_f01_03_root_displays_active_slide_image(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    loaded = assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
    assert loaded >= 1


def test_f01_04_root_zero_console_or_4xx_errors(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    diag = guest_page._e2e_diag  # type: ignore[attr-defined]
    assert_no_runtime_errors(diag, check_4xx=True)


def test_f01_05_root_has_discreet_admin_login_entry(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    admin_link = guest_page.locator("a[href*='/Account/Login' i]:visible, a[href='/Admin' i]:visible")
    assert admin_link.count() >= 1, "Expected discreet Admin/Login entry link on /"
    box = admin_link.first.bounding_box()
    assert box is not None and box["width"] > 0 and box["height"] > 0
