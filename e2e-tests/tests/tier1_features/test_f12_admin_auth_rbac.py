"""Tier 1 — F12: Admin Auth & Role Authorization Boundary (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import (
    extract_antiforgery_token,
    http_login_admin,
    http_request,
    is_auth_rejected_or_redirected,
    ui_login_admin,
    ui_logout_admin,
)

pytestmark = pytest.mark.tier1


def test_f12_01_login_page_returns_200_with_antiforgery_token(http_session, effective_base_url):
    resp = http_request(http_session, "GET", f"{effective_base_url}/Account/Login", allow_redirects=True)
    assert resp.status_code == 200
    token = extract_antiforgery_token(resp.text)
    assert len(token) > 10


def test_f12_02_valid_admin_credentials_set_auth_cookie(http_session, effective_base_url, e2e_config):
    http_login_admin(http_session, effective_base_url, e2e_config.admin_user, e2e_config.admin_pass)
    assert len(http_session.cookies) >= 1


def test_f12_03_authenticated_admin_can_access_admin_routes(admin_http_session, effective_base_url):
    for route in ("/Admin", "/Admin/Slides", "/Admin/Buttons"):
        resp = http_request(admin_http_session, "GET", f"{effective_base_url}{route}", allow_redirects=False)
        assert resp.status_code == 200, f"Expected HTTP 200 for {route}, got {resp.status_code}"


def test_f12_04_logout_clears_session_and_revokes_admin_access(
    browser_instance, effective_base_url, e2e_config
):
    ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    page = ctx.new_page()
    try:
        ui_login_admin(page, effective_base_url, e2e_config.admin_user, e2e_config.admin_pass)
        page.goto(f"{effective_base_url}/Admin", wait_until="networkidle")
        assert "/admin" in page.url.lower()

        ui_logout_admin(page)
        page.goto(f"{effective_base_url}/Admin", wait_until="networkidle")
        assert "/account/login" in page.url.lower(), f"Expected /Account/Login after logout, got {page.url}"
    finally:
        ctx.close()


def test_f12_05_valid_return_url_redirects_admin_to_target(
    browser_instance, effective_base_url, e2e_config
):
    ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    page = ctx.new_page()
    try:
        ui_login_admin(
            page,
            effective_base_url,
            e2e_config.admin_user,
            e2e_config.admin_pass,
            return_url="/Admin/Buttons",
        )
        assert "/admin/buttons" in page.url.lower(), f"Expected ReturnUrl redirect to /Admin/Buttons, got {page.url}"
    finally:
        ctx.close()

    # Also verify unauthenticated session cannot reach /Admin without redirect
    import requests  # noqa: PLC0415

    with requests.Session() as anon:
        anon.verify = False
        r = http_request(anon, "GET", f"{effective_base_url}/Admin", allow_redirects=False)
        assert is_auth_rejected_or_redirected(r)
