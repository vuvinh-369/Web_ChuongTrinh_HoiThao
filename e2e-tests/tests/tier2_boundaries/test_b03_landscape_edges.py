"""Tier 2 — B3: Landscape Multi-Device Layout Boundaries (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_create_block, http_create_button
from helpers.browser import (
    assert_no_horizontal_overflow,
    boxes_overlap,
    find_back_button,
    find_hub_buttons,
    goto_ok,
)

pytestmark = pytest.mark.tier2


def test_b03_01_narrow_mobile_landscape_667x375_no_overflow(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 667, "height": 375})
    for path in ("/", "/hub"):
        goto_ok(guest_page, f"{effective_base_url}{path}")
        assert_no_horizontal_overflow(guest_page)


def test_b03_02_ultrawide_1920x1080_no_overflow(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 1920, "height": 1080})
    for path in ("/", "/hub"):
        goto_ok(guest_page, f"{effective_base_url}{path}")
        assert_no_horizontal_overflow(guest_page)


@pytest.mark.mutating
def test_b03_03_long_vietnamese_button_label_wraps_without_overflow(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    long_label = f"{unique_prefix}Chương trình Giao lưu Văn hóa Sinh viên Công nghệ Thông tin Toàn quốc 2026"
    http_create_button(admin_http_session, effective_base_url, label=long_label)
    row = db.get_button_and_page_by_label(long_label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    guest_page.set_viewport_size({"width": 844, "height": 390})
    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert_no_horizontal_overflow(guest_page)


@pytest.mark.mutating
def test_b03_04_long_unbroken_token_in_freeform_html_no_overflow(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}LongTokenPage"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    unbroken = "https://example.com/" + ("superlongsegment" * 12)
    http_create_block(
        admin_http_session,
        effective_base_url,
        int(row["PageId"]),
        block_type="FreeformHtml",
        title="Long URL",
        content=f"<p>{unbroken}</p>",
    )

    guest_page.set_viewport_size({"width": 844, "height": 390})
    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    assert_no_horizontal_overflow(guest_page)


def test_b03_05_back_button_does_not_overlap_hub_buttons_at_844x390(guest_page, effective_base_url):
    guest_page.set_viewport_size({"width": 844, "height": 390})
    goto_ok(guest_page, f"{effective_base_url}/hub")
    back_box = find_back_button(guest_page, "/").bounding_box()
    assert back_box is not None
    buttons = find_hub_buttons(guest_page)
    for i in range(buttons.count()):
        btn_box = buttons.nth(i).bounding_box()
        assert btn_box is not None
        assert not boxes_overlap(back_box, btn_box), (
            f"Back button {back_box} overlaps hub button {i} {btn_box} at 844x390"
        )
