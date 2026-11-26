"""Tier 1 — F13: SQL Server Provisioning & Seed (`DESKTOP-C5LJ9BM\\SQL2025_DEV`) (5 cases)."""

from __future__ import annotations

import pytest

from helpers.config import EXPECTED_DB_TABLES
from helpers.db import is_truthy_db_bool

pytestmark = pytest.mark.tier1


def test_f13_01_database_has_all_five_tables(db):
    tables = set(db.verify_tables_exist())
    missing = [t for t in EXPECTED_DB_TABLES if t not in tables]
    assert not missing, f"Missing expected SQL tables in {db.database}: {missing} (found: {sorted(tables)})"


def test_f13_02_seeded_admin_user_exists_with_hashed_password(db, e2e_config):
    users = db.get_admin_users()
    admin = next((u for u in users if str(u["Username"]).lower() == e2e_config.admin_user.lower()), None)
    assert admin is not None, f"Seeded admin '{e2e_config.admin_user}' missing from AdminUsers"
    assert is_truthy_db_bool(admin["IsActive"])
    assert str(admin["Role"]) == "Admin"
    pwd_hash = str(admin["PasswordHash"])
    assert pwd_hash and pwd_hash != e2e_config.admin_pass and len(pwd_hash) > 20, (
        "Admin PasswordHash must be salted/hashed, not plaintext"
    )


def test_f13_03_seeded_home_slides_present(db):
    slides = db.get_slides(active_only=True)
    assert len(slides) >= 2, f"Expected >= 2 seeded active HomeSlides, got {len(slides)}"


def test_f13_04_seeded_buttons_and_pages_one_to_one(db):
    buttons = db.get_buttons(active_only=True)
    assert len(buttons) >= 3, f"Expected >= 3 seeded active HubButtons, got {len(buttons)}"
    slugs = [str(b["Slug"]) for b in buttons if b.get("Slug")]
    assert len(slugs) == len(buttons), "Every seeded HubButton must have a linked DynamicPage"
    assert len(set(slugs)) == len(slugs), f"Duplicate slugs detected in DynamicPages: {slugs}"


def test_f13_05_seeded_page_blocks_cover_multiple_types(db):
    rows = db.query("SELECT DISTINCT BlockType FROM dbo.PageBlocks WHERE IsActive = 1")
    types = {str(r["BlockType"]) for r in rows}
    assert len(types) >= 2, f"Expected >= 2 distinct active BlockTypes in seeded PageBlocks, found {types}"
