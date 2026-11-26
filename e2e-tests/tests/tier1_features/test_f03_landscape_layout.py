"""Tier 1 — F3: Landscape-First Multi-Device Layout (5 cases)."""

from __future__ import annotations

import pytest

from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_canva_r5_theme,
    assert_no_horizontal_overflow,
    assert_touch_target,
    discover_seeded_slugs,
    find_hub_buttons,
    goto_ok,
)

pytestmark = pytest.mark.tier1


def test_f03_01_home_no_horizontal_overflow_1280x800(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_no_horizontal_overflow(guest_page)
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)


def test_f03_02_hub_no_overflow_and_touch_targets_1280x800(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert_no_horizontal_overflow(guest_page)
    buttons = find_hub_buttons(guest_page)
    assert buttons.count() >= 1
    for i in range(buttons.count()):
        assert_touch_target(buttons.nth(i), min_w=120, min_h=44, viewport_width=1280, label=f"hub_btn_{i}")


def test_f03_03_child_page_no_overflow_1280x800(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs, "Expected seeded child page slug from /hub"
    goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
    assert_no_horizontal_overflow(guest_page)


def test_f03_04_mobile_landscape_844x390_no_overflow(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 844, "height": 390})
    for path in ("/", "/hub"):
        goto_ok(guest_page, f"{effective_base_url}{path}")
        assert_no_horizontal_overflow(guest_page)


def test_f03_05_pc_1440x900_and_tablet_1024x768_preserve_r5_theme(guest_page, effective_base_url):
    for w, h in ((1440, 900), (1024, 768)):
        guest_page.set_viewport_size({"width": w, "height": h})
        goto_ok(guest_page, f"{effective_base_url}/hub")
        assert_no_horizontal_overflow(guest_page)
        assert_canva_r5_theme(guest_page)
