"""Tier 2 — B8: Edit & Reorder Buttons Boundary Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import extract_antiforgery_token, http_create_button, http_edit_button, http_request
from helpers.db import is_truthy_db_bool

pytestmark = pytest.mark.tier2


def test_b08_01_get_edit_nonexistent_button_returns_404(admin_http_session, effective_base_url):
    resp = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Buttons/Edit/999999", allow_redirects=False)
    assert resp.status_code == 404


def test_b08_02_post_edit_nonexistent_button_returns_404(admin_http_session, effective_base_url):
    list_resp = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Buttons", allow_redirects=True)
    token = extract_antiforgery_token(list_resp.text)
    resp = http_request(
        admin_http_session,
        "POST",
        f"{effective_base_url}/Admin/Buttons/Edit/999999",
        data={"__RequestVerificationToken": token, "Id": "999999", "Label": "Ghost", "DisplayOrder": "1"},
        allow_redirects=False,
    )
    assert resp.status_code == 404


@pytest.mark.mutating
def test_b08_03_clearing_label_on_edit_fails_validation_preserving_original(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    orig = f"{unique_prefix}KeepLabel"
    http_create_button(admin_http_session, effective_base_url, label=orig)
    row = db.get_button_and_page_by_label(orig)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    resp = http_edit_button(
        admin_http_session,
        effective_base_url,
        int(row["Id"]),
        {"Label": "", "IsActive": True},
    )
    assert resp.status_code in (200, 400)
    still = db.get_button_and_page_by_id(int(row["Id"]))
    assert still is not None and still["Label"] == orig


@pytest.mark.mutating
def test_b08_04_extreme_display_order_handled_without_500(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}ExtremeOrder"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    for order in (-5, 9999):
        resp = http_edit_button(
            admin_http_session,
            effective_base_url,
            int(row["Id"]),
            {"Label": label, "DisplayOrder": order, "IsActive": True},
        )
        assert resp.status_code < 500


@pytest.mark.mutating
def test_b08_05_toggle_inactive_hides_and_reenable_restores_without_deleting_row(
    admin_http_session, http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}ToggleActive"
    http_create_button(admin_http_session, effective_base_url, label=label, is_active=True)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    btn_id = int(row["Id"])
    slug = str(row["Slug"])
    cleanup_registry.register_button(btn_id)

    http_edit_button(admin_http_session, effective_base_url, btn_id, {"Label": label, "IsActive": False})
    after_off = db.get_button_and_page_by_id(btn_id)
    assert after_off is not None and not is_truthy_db_bool(after_off["IsActive"])
    assert label not in http_request(http_session, "GET", f"{effective_base_url}/hub").text
    assert http_request(http_session, "GET", f"{effective_base_url}/page/{slug}").status_code == 404

    http_edit_button(admin_http_session, effective_base_url, btn_id, {"Label": label, "IsActive": True})
    assert label in http_request(http_session, "GET", f"{effective_base_url}/hub").text
    assert http_request(http_session, "GET", f"{effective_base_url}/page/{slug}").status_code == 200
