document.addEventListener('click', function (event) {
    var target = event.target.closest('[data-confirm]');

    if (!target) {
        return;
    }

    if (!window.confirm(target.getAttribute('data-confirm'))) {
        event.preventDefault();
    }
});

// Automatic CSRF Token Injection for all forms
document.addEventListener('DOMContentLoaded', function () {
    var csrfMeta = document.querySelector('meta[name="csrf-token"]');
    if (csrfMeta) {
        var token = csrfMeta.getAttribute('content');
        if (token) {
            document.querySelectorAll('form[method="post"], form[method="POST"]').forEach(function (form) {
                if (!form.querySelector('input[name="_csrf_token"]')) {
                    var input = document.createElement('input');
                    input.type = 'hidden';
                    input.name = '_csrf_token';
                    input.value = token;
                    form.prepend(input);
                }
            });
        }
    }
});

// ── Zoom (Ctrl + / Ctrl - / Ctrl 0 / Ctrl+Wheel) & Fullscreen (F11) ─────────
(function () {
    var IS_MOBILE = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
    var ZOOM_KEY = IS_MOBILE ? 'sr_app_zoom_mobile_v1' : 'sr_app_zoom_v2';
    var DEFAULT_ZOOM = IS_MOBILE ? 1.0 : 0.6;
    var MIN_ZOOM = 0.4;
    var MAX_ZOOM = 1.8;
    var STEP = 0.1;
    var toastTimer = null;

    function getSavedZoom() {
        var raw = parseFloat(localStorage.getItem(ZOOM_KEY));
        if (isNaN(raw) || raw < MIN_ZOOM || raw > MAX_ZOOM) return DEFAULT_ZOOM;
        return Math.round(raw * 100) / 100;
    }

    function updateZoomLabel(z) {
        var lbl = document.getElementById('zoomResetBtn');
        if (lbl) {
            lbl.textContent = Math.round(z * 100) + '%';
        }
    }

    function showToast(text) {
        var toast = document.getElementById('srZoomToast');
        if (!toast) {
            toast = document.createElement('div');
            toast.id = 'srZoomToast';
            toast.style.cssText =
                'position:fixed;right:20px;bottom:20px;z-index:9999;' +
                'background:var(--primary);color:#ffffff;padding:8px 16px;' +
                'border-radius:999px;font-size:13px;font-weight:800;' +
                'box-shadow:0 6px 18px rgba(0,0,0,0.28);pointer-events:none;' +
                'transition:opacity 0.2s ease;';
            document.body.appendChild(toast);
        }
        toast.textContent = text;
        toast.style.opacity = '1';
        clearTimeout(toastTimer);
        toastTimer = setTimeout(function () {
            toast.style.opacity = '0';
        }, 1200);
    }

    // ── Dual Theme Switcher (White + Tomato / Charcoal + Red) ────────────────
    var THEME_KEY = 'sr_app_theme_v1';

    function normalizeTheme(t) {
        return t === 'charcoal' ? 'charcoal' : 'white';
    }

    function syncThemeButtons(theme) {
        document.querySelectorAll('.theme-btn[data-theme-choice]').forEach(function (btn) {
            var isMatch = btn.getAttribute('data-theme-choice') === theme;
            btn.classList.toggle('active', isMatch);
            btn.setAttribute('aria-pressed', isMatch ? 'true' : 'false');
        });
    }

    function applyTheme(theme, announce) {
        var clean = normalizeTheme(theme);
        document.documentElement.setAttribute('data-theme', clean);
        localStorage.setItem(THEME_KEY, clean);
        syncThemeButtons(clean);
        if (window.AndroidTheme && window.AndroidTheme.setTheme) {
            try { window.AndroidTheme.setTheme(clean); } catch (e) {}
        }
        if (announce) {
            showToast(clean === 'charcoal' ? 'Charcoal + Red' : 'Cream + Tomato');
        }
    }

    window.srGetTheme = function () {
        return normalizeTheme(localStorage.getItem(THEME_KEY) || 'white');
    };

    window.srSetTheme = function (theme) {
        applyTheme(theme, true);
    };

    window.srToggleTheme = function () {
        var next = window.srGetTheme() === 'charcoal' ? 'white' : 'charcoal';
        applyTheme(next, true);
    };

    applyTheme(window.srGetTheme(), false);

    function applyZoom(z, announce) {
        z = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Math.round(z * 100) / 100));
        document.documentElement.style.setProperty('--app-zoom', String(z));
        document.documentElement.style.zoom = String(z);
        localStorage.setItem(ZOOM_KEY, String(z));
        updateZoomLabel(z);
        if (announce) {
            showToast('Zoom: ' + Math.round(z * 100) + '%');
        }
    }

    window.srZoomIn = function () {
        applyZoom(getSavedZoom() + STEP, true);
    };
    window.srZoomOut = function () {
        applyZoom(getSavedZoom() - STEP, true);
    };
    window.srZoomReset = function () {
        applyZoom(DEFAULT_ZOOM, true);
    };

    window.srToggleFullscreen = function () {
        if (window.pywebview && window.pywebview.api && window.pywebview.api.toggle_fullscreen) {
            window.pywebview.api.toggle_fullscreen().then(function (isFs) {
                var btn = document.getElementById('fullscreenBtn');
                if (btn) btn.classList.toggle('is-fs', !!isFs);
                showToast(isFs ? 'Fullscreen ON (F11 / Esc)' : 'Fullscreen OFF');
            });
            return;
        }
        if (!document.fullscreenElement) {
            document.documentElement.requestFullscreen().catch(function () {});
        } else {
            document.exitFullscreen().catch(function () {});
        }
    };

    // Apply immediately to prevent flicker
    applyZoom(getSavedZoom(), false);

    document.addEventListener('DOMContentLoaded', function () {
        updateZoomLabel(getSavedZoom());
        syncThemeButtons(window.srGetTheme());
    });

    document.addEventListener('fullscreenchange', function () {
        var btn = document.getElementById('fullscreenBtn');
        if (btn) btn.classList.toggle('is-fs', !!document.fullscreenElement);
    });

    document.addEventListener('keydown', function (e) {
        if (e.ctrlKey || e.metaKey) {
            if (e.key === '+' || e.key === '=' || e.code === 'NumpadAdd') {
                e.preventDefault();
                window.srZoomIn();
                return;
            }
            if (e.key === '-' || e.key === '_' || e.code === 'NumpadSubtract') {
                e.preventDefault();
                window.srZoomOut();
                return;
            }
            if (e.key === '0' || e.code === 'Numpad0') {
                e.preventDefault();
                window.srZoomReset();
                return;
            }
        }
        if (e.key === 'F11') {
            e.preventDefault();
            window.srToggleFullscreen();
        } else if (e.key === 'Escape' && window.pywebview && window.pywebview.api && window.pywebview.api.exit_fullscreen) {
            window.pywebview.api.exit_fullscreen();
        }
    });

    window.addEventListener('wheel', function (e) {
        if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            if (e.deltaY < 0) {
                window.srZoomIn();
            } else if (e.deltaY > 0) {
                window.srZoomOut();
            }
        }
    }, { passive: false });
})();
