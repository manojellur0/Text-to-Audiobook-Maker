"""Global CSS, theme synchronization, and reusable UI helper components."""

from nicegui import ui

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
    --brand-primary: #6366f1;
    --brand-secondary: #8b5cf6;
}

body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background-color: #f8fafc;
    color: #0f172a;
}

body.body--dark {
    background-color: #0b1120 !important;
    color: #f1f5f9 !important;
}

/* Header styling (overrides Quasar's default primary q-header background) */
.app-header {
    background-color: rgba(255, 255, 255, 0.92) !important;
    color: #0f172a !important;
    border-bottom: 1px solid #e2e8f0 !important;
    backdrop-filter: blur(12px);
}

body.body--dark .app-header,
html.dark .app-header {
    background-color: rgba(15, 23, 42, 0.92) !important;
    color: #f1f5f9 !important;
    border-bottom: 1px solid #1e293b !important;
}

/* Sidebar drawer styling */
.app-drawer {
    background-color: #f8fafc !important;
    color: #1e293b !important;
    border-right: 1px solid #e2e8f0 !important;
}

body.body--dark .app-drawer,
html.dark .app-drawer {
    background-color: #0f172a !important;
    color: #e2e8f0 !important;
    border-right: 1px solid #1e293b !important;
}

/* Ensure Quasar cards respect theme cleanly */
body.body--dark .q-card.app-surface {
    background-color: #1e293b !important;
    color: #f1f5f9 !important;
    border-color: #334155 !important;
}

.app-card {
    border-radius: 16px;
    transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.app-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 12px 28px -8px rgba(99, 102, 241, 0.16);
}

.stat-card {
    border-radius: 16px;
    transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.stat-card:hover {
    transform: translateY(-3px);
    box-shadow: 0 14px 30px -10px rgba(99, 102, 241, 0.22);
}

.nav-item {
    border-radius: 12px;
    transition: background-color 0.15s ease, color 0.15s ease;
}

.gradient-hero {
    background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 55%, #9333ea 100%) !important;
    color: #ffffff !important;
}

.soft-scroll::-webkit-scrollbar {
    width: 6px;
    height: 6px;
}
.soft-scroll::-webkit-scrollbar-thumb {
    background: rgba(148, 163, 184, 0.4);
    border-radius: 9999px;
}
</style>
<script>
(function() {
    function syncDarkClass() {
        const isDark = document.body && document.body.classList.contains('body--dark');
        document.documentElement.classList.toggle('dark', !!isDark);
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function() {
            syncDarkClass();
            new MutationObserver(syncDarkClass).observe(document.body, { attributes: true, attributeFilter: ['class'] });
        });
    } else {
        syncDarkClass();
        new MutationObserver(syncDarkClass).observe(document.body, { attributes: true, attributeFilter: ['class'] });
    }
})();
</script>
"""


def inject_styles() -> None:
    """Inject global typography, color, dark-mode sync, and animation styles."""
    ui.colors(
        primary="#6366f1",
        secondary="#8b5cf6",
        accent="#ec4899",
        positive="#10b981",
        negative="#ef4444",
        warning="#f59e0b",
        info="#3b82f6",
    )
    ui.add_head_html(CUSTOM_CSS)


def notify_success(message: str) -> None:
    ui.notify(message, type="positive", position="top-right", timeout=3500)


def notify_error(message: str) -> None:
    ui.notify(message, type="negative", position="top-right", timeout=5000)


def notify_info(message: str) -> None:
    ui.notify(message, type="info", position="top-right", timeout=3500)


def notify_warning(message: str) -> None:
    ui.notify(message, type="warning", position="top-right", timeout=4500)
