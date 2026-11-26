"""Tier 1 — F8: Edit & Reorder Buttons (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_create_button, http_edit_button, http_request
from helpers.browser import find_hub_buttons, goto_ok

pytestmark = [pytest.mark.tier1, pytest.mark.mutating]


def _create_temp_button(admin_http_session, base_url, db, reg, label, order=50):
    http_create_button(admin_http_session, base_url, label=label, display_order=order)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    reg.register_button(int(row["Id"]))
    return row


def test_f08_01_edit_button_form_loads_existing_values(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}EditLoad"
    row = _create_temp_button(admin_http_session, effective_base_url, db, cleanup_registry, label)
    resp = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Buttons/Edit/{row['Id']}", allow_redirects=True)
    assert resp.status_code == 200
    assert label in resp.text


def test_f08_02_update_label_and_subtitle_persists_and_updates_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    row = _create_temp_button(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}Before")
    new_label = f"{unique_prefix}After"
    new_sub = f"{unique_prefix}UpdatedSub"
    resp = http_edit_button(
        admin_http_session,
        effective_base_url,
        int(row["Id"]),
        {"Label": new_label, "Subtitle": new_sub, "IsActive": True},
    )
    assert resp.status_code == 200
    updated = db.get_button_and_page_by_id(int(row["Id"]))
    assert updated is not None and updated["Label"] == new_label and updated["Subtitle"] == new_sub

    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert new_label in guest_page.locator("main").inner_text()


def test_f08_03_update_style_variant_changes_rendered_style(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}ThemeSwap"
    row = _create_temp_button(admin_http_session, effective_base_url, db, cleanup_registry, label)
    goto_ok(guest_page, f"{effective_base_url}/hub")
    el = guest_page.locator(f"a[href='/page/{row['Slug']}']:visible").first
    before_bg = el.evaluate("e => window.getComputedStyle(e).backgroundImage + '|' + e.className")

    http_edit_button(
        admin_http_session,
        effective_base_url,
        int(row["Id"]),
        {"Label": label, "StyleVariant": "green", "IsActive": True},
    )
    updated = db.get_button_and_page_by_id(int(row["Id"]))
    assert updated is not None and updated["StyleVariant"] == "green"

    goto_ok(guest_page, f"{effective_base_url}/hub")
    el_after = guest_page.locator(f"a[href='/page/{row['Slug']}']:visible").first
    after_bg = el_after.evaluate("e => window.getComputedStyle(e).backgroundImage + '|' + e.className")
    assert before_bg != after_bg, "Expected StyleVariant update from cyan-blue to green to alter class or background"


def test_f08_04_update_display_order_reorders_buttons_on_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    r1 = _create_temp_button(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}First", order=80)
    r2 = _create_temp_button(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}Second", order=90)

    http_edit_button(
        admin_http_session,
        effective_base_url,
        int(r2["Id"]),
        {"Label": r2["Label"], "DisplayOrder": 70, "IsActive": True},
    )
    goto_ok(guest_page, f"{effective_base_url}/hub")
    buttons = find_hub_buttons(guest_page)
    hrefs = [buttons.nth(i).get_attribute("href") for i in range(buttons.count())]
    assert hrefs.index(f"/page/{r2['Slug']}") < hrefs.index(f"/page/{r1['Slug']}")


def test_f08_05_update_badge_text_displays_on_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}Badged"
    row = _create_temp_button(admin_http_session, effective_base_url, db, cleanup_registry, label)
    http_edit_button(
        admin_http_session,
        effective_base_url,
        int(row["Id"]),
        {"Label": label, "BadgeText": "NEW", "IsActive": True},
    )
    updated = db.get_button_and_page_by_id(int(row["Id"]))
    assert updated is not None and updated["BadgeText"] == "NEW"
    goto_ok(guest_page, f"{effective_base_url}/hub")
    btn_text = guest_page.locator(f"a[href='/page/{row['Slug']}']:visible").first.inner_text()
    assert "NEW" in btn_text
