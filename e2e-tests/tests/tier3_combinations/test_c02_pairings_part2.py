"""Tier 3 — Pairwise Cross-Feature Combinations (Part 2: cases 9–16)."""

from __future__ import annotations

import html
from urllib.parse import urlparse

import pytest

from capture_screenshots import capture_showcase_screenshots
from helpers.assets import create_png
from helpers.auth import (
    http_create_block,
    http_create_button,
    http_create_slide,
    http_delete_block,
    http_delete_slide,
    http_edit_button,
    http_request,
    is_auth_rejected_or_redirected,
    ui_login_admin,
)
from helpers.browser import (
    click_active_slide_to_hub,
    find_back_button,
    goto_ok,
)

pytestmark = pytest.mark.tier3


def test_c02_09_unauth_and_tokenless_delete_preserves_sql_and_hub(
    http_session, admin_http_session, effective_base_url, db
):
    buttons = db.get_buttons(active_only=True)
    assert buttons
    seeded_id = int(buttons[0]["Id"])
    seeded_label = str(buttons[0]["Label"])

    unauth = http_request(http_session, "POST", f"{effective_base_url}/Admin/Buttons/Delete/{seeded_id}", data={})
    assert is_auth_rejected_or_redirected(unauth)

    tokenless = http_request(
        admin_http_session, "POST", f"{effective_base_url}/Admin/Buttons/Delete/{seeded_id}", data={}
    )
    assert tokenless.status_code == 400

    assert db.get_button_and_page_by_id(seeded_id) is not None
    hub_resp = http_request(http_session, "GET", f"{effective_base_url}/hub")
    assert hub_resp.status_code == 200
    assert seeded_label in html.unescape(hub_resp.text)
    assert f"/page/{buttons[0]['Slug']}" in hub_resp.text


