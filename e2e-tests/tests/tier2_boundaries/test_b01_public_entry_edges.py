"""Tier 2 — B1: Default Public Entry `/` Boundary & Edge Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_request
from helpers.browser import assert_all_visible_images_loaded, goto_ok

pytestmark = pytest.mark.tier2


def test_b01_01_home_index_alias_matches_root_200(http_session, effective_base_url):
    r_root = http_request(http_session, "GET", f"{effective_base_url}/", allow_redirects=True)
    r_alias = http_request(http_session, "GET", f"{effective_base_url}/Home/Index", allow_redirects=True)
    assert r_root.status_code == 200
    assert r_alias.status_code == 200


def test_b01_02_root_with_utm_query_noise_renders_200(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/?utm_source=tablet&kiosk=1")
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)


def test_b01_03_unknown_public_route_returns_404_not_500(http_session, effective_base_url):
    resp = http_request(http_session, "GET", f"{effective_base_url}/nonexistent-public-route-xyz", allow_redirects=False)
    assert resp.status_code == 404, f"Expected 404 for unknown route, got {resp.status_code}"


def test_b01_04_root_works_with_cookies_cleared(browser_instance, effective_base_url):
    ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    try:
        ctx.clear_cookies()
        page = ctx.new_page()
        goto_ok(page, f"{effective_base_url}/", expected_status=200)
        assert_all_visible_images_loaded(page, require_at_least_one=True)
    finally:
        ctx.close()


def test_b01_05_head_root_does_not_return_500(http_session, effective_base_url):
    resp = http_request(http_session, "HEAD", f"{effective_base_url}/", allow_redirects=False)
    assert resp.status_code == 200, f"Expected HTTP 200 on HEAD /, got {resp.status_code}"
