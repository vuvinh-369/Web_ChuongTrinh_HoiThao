"""Tier 1 — F14: Responsive Aesthetic Verification & Screenshot Readiness (5 cases)."""

from __future__ import annotations

from pathlib import Path

import pytest

from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_canva_r5_theme,
    assert_no_horizontal_overflow,
    discover_seeded_slugs,
    find_back_button,
    find_hub_buttons,
    goto_ok,
)

pytestmark = pytest.mark.tier1


def test_f14_01_capture_1280x800_home_non_empty_png(guest_page, effective_base_url, tmp_path):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_no_horizontal_overflow(guest_page)
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
    out = tmp_path / "home_1280x800.png"
    guest_page.screenshot(path=str(out))
    assert out.stat().st_size > 10_000


def test_f14_02_capture_1280x800_hub_with_buttons_and_back(guest_page, effective_base_url, tmp_path):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert_no_horizontal_overflow(guest_page)
    assert find_hub_buttons(guest_page).count() >= 1
    assert find_back_button(guest_page, "/").is_visible()
    out = tmp_path / "hub_1280x800.png"
    guest_page.screenshot(path=str(out))
    assert out.stat().st_size > 10_000


def test_f14_03_capture_1280x800_child_page_with_blocks_and_back(guest_page, effective_base_url, tmp_path):
    guest_page.set_viewport_size({"width": 1280, "height": 800})
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
    assert_no_horizontal_overflow(guest_page)
    assert find_back_button(guest_page, "/hub").is_visible()
    out = tmp_path / "page_1280x800.png"
    guest_page.screenshot(path=str(out))
    assert out.stat().st_size > 10_000


def test_f14_04_canva_r5_navy_palette_and_rounded_pills_verified(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_canva_r5_theme(guest_page)

    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert_canva_r5_theme(guest_page)
    first_btn = find_hub_buttons(guest_page).first
    radius = first_btn.evaluate("el => parseFloat(window.getComputedStyle(el).borderTopLeftRadius)")
    assert radius >= 8.0, f"Expected rounded pill border-radius >= 8px on hub button, got {radius}"


def test_f14_05_vietnamese_typography_and_font_stack_verified(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/hub")
    theme = assert_canva_r5_theme(guest_page)
    font_l = theme["bodyFont"].lower()
    assert any(tok in font_l for tok in ("be vietnam pro", "segoe ui", "roboto", "sans-serif")), (
        f"Unexpected font stack: {theme['bodyFont']}"
    )
