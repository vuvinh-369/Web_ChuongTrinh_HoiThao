"""Tier 4 — Scenarios 3–7: End-to-End Admin/Guest Workflows & Screenshot Capture (5 items)."""

from __future__ import annotations

import pytest

from capture_screenshots import capture_showcase_screenshots
from helpers.assets import create_jpg, create_png
from helpers.auth import (
    http_create_block,
    http_create_button,
    http_create_slide,
    http_delete_button,
    http_delete_slide,
    http_edit_button,
    http_request,
    is_auth_rejected_or_redirected,
    ui_login_admin,
)
from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_no_horizontal_overflow,
    click_active_slide_to_hub,
    find_hub_buttons,
    goto_ok,
)

pytestmark = pytest.mark.tier4


@pytest.mark.mutating
def test_s03_coordinator_publishes_program_section(
    browser_instance,
    admin_http_session,
    effective_base_url,
    e2e_config,
    unique_prefix,
    cleanup_registry,
    db,
    tmp_path,
):
    admin_ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    guest_ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    try:
        admin_pg = admin_ctx.new_page()
        ui_login_admin(admin_pg, effective_base_url, e2e_config.admin_user, e2e_config.admin_pass)

        label = f"{unique_prefix}Chào mừng Tân sinh viên"
        http_create_button(admin_http_session, effective_base_url, label=label, style_variant="cyan-blue")
        row = db.get_button_and_page_by_label(label)
        assert row is not None and row["PageId"] is not None
        bid = int(row["Id"])
        pid = int(row["PageId"])
        slug = str(row["Slug"])
        cleanup_registry.register_button(bid)

        http_create_block(
            admin_http_session, effective_base_url, pid,
            block_type="HeadingText", title=f"{unique_prefix}Giới thiệu", content="Chào mừng khóa mới", display_order=1,
        )
        http_create_block(
            admin_http_session, effective_base_url, pid,
            block_type="Image", title=f"{unique_prefix}Banner", upload_file=create_png(tmp_path, "s03.png"), display_order=2,
        )
        http_create_block(
            admin_http_session, effective_base_url, pid,
            block_type="VideoLink", title=f"{unique_prefix}Trailer", link_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", display_order=3,
        )
        http_create_block(
            admin_http_session, effective_base_url, pid,
            block_type="FreeformHtml", title=f"{unique_prefix}Schedule", content="<p><strong>19:00</strong> Gala Night</p>", display_order=4,
        )

        guest_pg = guest_ctx.new_page()
        goto_ok(guest_pg, f"{effective_base_url}/hub")
        guest_pg.locator(f"a[href='/page/{slug}']:visible").first.click()
        guest_pg.wait_for_load_state("networkidle", timeout=15000)
        assert_all_visible_images_loaded(guest_pg, require_at_least_one=True)
        assert "Gala Night" in guest_pg.locator("main").inner_text()
        guest_pg.reload(wait_until="networkidle")
        assert "Chào mừng khóa mới" in guest_pg.locator("main").inner_text()

        assert len(db.get_blocks_for_page(pid)) == 4

        http_delete_button(admin_http_session, effective_base_url, bid)
        resp = guest_pg.goto(f"{effective_base_url}/page/{slug}", wait_until="networkidle")
        assert resp is not None and resp.status == 404
    finally:
        admin_ctx.close()
        guest_ctx.close()


