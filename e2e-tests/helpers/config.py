"""Configuration, viewport definitions, and local browser discovery.

All symbols here are strictly side-effect-free at import time so
``pytest --collect-only -q`` succeeds offline without a live app or DB.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

DEFAULT_BASE_URL = "http://localhost:5190"
DEFAULT_ADMIN_USER = "admin"
DEFAULT_ADMIN_PASS = "Admin@123456"
DEFAULT_SQL_SERVER = r"DESKTOP-C5LJ9BM\SQL2025_DEV"
DEFAULT_SQL_DB = "Web_ChuongTrinh_VKIT"
DEFAULT_SCREENSHOT_DIR = str(Path(__file__).resolve().parent.parent / "artifacts" / "screenshots")

LANDSCAPE_VIEWPORTS: list[tuple[str, int, int]] = [
    ("tablet_1024x768", 1024, 768),
    ("tablet_1280x800", 1280, 800),
    ("mobile_844x390", 844, 390),
    ("pc_1440x900", 1440, 900),
]

PRIMARY_SCREENSHOT_VIEWPORT: tuple[str, int, int] = ("tablet_1280x800", 1280, 800)

EXPECTED_DB_TABLES: tuple[str, ...] = (
    "AdminUsers",
    "HomeSlides",
    "HubButtons",
    "DynamicPages",
    "PageBlocks",
)


@dataclass(frozen=True)
class E2EConfig:
    base_url: str = DEFAULT_BASE_URL
    admin_user: str = DEFAULT_ADMIN_USER
    admin_pass: str = DEFAULT_ADMIN_PASS
    sql_server: str = DEFAULT_SQL_SERVER
    sql_db: str = DEFAULT_SQL_DB
    browser_path: Optional[str] = None
    headed: bool = False
    capture_screenshots: bool = False
    screenshot_dir: str = DEFAULT_SCREENSHOT_DIR
    all_viewports: bool = False
    slow_mo_ms: int = 0


def load_config_from_env(**overrides: object) -> E2EConfig:
    base_url = str(
        overrides.get("base_url")
        or os.environ.get("E2E_BASE_URL")
        or os.environ.get("BASE_URL")
        or DEFAULT_BASE_URL
    ).rstrip("/")
    admin_user = str(
        overrides.get("admin_user")
        or os.environ.get("E2E_ADMIN_USER")
        or DEFAULT_ADMIN_USER
    )
    admin_pass = str(
        overrides.get("admin_pass")
        or os.environ.get("E2E_ADMIN_PASS")
        or DEFAULT_ADMIN_PASS
    )
    sql_server = str(
        overrides.get("sql_server")
        or os.environ.get("E2E_SQL_SERVER")
        or DEFAULT_SQL_SERVER
    )
    sql_db = str(
        overrides.get("sql_db")
        or os.environ.get("E2E_SQL_DB")
        or DEFAULT_SQL_DB
    )
    browser_path_raw = overrides.get("browser_path") or os.environ.get("E2E_BROWSER_PATH")
    browser_path = str(browser_path_raw) if browser_path_raw else None
    headed = bool(overrides.get("headed", os.environ.get("E2E_HEADED", "").lower() in ("1", "true", "yes")))
    capture_screenshots = bool(
        overrides.get(
            "capture_screenshots",
            os.environ.get("E2E_CAPTURE_SCREENSHOTS", "").lower() in ("1", "true", "yes"),
        )
    )
    screenshot_dir = str(
        overrides.get("screenshot_dir")
        or os.environ.get("E2E_SCREENSHOT_DIR")
        or DEFAULT_SCREENSHOT_DIR
    )
    all_viewports = bool(
        overrides.get(
            "all_viewports",
            os.environ.get("E2E_ALL_VIEWPORTS", "").lower() in ("1", "true", "yes"),
        )
    )
    return E2EConfig(
        base_url=base_url,
        admin_user=admin_user,
        admin_pass=admin_pass,
        sql_server=sql_server,
        sql_db=sql_db,
        browser_path=browser_path,
        headed=headed,
        capture_screenshots=capture_screenshots,
        screenshot_dir=screenshot_dir,
        all_viewports=all_viewports,
    )


def resolve_browser_executable(explicit_path: Optional[str] = None) -> tuple[Optional[str], Optional[str]]:
    """Return ``(executable_path, channel)`` preferring local Chrome/Edge binaries.

    Avoids requiring ``playwright install chromium`` when system Chrome or Edge
    is present on Windows.
    """
    candidates: list[str] = []
    if explicit_path:
        candidates.append(explicit_path)
    env_path = os.environ.get("E2E_BROWSER_PATH")
    if env_path:
        candidates.append(env_path)

    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates.extend(
        [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
    )
    if local_app_data:
        candidates.extend(
            [
                str(Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(local_app_data) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
            ]
        )

    for cmd in ("chrome", "msedge", "chromium"):
        found = shutil.which(cmd)
        if found:
            candidates.append(found)

    for cand in candidates:
        if cand and Path(cand).is_file():
            return str(Path(cand)), None

    return None, "msedge"
