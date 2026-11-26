"""Tier 1 — F2: Slideshow / Gallery & Click Navigation to `/hub` (5 cases)."""

from __future__ import annotations

import pytest

from helpers.browser import (
    assert_all_visible_images_loaded,
    click_active_slide_to_hub,
    find_back_button,
    find_slide_controls,
    goto_ok,
)

pytestmark = pytest.mark.tier1


def test_f02_01_root_shows_multiple_seeded_slides_or_indicators(guest_page, effective_base_url, db):
    active_slides = db.get_slides(active_only=True)
    assert len(active_slides) >= 2, f"Expected >= 2 seeded active slides in DB, found {len(active_slides)}"

    goto_ok(guest_page, f"{effective_base_url}/")
    controls = find_slide_controls(guest_page)
    imgs_count = guest_page.locator("main img").count()
    assert imgs_count >= 2 or controls["dots"].count() >= 2 or controls["next"].count() >= 1, (
        "Expected multiple slide images or slideshow navigation controls on /"
    )


def _capture_slide_state(page) -> str:
    return str(
        page.evaluate(
            """() => {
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
                const isInViewportX = (el) => {
                    const rect = el.getBoundingClientRect();
                    return rect.right > 1 && rect.left < window.innerWidth - 1;
                };

                const imgs = Array.from(document.querySelectorAll('main img'));
                const visImg = imgs.find(i => isActuallyVisible(i) && isInViewportX(i)) || imgs.find(isActuallyVisible);

                const activeEls = Array.from(document.querySelectorAll(
                    'main .carousel-item.active, main .slide.active, main .active, main .is-active, main [data-active="true"], main [aria-current="true"], main [aria-selected="true"]'
                )).filter(el => {
                    const st = window.getComputedStyle(el);
                    return st.display !== 'none' && st.visibility !== 'hidden' && parseFloat(st.opacity) > 0 && el.getAttribute('aria-hidden') !== 'true';
                });
                const activeSig = activeEls.map(el => {
                    const img = el.tagName === 'IMG' ? el : el.querySelector('img');
                    const idx = el.parentElement ? Array.from(el.parentElement.children).indexOf(el) : -1;
                    return `${el.tagName}#${idx}:${img ? (img.getAttribute('src') || '') : ''}:${(el.innerText || '').trim()}`;
                }).join(';');

                const tracks = Array.from(document.querySelectorAll(
                    'main [class*="track" i], main [class*="slide" i], main [class*="carousel" i], main [data-slide-track]'
                )).map(el => {
                    const st = window.getComputedStyle(el);
                    return `${st.transform}|${Math.round(el.scrollLeft)}`;
                }).join(';');

                return JSON.stringify({
                    visSrc: visImg ? (visImg.getAttribute('src') || '') : '',
                    activeSig,
                    tracks,
                    mainText: (document.querySelector('main')?.innerText || '').trim(),
                });
            }"""
        )
    )


def test_f02_02_next_prev_controls_change_active_slide(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    controls = find_slide_controls(guest_page)
    assert controls["next"].count() >= 1, "Expected slideshow Next control button on /"

    before_state = _capture_slide_state(guest_page)
    controls["next"].first.click()
    guest_page.wait_for_timeout(450)
    after_state = _capture_slide_state(guest_page)
    assert before_state != after_state, "Clicking slideshow Next control did not change visible slide/state"

    if controls["prev"].count() >= 1:
        controls["prev"].first.click()
        guest_page.wait_for_timeout(450)
        prev_state = _capture_slide_state(guest_page)
        assert prev_state != after_state, "Clicking slideshow Prev control did not change visible slide/state"


def test_f02_03_slide_indicator_or_thumbnail_activates_slide(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    controls = find_slide_controls(guest_page)
    if controls["dots"].count() >= 2:
        controls["dots"].nth(1).click()
        guest_page.wait_for_timeout(400)
        assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
    else:
        thumbs = guest_page.locator("main button:has(img):visible, [data-slide-index]:visible")
        assert thumbs.count() >= 2, "Expected slide indicators or thumbnails on /"
        thumbs.nth(1).click()
        guest_page.wait_for_timeout(400)
        assert_all_visible_images_loaded(guest_page, require_at_least_one=True)


def test_f02_04_clicking_active_slide_navigates_to_hub(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
    click_active_slide_to_hub(guest_page)
    assert guest_page.locator("main a[href^='/page/']:visible, a[href^='/page/']:visible").count() >= 1


def test_f02_05_slideshow_interactive_after_back_from_hub(guest_page, effective_base_url):
    goto_ok(guest_page, f"{effective_base_url}/")
    click_active_slide_to_hub(guest_page)
    back = find_back_button(guest_page, "/")
    back.click()
    guest_page.wait_for_load_state("networkidle", timeout=15000)
    controls = find_slide_controls(guest_page)
    if controls["next"].count() >= 1:
        controls["next"].first.click()
        guest_page.wait_for_timeout(300)
    assert_all_visible_images_loaded(guest_page, require_at_least_one=True)
