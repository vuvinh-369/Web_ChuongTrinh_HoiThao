"""Tier 2 — B4: Navigation Hub `/hub` Edge & Boundary Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_create_button, http_request
from helpers.browser import assert_no_horizontal_overflow, goto_ok

pytestmark = pytest.mark.tier2


@pytest.mark.mutating
def test_b04_01_inactive_hub_button_hidden_from_guest_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}HiddenBtn"
    http_create_button(admin_http_session, effective_base_url, label=label, is_active=False)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert label not in guest_page.locator("main").inner_text()
    assert guest_page.locator(f"a[href='/page/{row['Slug']}']").count() == 0


@pytest.mark.mutating
def test_b04_02_button_with_inactive_dynamic_page_handled_cleanly(
    admin_http_session, http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}DeactivatedPage"
    http_create_button(admin_http_session, effective_base_url, label=label, is_active=True)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    db.execute("UPDATE dbo.DynamicPages SET IsActive = 0 WHERE Id = ?", (int(row["PageId"]),))
    page_resp = http_request(http_session, "GET", f"{effective_base_url}/page/{row['Slug']}")
    assert page_resp.status_code == 404, f"Expected 404 when DynamicPage.IsActive=0, got {page_resp.status_code}"

    hub_resp = http_request(http_session, "GET", f"{effective_base_url}/hub")
    assert hub_resp.status_code == 200


@pytest.mark.mutating
def test_b04_03_hub_long_label_does_not_clip_text(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}Hội nghị Tổng kết Chương trình VKIT Mở rộng"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert_no_horizontal_overflow(guest_page)
    link = guest_page.locator(f"a[href='/page/{row['Slug']}']:visible").first
    assert label in link.inner_text()


def test_b04_04_post_to_hub_rejected_without_500(http_session, effective_base_url):
    resp = http_request(http_session, "POST", f"{effective_base_url}/hub", data={"x": "1"}, allow_redirects=False)
    assert resp.status_code in (400, 404, 405), f"Unexpected status {resp.status_code} for POST /hub"


@pytest.mark.mutating
def test_b04_05_empty_subtitle_and_badge_render_without_null_literal(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}CleanEmptyMeta"
    http_create_button(admin_http_session, effective_base_url, label=label, subtitle="", badge_text="")
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/hub")
    btn_text = guest_page.locator(f"a[href='/page/{row['Slug']}']:visible").first.inner_text().strip()
    assert "null" not in btn_text.lower() and "undefined" not in btn_text.lower()
