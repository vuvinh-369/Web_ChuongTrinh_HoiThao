"""Tier 2 — B9: Delete Button Cascade Security & Edge Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import (
    http_create_block,
    http_create_button,
    http_delete_button,
    http_request,
    is_auth_rejected_or_redirected,
)

pytestmark = pytest.mark.tier2


def test_b09_01_delete_nonexistent_button_returns_404(admin_http_session, effective_base_url):
    resp = http_delete_button(admin_http_session, effective_base_url, 999999, allow_redirects=False)
    assert resp.status_code == 404


@pytest.mark.mutating
def test_b09_02_double_delete_same_button_returns_404_second_time(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}DoubleDel"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    btn_id = int(row["Id"])
    cleanup_registry.register_button(btn_id)

    first = http_delete_button(admin_http_session, effective_base_url, btn_id, allow_redirects=True)
    assert first.status_code == 200
    second = http_delete_button(admin_http_session, effective_base_url, btn_id, allow_redirects=False)
    assert second.status_code == 404


def test_b09_03_unauthenticated_delete_rejected_and_preserves_seeded_button(
    http_session, effective_base_url, db
):
    buttons = db.get_buttons(active_only=True)
    assert buttons
    target_id = int(buttons[0]["Id"])

    resp = http_request(
        http_session,
        "POST",
        f"{effective_base_url}/Admin/Buttons/Delete/{target_id}",
        data={},
        allow_redirects=False,
    )
    assert is_auth_rejected_or_redirected(resp)
    assert db.get_button_and_page_by_id(target_id) is not None


@pytest.mark.mutating
def test_b09_04_delete_without_csrf_token_returns_400_and_preserves_button(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}NoCsrfDel"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    btn_id = int(row["Id"])
    cleanup_registry.register_button(btn_id)

    resp = http_request(
        admin_http_session,
        "POST",
        f"{effective_base_url}/Admin/Buttons/Delete/{btn_id}",
        data={},
        allow_redirects=False,
    )
    assert resp.status_code == 400, f"Expected 400 Bad Request when CSRF token omitted, got {resp.status_code}"
    assert db.get_button_and_page_by_id(btn_id) is not None


@pytest.mark.mutating
def test_b09_05_delete_button_with_blocks_leaves_sibling_buttons_intact(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    l_del = f"{unique_prefix}SiblingDel"
    l_keep = f"{unique_prefix}SiblingKeep"
    http_create_button(admin_http_session, effective_base_url, label=l_del)
    http_create_button(admin_http_session, effective_base_url, label=l_keep)
    r_del = db.get_button_and_page_by_label(l_del)
    r_keep = db.get_button_and_page_by_label(l_keep)
    assert r_del and r_keep
    cleanup_registry.register_button(int(r_del["Id"]))
    cleanup_registry.register_button(int(r_keep["Id"]))

    http_create_block(
        admin_http_session, effective_base_url, int(r_del["PageId"]), block_type="HeadingText", title="Temp"
    )
    http_create_block(
        admin_http_session, effective_base_url, int(r_keep["PageId"]), block_type="HeadingText", title="KeepMe"
    )

    http_delete_button(admin_http_session, effective_base_url, int(r_del["Id"]))
    assert db.get_button_and_page_by_id(int(r_del["Id"])) is None
    assert db.get_button_and_page_by_id(int(r_keep["Id"])) is not None
    assert len(db.get_blocks_for_page(int(r_keep["PageId"]))) == 1
