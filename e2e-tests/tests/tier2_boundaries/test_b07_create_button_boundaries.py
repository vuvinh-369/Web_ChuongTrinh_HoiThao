"""Tier 2 — B7: Create Button + Auto-Create Page Boundaries (5 cases)."""

from __future__ import annotations

import re

import pytest

from helpers.auth import http_create_button

pytestmark = [pytest.mark.tier2, pytest.mark.mutating]


def test_b07_01_blank_label_rejected_without_db_insert(admin_http_session, effective_base_url, db):
    before = db.count_rows("HubButtons")
    resp = http_create_button(admin_http_session, effective_base_url, label="   ")
    assert resp.status_code in (200, 400)
    assert db.count_rows("HubButtons") == before, "Blank label must not insert a HubButton row"


def test_b07_02_overlength_label_exceeding_150_chars_handled_without_500(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    overlong = unique_prefix + ("A" * 220)
    resp = http_create_button(admin_http_session, effective_base_url, label=overlong)
    assert resp.status_code < 500, f"Overlength label triggered server error {resp.status_code}"
    # Clean up if truncated & saved rather than rejected
    cleanup_registry.register_prefix(unique_prefix)
    row = db.get_button_and_page_by_label(overlong)
    if row is not None:
        cleanup_registry.register_button(int(row["Id"]))


def test_b07_03_vietnamese_diacritics_produce_clean_ascii_slug(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}Đoàn - Hội Đặc Biệt & 100%"
    resp = http_create_button(admin_http_session, effective_base_url, label=label)
    assert resp.status_code == 200
    row = db.get_button_and_page_by_label(label)
    assert row is not None
    cleanup_registry.register_button(int(row["Id"]))
    slug = str(row["Slug"])
    assert re.fullmatch(r"[a-z0-9-]+", slug), f"Slug contains non-ASCII/invalid chars: {slug}"
    assert "doan-hoi-dac-biet-100" in slug


def test_b07_04_duplicate_button_labels_disambiguate_unique_slugs(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    dup_label = f"{unique_prefix}Trùng Tên"
    r1 = http_create_button(admin_http_session, effective_base_url, label=dup_label)
    r2 = http_create_button(admin_http_session, effective_base_url, label=dup_label)
    assert r1.status_code == 200 and r2.status_code == 200

    rows = db.query(
        "SELECT b.Id, p.Slug FROM dbo.HubButtons b "
        "INNER JOIN dbo.DynamicPages p ON p.HubButtonId = b.Id "
        "WHERE b.Label = ? ORDER BY b.Id",
        (dup_label,),
    )
    assert len(rows) == 2, f"Expected 2 disambiguated buttons, got {len(rows)}"
    for r in rows:
        cleanup_registry.register_button(int(r["Id"]))
    assert rows[0]["Slug"] != rows[1]["Slug"], "Duplicate labels must generate distinct slugs"


def test_b07_05_unknown_style_variant_does_not_500(
    admin_http_session, effective_base_url, unique_prefix, cleanup_registry, db
):
    label = f"{unique_prefix}BadVariant"
    resp = http_create_button(
        admin_http_session,
        effective_base_url,
        label=label,
        style_variant="invalid-gradient-xyz",
    )
    assert resp.status_code < 500
    row = db.get_button_and_page_by_label(label)
    if row is not None:
        cleanup_registry.register_button(int(row["Id"]))
