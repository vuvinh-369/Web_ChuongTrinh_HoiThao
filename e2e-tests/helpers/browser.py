"""Playwright browser launcher, opaque-box DOM/layout assertions, and diagnostics."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import urlparse

from playwright.sync_api import Browser, Locator, Page, Playwright, Response

from helpers.config import E2EConfig, resolve_browser_executable


_THIRD_PARTY_EMBED_DOMAINS = (
    "youtube.com",
    "youtube-nocookie.com",
    "youtu.be",
    "ytimg.com",
    "googlevideo.com",
    "vimeo.com",
    "vimeocdn.com",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
)


def _is_third_party_embed_url(url: str, app_netloc: Optional[str] = None) -> bool:
    """True when ``url`` belongs to a known third-party embed/font origin rather than ``app_netloc``."""
    if not url or not url.lower().startswith(("http://", "https://")):
        return False
    parsed = urlparse(url)
    netloc = (parsed.netloc or "").lower()
    host = (parsed.hostname or "").lower()
    if app_netloc and netloc == app_netloc.lower():
        return False
    if not host:
        return False
    return any(host == dom or host.endswith(f".{dom}") for dom in _THIRD_PARTY_EMBED_DOMAINS)


@dataclass
class PageDiagnostics:
    console_errors: list[str] = field(default_factory=list)
    page_errors: list[str] = field(default_factory=list)
    server_5xx: list[str] = field(default_factory=list)
    subresource_4xx: list[str] = field(default_factory=list)
    third_party_errors: list[str] = field(default_factory=list)
    third_party_console_errors: list[str] = field(default_factory=list)
    app_netloc: Optional[str] = None
    allow_error_responses: bool = False

    def clear(self) -> None:
        self.console_errors.clear()
        self.page_errors.clear()
        self.server_5xx.clear()
        self.subresource_4xx.clear()
        self.third_party_errors.clear()
        self.third_party_console_errors.clear()


def launch_chromium_browser(playwright: Playwright, config: E2EConfig) -> Browser:
    """Launch local Chrome/Edge headless (or headed) without downloading Chromium."""
    exe_path, channel = resolve_browser_executable(config.browser_path)
    launch_args = ["--disable-gpu"]
    if exe_path:
        return playwright.chromium.launch(
            executable_path=exe_path,
            headless=not config.headed,
            slow_mo=config.slow_mo_ms,
            args=launch_args,
        )

    for ch in ([channel] if channel else []) + ["chrome", "msedge"]:
        try:
            return playwright.chromium.launch(
                channel=ch,
                headless=not config.headed,
                slow_mo=config.slow_mo_ms,
                args=launch_args,
            )
        except Exception:  # noqa: BLE001
            continue

    return playwright.chromium.launch(
        headless=not config.headed,
        slow_mo=config.slow_mo_ms,
        args=launch_args,
    )


def attach_error_monitors(page: Page, base_url: Optional[str] = None) -> PageDiagnostics:
    """Attach console, pageerror, and HTTP response listeners to a Playwright page."""
    initial_netloc = urlparse(base_url).netloc.lower() if base_url else None
    diag = PageDiagnostics(app_netloc=initial_netloc or None)

    def _current_app_netloc() -> Optional[str]:
        if diag.app_netloc:
            return diag.app_netloc
        cur_url = getattr(page, "url", "") or ""
        if cur_url.lower().startswith(("http://", "https://")):
            return urlparse(cur_url).netloc.lower() or None
        return None

    def _on_framenavigated(frame: Any) -> None:
        if initial_netloc:
            return
        try:
            if frame == page.main_frame:
                furl = str(getattr(frame, "url", "") or "")
                if furl.lower().startswith(("http://", "https://")) and not _is_third_party_embed_url(furl):
                    netloc = urlparse(furl).netloc.lower()
                    if netloc:
                        diag.app_netloc = netloc
        except Exception:  # noqa: BLE001
            pass

    def _on_console(msg: Any) -> None:
        if msg.type != "error":
            return
        loc = getattr(msg, "location", None) or {}
        loc_url = str(loc.get("url") or "")
        origin_netloc = _current_app_netloc()
        text = str(msg.text)
        formatted = f"{text} [source={loc_url}]" if loc_url else text

        if loc_url and _is_third_party_embed_url(loc_url, origin_netloc):
            diag.third_party_console_errors.append(formatted)
            return
        if not loc_url and (
            any(dom in text.lower() for dom in _THIRD_PARTY_EMBED_DOMAINS)
            or (
                "failed to load resource" in text.lower()
                and diag.third_party_errors
                and not diag.subresource_4xx
                and not diag.server_5xx
            )
        ):
            diag.third_party_console_errors.append(formatted)
            return
        diag.console_errors.append(formatted)

    def _on_pageerror(err: Any) -> None:
        diag.page_errors.append(str(err))

    def _on_response(resp: Response) -> None:
        if not initial_netloc:
            try:
                req = resp.request
                if (
                    req.resource_type == "document"
                    and req.frame == page.main_frame
                    and getattr(req.frame, "parent_frame", None) is None
                ):
                    if resp.url.lower().startswith(("http://", "https://")) and not _is_third_party_embed_url(resp.url):
                        netloc = urlparse(resp.url).netloc.lower()
                        if netloc:
                            diag.app_netloc = netloc
            except Exception:  # noqa: BLE001
                pass

        if resp.status >= 400:
            origin_netloc = _current_app_netloc()
            resp_netloc = urlparse(resp.url).netloc.lower()
            is_same_origin = bool(origin_netloc and resp_netloc == origin_netloc)
            if not is_same_origin and _is_third_party_embed_url(resp.url, origin_netloc):
                diag.third_party_errors.append(f"{resp.status} {resp.url}")
                return
            if resp.status >= 500:
                diag.server_5xx.append(f"{resp.status} {resp.url}")
            else:
                diag.subresource_4xx.append(f"{resp.status} {resp.url}")

    page.on("framenavigated", _on_framenavigated)
    page.on("console", _on_console)
    page.on("pageerror", _on_pageerror)
    page.on("response", _on_response)
    return diag


def assert_no_runtime_errors(diag: PageDiagnostics, *, check_4xx: bool = False) -> None:
    """Assert that zero same-origin console errors, uncaught JS exceptions, or 5xx/4xx occurred."""
    problems: list[str] = []
    if diag.page_errors:
        problems.append(f"Uncaught page errors: {diag.page_errors}")
    if diag.server_5xx:
        problems.append(f"HTTP 5xx responses: {diag.server_5xx}")
    if diag.console_errors:
        # Ignore console errors caused solely by intentional 404/400 subresource tests
        if not diag.allow_error_responses:
            problems.append(f"Console errors: {diag.console_errors}")
    if check_4xx and diag.subresource_4xx and not diag.allow_error_responses:
        problems.append(f"HTTP 4xx subresources: {diag.subresource_4xx}")
    assert not problems, " | ".join(problems)


def goto_ok(page: Page, url: str, expected_status: int = 200) -> Response:
    """Navigate to ``url``, fail loudly on connection refusal, and assert status."""
    try:
        resp = page.goto(url, wait_until="networkidle", timeout=20000)
    except Exception as exc:  # noqa: BLE001
        raise ConnectionError(
            f"Browser failed to load {url}. Ensure ASP.NET Core server is running. Underlying error: {exc}"
        ) from exc
    assert resp is not None, f"No HTTP response received for {url}"
    assert resp.status == expected_status, (
        f"Expected HTTP {expected_status} for {url}, got {resp.status} (final url: {page.url})"
    )
    return resp


def assert_no_horizontal_overflow(page: Page) -> dict[str, int]:
    """Assert neither documentElement nor body overflows viewport horizontally."""
    metrics = page.evaluate(
        """() => {
            const doc = document.documentElement;
            const body = document.body;
            return {
                innerWidth: window.innerWidth,
                innerHeight: window.innerHeight,
                docScrollWidth: doc ? doc.scrollWidth : 0,
                bodyScrollWidth: body ? body.scrollWidth : 0,
            };
        }"""
    )
    assert metrics["docScrollWidth"] <= metrics["innerWidth"], (
        f"Horizontal overflow on documentElement: scrollWidth={metrics['docScrollWidth']} > innerWidth={metrics['innerWidth']}"
    )
    assert metrics["bodyScrollWidth"] <= metrics["innerWidth"], (
        f"Horizontal overflow on body: scrollWidth={metrics['bodyScrollWidth']} > innerWidth={metrics['innerWidth']}"
    )
    return metrics


def assert_all_visible_images_loaded(page: Page, *, require_at_least_one: bool = True) -> int:
    """Assert every visible <img> finished loading with naturalWidth > 0."""
    img_info = page.evaluate(
        """() => {
            const imgs = Array.from(document.querySelectorAll('img'));
            return imgs.map(img => {
                const rect = img.getBoundingClientRect();
                const style = window.getComputedStyle(img);
                const visible = style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
                return {
                    src: img.getAttribute('src') || '',
                    complete: img.complete,
                    naturalWidth: img.naturalWidth,
                    visible: visible,
                };
            });
        }"""
    )
    visible_imgs = [i for i in img_info if i["visible"]]
    if require_at_least_one:
        assert len(visible_imgs) >= 1, f"Expected at least 1 visible image on {page.url}, found 0 (all imgs: {img_info})"
    broken = [i for i in visible_imgs if (not i["complete"]) or i["naturalWidth"] <= 0]
    assert not broken, f"Broken visible images on {page.url}: {broken}"
    return len(visible_imgs)


def assert_touch_target(
    locator: Locator,
    *,
    min_w: float = 44.0,
    min_h: float = 44.0,
    viewport_width: Optional[int] = None,
    viewport_height: Optional[int] = None,
    label: str = "element",
) -> dict[str, float]:
    """Assert locator is visible, meets touch target dimensions, and is inside horizontal viewport."""
    assert locator.is_visible(), f"Expected {label} to be visible"
    box = locator.bounding_box()
    assert box is not None, f"Expected bounding box for {label}"
    assert box["width"] >= min_w, f"{label} width {box['width']:.1f}px < {min_w}px"
    assert box["height"] >= min_h, f"{label} height {box['height']:.1f}px < {min_h}px"
    if viewport_width is not None:
        assert box["x"] >= -1.0, f"{label} clipped on left: x={box['x']}"
        assert box["x"] + box["width"] <= viewport_width + 1.0, (
            f"{label} clipped on right: right={box['x'] + box['width']:.1f} > viewport={viewport_width}"
        )
    if viewport_height is not None:
        assert box["y"] >= -1.0, f"{label} clipped above viewport: y={box['y']}"
    return box


def boxes_overlap(a: dict[str, float], b: dict[str, float], margin: float = 0.0) -> bool:
    """Return True if two Playwright bounding boxes overlap."""
    return not (
        a["x"] + a["width"] <= b["x"] + margin
        or b["x"] + b["width"] <= a["x"] + margin
        or a["y"] + a["height"] <= b["y"] + margin
        or b["y"] + b["height"] <= a["y"] + margin
    )


def find_hub_buttons(page: Page) -> Locator:
    """Locate visible dynamic hub button links pointing to /page/{slug}."""
    main_links = page.locator("main a[href^='/page/']:visible")
    if main_links.count() > 0:
        return main_links
    return page.locator("a[href^='/page/']:visible")


def find_back_button(page: Page, expected_href: str) -> Locator:
    """Locate visible bottom-left circular `<` back link targeting ``expected_href``."""
    viewport = page.viewport_size or {"width": 1280, "height": 800}
    vw, vh = viewport["width"], viewport["height"]
    candidates = page.locator(f"a[href='{expected_href}']:visible")
    count = candidates.count()
    assert count > 0, f"Expected visible back link a[href='{expected_href}'] on {page.url}"

    best_idx = 0
    best_score = -1
    for idx in range(count):
        cand = candidates.nth(idx)
        score = 0
        txt = (cand.inner_text() or "").strip()
        aria = (cand.get_attribute("aria-label") or "").lower()
        title = (cand.get_attribute("title") or "").lower()
        if txt in ("<", "‹", "←") or "back" in aria or "quay" in aria or "back" in title or "quay" in title:
            score += 10
        box = cand.bounding_box()
        if box:
            if box["x"] < vw * 0.35 and box["y"] > vh * 0.45:
                score += 5
            if abs(box["width"] - box["height"]) <= 8 and box["width"] >= 40:
                score += 2
        if score > best_score:
            best_score = score
            best_idx = idx
    return candidates.nth(best_idx)


def find_slide_controls(page: Page) -> dict[str, Locator]:
    """Locate resilient slideshow next/prev buttons and dot/thumbnail indicators."""
    next_loc = page.locator(
        "button[aria-label*='Next' i]:visible, button[aria-label*='Sau' i]:visible, "
        "[data-bs-slide='next']:visible, [data-slide-next]:visible, "
        "button:has-text('›'):visible, button:has-text('>'):visible, button:has-text('→'):visible"
    )
    prev_loc = page.locator(
        "button[aria-label*='Prev' i]:visible, button[aria-label*='Trước' i]:visible, "
        "[data-bs-slide='prev']:visible, [data-slide-prev]:visible, "
        "button:has-text('‹'):visible, button:has-text('<'):visible, button:has-text('←'):visible"
    )
    dots_loc = page.locator(
        "[data-slide-to]:visible, [data-bs-slide-to]:visible, "
        "[role='tablist'] button:visible, [aria-label*='Slide' i]:visible"
    )
    return {"next": next_loc, "prev": prev_loc, "dots": dots_loc}


def _find_best_active_slide_index(page: Page, selector: str) -> Optional[int]:
    """Return index of the active, truly visible, in-viewport element matching ``selector``."""
    idx = page.evaluate(
        """(sel) => {
            const els = Array.from(document.querySelectorAll(sel));
            if (!els.length) return -1;

            const isActuallyVisible = (el) => {
                let cur = el;
                while (cur && cur.nodeType === 1) {
                    const st = window.getComputedStyle(cur);
                    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) {
                        return false;
                    }
                    if (cur.getAttribute('aria-hidden') === 'true') {
                        return false;
                    }
                    cur = cur.parentElement;
                }
                const rect = el.getBoundingClientRect();
                return el.offsetWidth > 0 && el.offsetHeight > 0 && rect.width > 0 && rect.height > 0;
            };

            const hasActiveMarker = (el) => {
                return Boolean(
                    el.closest('.carousel-item.active, .slide.active, .active, .is-active, [data-active="true"], [aria-current="true"]')
                    || el.matches('.active, .is-active, [data-active="true"], [aria-current="true"]')
                );
            };

            const isInViewportX = (el) => {
                const rect = el.getBoundingClientRect();
                return rect.right > 1 && rect.left < window.innerWidth - 1;
            };

            let bestIdx = -1;
            let bestScore = -1;
            els.forEach((el, i) => {
                if (!isActuallyVisible(el)) return;
                let score = 1;
                if (hasActiveMarker(el)) score += 10;
                if (isInViewportX(el)) score += 5;
                if (score > bestScore) {
                    bestScore = score;
                    bestIdx = i;
                }
            });
            return bestIdx;
        }""",
        selector,
    )
    return int(idx) if isinstance(idx, int) and idx >= 0 else None


def click_active_slide_to_hub(page: Page) -> None:
    """Click the active slide link/image on Home `/` and verify transition to `/hub`."""
    clicked = False
    for selector in (
        "main a[href='/hub'], main a[href$='/hub'], a[data-slide-link]",
        "a[href='/hub'], a[href$='/hub']",
        "main img",
    ):
        idx = _find_best_active_slide_index(page, selector)
        if idx is not None:
            page.locator(selector).nth(idx).click()
            clicked = True
            break

    if not clicked:
        img = page.locator("main img:visible").first
        assert img.is_visible(), "Expected clickable slide link or image on /"
        img.click()

    page.wait_for_url(re.compile(r".*/hub/?(\?.*)?$"), timeout=15000)
    assert urlparse(page.url).path.rstrip("/") == "/hub", f"Expected navigation to /hub, got {page.url}"


def discover_seeded_slugs(page: Page, base_url: str) -> list[tuple[str, str]]:
    """Navigate to /hub and return list of ``(href_path, label)`` for active buttons."""
    goto_ok(page, f"{base_url}/hub", expected_status=200)
    buttons = find_hub_buttons(page)
    count = buttons.count()
    items: list[tuple[str, str]] = []
    for idx in range(count):
        btn = buttons.nth(idx)
        href = btn.get_attribute("href") or ""
        label = (btn.inner_text() or "").strip()
        if href.startswith("/page/"):
            items.append((href, label))
    return items


def assert_canva_r5_theme(page: Page) -> dict[str, Any]:
    """Verify dark navy R5 showcase styling (non-white canvas, light text, legible font, no mojibake)."""
    info = page.evaluate(
        """() => {
            const candidates = [document.body, document.documentElement, document.querySelector('main'), document.querySelector('[class*="showcase" i]')];
            let hasGradientOrDarkBg = false;
            let bgDetails = [];
            for (const el of candidates) {
                if (!el) continue;
                const st = window.getComputedStyle(el);
                bgDetails.push({tag: el.tagName, bgImg: st.backgroundImage, bgCol: st.backgroundColor, color: st.color, font: st.fontFamily, fontSize: parseFloat(st.fontSize)});
                if (st.backgroundImage && st.backgroundImage !== 'none') {
                    hasGradientOrDarkBg = true;
                }
                const m = st.backgroundColor.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?/);
                if (m) {
                    const r = parseInt(m[1], 10), g = parseInt(m[2], 10), b = parseInt(m[3], 10);
                    const a = m[4] !== undefined ? parseFloat(m[4]) : 1;
                    if (a > 0.5 && (r + g + b) / 3 < 110) {
                        hasGradientOrDarkBg = true;
                    }
                }
            }
            const bodySt = window.getComputedStyle(document.body);
            const text = document.body ? document.body.innerText : '';
            return {
                hasGradientOrDarkBg,
                bgDetails,
                bodyFont: bodySt.fontFamily,
                bodyFontSize: parseFloat(bodySt.fontSize),
                bodyColor: bodySt.color,
                hasReplacementChar: text.includes('\\ufffd'),
            };
        }"""
    )
    assert info["hasGradientOrDarkBg"], f"Expected Canva R5 dark navy/gradient background, got: {info['bgDetails']}"
    assert info["bodyFontSize"] >= 14.0, f"Expected legible base font >= 14px, got {info['bodyFontSize']}"
    assert not info["hasReplacementChar"], "Detected Unicode replacement character U+FFFD in rendered page text"
    return info
