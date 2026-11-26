"""Tier 2 — B12: Admin Auth & Role Authorization Security Boundaries (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import (
    extract_antiforgery_token,
    http_request,
    is_auth_rejected_or_redirected,
    prepare_form_payload,
)

pytestmark = pytest.mark.tier2


def test_b12_01_unauthenticated_admin_gets_redirect_without_admin_html(http_session, effective_base_url):
    for route in ("/Admin", "/Admin/Slides", "/Admin/Buttons", "/Admin/Pages/Edit/1"):
        resp = http_request(http_session, "GET", f"{effective_base_url}{route}", allow_redirects=False)
        assert is_auth_rejected_or_redirected(resp), f"Route {route} exposed without auth: status={resp.status_code}"
        assert "AdminDashboard" not in resp.text and "Quản lý Slide" not in resp.text


def test_b12_02_unauthenticated_admin_posts_rejected_without_db_mutation(http_session, effective_base_url, db):
    before_slides = db.count_rows("HomeSlides")
    before_buttons = db.count_rows("HubButtons")
    before_blocks = db.count_rows("PageBlocks")

    endpoints = (
        f"{effective_base_url}/Admin/Slides/Create",
        f"{effective_base_url}/Admin/Buttons/Create",
        f"{effective_base_url}/Admin/Buttons/Delete/1",
        f"{effective_base_url}/Admin/Pages/1/Blocks/Create",
    )
    for url in endpoints:
        resp = http_request(http_session, "POST", url, data={"Label": "Intruder", "Title": "Intruder"}, allow_redirects=False)
        assert is_auth_rejected_or_redirected(resp), f"POST {url} not blocked: {resp.status_code}"

    assert db.count_rows("HomeSlides") == before_slides
    assert db.count_rows("HubButtons") == before_buttons
    assert db.count_rows("PageBlocks") == before_blocks


def test_b12_03_wrong_password_fails_login_and_sets_no_auth_cookie(
    http_session, effective_base_url, e2e_config
):
    login_url = f"{effective_base_url}/Account/Login"
    get_resp = http_request(http_session, "GET", login_url, allow_redirects=True)
    _, payload = prepare_form_payload(
        get_resp.text,
        {"Username": e2e_config.admin_user, "Password": "WrongPassword!999"},
        action_hint="login",
    )
    post_resp = http_request(http_session, "POST", login_url, data=payload, allow_redirects=False)
    assert not (post_resp.status_code in (302, 303) and "/admin" in post_resp.headers.get("Location", "").lower())

    check_admin = http_request(http_session, "GET", f"{effective_base_url}/Admin", allow_redirects=False)
    assert is_auth_rejected_or_redirected(check_admin)


def test_b12_04_open_redirect_return_url_rejected_or_ignored(
    http_session, effective_base_url, e2e_config
):
    login_url = f"{effective_base_url}/Account/Login?ReturnUrl=https%3A%2F%2Fevil.example.com"
    get_resp = http_request(http_session, "GET", login_url, allow_redirects=True)
    _, payload = prepare_form_payload(
        get_resp.text,
        {"Username": e2e_config.admin_user, "Password": e2e_config.admin_pass, "ReturnUrl": "https://evil.example.com"},
        action_hint="login",
    )
    post_resp = http_request(http_session, "POST", login_url, data=payload, allow_redirects=False)
    loc = post_resp.headers.get("Location", "").lower()
    assert "evil.example.com" not in loc, f"Open redirect allowed! Location={loc}"


@pytest.mark.mutating
def test_b12_05_authenticated_admin_post_without_antiforgery_returns_400(
    admin_http_session, effective_base_url, unique_prefix, db
):
    before = db.count_rows("HubButtons")
    resp = http_request(
        admin_http_session,
        "POST",
        f"{effective_base_url}/Admin/Buttons/Create",
        data={"Label": f"{unique_prefix}NoToken"},
        allow_redirects=False,
    )
    assert resp.status_code == 400, f"Expected 400 on missing anti-forgery token, got {resp.status_code}"
    assert db.count_rows("HubButtons") == before
