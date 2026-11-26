"""Tier 1 — F9: Delete Button -> Cascade Delete/Hide Page (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_create_block, http_create_button, http_delete_button, http_request
from helpers.browser import goto_ok

pytestmark = [pytest.mark.tier1, pytest.mark.mutating]


def _seed_disposable_button(admin_http_session, base_url, db, reg, label):
    http_create_button(admin_http_session, base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    reg.register_button(int(row["Id"]))
    return row


def test_f09_01_delete_button_post_redirects_cleanly(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    row = _seed_disposable_button(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}Del1")
    resp = http_delete_button(admin_http_session, effective_base_url, int(row["Id"]), allow_redirects=True)
    assert resp.status_code == 200


def test_f09_02_deleted_button_disappears_from_admin_buttons_list(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}Del2"
    row = _seed_disposable_button(admin_http_session, effective_base_url, db, cleanup_registry, label)
    http_delete_button(admin_http_session, effective_base_url, int(row["Id"]))
    list_resp = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Buttons", allow_redirects=True)
    assert list_resp.status_code == 200
    assert label not in list_resp.text


def test_f09_03_deleted_button_disappears_from_guest_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}Del3"
    row = _seed_disposable_button(admin_http_session, effective_base_url, db, cleanup_registry, label)
    http_delete_button(admin_http_session, effective_base_url, int(row["Id"]))
    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert guest_page.locator(f"a[href='/page/{row['Slug']}']").count() == 0
    assert label not in guest_page.locator("main").inner_text()


def test_f09_04_deleted_button_child_page_returns_404(
    admin_http_session, http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    row = _seed_disposable_button(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}Del4")
    slug = str(row["Slug"])
    assert http_request(http_session, "GET", f"{effective_base_url}/page/{slug}").status_code == 200

    http_delete_button(admin_http_session, effective_base_url, int(row["Id"]))
    after_resp = http_request(http_session, "GET", f"{effective_base_url}/page/{slug}")
    assert after_resp.status_code == 404, f"Expected 404 on deleted page /page/{slug}, got {after_resp.status_code}"


def test_f09_05_delete_button_cascades_page_and_blocks_in_sql(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    row = _seed_disposable_button(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}Del5")
    page_id = int(row["PageId"])
    http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="HeadingText",
        title=f"{unique_prefix}BlockTitle",
        content="Cascade test",
    )
    assert len(db.get_blocks_for_page(page_id)) == 1

    http_delete_button(admin_http_session, effective_base_url, int(row["Id"]))
    assert db.get_button_and_page_by_id(int(row["Id"])) is None
    assert db.get_page_by_slug(str(row["Slug"])) is None
    assert len(db.get_blocks_for_page(page_id)) == 0
