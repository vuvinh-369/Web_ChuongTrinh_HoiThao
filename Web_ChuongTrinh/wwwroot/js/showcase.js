(() => {
    'use strict';

    const root = document.querySelector('[data-slideshow]');
    if (!root) {
        return;
    }

    const viewport = root.querySelector('[data-slide-viewport]');
    const track = root.querySelector('[data-slide-track]');
    const slides = Array.from(root.querySelectorAll('[data-slide-index]'));
    const dots = Array.from(root.querySelectorAll('[data-slide-to]'));
    const prevBtn = root.querySelector('[data-slide-prev]');
    const nextBtn = root.querySelector('[data-slide-next]');

    if (slides.length === 0) {
        return;
    }

    let current = slides.findIndex((slide) => slide.classList.contains('is-active'));
    if (current < 0) {
        current = 0;
    }

    let autoplayTimer = null;
    let suppressNextClick = false;
    let pointerStartX = null;
    let pointerStartY = null;

    const autoplayAttr = Number.parseInt(root.getAttribute('data-autoplay-ms') || '7500', 10);
    const autoplayMs = Number.isFinite(autoplayAttr) && autoplayAttr >= 2000 ? autoplayAttr : 7500;
    const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function syncSlideClasses() {
        slides.forEach((slide, idx) => {
            const active = idx === current;
            slide.classList.toggle('is-active', active);
            slide.classList.toggle('active', active);
            slide.setAttribute('data-active', active ? 'true' : 'false');
            slide.setAttribute('aria-hidden', active ? 'false' : 'true');
        });

        dots.forEach((dot, idx) => {
            const active = idx === current;
            dot.classList.toggle('is-active', active);
            dot.classList.toggle('active', active);
            dot.setAttribute('aria-selected', active ? 'true' : 'false');
            dot.setAttribute('aria-current', active ? 'true' : 'false');
        });

        if (track) {
            track.setAttribute('data-active-index', String(current));
        }
    }

    function stopAutoplay() {
        if (autoplayTimer !== null) {
            window.clearInterval(autoplayTimer);
            autoplayTimer = null;
        }
    }

    function startAutoplay() {
        stopAutoplay();
        if (slides.length <= 1 || reduceMotion) {
            return;
        }
        autoplayTimer = window.setInterval(() => {
            goTo(current + 1, false);
        }, autoplayMs);
    }

    function goTo(targetIndex, userTriggered) {
        if (slides.length <= 1) {
            current = 0;
            syncSlideClasses();
            return;
        }

        const total = slides.length;
        current = ((targetIndex % total) + total) % total;
        syncSlideClasses();

        if (userTriggered) {
            startAutoplay();
        }
    }

    if (prevBtn) {
        prevBtn.addEventListener('click', (event) => {
            event.preventDefault();
            goTo(current - 1, true);
        });
    }

    if (nextBtn) {
        nextBtn.addEventListener('click', (event) => {
            event.preventDefault();
            goTo(current + 1, true);
        });
    }

    dots.forEach((dot, idx) => {
        dot.addEventListener('click', (event) => {
            event.preventDefault();
            const parsed = Number.parseInt(dot.getAttribute('data-slide-to') || String(idx), 10);
            goTo(Number.isFinite(parsed) ? parsed : idx, true);
        });
    });

    slides.forEach((slide) => {
        const img = slide.querySelector('.slide-img');
        if (img) {
            img.addEventListener('error', () => {
                slide.classList.add('is-broken');
            });
            if (img.complete && img.naturalWidth === 0) {
                slide.classList.add('is-broken');
            }
        }

        const link = slide.querySelector('[data-slide-link]');
        if (link) {
            link.addEventListener('click', (event) => {
                if (suppressNextClick) {
                    event.preventDefault();
                    suppressNextClick = false;
                }
            });
        }
    });

    if (viewport && slides.length > 1) {
        viewport.addEventListener('touchstart', (event) => {
            if (event.touches.length !== 1) {
                return;
            }
            pointerStartX = event.touches[0].clientX;
            pointerStartY = event.touches[0].clientY;
            stopAutoplay();
        }, { passive: true });

        viewport.addEventListener('touchend', (event) => {
            if (pointerStartX === null || pointerStartY === null || event.changedTouches.length === 0) {
                pointerStartX = null;
                pointerStartY = null;
                startAutoplay();
                return;
            }

            const dx = event.changedTouches[0].clientX - pointerStartX;
            const dy = event.changedTouches[0].clientY - pointerStartY;
            pointerStartX = null;
            pointerStartY = null;

            if (Math.abs(dx) >= 45 && Math.abs(dx) > Math.abs(dy) * 1.2) {
                suppressNextClick = true;
                window.setTimeout(() => {
                    suppressNextClick = false;
                }, 400);
                goTo(dx < 0 ? current + 1 : current - 1, true);
            } else {
                startAutoplay();
            }
        }, { passive: true });
    }

    document.addEventListener('keydown', (event) => {
        if (slides.length <= 1) {
            return;
        }
        const tag = event.target && event.target.tagName ? event.target.tagName.toUpperCase() : '';
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
            return;
        }
        if (event.key === 'ArrowRight') {
            goTo(current + 1, true);
        } else if (event.key === 'ArrowLeft') {
            goTo(current - 1, true);
        }
    });

    root.addEventListener('mouseenter', stopAutoplay);
    root.addEventListener('mouseleave', startAutoplay);
    root.addEventListener('focusin', stopAutoplay);
    root.addEventListener('focusout', startAutoplay);

    syncSlideClasses();
    startAutoplay();
})();
