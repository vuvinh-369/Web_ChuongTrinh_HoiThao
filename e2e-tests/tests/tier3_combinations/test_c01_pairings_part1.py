"""Tier 3 — Pairwise Cross-Feature Combinations (Part 1: cases 1–8)."""

from __future__ import annotations

from urllib.parse import urlparse

import pytest

from helpers.assets import create_png
from helpers.auth import (
    http_create_block,
    http_create_button,
    http_create_slide,
    http_delete_button,
    http_delete_slide,
    http_edit_button,
    http_move_block,
    http_request,
    ui_login_admin,
    ui_logout_admin,
)
from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_no_horizontal_overflow,
    click_active_slide_to_hub,
    find_back_button,
    find_hub_buttons,
    find_slide_controls,
    goto_ok,
)

pytestmark = [pytest.mark.tier3, pytest.mark.mutating]


def test_c01_01_admin_login_upload_slide_guest_sees_logout_and_delete(
    browser_instance, admin_http_session, effective_base_url, e2e_config, unique_prefix, cleanup_registry, db, tmp_path
):
    admin_ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    guest_ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    try:
        admin_pg = admin_ctx.new_page()
        ui_login_admin(admin_pg, effective_base_url, e2e_config.admin_user, e2e_config.admin_pass)

        title = f"{unique_prefix}PairSlide"
        png = create_png(tmp_path, f"{unique_prefix}pair_slide.png")
        http_create_slide(admin_http_session, effective_base_url, title=title, upload_file=png, display_order=1)
        row = db.get_slide_by_title(title)
        assert row is not None
        cleanup_registry.register_slide(int(row["Id"]))

        guest_pg = guest_ctx.new_page()
        goto_ok(guest_pg, f"{effective_base_url}/")
        assert str(row["ImagePath"]) in guest_pg.content()

        admin_pg.goto(f"{effective_base_url}/Admin", wait_until="networkidle")
        ui_logout_admin(admin_pg)

        guest_pg.reload(wait_until="networkidle")
        assert str(row["ImagePath"]) in guest_pg.content()

        http_delete_slide(admin_http_session, effective_base_url, int(row["Id"]))
        assert db.get_slide_by_title(title) is None
    finally:
        admin_ctx.close()
        guest_ctx.close()


def test_c01_02_login_create_button_sql_and_guest_hub_click_to_page(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}PairBtn"
    http_create_button(admin_http_session, effective_base_url, label=label, style_variant="cyan-blue")
    row = db.get_button_and_page_by_label(label)
    assert row is not None and row["PageId"] is not None
    cleanup_registry.register_button(int(row["Id"]))

    goto_ok(guest_page, f"{effective_base_url}/hub")
    link = guest_page.locator(f"a[href='/page/{row['Slug']}']:visible").first
    link.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert f"/page/{row['Slug']}" in guest_page.url


def test_c01_03_create_button_add_all_four_block_types_render_in_order(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    label = f"{unique_prefix}FourBlocks"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    page_id = int(row["PageId"])
    cleanup_registry.register_button(int(row["Id"]))

    http_create_block(
        admin_http_session, effective_base_url, page_id,
        block_type="HeadingText", title=f"{unique_prefix}B1_Heading", content="Intro", display_order=1,
    )
    http_create_block(
        admin_http_session, effective_base_url, page_id,
        block_type="Image", title=f"{unique_prefix}B2_Image", upload_file=create_png(tmp_path, f"{unique_prefix}b2.png"), display_order=2,
    )
    http_create_block(
        admin_http_session, effective_base_url, page_id,
        block_type="VideoLink", title=f"{unique_prefix}B3_Video", link_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", display_order=3,
    )
    http_create_block(
        admin_http_session, effective_base_url, page_id,
        block_type="FreeformHtml", title=f"{unique_prefix}B4_Html", content="<ul><li>Agenda Item</li></ul>", display_order=4,
    )

    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    main_txt = guest_page.locator("main").inner_text()
    positions = [
        main_txt.find(f"{unique_prefix}B1_Heading"),
        main_txt.find(f"{unique_prefix}B2_Image"),
        main_txt.find(f"{unique_prefix}B3_Video"),
        main_txt.find(f"{unique_prefix}B4_Html"),
    ]
    assert all(p >= 0 for p in positions), f"Missing blocks in rendered page: {positions}"
    assert positions == sorted(positions), f"Expected ascending order, got {positions}"
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)


