"""Tier 2 — B13: SQL Server Integrity & Unicode Persistence Boundaries (5 cases)."""

from __future__ import annotations

import pytest

from helpers.auth import http_create_button
from helpers.browser import goto_ok

pytestmark = pytest.mark.tier2


def test_b13_01_dynamic_pages_slug_unique_index_enforced(db):
    dups = db.query(
        "SELECT Slug, COUNT(*) AS Cnt FROM dbo.DynamicPages GROUP BY Slug HAVING COUNT(*) > 1"
    )
    assert len(dups) == 0, f"Duplicate slugs found in DynamicPages: {dups}"


def test_b13_02_no_orphan_dynamic_pages_without_hub_button(db):
    orphans = db.query(
        "SELECT dp.Id, dp.Slug FROM dbo.DynamicPages dp "
        "LEFT JOIN dbo.HubButtons hb ON dp.HubButtonId = hb.Id WHERE hb.Id IS NULL"
    )
    assert len(orphans) == 0, f"Orphan DynamicPages detected: {orphans}"


def test_b13_03_no_orphan_page_blocks_without_dynamic_page(db):
    orphans = db.query(
        "SELECT pb.Id FROM dbo.PageBlocks pb "
        "LEFT JOIN dbo.DynamicPages dp ON pb.DynamicPageId = dp.Id WHERE dp.Id IS NULL"
    )
    assert len(orphans) == 0, f"Orphan PageBlocks detected: {orphans}"


@pytest.mark.mutating
def test_b13_04_vietnamese_unicode_round_trips_sql_server_without_mojibake(
    admin_http_session, guest_page, effective_base_url, unique_prefix, cleanup_registry, db
):
    vn_label = f"{unique_prefix}Đánh giá Tổng kết VKIT — 2026"
    http_create_button(admin_http_session, effective_base_url, label=vn_label)
    row = db.get_button_and_page_by_label(vn_label)
    assert row is not None, "Vietnamese Unicode label failed exact SQL Server round-trip"
    cleanup_registry.register_button(int(row["Id"]))
    assert row["Label"] == vn_label

    goto_ok(guest_page, f"{effective_base_url}/hub")
    assert vn_label in guest_page.locator("main").inner_text()


def test_b13_05_seeded_counts_intact_and_non_empty(db):
    assert db.count_rows("AdminUsers") >= 1
    assert db.count_rows("HomeSlides") >= 2
    assert db.count_rows("HubButtons") >= 3
    assert db.count_rows("DynamicPages") >= 3
    assert db.count_rows("PageBlocks") >= 3