@pytest.mark.mutating
def test_s04_homepage_gallery_refresh(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    title = f"{unique_prefix}EventBanner2026"
    jpg = create_jpg(tmp_path, f"{unique_prefix}gallery.jpg")
    http_create_slide(
        admin_http_session, effective_base_url, title=title, subtitle="VKIT 2026", upload_file=jpg, display_order=1
    )
    row = db.get_slide_by_title(title)
    assert row is not None
    sid = int(row["Id"])
    cleanup_registry.register_slide(sid)

    goto_ok(guest_page, f"{effective_base_url}/")
    assert str(row["ImagePath"]) in guest_page.content()
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
    click_active_slide_to_hub(guest_page)

    http_delete_slide(admin_http_session, effective_base_url, sid)
    goto_ok(guest_page, f"{effective_base_url}/")
    assert str(row["ImagePath"]) not in guest_page.content()


@pytest.mark.mutating
def test_s05_hub_curation_and_decommission(
    admin_http_session, guest_page, http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    orig = f"{unique_prefix}CurateInit"
    http_create_button(admin_http_session, effective_base_url, label=orig, style_variant="cyan-blue", display_order=90)
    row = db.get_button_and_page_by_label(orig)
    assert row is not None
    bid = int(row["Id"])
    slug = str(row["Slug"])
    cleanup_registry.register_button(bid)

    updated = f"{unique_prefix}CurateFinal"
    top_order = min((int(b["DisplayOrder"]) for b in db.get_buttons(active_only=True)), default=1) - 1
    http_edit_button(
        admin_http_session,
        effective_base_url,
        bid,
        {"Label": updated, "StyleVariant": "green", "DisplayOrder": top_order, "IsActive": True},
    )

    goto_ok(guest_page, f"{effective_base_url}/hub")
    btns = find_hub_buttons(guest_page)
    assert btns.first.get_attribute("href") == f"/page/{slug}"
    assert updated in btns.first.inner_text()

    http_delete_button(admin_http_session, effective_base_url, bid)
    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert guest_page.locator(f"a[href='/page/{slug}']").count() == 0
    assert http_request(http_session, "GET", f"{effective_base_url}/page/{slug}").status_code == 404
    assert db.get_page_by_slug(slug) is None


def test_s06_intruder_penetration_vs_guest(
    http_session, guest_page, effective_base_url, db
):
    before_slides = db.count_rows("HomeSlides")
    before_buttons = db.count_rows("HubButtons")
    before_pages = db.count_rows("DynamicPages")
    before_blocks = db.count_rows("PageBlocks")

    # Spoofed auth cookie + unauthenticated Admin GET/POST probes
    http_session.cookies.set(".AspNetCore.Cookies", "forged-invalid-cookie-value")
    for get_route in ("/Admin", "/Admin/Slides", "/Admin/Buttons", "/Admin/Pages/Edit/1"):
        r = http_request(http_session, "GET", f"{effective_base_url}{get_route}", allow_redirects=False)
        assert is_auth_rejected_or_redirected(r)

    for post_route in (
        "/Admin/Slides/Create",
        "/Admin/Buttons/Create",
        "/Admin/Buttons/Delete/1",
        "/Admin/Pages/1/Blocks/Create",
    ):
        r = http_request(
            http_session,
            "POST",
            f"{effective_base_url}{post_route}",
            data={"__RequestVerificationToken": "forged", "Label": "Hack", "Title": "Hack"},
            allow_redirects=False,
        )
        assert is_auth_rejected_or_redirected(r)

    # Concurrent legitimate guest browsing remains unaffected
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_no_horizontal_overflow(guest_page)
    click_active_slide_to_hub(guest_page)
    assert find_hub_buttons(guest_page).count() >= 3

    assert db.count_rows("HomeSlides") == before_slides
    assert db.count_rows("HubButtons") == before_buttons
    assert db.count_rows("DynamicPages") == before_pages
    assert db.count_rows("PageBlocks") == before_blocks


@pytest.mark.screenshots
def test_s07_aesthetic_screenshot_capture(browser_instance, effective_base_url, e2e_config):
    captured = capture_showcase_screenshots(
        effective_base_url,
        e2e_config.screenshot_dir,
        browser_path=e2e_config.browser_path,
        all_viewports=e2e_config.all_viewports,
        browser=browser_instance,
    )
    filenames = {item["file"].replace("\\", "/").split("/")[-1] for item in captured}
    assert {"home_1280x800.png", "hub_1280x800.png", "page_1280x800.png"}.issubset(filenames), (
        f"Missing expected 1280x800 screenshots; captured: {filenames}"
    )
