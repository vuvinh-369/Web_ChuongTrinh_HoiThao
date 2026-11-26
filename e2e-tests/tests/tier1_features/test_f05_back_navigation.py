"""Tier 1 — F5: Circular Back Navigation (`<`) (5 cases)."""

from __future__ import annotations

from urllib.parse import urlparse

import pytest

from helpers.browser import (
    assert_touch_target,
    discover_seeded_slugs,
    find_back_button,
    goto_ok,
)

pytestmark = pytest.mark.tier1


def test_f05_01_hub_renders_bottom_left_back_button_to_home(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    goto_ok(guest_page, f"{effective_base_url}/hub")
    back = find_back_button(guest_page, "/")
    box = assert_touch_target(back, min_w=44, min_h=44, viewport_width=1280, label="hub_back")
    assert box["x"] < 1280 * 0.35 and box["y"] > 800 * 0.45, f"Back button not bottom-left: {box}"


def test_f05_02_hub_back_button_navigates_to_home(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/hub")
    back = find_back_button(guest_page, "/")
    back.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path in ("", "/")


def test_f05_03_child_page_renders_bottom_left_back_button_to_hub(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
    back = find_back_button(guest_page, "/hub")
    box = assert_touch_target(back, min_w=44, min_h=44, viewport_width=1280, label="page_back")
    assert box["x"] < 1280 * 0.35 and box["y"] > 800 * 0.45, f"Back button not bottom-left: {box}"


def test_f05_04_child_page_back_button_navigates_to_hub(guest_page, effective_base_url):
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
    back = find_back_button(guest_page, "/hub")
    back.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path.rstrip("/") == "/hub"


def test_f05_05_back_button_touch_target_on_mobile_and_tablet(guest_page, effective_base_url):
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    for w, h in ((844, 390), (1280, 800)):
        guest_page.set_viewport_size({"width": w, "height": h})
        goto_ok(guest_page, f"{effective_base_url}/hub")
        assert_touch_target(find_back_button(guest_page, "/"), min_w=44, min_h=44, viewport_width=w)
        goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
        assert_touch_target(find_back_button(guest_page, "/hub"), min_w=44, min_h=44, viewport_width=w)