def test_c01_04_edit_button_label_theme_order_and_back_navigation(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    http_create_button(admin_http_session, effective_base_url, label=f"{unique_prefix}Orig", display_order=95)
    row = db.get_button_and_page_by_label(f"{unique_prefix}Orig")
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    updated_label = f"{unique_prefix}UpdatedPurple"
    top_order = min((int(b["DisplayOrder"]) for b in db.get_buttons(active_only=True)), default=1) - 1
    http_edit_button(
        admin_http_session,
        effective_base_url,
        int(row["Id"]),
        {"Label": updated_label, "StyleVariant": "blue-purple", "DisplayOrder": top_order, "IsActive": True},
    )

    goto_ok(guest_page, f"{effective_base_url}/hub")
    btns = find_hub_buttons(guest_page)
    assert btns.first.get_attribute("href") == f"/page/{row['Slug']}"
    btns.first.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    find_back_button(guest_page, "/hub").click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path.rstrip("/") == "/hub"


def test_c01_05_create_populate_verify_then_delete_button_404(
    admin_http_session, guest_page, http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}DeleteFlow"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    http_create_block(
        admin_http_session, effective_base_url, int(row["PageId"]), block_type="HeadingText", title=f"{unique_prefix}Body"
    )
    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    assert f"{unique_prefix}Body" in guest_page.locator("main").inner_text()

    http_delete_button(admin_http_session, effective_base_url, int(row["Id"]))
    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert guest_page.locator(f"a[href='/page/{row['Slug']}']").count() == 0
    assert http_request(http_session, "GET", f"{effective_base_url}/page/{row['Slug']}").status_code == 404


def test_c01_06_move_block_up_twice_reorders_c_a_b(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    http_create_button(admin_http_session, effective_base_url, label=f"{unique_prefix}ReorderBlks")
    row = db.get_button_and_page_by_label(f"{unique_prefix}ReorderBlks")
    assert row is not None
    page_id = int(row["PageId"])
    cleanup_registry.register_button(int(row["Id"]))

    for idx, suffix in enumerate(("BlkA", "BlkB", "BlkC"), start=1):
        http_create_block(
            admin_http_session, effective_base_url, page_id, block_type="HeadingText", title=f"{unique_prefix}{suffix}", display_order=idx
        )
    blocks = db.get_blocks_for_page(page_id)
    assert len(blocks) == 3
    c_id = int(blocks[2]["Id"])

    http_move_block(admin_http_session, effective_base_url, page_id, c_id, "up")
    http_move_block(admin_http_session, effective_base_url, page_id, c_id, "up")

    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    txt = guest_page.locator("main").inner_text()
    pa = txt.find(f"{unique_prefix}BlkA")
    pb = txt.find(f"{unique_prefix}BlkB")
    pc = txt.find(f"{unique_prefix}BlkC")
    assert pc < pa < pb, f"Expected order C < A < B, got positions C={pc}, A={pa}, B={pb}"


def test_c01_07_freeform_xss_sanitized_safe_strong_preserved(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    http_create_button(admin_http_session, effective_base_url, label=f"{unique_prefix}SanitizePair")
    row = db.get_button_and_page_by_label(f"{unique_prefix}SanitizePair")
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    http_create_block(
        admin_http_session,
        effective_base_url,
        int(row["PageId"]),
        block_type="FreeformHtml",
        title=f"{unique_prefix}HtmlSec",
        content="<script>window.__xssFired=true;</script><strong>Nội dung an toàn</strong>",
    )
    assert len(db.get_blocks_for_page(int(row["PageId"]))) == 1

    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    assert not guest_page.evaluate("() => Boolean(window.__xssFired)")
    assert guest_page.locator("main strong:has-text('Nội dung an toàn')").count() >= 1


def test_c01_08_upload_slide_cycle_at_844x390_and_click_to_hub(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    title = f"{unique_prefix}MobileSlide"
    png = create_png(tmp_path, f"{unique_prefix}mob_slide.png")
    http_create_slide(admin_http_session, effective_base_url, title=title, upload_file=png, display_order=1)
    row = db.get_slide_by_title(title)
    assert row is not None
    cleanup_registry.register_slide(int(row["Id"]))

    guest_page.set_viewport_size({"width": 844, "height": 390})
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_no_horizontal_overflow(guest_page)
    controls = find_slide_controls(guest_page)
    if controls["next"].count() >= 1:
        controls["next"].first.click()
        guest_page.wait_for_timeout(300)
    click_active_slide_to_hub(guest_page)
    assert_no_horizontal_overflow(guest_page)
