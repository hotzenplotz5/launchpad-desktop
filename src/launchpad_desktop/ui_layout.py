"""Qt-only helpers for status items and persistent split layouts."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QTableWidgetItem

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
        item.setToolTip(hint)
        item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, hint)
    return item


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
        geometry = settings.value("layout/geometry")
        if isinstance(geometry, QByteArray) and not geometry.isEmpty():
            window.restoreGeometry(geometry)
        navigation.setSizes(self.navigation_sizes)
        ppa.setSizes(self.ppa_sizes)
        navigation.splitterMoved.connect(self.remember_navigation)
        ppa.splitterMoved.connect(self.remember_ppa)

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
