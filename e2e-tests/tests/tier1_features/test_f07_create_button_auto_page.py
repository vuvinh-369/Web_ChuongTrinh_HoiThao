"""Tier 1 — F7: Create Button + Auto-Create Linked Child Page (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_create_button, http_request
from helpers.browser import assert_no_runtime_errors, goto_ok

pytestmark = [pytest.mark.tier1, pytest.mark.mutating]


def test_f07_01_admin_buttons_create_form_returns_200(admin_http_session, effective_base_url):
    resp = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Buttons/Create", allow_redirects=True)
    assert resp.status_code == 200
    assert "__RequestVerificationToken" in resp.text


def test_f07_02_create_button_redirects_cleanly_to_page_or_buttons(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}AutoRedirect"
    resp = http_create_button(admin_http_session, effective_base_url, label=label)
    assert resp.status_code == 200
    row = db.get_button_and_page_by_label(label)
    assert row is not None, f"Button '{label}' was not persisted"
    cleanup_registry.register_button(int(row["Id"]))
    assert ("/admin/pages/edit/" in resp.url.lower()) or ("/admin/buttons" in resp.url.lower()), (
        f"Unexpected redirect target after button creation: {resp.url}"
    )


def test_f07_03_create_button_creates_one_to_one_sql_button_and_page(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}Chương trình Mới"
    resp = http_create_button(admin_http_session, effective_base_url, label=label, style_variant="blue-purple")
    assert resp.status_code == 200
    row = db.get_button_and_page_by_label(label)
    assert row is not None, "Expected HubButton row in SQL Server"
    cleanup_registry.register_button(int(row["Id"]))
    assert row["PageId"] is not None, "Expected atomic 1-to-1 DynamicPage row"
    assert row["Slug"] and len(str(row["Slug"])) > 0, "Expected non-empty unique Slug"


def test_f07_04_created_button_appears_immediately_on_guest_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}GuestHubVisible"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/hub")
    link = guest_page.locator(f"a[href='/page/{row['Slug']}']:visible")
    assert link.count() == 1, f"Expected button link /page/{row['Slug']} on /hub"
    assert label in link.first.inner_text()


def test_f07_05_clicking_created_button_opens_auto_created_page(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}ClickOpenPage"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/hub")
    guest_page.locator(f"a[href='/page/{row['Slug']}']:visible").first.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert f"/page/{row['Slug']}" in guest_page.url
    assert_no_runtime_errors(guest_page._e2e_diag)  # type: ignore[attr-defined]
