"""Tier 2 — B6: Guest Child Page Rendering `/page/{slug}` Edge Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_create_block, http_create_button, http_edit_button, http_request
from helpers.browser import goto_ok

pytestmark = pytest.mark.tier2


def test_b06_01_missing_slug_returns_404(http_session, effective_base_url):
    resp = http_request(http_session, "GET", f"{effective_base_url}/page/does-not-exist-99999")
    assert resp.status_code == 404


def test_b06_02_empty_slug_does_not_return_500(http_session, effective_base_url):
    resp = http_request(http_session, "GET", f"{effective_base_url}/page/")
    assert resp.status_code == 404, f"Expected 404 for empty /page/ slug, got {resp.status_code}"


def test_b06_03_traversal_like_slug_never_leaks_admin(http_session, effective_base_url):
    resp = http_request(http_session, "GET", f"{effective_base_url}/page/..%2FAdmin", allow_redirects=False)
    assert resp.status_code in (400, 404), f"Expected 400/404 for traversal slug, got {resp.status_code}"
    assert "AdminDashboard" not in resp.text and "/Admin/Slides" not in resp.text


@pytest.mark.mutating
def test_b06_04_page_with_inactive_button_returns_404(
    admin_http_session, http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}InactiveBtnPage"
    http_create_button(admin_http_session, effective_base_url, label=label, is_active=True)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    http_edit_button(
        admin_http_session,
        effective_base_url,
        int(row["Id"]),
        {"Label": label, "IsActive": False},
    )
    resp = http_request(http_session, "GET", f"{effective_base_url}/page/{row['Slug']}")
    assert resp.status_code == 404, f"Expected 404 when parent HubButton.IsActive=false, got {resp.status_code}"


@pytest.mark.mutating
def test_b06_05_inactive_page_block_not_rendered_on_guest_page(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}InactiveBlockHost"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    hidden_title = f"{unique_prefix}HiddenBlock"
    visible_title = f"{unique_prefix}VisibleBlock"
    http_create_block(
        admin_http_session,
        effective_base_url,
        int(row["PageId"]),
        block_type="HeadingText",
        title=hidden_title,
        content="Should remain hidden",
        is_active=False,
    )
    http_create_block(
        admin_http_session,
        effective_base_url,
        int(row["PageId"]),
        block_type="HeadingText",
        title=visible_title,
        content="Should appear",
        is_active=True,
    )

    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    main_text = guest_page.locator("main").inner_text()
    assert visible_title in main_text
    assert hidden_title not in main_text
