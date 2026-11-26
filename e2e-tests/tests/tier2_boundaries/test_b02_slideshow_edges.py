"""Tier 2 — B2: Slideshow / Gallery Edge & Boundary Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.assets import create_png
from helpers.auth import http_create_slide, http_request
from helpers.browser import (
    assert_no_horizontal_overflow,
    click_active_slide_to_hub,
    find_slide_controls,
    goto_ok,
)

pytestmark = pytest.mark.tier2


@pytest.mark.mutating
def test_b02_01_inactive_slide_excluded_from_public_root(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    title = f"{unique_prefix}InactiveSlide"
    img = create_png(tmp_path, f"{unique_prefix}inactive.png")
    resp = http_create_slide(
        admin_http_session, effective_base_url, title=title, upload_file=img, is_active=False
    )
    assert resp.status_code == 200
    row = db.get_slide_by_title(title)
    assert row is not None
    cleanup_registry.register_slide(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/")
    assert title not in guest_page.content(), "Inactive slide should NOT be rendered on public /"


@pytest.mark.mutating
def test_b02_02_slide_with_missing_image_still_allows_navigation_to_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    guest_page._e2e_diag.allow_error_responses = True  # type: ignore[attr-defined]
    title = f"{unique_prefix}MissingImgSlide"
    http_create_slide(
        admin_http_session,
        effective_base_url,
        title=title,
        image_path="/uploads/slides/nonexistent-e2e-file.png",
        display_order=1,
        is_active=True,
    )
    row = db.get_slide_by_title(title)
    assert row is not None
    cleanup_registry.register_slide(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/")
    click_active_slide_to_hub(guest_page)


def test_b02_03_rapid_double_click_next_prev_controls_no_js_error(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    controls = find_slide_controls(guest_page)
    if controls["next"].count() >= 1:
        controls["next"].first.dblclick()
        guest_page.wait_for_timeout(150)
    if controls["prev"].count() >= 1:
        controls["prev"].first.dblclick()
        guest_page.wait_for_timeout(150)
    assert len(guest_page._e2e_diag.page_errors) == 0  # type: ignore[attr-defined]


@pytest.mark.mutating
def test_b02_04_very_long_slide_title_wraps_without_overflow(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    long_title = f"{unique_prefix}" + ("Trình chiếu sự kiện VKIT năm học mới " * 4)[:155]
    img = create_png(tmp_path, f"{unique_prefix}longtitle.png")
    http_create_slide(
        admin_http_session, effective_base_url, title=long_title, upload_file=img, display_order=1
    )
    row = db.get_slide_by_title(long_title)
    assert row is not None
    cleanup_registry.register_slide(int(row["Id"]))

    guest_page.set_viewport_size({"width": 844, "height": 390})
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_no_horizontal_overflow(guest_page)


@pytest.mark.mutating
def test_b02_05_slide_display_order_tie_breaking_deterministic(
    admin_http_session, http_session, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    t1 = f"{unique_prefix}TieA"
    t2 = f"{unique_prefix}TieB"
    http_create_slide(admin_http_session, effective_base_url, title=t1, upload_file=create_png(tmp_path, "tie1.png"), display_order=500)
    http_create_slide(admin_http_session, effective_base_url, title=t2, upload_file=create_png(tmp_path, "tie2.png"), display_order=500)
    r1 = db.get_slide_by_title(t1)
    r2 = db.get_slide_by_title(t2)
    assert r1 and r2
    cleanup_registry.register_slide(int(r1["Id"]))
    cleanup_registry.register_slide(int(r2["Id"]))

    html1 = http_request(http_session, "GET", f"{effective_base_url}/", allow_redirects=True).text
    html2 = http_request(http_session, "GET", f"{effective_base_url}/", allow_redirects=True).text
    assert html1.find(t1) < html1.find(t2)
    assert html2.find(t1) < html2.find(t2)