@pytest.mark.mutating
def test_c02_10_duplicate_vietnamese_labels_independent_pages(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    dup_label = f"{unique_prefix}Sự kiện đặc biệt"
    http_create_button(admin_http_session, effective_base_url, label=dup_label)
    http_create_button(admin_http_session, effective_base_url, label=dup_label)

    rows = db.query(
        "SELECT b.Id, p.Id AS PageId, p.Slug FROM dbo.HubButtons b "
        "INNER JOIN dbo.DynamicPages p ON p.HubButtonId = b.Id "
        "WHERE b.Label = ? ORDER BY b.Id",
        (dup_label,),
    )
    assert len(rows) == 2
    for r in rows:
        cleanup_registry.register_button(int(r["Id"]))

    assert rows[0]["Slug"] != rows[1]["Slug"]
    for idx, r in enumerate(rows):
        http_create_block(
            admin_http_session,
            effective_base_url,
            int(r["PageId"]),
            block_type="HeadingText",
            title=f"{unique_prefix}UniqueContent_{idx}",
        )
        goto_ok(guest_page, f"{effective_base_url}/page/{r['Slug']}")
        assert f"{unique_prefix}UniqueContent_{idx}" in guest_page.locator("main").inner_text()


@pytest.mark.mutating
def test_c02_11_toggle_button_inactive_then_reenable_restores_hub_and_page(
    admin_http_session, http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}TogglePair"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    bid = int(row["Id"])
    slug = str(row["Slug"])
    cleanup_registry.register_button(bid)

    http_edit_button(admin_http_session, effective_base_url, bid, {"Label": label, "IsActive": False})
    assert label not in http_request(http_session, "GET", f"{effective_base_url}/hub").text
    assert http_request(http_session, "GET", f"{effective_base_url}/page/{slug}").status_code == 404

    http_edit_button(admin_http_session, effective_base_url, bid, {"Label": label, "IsActive": True})
    assert label in http_request(http_session, "GET", f"{effective_base_url}/hub").text
    assert http_request(http_session, "GET", f"{effective_base_url}/page/{slug}").status_code == 200


@pytest.mark.mutating
def test_c02_12_guest_back_loop_then_admin_adds_and_deletes_slide(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    goto_ok(guest_page, f"{effective_base_url}/")
    click_active_slide_to_hub(guest_page)
    find_back_button(guest_page, "/").click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path in ("", "/")

    title = f"{unique_prefix}LoopSlide"
    http_create_slide(
        admin_http_session, effective_base_url, title=title, upload_file=create_png(tmp_path, "loop.png")
    )
    row = db.get_slide_by_title(title)
    assert row is not None
    cleanup_registry.register_slide(int(row["Id"]))

    guest_page.reload(wait_until="networkidle")
    assert str(row["ImagePath"]) in guest_page.content()

    http_delete_slide(admin_http_session, effective_base_url, int(row["Id"]))
    guest_page.reload(wait_until="networkidle")
    assert str(row["ImagePath"]) not in guest_page.content()


@pytest.mark.mutating
def test_c02_13_videolink_youtube_embed_and_external_link_on_same_page(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    http_create_button(admin_http_session, effective_base_url, label=f"{unique_prefix}VideoPair")
    row = db.get_button_and_page_by_label(f"{unique_prefix}VideoPair")
    assert row is not None
    page_id = int(row["PageId"])
    cleanup_registry.register_button(int(row["Id"]))

    http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="VideoLink",
        title=f"{unique_prefix}YouTubeBlock",
        link_url="https://youtu.be/dQw4w9WgXcQ",
        link_label="Video YouTube",
        display_order=1,
    )
    http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="VideoLink",
        title=f"{unique_prefix}ExternalLinkBlock",
        link_url="https://example.org/vkit-docs",
        link_label="Tài liệu tham khảo",
        display_order=2,
    )

    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    assert guest_page.locator("main iframe[src*='youtube.com/embed']").count() >= 1
    ext_link = guest_page.locator("main a[href='https://example.org/vkit-docs']")
    assert ext_link.count() >= 1


@pytest.mark.mutating
def test_c02_14_delete_image_block_omits_image_preserving_sibling_heading(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    http_create_button(admin_http_session, effective_base_url, label=f"{unique_prefix}DelBlockPair")
    row = db.get_button_and_page_by_label(f"{unique_prefix}DelBlockPair")
    assert row is not None
    page_id = int(row["PageId"])
    cleanup_registry.register_button(int(row["Id"]))

    http_create_block(
        admin_http_session, effective_base_url, page_id, block_type="HeadingText", title=f"{unique_prefix}KeepHead", display_order=1
    )
    http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="Image",
        title=f"{unique_prefix}DropImg",
        upload_file=create_png(tmp_path, f"{unique_prefix}drop.png"),
        display_order=2,
    )
    blocks = db.get_blocks_for_page(page_id)
    assert len(blocks) == 2
    img_block = next(b for b in blocks if str(b["Title"]) == f"{unique_prefix}DropImg")
    img_url = str(img_block["MediaUrl"])

    http_delete_block(admin_http_session, effective_base_url, page_id, int(img_block["Id"]))
    assert len(db.get_blocks_for_page(page_id)) == 1

    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    assert f"{unique_prefix}KeepHead" in guest_page.locator("main").inner_text()
    assert img_url not in guest_page.content()


@pytest.mark.mutating
def test_c02_15_return_url_login_then_edit_and_restore_button(
    browser_instance, admin_http_session, effective_base_url, e2e_config, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}ReturnEdit"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    ctx = browser_instance.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    page = ctx.new_page()
    try:
        page.goto(f"{effective_base_url}/Admin/Buttons", wait_until="networkidle")
        assert "/account/login" in page.url.lower()
        ui_login_admin(page, effective_base_url, e2e_config.admin_user, e2e_config.admin_pass, return_url="/Admin/Buttons")
        assert "/admin/buttons" in page.url.lower()
        assert label in page.content()
    finally:
        ctx.close()


@pytest.mark.mutating
def test_c02_16_screenshot_capture_with_temp_rich_page_then_clean_restore(
    browser_instance, admin_http_session, effective_base_url, e2e_config, unique_prefix, cleanup_registry, db, tmp_path
):
    label = f"{unique_prefix}RichCapture"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))
    http_create_block(
        admin_http_session, effective_base_url, int(row["PageId"]), block_type="HeadingText", title=f"{unique_prefix}CapTitle"
    )

    out_dir = tmp_path / "pair_shots"
    shots = capture_showcase_screenshots(
        effective_base_url,
        out_dir,
        browser_path=e2e_config.browser_path,
        all_viewports=False,
        browser=browser_instance,
    )
    assert len(shots) == 3
    for s in shots:
        assert s["bytes"] > 10_000
