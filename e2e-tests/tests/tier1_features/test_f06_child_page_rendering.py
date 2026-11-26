"""Tier 1 — F6: Guest Child Page Rendering `/page/{slug}` (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_request, is_login_redirect
from helpers.browser import assert_all_visible_images_loaded, goto_ok

pytestmark = pytest.mark.tier1


def _find_seeded_pages_with_blocks(db):
    buttons = [b for b in db.get_buttons(active_only=True) if b.get("PageId") and b.get("Slug")]
    assert buttons, "Expected seeded active HubButtons with linked DynamicPages"
    pages = []
    for btn in buttons:
        blocks = db.get_blocks_for_page(int(btn["PageId"]), active_only=True)
        pages.append((btn, blocks))
    return pages


def test_f06_01_guest_child_page_returns_200_and_title(guest_page, http_session, effective_base_url, db):
    pages = _find_seeded_pages_with_blocks(db)
    btn, _ = pages[0]
    slug = str(btn["Slug"])
    resp = http_request(http_session, "GET", f"{effective_base_url}/page/{slug}", allow_redirects=False)
    assert not is_login_redirect(resp)
    assert resp.status_code == 200

    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    main_text = guest_page.locator("main").inner_text()
    assert str(btn["PageTitle"]) in main_text or str(btn["Label"]) in main_text


def test_f06_02_child_page_renders_heading_text_block(guest_page, effective_base_url, db):
    pages = _find_seeded_pages_with_blocks(db)
    target = next(
        ((btn, blk) for btn, blks in pages for blk in blks if str(blk["BlockType"]) in ("1", "HeadingText")),
        None,
    )
    assert target is not None, "Expected at least one seeded HeadingText (BlockType=1) block"
    btn, blk = target
    goto_ok(guest_page, f"{effective_base_url}/page/{btn['Slug']}")
    main_text = guest_page.locator("main").inner_text()
    expected = str(blk.get("Title") or blk.get("Content") or "").strip()
    assert expected and expected in main_text, f"Expected HeadingText '{expected}' on /page/{btn['Slug']}"


def test_f06_03_child_page_renders_image_block_loaded(guest_page, effective_base_url, db):
    pages = _find_seeded_pages_with_blocks(db)
    target = next(
        ((btn, blk) for btn, blks in pages for blk in blks if str(blk["BlockType"]) in ("2", "Image")),
        None,
    )
    assert target is not None, "Expected at least one seeded Image (BlockType=2) block"
    btn, _ = target
    goto_ok(guest_page, f"{effective_base_url}/page/{btn['Slug']}")
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)


def test_f06_04_child_page_renders_video_or_freeform_blocks(guest_page, effective_base_url, db):
    pages = _find_seeded_pages_with_blocks(db)
    video_target = next(
        ((btn, blk) for btn, blks in pages for blk in blks if str(blk["BlockType"]) in ("3", "VideoLink")),
        None,
    )
    freeform_target = next(
        ((btn, blk) for btn, blks in pages for blk in blks if str(blk["BlockType"]) in ("4", "FreeformHtml")),
        None,
    )
    assert video_target is not None or freeform_target is not None, (
        "Expected seeded VideoLink or FreeformHtml block in PageBlocks"
    )
    if video_target is not None:
        btn, blk = video_target
        goto_ok(guest_page, f"{effective_base_url}/page/{btn['Slug']}")
        media = guest_page.locator("main iframe, main video, main a[href^='http']")
        assert media.count() >= 1, f"Expected rendered VideoLink element on /page/{btn['Slug']}"
    if freeform_target is not None:
        btn, blk = freeform_target
        goto_ok(guest_page, f"{effective_base_url}/page/{btn['Slug']}")
        assert len(guest_page.locator("main").inner_text().strip()) > 0


def test_f06_05_blocks_appear_in_ascending_display_order(guest_page, effective_base_url, db):
    pages = _find_seeded_pages_with_blocks(db)
    multi = next(((btn, blks) for btn, blks in pages if len([b for b in blks if b.get("Title")]) >= 2), None)
    assert multi is not None, "Expected seeded page with >= 2 titled blocks to verify DOM order"
    btn, blks = multi
    titled = [str(b["Title"]).strip() for b in blks if b.get("Title")]
    goto_ok(guest_page, f"{effective_base_url}/page/{btn['Slug']}")
    body = guest_page.locator("main").inner_text()
    positions = [body.find(title) for title in titled]
    assert all(p >= 0 for p in positions), f"Missing block titles {titled} on /page/{btn['Slug']}"
    assert positions == sorted(positions), f"Blocks rendered out of DisplayOrder: {titled} -> {positions}"
