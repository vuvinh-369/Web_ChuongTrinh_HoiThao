"""Tier 2 — B10: Multi-Type Content Block Security & Boundary Cases (5 cases)."""

from __future__ import annotations

import pytest

from helpers.assets import create_fake_exe_as_png, create_xss_svg
from helpers.auth import (
    http_create_block,
    http_create_button,
    http_delete_block,
    http_move_block,
)
from helpers.browser import goto_ok

pytestmark = [pytest.mark.tier2, pytest.mark.mutating]


def _make_page(admin_http_session, base_url, db, reg, label):
    http_create_button(admin_http_session, base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    reg.register_button(int(row["Id"]))
    return int(row["PageId"]), str(row["Slug"])


def test_b10_01_disguised_exe_or_xss_svg_upload_rejected(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db, tmp_path
):
    page_id, _ = _make_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}BadUpload")
    bad_exe = create_fake_exe_as_png(tmp_path, f"{unique_prefix}mal.png")
    bad_svg = create_xss_svg(tmp_path, f"{unique_prefix}xss.svg")

    r1 = http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="Image",
        title="BadExe",
        upload_file=bad_exe,
    )
    r2 = http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="Image",
        title="BadSvg",
        upload_file=bad_svg,
        upload_content_type="image/svg+xml",
    )
    assert r1.status_code < 500 and r2.status_code < 500
    # Neither payload should produce an active valid SVG/EXE upload
    blocks = db.get_blocks_for_page(page_id)
    for b in blocks:
        media = str(b.get("MediaUrl") or "").lower()
        assert not media.endswith(".svg"), "SVG script upload must never be saved"


def test_b10_02_freeform_html_xss_stripped_and_zero_script_execution(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, slug = _make_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}XssHtml")
    payload = "<script>window.__e2eXssTriggered=true;</script><img src='x' onerror='window.__e2eXssTriggered=true'><p>SafeText</p>"
    resp = http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="FreeformHtml",
        title=f"{unique_prefix}XssCheck",
        content=payload,
    )
    assert resp.status_code == 200

    guest_page._e2e_diag.allow_error_responses = True  # type: ignore[attr-defined]
    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    triggered = guest_page.evaluate("() => Boolean(window.__e2eXssTriggered)")
    assert not triggered, "XSS payload executed inside FreeformHtml!"
    assert "SafeText" in guest_page.locator("main").inner_text()
    main_html = guest_page.locator("main").inner_html().lower()
    assert "<script" not in main_html and "onerror=" not in main_html


def test_b10_03_javascript_uri_video_link_never_rendered_executable(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, slug = _make_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}JsVid")
    resp = http_create_block(
        admin_http_session,
        effective_base_url,
        page_id,
        block_type="VideoLink",
        title=f"{unique_prefix}BadLink",
        link_url="javascript:alert(1)",
        link_label="Click",
    )
    assert resp.status_code < 500
    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    js_links = guest_page.locator("main a[href^='javascript:' i], main iframe[src^='javascript:' i]")
    assert js_links.count() == 0, "javascript: URI must never render as clickable href or iframe src"


def test_b10_04_move_up_first_and_move_down_last_are_safe_noops(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, _ = _make_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}MoveEdge")
    http_create_block(admin_http_session, effective_base_url, page_id, block_type="HeadingText", title="Only1", display_order=1)
    http_create_block(admin_http_session, effective_base_url, page_id, block_type="HeadingText", title="Only2", display_order=2)
    blocks = db.get_blocks_for_page(page_id)
    assert len(blocks) == 2

    r_up = http_move_block(admin_http_session, effective_base_url, page_id, int(blocks[0]["Id"]), "up")
    r_dn = http_move_block(admin_http_session, effective_base_url, page_id, int(blocks[1]["Id"]), "down")
    assert r_up.status_code == 200 and r_dn.status_code == 200
    after = db.get_blocks_for_page(page_id)
    assert [int(b["Id"]) for b in after] == [int(blocks[0]["Id"]), int(blocks[1]["Id"])]


def test_b10_05_delete_nonexistent_block_id_returns_404(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    page_id, _ = _make_page(admin_http_session, effective_base_url, db, cleanup_registry, f"{unique_prefix}DelBlk404")
    resp = http_delete_block(admin_http_session, effective_base_url, page_id, 999999, allow_redirects=False)
    assert resp.status_code == 404
