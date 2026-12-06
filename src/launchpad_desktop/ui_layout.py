"""Qt-only helpers for status items and persistent split layouts."""
from html import escape

from PySide6.QtCore import QByteArray, QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QTableWidgetItem

from .ui_state import splitter_sizes, status_category


NAV_DEFAULT = (210, 950)
PPA_DEFAULT = (180, 470)
COLORS = {
    "success": "#27965e", "error": "#dc4646", "warning": "#d99b18",
    "pending": "#8b93a3", "running": "#3489d8", "neutral": "#78828d",
}
LABELS = {
    "success": "Bestätigter Erfolg", "error": "Fehler", "warning": "Hinweis / nicht abgeschlossen",
    "pending": "Wartend", "running": "In Bearbeitung", "neutral": "Neutraler Zustand",
}
_icons = {}


def _status_icon(category):
    if category not in _icons:
        pixmap = QPixmap(32, 32)
        pixmap.setDevicePixelRatio(2.0)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor("#737373"), 1))
            painter.setBrush(QColor(COLORS[category]))
            painter.drawEllipse(3, 3, 10, 10)
        finally:
            painter.end()
        _icons[category] = QIcon(pixmap)
    return _icons[category]


def status_item(mode, header, text, raw=None):
    item = QTableWidgetItem(str(text))
    category = status_category(mode, header, str(text) if raw is None else raw)
    if category:
        item.setIcon(_status_icon(category))
        hint = str(text) + " · " + LABELS[category]
        item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, hint)
    else:
        hint = str(text)
    if hint:
        # Qt tooltips support rich text: escape remote package and description text.
        item.setToolTip("<qt>" + escape(hint).replace("\n", "<br>") + "</qt>")
    return item


def reset_window_settings(settings):
    """Recovery only: retain accounts, tokens, cache and other preferences."""
    for key in ("layout/geometry", "layout/navigation_sizes", "layout/ppa_sizes"):
        settings.remove(key)
    settings.setValue("desktop/keep_open", False)
    settings.sync()


def bounded_frame(frame, available):
    """Fit a normal window frame to a single screen's usable rectangle."""
    width = min(max(1, frame.width()), available.width())
    height = min(max(1, frame.height()), available.height())
    left = min(max(frame.left(), available.left()), available.right() - width + 1)
    top = min(max(frame.top(), available.top()), available.bottom() - height + 1)
    return QRect(left, top, width, height)


class WindowLayout:
    """Store geometry and two-pane sizes, keeping hidden-pane sizes intact."""
    def __init__(self, window, settings, navigation, ppa, ppa_pane):
        self.window = window
        self.settings = settings
        self.navigation = navigation
        self.ppa = ppa
        self.ppa_pane = ppa_pane
        self.ppa_sizes = splitter_sizes(settings.value("layout/ppa_sizes"), PPA_DEFAULT)
        self.navigation_sizes = splitter_sizes(settings.value("layout/navigation_sizes"), NAV_DEFAULT)
        navigation.setSizes(self.navigation_sizes)
        ppa.setSizes(self.ppa_sizes)
        navigation.splitterMoved.connect(self.remember_navigation)
        ppa.splitterMoved.connect(self.remember_ppa)

    def restore(self):
        # Apply saved geometry only after the initial view has hidden unrelated controls.
        geometry = self.settings.value("layout/geometry")
        if isinstance(geometry, QByteArray) and not geometry.isEmpty():
            self.window.restoreGeometry(geometry)
        self.window.setWindowState(self.window.windowState() & ~Qt.WindowState.WindowMinimized)
        self.ensure_visible()

    def ensure_visible(self):
        w = self.window
        if w.isMaximized() or w.isFullScreen() or w.isMinimized():
            return
        frame = w.frameGeometry()
        screens = QApplication.screens()
        if not screens:
            return
        # Prefer the screen containing the window center; otherwise largest intersection.
        screen = QApplication.screenAt(frame.center())
        if screen is None:
            def intersection_area(candidate):
                overlap = candidate.availableGeometry().intersected(frame)
                return max(0, overlap.width()) * max(0, overlap.height())
            screen = max(screens, key=intersection_area)
            if not intersection_area(screen):
                screen = QApplication.primaryScreen() or screens[0]
        fitted = bounded_frame(frame, screen.availableGeometry())
        if fitted == frame:
            return
        border_width = max(0, frame.width() - w.width())
        border_height = max(0, frame.height() - w.height())
        w.resize(max(1, fitted.width() - border_width), max(1, fitted.height() - border_height))
        w.move(fitted.topLeft())

    def reset(self):
        reset_window_settings(self.settings)
        self.ppa_sizes = PPA_DEFAULT
        self.navigation_sizes = NAV_DEFAULT
        self.window.showNormal()
        self.window.resize(1160, 800)
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.window.move(screen.availableGeometry().topLeft())
        self.navigation.setSizes(self.navigation_sizes)
        self.ppa.setSizes(self.ppa_sizes)
        self.ensure_visible()
        self.save()

    def remember_navigation(self, *_):
        self.navigation_sizes = splitter_sizes(self.navigation.sizes(), self.navigation_sizes)

    def remember_ppa(self, *_):
        if not self.ppa_pane.isHidden():
            self.ppa_sizes = splitter_sizes(self.ppa.sizes(), self.ppa_sizes)

    def set_ppa_visible(self, visible):
        if visible == (not self.ppa_pane.isHidden()):
            return
        if not visible:
            self.remember_ppa()
        self.ppa_pane.setVisible(visible)
        if visible:
            self.ppa.setSizes(self.ppa_sizes)

    def save(self):
        self.remember_navigation()
        self.remember_ppa()
        self.settings.setValue("layout/geometry", self.window.saveGeometry())
        self.settings.setValue("layout/navigation_sizes", self.navigation_sizes)
        self.settings.setValue("layout/ppa_sizes", self.ppa_sizes)
