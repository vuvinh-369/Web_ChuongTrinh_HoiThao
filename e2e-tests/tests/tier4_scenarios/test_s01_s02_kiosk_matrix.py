"""Tier 4 — Scenarios 1 & 2: Guest Kiosk Walkthrough & Responsive Matrix (8 items across 4 viewports)."""

from __future__ import annotations

from urllib.parse import urlparse

import pytest

from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_canva_r5_theme,
    assert_no_horizontal_overflow,
    assert_no_runtime_errors,
    assert_touch_target,
    boxes_overlap,
    click_active_slide_to_hub,
    discover_seeded_slugs,
    find_back_button,
    find_hub_buttons,
    goto_ok,
)
from helpers.config import LANDSCAPE_VIEWPORTS

pytestmark = pytest.mark.tier4


@pytest.mark.parametrize("vp_name,width,height", LANDSCAPE_VIEWPORTS, ids=[v[0] for v in LANDSCAPE_VIEWPORTS])
def test_s01_guest_kiosk_walkthrough(guest_page, effective_base_url, vp_name, width, height):
    guest_page.set_viewport_size({"width": width, "height": height})
    diag = guest_page._e2e_diag  # type: ignore[attr-defined]

    goto_ok(guest_page, f"{effective_base_url}/")
    assert_no_horizontal_overflow(guest_page)
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)

    click_active_slide_to_hub(guest_page)
    assert_no_horizontal_overflow(guest_page)

    buttons = find_hub_buttons(guest_page)
    total = buttons.count()
    assert total >= 3, f"[{vp_name}] Expected >= 3 active hub buttons"
    hrefs = [buttons.nth(i).get_attribute("href") for i in range(total)]

    for href in hrefs:
        assert href and href.startswith("/page/")
        guest_page.locator(f"a[href='{href}']:visible").first.click()
        guest_page.wait_for_load_state("networkidle", timeout=15000)
        assert href in guest_page.url
        assert_no_horizontal_overflow(guest_page)
        assert_all_visible_images_loaded(guest_page, require_at_least_one=False)

        back_to_hub = find_back_button(guest_page, "/hub")
        back_to_hub.click()
        guest_page.wait_for_load_state("networkidle", timeout=15000)
        assert urlparse(guest_page.url).path.rstrip("/") == "/hub"

    back_to_home = find_back_button(guest_page, "/")
    back_to_home.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path in ("", "/")
    assert_no_runtime_errors(diag, check_4xx=True)


@pytest.mark.parametrize("vp_name,width,height", LANDSCAPE_VIEWPORTS, ids=[v[0] for v in LANDSCAPE_VIEWPORTS])
def test_s02_responsive_landscape_matrix(guest_page, effective_base_url, vp_name, width, height):
    guest_page.set_viewport_size({"width": width, "height": height})

    # Home /
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_no_horizontal_overflow(guest_page)
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
    assert_canva_r5_theme(guest_page)

    # Hub /hub
    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert_no_horizontal_overflow(guest_page)
    assert_canva_r5_theme(guest_page)

    back_hub_box = assert_touch_target(
        find_back_button(guest_page, "/"),
        min_w=44,
        min_h=44,
        viewport_width=width,
        label=f"{vp_name}_hub_back",
    )
    btns = find_hub_buttons(guest_page)
    assert btns.count() >= 1
    for i in range(btns.count()):
        b_box = assert_touch_target(
            btns.nth(i),
            min_w=120,
            min_h=44,
            viewport_width=width,
            label=f"{vp_name}_btn_{i}",
        )
        assert not boxes_overlap(back_hub_box, b_box), (
            f"[{vp_name}] Back button {back_hub_box} overlaps hub button {i} {b_box}"
        )

    # First seeded child page /page/{slug}
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
    assert_no_horizontal_overflow(guest_page)
    assert_all_visible_images_loaded(guest_page, require_at_least_one=False)
    assert_touch_target(
        find_back_button(guest_page, "/hub"),
        min_w=44,
        min_h=44,
        viewport_width=width,
        label=f"{vp_name}_page_back",
    )
