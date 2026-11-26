"""Tier 1 — F10: Multi-Type Content Block CRUD (5 cases)."""

from __future__ import annotations

import pytest

from helpers.assets import create_png
from helpers.auth import (
    http_create_block,
    http_create_button,
    http_delete_block,
    http_edit_block,
    http_move_block,
)
from helpers.browser import assert_all_visible_images_loaded, goto_ok

pytestmark = [pytest.mark.tier1, pytest.mark.mutating]


def _create_page(admin_http_session, base_url, db, reg, label):
    http_create_button(admin_http_session, base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    reg.register_button(int(row["Id"]))
    return int(row["PageId"]), str(row["Slug"])


def test_f10_01_add_heading_text_block_visible_on_page(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, slug = _create_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}BlkH")
    title = f"{unique_prefix}Heading"
    content = "Nội dung giới thiệu chương trình VKIT"
    resp = http_create_block(
        admin_http_session, effective_base_url, page_id, block_type="HeadingText", title=title, content=content
    )
    assert resp.status_code == 200

    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    text = guest_page.locator("main").inner_text()
    assert title in text and content in text


def test_f10_02_add_image_block_via_upload_served_and_loaded(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    page_id, slug = _create_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}BlkImg")
    img_file = create_png(tmp_path, f"{unique_prefix}block.png")
    resp = http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="Image",
        title=f"{unique_prefix}UploadedImg",
        upload_file=img_file,
    )
    assert resp.status_code == 200
    blocks = db.get_blocks_for_page(page_id)
    assert len(blocks) == 1
    assert "/uploads/" in str(blocks[0]["MediaUrl"])

    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)


def test_f10_03_add_video_link_block_youtube_renders(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, slug = _create_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}BlkVid")
    resp = http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="VideoLink",
        title=f"{unique_prefix}Video",
        link_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        link_label="Xem video",
    )
    assert resp.status_code == 200

    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    embed = guest_page.locator("main iframe[src*='youtube'], main a[href*='youtube']")
    assert embed.count() >= 1


def test_f10_04_add_freeform_html_block_renders_markup(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, slug = _create_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}BlkHtml")
    html_body = "<div class='e2e-agenda'><strong>08:30</strong> - Khai mạc sự kiện</div>"
    resp = http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="FreeformHtml",
        title=f"{unique_prefix}Agenda",
        content=html_body,
    )
    assert resp.status_code == 200

    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    assert "08:30" in guest_page.locator("main").inner_text()
    assert guest_page.locator("main strong:has-text('08:30')").count() >= 1


def test_f10_05_edit_move_and_delete_block_reflected_on_page_and_sql(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, slug = _create_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}BlkCrud")
    http_create_block(
        admin_http_session, effective_base_url, page_id, block_type="HeadingText", title=f"{unique_prefix}First", display_order=1
    )
    http_create_block(
        admin_http_session, effective_base_url, page_id, block_type="HeadingText", title=f"{unique_prefix}Second", display_order=2
    )
    blocks = db.get_blocks_for_page(page_id)
    assert len(blocks) == 2
    second_id = int(blocks[1]["Id"])

    http_edit_block(
        admin_http_session,
        effective_base_url,
        page_id,
        second_id,
        {"BlockType": "HeadingText", "Title": f"{unique_prefix}SecondEdited", "Content": "Edited", "DisplayOrder": 2, "IsActive": True},
    )
    http_move_block(admin_http_session, effective_base_url, page_id, second_id, "up")
    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    txt = guest_page.locator("main").inner_text()
    assert txt.find(f"{unique_prefix}SecondEdited") < txt.find(f"{unique_prefix}First")

    first_id = int(blocks[0]["Id"])
    http_delete_block(admin_http_session, effective_base_url, page_id, first_id)
    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    assert f"{unique_prefix}First" not in guest_page.locator("main").inner_text()
    assert len(db.get_blocks_for_page(page_id)) == 1
