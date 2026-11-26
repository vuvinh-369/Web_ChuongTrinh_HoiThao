"""Standalone & reusable screenshot capture runner for Agent-as-Judge visual audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Optional

from playwright.sync_api import Browser, sync_playwright

from helpers.auth import resolve_effective_base_url
from helpers.browser import (
    assert_all_visible_images_loaded,
    assert_no_horizontal_overflow,
    assert_no_runtime_errors,
    attach_error_monitors,
    discover_seeded_slugs,
    goto_ok,
    launch_chromium_browser,
)
from helpers.config import (
    DEFAULT_BASE_URL,
    DEFAULT_SCREENSHOT_DIR,
    LANDSCAPE_VIEWPORTS,
    PRIMARY_SCREENSHOT_VIEWPORT,
    E2EConfig,
)


def _capture_with_browser(
    browser: Browser,
    resolved_base: str,
    target_dir: Path,
    viewports: list[tuple[str, int, int]],
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    # Discover first active child page slug from /hub
    probe_ctx = browser.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
    try:
        probe_page = probe_ctx.new_page()
        slugs = discover_seeded_slugs(probe_page, resolved_base)
    finally:
        probe_ctx.close()
    assert slugs, f"Expected at least 1 active /page/{{slug}} button on {resolved_base}/hub"
    first_slug_path = slugs[0][0]

    routes = [
        ("home", "/"),
        ("hub", "/hub"),
        ("page", first_slug_path),
    ]

    for _vp_name, width, height in viewports:
        ctx = browser.new_context(
            viewport={"width": width, "height": height},
            ignore_https_errors=True,
        )
        page = ctx.new_page()
        diag = attach_error_monitors(page, base_url=resolved_base)
        try:
            for route_key, route_path in routes:
                diag.clear()
                goto_ok(page, f"{resolved_base}{route_path}", expected_status=200)
                overflow = assert_no_horizontal_overflow(page)
                img_count = assert_all_visible_images_loaded(page, require_at_least_one=(route_key == "home"))
                assert_no_runtime_errors(diag, check_4xx=True)

                filename = f"{route_key}_{width}x{height}.png"
                out_file = target_dir / filename
                page.screenshot(path=str(out_file), full_page=False)
                size_bytes = out_file.stat().st_size
                assert size_bytes > 5_000, f"Screenshot {out_file} unexpectedly tiny ({size_bytes} bytes)"
                results.append(
                    {
                        "route": route_path,
                        "viewport": f"{width}x{height}",
                        "file": str(out_file.resolve()),
                        "bytes": size_bytes,
                        "images_loaded": img_count,
                        "scrollWidth": overflow["docScrollWidth"],
                        "innerWidth": overflow["innerWidth"],
                    }
                )
        finally:
            ctx.close()

    return results


def capture_showcase_screenshots(
    base_url: str,
    out_dir: str | Path,
    *,
    browser_path: Optional[str] = None,
    all_viewports: bool = False,
    browser: Optional[Browser] = None,
) -> list[dict[str, Any]]:
    """Capture ``home``, ``hub``, and first active ``page`` screenshots for visual judging."""
    resolved_base = resolve_effective_base_url(base_url)
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    viewports = list(LANDSCAPE_VIEWPORTS) if all_viewports else [PRIMARY_SCREENSHOT_VIEWPORT]
    if browser is not None:
        return _capture_with_browser(browser, resolved_base, target_dir, viewports)

    cfg = E2EConfig(base_url=resolved_base, browser_path=browser_path)
    with sync_playwright() as pw:
        launched_browser = launch_chromium_browser(pw, cfg)
        try:
            return _capture_with_browser(launched_browser, resolved_base, target_dir, viewports)
        finally:
            launched_browser.close()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Capture landscape showcase screenshots of Web_ChuongTrinh for Agent-as-Judge evaluation."
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Target base URL (default: {DEFAULT_BASE_URL})")
    parser.add_argument("--out-dir", default=DEFAULT_SCREENSHOT_DIR, help="Output directory for PNG screenshots")
    parser.add_argument("--browser-path", default=None, help="Optional explicit path to chrome.exe or msedge.exe")
    parser.add_argument("--all-viewports", action="store_true", help="Capture all 4 landscape viewports instead of 1280x800 only")
    args = parser.parse_args(argv)

    captured = capture_showcase_screenshots(
        args.base_url,
        args.out_dir,
        browser_path=args.browser_path,
        all_viewports=args.all_viewports,
    )
    print(json.dumps(captured, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
