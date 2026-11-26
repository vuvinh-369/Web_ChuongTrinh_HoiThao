"""Tier 2 — B11: Home Slideshow Image CRUD Boundary Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.assets import create_text_file, create_xss_svg, create_zero_byte_png
from helpers.auth import (
    extract_antiforgery_token,
    http_create_slide,
    http_delete_slide,
    http_request,
    is_auth_rejected_or_redirected,
)

pytestmark = pytest.mark.tier2


@pytest.mark.mutating
def test_b11_01_create_slide_without_file_or_image_path_rejected(
    admin_http_session, effective_base_url, unique_prefix, db
):
    before = db.count_rows("HomeSlides")
    resp = http_create_slide(
        admin_http_session,
        effective_base_url,
        title=f"{unique_prefix}NoImageSlide",
        image_path="",
        upload_file=None,
    )
    assert resp.status_code in (200, 400)
    assert db.count_rows("HomeSlides") == before, "Slide without image file or ImagePath must not persist"


@pytest.mark.mutating
def test_b11_02_slide_upload_invalid_extension_rejected(
    admin_http_session, effective_base_url, unique_prefix, db, tmp_path
):
    before = db.count_rows("HomeSlides")
    txt_file = create_text_file(tmp_path, f"{unique_prefix}bad.txt")
    svg_file = create_xss_svg(tmp_path, f"{unique_prefix}bad.svg")

    r1 = http_create_slide(
        admin_http_session,
        effective_base_url,
        title=f"{unique_prefix}TxtSlide",
        upload_file=txt_file,
        content_type="text/plain",
    )
    r2 = http_create_slide(
        admin_http_session,
        effective_base_url,
        title=f"{unique_prefix}SvgSlide",
        upload_file=svg_file,
        content_type="image/svg+xml",
    )
    assert r1.status_code < 500 and r2.status_code < 500
    assert db.count_rows("HomeSlides") == before


@pytest.mark.mutating
def test_b11_03_slide_upload_zero_byte_png_rejected(
    admin_http_session, effective_base_url, unique_prefix, db, tmp_path
):
    before = db.count_rows("HomeSlides")
    empty_png = create_zero_byte_png(tmp_path, f"{unique_prefix}empty.png")
    resp = http_create_slide(
        admin_http_session,
        effective_base_url,
        title=f"{unique_prefix}ZeroByteSlide",
        upload_file=empty_png,
    )
    assert resp.status_code < 500
    assert db.count_rows("HomeSlides") == before


def test_b11_04_edit_and_delete_nonexistent_slide_return_404(admin_http_session, effective_base_url):
    get_edit = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Slides/Edit/999999", allow_redirects=False)
    assert get_edit.status_code == 404

    del_resp = http_delete_slide(admin_http_session, effective_base_url, 999999, allow_redirects=False)
    assert del_resp.status_code == 404


def test_b11_05_unauthenticated_slide_create_rejected_without_db_mutation(
    http_session, effective_base_url, unique_prefix, db
):
    before = db.count_rows("HomeSlides")
    resp = http_request(
        http_session,
        "POST",
        f"{effective_base_url}/Admin/Slides/Create",
        data={"Title": f"{unique_prefix}IntruderSlide", "ImagePath": "/images/seed/slide1.png"},
        allow_redirects=False,
    )
    assert is_auth_rejected_or_redirected(resp)
    assert db.count_rows("HomeSlides") == before
