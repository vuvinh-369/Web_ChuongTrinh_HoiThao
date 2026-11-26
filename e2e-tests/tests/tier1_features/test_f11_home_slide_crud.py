"""Tier 1 — F11: Home Slideshow Image CRUD (5 cases)."""

from __future__ import annotations

import pytest

from helpers.assets import create_png
from helpers.auth import http_create_slide, http_delete_slide, http_edit_slide, http_request
from helpers.browser import assert_all_visible_images_loaded, goto_ok

pytestmark = [pytest.mark.tier1, pytest.mark.mutating]


def test_f11_01_admin_slides_lists_seeded_slides(admin_http_session, effective_base_url, db):
    slides = db.get_slides()
    assert len(slides) >= 2
    resp = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Slides", allow_redirects=True)
    assert resp.status_code == 200
    assert str(slides[0]["Title"]) in resp.text


def test_f11_02_create_slide_via_png_upload_saved_and_visible(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    title = f"{unique_prefix}UploadSlide"
    png_path = create_png(tmp_path, f"{unique_prefix}slide.png")
    resp = http_create_slide(
        admin_http_session,
        effective_base_url,
        title=title,
        subtitle="Uploaded via E2E",
        upload_file=png_path,
        display_order=1,
    )
    assert resp.status_code == 200
    row = db.get_slide_by_title(title)
    assert row is not None, f"Uploaded slide '{title}' not found in HomeSlides"
    cleanup_registry.register_slide(int(row["Id"]))
    assert "/uploads/" in str(row["ImagePath"])

    goto_ok(guest_page, f"{effective_base_url}/")
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
    assert str(row["ImagePath"]) in guest_page.content()


def test_f11_03_create_slide_via_image_path_visible_on_home(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    seeded = db.get_slides(active_only=True)
    assert seeded, "Expected at least one seeded slide"
    existing_img = str(seeded[0]["ImagePath"])
    title = f"{unique_prefix}PathSlide"
    resp = http_create_slide(
        admin_http_session,
        effective_base_url,
        title=title,
        image_path=existing_img,
        display_order=99,
    )
    assert resp.status_code == 200
    row = db.get_slide_by_title(title)
    assert row is not None
    assert str(row["ImagePath"] or "").strip()
    cleanup_registry.register_slide(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/")
    content = guest_page.content()
    assert title in content or str(row["ImagePath"]) in content


def test_f11_04_edit_slide_title_and_order_persists_to_sql_and_home(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    png_path = create_png(tmp_path, f"{unique_prefix}edit_slide.png")
    orig_title = f"{unique_prefix}SlideBefore"
    http_create_slide(admin_http_session, effective_base_url, title=orig_title, upload_file=png_path, display_order=50)
    row = db.get_slide_by_title(orig_title)
    assert row is not None
    cleanup_registry.register_slide(int(row["Id"]))

    new_title = f"{unique_prefix}SlideAfter"
    resp = http_edit_slide(
        admin_http_session,
        effective_base_url,
        int(row["Id"]),
        {"Title": new_title, "Subtitle": "Updated Sub", "ImagePath": row["ImagePath"], "DisplayOrder": 1, "IsActive": True},
    )
    assert resp.status_code == 200
    updated = db.get_slide_by_title(new_title)
    assert updated is not None and int(updated["DisplayOrder"]) == 1

    goto_ok(guest_page, f"{effective_base_url}/")
    assert new_title in guest_page.content()


def test_f11_05_delete_slide_removes_from_home_admin_and_sql(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    png_path = create_png(tmp_path, f"{unique_prefix}del_slide.png")
    title = f"{unique_prefix}SlideToDelete"
    http_create_slide(admin_http_session, effective_base_url, title=title, upload_file=png_path)
    row = db.get_slide_by_title(title)
    assert row is not None
    slide_id = int(row["Id"])
    cleanup_registry.register_slide(slide_id)

    del_resp = http_delete_slide(admin_http_session, effective_base_url, slide_id)
    assert del_resp.status_code == 200
    assert db.get_slide_by_title(title) is None

    admin_list = http_request(admin_http_session, "GET", f"{effective_base_url}/Admin/Slides", allow_redirects=True)
    assert title not in admin_list.text

    goto_ok(guest_page, f"{effective_base_url}/")
    assert title not in guest_page.content()
