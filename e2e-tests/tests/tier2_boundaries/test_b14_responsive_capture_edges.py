"""Tier 2 — B14: Responsive Viewport & Screenshot Capture Edge Cases (5 cases)."""

from __future__ import annotations

import pytest

from capture_screenshots import capture_showcase_screenshots
from helpers.assets import create_png
from helpers.auth import http_create_block, http_create_button
from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_no_horizontal_overflow,
    assert_no_runtime_errors,
    boxes_overlap,
    discover_seeded_slugs,
    find_back_button,
    find_hub_buttons,
    goto_ok,
)
from helpers.config import LANDSCAPE_VIEWPORTS

pytestmark = pytest.mark.tier2


def test_b14_01_all_four_viewports_zero_runtime_errors_across_public_routes(
    guest_page, effective_base_url
):
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    routes = ["/", "/hub", slugs[0][0]]
    diag = guest_page._e2e_diag  # type: ignore[attr-defined]
    for _name, w, h in LANDSCAPE_VIEWPORTS:
        guest_page.set_viewport_size({"width": w, "height": h})
        for r in routes:
            diag.clear()
            goto_ok(guest_page, f"{effective_base_url}{r}")
            assert_no_horizontal_overflow(guest_page)
            assert_no_runtime_errors(diag, check_4xx=True)


@pytest.mark.mutating
def test_b14_02_dynamic_uploaded_block_image_loads_with_nonzero_width(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    label = f"{unique_prefix}ImgLoadCheck"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    png = create_png(tmp_path, f"{unique_prefix}check.png")
    http_create_block(
        admin_http_session,
        effective_base_url,
        int(row["PageId"]),
        block_type="Image",
        title="LoadedImg",
        upload_file=png,
    )
    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)


def test_b14_03_back_button_no_overlap_over_last_hub_button_844x390(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 844, "height": 390})
    goto_ok(guest_page, f"{effective_base_url}/hub")
    back_box = find_back_button(guest_page, "/").bounding_box()
    btns = find_hub_buttons(guest_page)
    assert back_box is not None and btns.count() >= 1
    last_box = btns.nth(btns.count() - 1).bounding_box()
    assert last_box is not None
    assert not boxes_overlap(back_box, last_box)


def test_b14_04_missing_page_404_has_zero_uncaught_js_exceptions(guest_page, effective_base_url):
    guest_page._e2e_diag.allow_error_responses = True  # type: ignore[attr-defined]
    goto_ok(guest_page, f"{effective_base_url}/page/e2e-definitely-missing-404", expected_status=404)
    assert len(guest_page._e2e_diag.page_errors) == 0  # type: ignore[attr-defined]
    assert len(guest_page._e2e_diag.server_5xx) == 0  # type: ignore[attr-defined]


def test_b14_05_screenshot_runner_rejects_unreachable_server_loudly(tmp_path):
    with pytest.raises(ConnectionError):
        capture_showcase_screenshots("http://127.0.0.1:59999", tmp_path)
