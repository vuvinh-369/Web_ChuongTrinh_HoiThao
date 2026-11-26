"""Tier 1 — F4: Dynamic Button Navigation Hub `/hub` (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_request, is_login_redirect
from helpers.browser import assert_touch_target, find_hub_buttons, goto_ok

pytestmark = pytest.mark.tier1


def test_f04_01_hub_returns_200_without_login(http_session, effective_base_url):
    resp = http_request(http_session, "GET", f"{effective_base_url}/hub", allow_redirects=False)
    assert not is_login_redirect(resp)
    assert resp.status_code == 200


def test_f04_02_hub_renders_at_least_three_seeded_buttons(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/hub")
    buttons = find_hub_buttons(guest_page)
    assert buttons.count() >= 3, f"Expected >= 3 seeded hub buttons, got {buttons.count()}"


def test_f04_03_hub_buttons_match_sql_display_order(guest_page, effective_base_url, db):
    db_buttons = [b for b in db.get_buttons(active_only=True) if b.get("Slug")]
    assert len(db_buttons) >= 3
    goto_ok(guest_page, f"{effective_base_url}/hub")
    buttons = find_hub_buttons(guest_page)
    rendered_hrefs = [buttons.nth(i).get_attribute("href") for i in range(buttons.count())]
    expected_hrefs = [f"/page/{b['Slug']}" for b in db_buttons]
    assert rendered_hrefs == expected_hrefs, f"Hub order mismatch: rendered={rendered_hrefs} vs db={expected_hrefs}"


def test_f04_04_clicking_each_seeded_button_opens_matching_page(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/hub")
    buttons = find_hub_buttons(guest_page)
    total = buttons.count()
    assert total >= 1
    for i in range(total):
        goto_ok(guest_page, f"{effective_base_url}/hub")
        btn = find_hub_buttons(guest_page).nth(i)
        href = btn.get_attribute("href") or ""
        btn.click()
        guest_page.wait_for_load_state("networkidle", timeout=15000)
        assert href in guest_page.url, f"Expected navigation to {href}, got {guest_page.url}"
        assert len(guest_page.locator("main").inner_text().strip()) > 0


def test_f04_05_hub_buttons_meet_touch_target_dimensions(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    goto_ok(guest_page, f"{effective_base_url}/hub")
    buttons = find_hub_buttons(guest_page)
    for i in range(buttons.count()):
        assert_touch_target(buttons.nth(i), min_w=120, min_h=44, viewport_width=1280, label=f"button_{i}")
