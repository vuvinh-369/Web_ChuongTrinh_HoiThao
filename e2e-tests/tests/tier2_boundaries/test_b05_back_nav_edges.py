"""Tier 2 — B5: Circular Back Navigation (`<`) Edge Cases (5 cases)."""

from __future__ import annotations

from urllib.parse import urlparse

import pytest

from helpers.auth import http_create_block, http_create_button
from helpers.browser import discover_seeded_slugs, find_back_button, goto_ok

pytestmark = pytest.mark.tier2


def test_b05_01_direct_entry_to_child_page_still_backs_to_hub(guest_page, effective_base_url, db):
    buttons = [b for b in db.get_buttons(active_only=True) if b.get("Slug")]
    assert buttons
    slug = buttons[0]["Slug"]
    goto_ok(guest_page, f"{effective_base_url}/page/{slug}")
    back = find_back_button(guest_page, "/hub")
    back.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path.rstrip("/") == "/hub"


def test_b05_02_direct_entry_to_hub_still_backs_to_home(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/hub")
    back = find_back_button(guest_page, "/")
    back.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path in ("", "/")


def test_b05_03_back_button_works_after_page_reload(guest_page, effective_base_url):
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
    guest_page.reload(wait_until="networkidle")
    back = find_back_button(guest_page, "/hub")
    back.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path.rstrip("/") == "/hub"


@pytest.mark.mutating
def test_b05_04_back_button_remains_clickable_on_tall_scrollable_page(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}TallScroll"
    http_create_button(admin_http_session, effective_base_url, label=label)
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))

    for idx in range(1, 7):
        http_create_block(
            admin_http_session,
            effective_base_url,
            int(row["PageId"]),
            block_type="HeadingText",
            title=f"{unique_prefix}Section {idx}",
            content="Lorem ipsum dolor sit amet " * 12,
            display_order=idx,
        )

    guest_page.set_viewport_size({"width": 844, "height": 390})
    goto_ok(guest_page, f"{effective_base_url}/page/{row['Slug']}")
    guest_page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    back = find_back_button(guest_page, "/hub")
    assert back.is_visible()
    back.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    assert urlparse(guest_page.url).path.rstrip("/") == "/hub"


def test_b05_05_back_button_never_points_to_admin(guest_page, effective_base_url):
    slugs = discover_seeded_slugs(guest_page, effective_base_url)
    assert slugs
    goto_ok(guest_page, f"{effective_base_url}/hub")
    href_hub = find_back_button(guest_page, "/").get_attribute("href") or ""
    assert "/admin" not in href_hub.lower()
    goto_ok(guest_page, f"{effective_base_url}{slugs[0][0]}")
    href_page = find_back_button(guest_page, "/hub").get_attribute("href") or ""
    assert "/admin" not in href_page.lower()
