"""Native Qt appearance controls and read-only dashboard metric cards."""
from PySide6.QtCore import QByteArray, QEvent, QRectF, QSize, Qt, QPointF
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QLabel, QListWidget, QVBoxLayout, QWidget

from .dashboard_metrics import COUNTERS, theme_preference
from .ui_help import set_help


def desktop_palette(dark):
    """Complete, paired foreground/background roles independent of the OS style."""
    palette = QPalette()
    role = QPalette.ColorRole
    colors = {
        role.Window: "#151d29" if dark else "#f4f6fa",
        role.WindowText: "#edf2f8" if dark else "#172334",
        role.Base: "#1d2938" if dark else "#ffffff",
        role.AlternateBase: "#253346" if dark else "#edf2f8",
        role.Text: "#edf2f8" if dark else "#172334",
        role.Button: "#2c3b50" if dark else "#e4ebf5",
        role.ButtonText: "#edf2f8" if dark else "#172334",
        role.ToolTipBase: "#253346" if dark else "#ffffff",
        role.ToolTipText: "#edf2f8" if dark else "#172334",
        role.Highlight: "#145aab" if dark else "#1264cf",
        role.HighlightedText: "#ffffff",
        role.PlaceholderText: "#a9b9cd" if dark else "#526378",
        role.Link: "#8abaff" if dark else "#0757b9",
        role.LinkVisited: "#c5b2ff" if dark else "#6545a4",
        role.Light: "#465972" if dark else "#ffffff",
        role.Midlight: "#3d5067" if dark else "#d2dce9",
        role.Mid: "#465972" if dark else "#b1bfce",
        role.Dark: "#101722" if dark else "#8998aa",
        role.Shadow: "#080e16" if dark else "#526378",
        role.BrightText: "#ffffff" if dark else "#9a1925",
    }
    for key, color in colors.items():
        palette.setColor(key, QColor(color))
    disabled = QColor("#a0aec0" if dark else "#5c6b7b")
    for key in (role.WindowText, role.Text, role.ButtonText, role.PlaceholderText):
        palette.setColor(QPalette.ColorGroup.Disabled, key, disabled)
    return palette


def refresh_theme_palette(value):
    app = QApplication.instance()
    dark = value == "dark" or (value == "system" and
                               app.styleHints().colorScheme() == Qt.ColorScheme.Dark)
    palette = desktop_palette(dark)
    stylesheet = desktop_workspace_style()
    # Reapplying an unchanged application stylesheet repolishes existing
    # widgets. Only propagate real appearance changes.
    if app.palette() != palette:
        app.setPalette(palette)
    if app.styleSheet() != stylesheet:
        app.setStyleSheet(stylesheet)
    return dark


def desktop_workspace_style():
    """Common native-widget tokens for both themes and existing dialogs."""
    return """
        QMainWindow { background: palette(window); }
        QWidget#mainHeader, QWidget#connectionBar { background: palette(window); }
        QPushButton { background: palette(base); color: palette(button-text);
            border: 1px solid palette(midlight); border-radius: 5px; padding: 5px 9px; }
        QPushButton:hover:enabled { border-color: palette(highlight); }
        QPushButton:pressed:enabled, QPushButton:checked:enabled { background: palette(alternate-base); }
        QPushButton:disabled { color: palette(button-text); background: palette(window); }
        QLineEdit, QComboBox, QPlainTextEdit { background: palette(base); color: palette(text);
            border: 1px solid palette(midlight); border-radius: 4px; padding: 4px; }
        QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { border-color: palette(highlight); }
        QTableWidget, QListWidget, QTreeWidget { background: palette(base); alternate-background-color: palette(alternate-base);
            border: 1px solid palette(midlight); border-radius: 4px; }
        QHeaderView::section { background: palette(alternate-base); color: palette(text);
            border: 0; border-bottom: 1px solid palette(midlight); padding: 6px; }
        QTabWidget::pane { border: 1px solid palette(midlight); }
        QTabBar::tab { background: palette(window); padding: 8px 13px; border-bottom: 2px solid transparent; }
        QTabBar::tab:selected { border-bottom-color: palette(highlight); font-weight: bold; }
        QSplitter::handle { background: palette(window); }
        QLabel#inspectorTitle { font-size: 17pt; font-weight: bold; }
        QLabel#packageCardHeading { font-size: 12pt; font-weight: bold; }
        QTableWidget#quiltPatchList { selection-background-color: palette(highlight); selection-color: palette(highlighted-text); }
        QLabel#inspectorEyebrow { font-weight: bold; color: palette(placeholder-text); }
        QFrame#overviewCard, QFrame#quiltInlinePanel { background: palette(base);
            border: 1px solid palette(midlight); border-radius: 7px; }
        QStatusBar { border-top: 1px solid palette(midlight); }
        QPushButton#debianEditorCommit:enabled, QPushButton#debianEditorReview:enabled {
            background: palette(highlight); color: palette(highlighted-text); font-weight: bold; }
    """


def apply_theme(value):
    value = theme_preference(value)
    app = QApplication.instance()
    # Windows native style may paint tables/buttons using OS colors despite
    # a widget's palette. Use Qt's native-widget Fusion renderer consistently.
    if app.style().objectName().casefold() != "fusion":
        app.setStyle("Fusion")
    scheme = {"system": Qt.ColorScheme.Unknown, "light": Qt.ColorScheme.Light,
              "dark": Qt.ColorScheme.Dark}[value]
    app.styleHints().setColorScheme(scheme)
    return refresh_theme_palette(value)


def status_color(state, dark):
    return ({
        "available": "#91c5ff", "package_current": "#72dda5",
        "failed": "#ff9ba2", "building": "#f8ca75",
    } if dark else {
        "available": "#0757b9", "package_current": "#136d3d",
        "failed": "#aa2531", "building": "#805000",
    }).get(state, "")


# Original monochrome 24-unit glyphs: one visual language, no brand assets.
NAV_GLYPHS = (
    "M3 3H10V10H3Z M14 3H21V10H14Z M3 14H10V21H3Z M14 14H21V21H14Z",
    "M12 3L21 8V16L12 21L3 16V8Z M3 8L12 13L21 8 M12 13V21 M7.5 5.5L16.5 10.5",
    "M5 3H14L19 8V21H5Z M14 3V8H19 M8 12H16 M8 16H16",
    "M4 20L13 11 M9 7L13 3L21 11L17 15Z M11 9L15 13",
    "M3 7L12 3L21 7L12 11Z M3 12L12 16L21 12 M3 17L12 21L21 17",
    "M8 8H20V21H8Z M16 8V3H4V16H8",
    "M6 8V16 M6 12H13Q18 12 18 7 M6 2A3 3 0 1 0 6 8A3 3 0 1 0 6 2Z M6 16A3 3 0 1 0 6 22A3 3 0 1 0 6 16Z M18 2A3 3 0 1 0 18 8A3 3 0 1 0 18 2Z",
    "M3 4H21V20H3Z M3 8H21 M9 11L6 14L9 17 M15 11L18 14L15 17 M13 11L11 17",
)


def navigation_icon(path, palette):
    icon = QIcon()
    for role, mode in ((QPalette.ColorRole.Text, QIcon.Mode.Normal),
                       (QPalette.ColorRole.HighlightedText, QIcon.Mode.Selected)):
        color = palette.color(role).name()
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
               f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.7" '
               'stroke-linecap="round" stroke-linejoin="round"/></svg>')
        renderer = QSvgRenderer(QByteArray(svg.encode("ascii")))
        for pixels in (20, 30, 40, 60):
            pixmap = QPixmap(pixels, pixels)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            try:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                renderer.render(painter, QRectF(0, 0, pixels, pixels))
            finally:
                painter.end()
            pixmap.setDevicePixelRatio(pixels / 20)
            icon.addPixmap(pixmap, mode)
    return icon


def decorate_navigation(widget):
    widget.setIconSize(QSize(20, 20))
    for i, path in enumerate(NAV_GLYPHS[:widget.count()]):
        item = widget.item(i)
        item.setIcon(navigation_icon(path, widget.palette()))
        item.setSizeHint(QSize(0, max(36, widget.fontMetrics().height() + 16)))


class NavigationList(QListWidget):
    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.FontChange,
                            QEvent.Type.StyleChange):
            decorate_navigation(self)


class ConnectionMark(QLabel):
    """Real painted status icon; green only after confirmed authentication."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(20, 20)
        self.set_state("unknown")

    def set_state(self, state):
        self.state = state
        color = {"connected": "#16834b", "invalid": "#c43a3a",
                 "unverified": "#b47713", "ambiguous": "#b47713",
                 "pending": "#3478ba"}.get(state, "#80858c")
        pixmap = QPixmap(40, 40)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(1, 1, 18, 18)
            pen = QPen(QColor("#ffffff"), 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            if state == "connected":
                painter.drawLine(QPointF(5.5, 10), QPointF(8.5, 13))
                painter.drawLine(QPointF(8.5, 13), QPointF(14.5, 7))
            elif state in ("invalid", "unverified", "ambiguous"):
                painter.drawLine(QPointF(10, 5), QPointF(10, 10))
                painter.drawPoint(QPointF(10, 14))
            else:
                painter.drawLine(QPointF(6, 10), QPointF(14, 10))
        finally:
            painter.end()
        self.setPixmap(pixmap)
        description = {"connected": "Anmeldung bestätigt", "invalid": "Anmeldung fehlgeschlagen",
                       "pending": "Anmeldung wird geprüft", "unverified": "Zugang nicht bestätigt",
                       "ambiguous": "Konto auswählen", "missing": "Nicht angemeldet"}.get(state, "Noch nicht geprüft")
        self.setAccessibleName(description)
        self.setToolTip(description)


class DashboardPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.context = QLabel()
        self.context.setTextFormat(Qt.TextFormat.PlainText)
        self.context.setWordWrap(True)
        layout.addWidget(self.context)
        grid = QGridLayout()
        self.values = []
        self.headings = []
        for index, (_, label, hint) in enumerate(COUNTERS):
            frame = QFrame()
            frame.setFrameShape(QFrame.Shape.StyledPanel)
            card = QVBoxLayout(frame)
            heading = QLabel(label)
            heading.setWordWrap(True)
            value = QLabel("—")
            font = value.font()
            font.setPointSize(21)
            font.setBold(True)
            value.setFont(font)
            set_help(frame, hint)
            set_help(heading, hint)
            set_help(value, hint)
            value.setAccessibleName(label)
            card.addWidget(heading)
            card.addWidget(value)
            grid.addWidget(frame, 0, index)
            grid.setColumnStretch(index, 1)
            self.values.append(value)
            self.headings.append(heading)
        layout.addLayout(grid)
        self.metrics = None
        self.clear()

    def clear(self):
        self.metrics = None
        self.context.setText("Binär-Builds · noch keine bestätigten Zähler")
        for value in self.values:
            value.setText("—")

    def show_metrics(self, metrics):
        self.metrics = metrics
        scope = "Aktuelle Builds" if metrics.current else "Buildhistorie"
        self.context.setText(f"{metrics.ppa} · {scope} · Stand {metrics.observed_at} · — = unbekannt")
        labels = ("Aktuell gesamt", "Wartend / laufend", "Aktuelle Fehler", "Erfolgreich", "Historisch") if metrics.current else tuple(label for _, label, _ in COUNTERS)
        for index, (heading, label, value) in enumerate(zip(self.headings, self.values, metrics.display_values())):
            heading.setText(labels[index])
            hint = ("Nach Paket, PPA, Ubuntu-Serie und Architektur gruppierte Builddaten; bei Teilansicht unbekannt."
                    if metrics.current else COUNTERS[index][2])
            set_help(heading, hint)
            set_help(label, hint)
            label.setAccessibleName(labels[index])
            label.setText(value)

    def mark_stale(self):
        if self.metrics is not None:
            self.context.setText(f"{self.metrics.ppa} · Letzter bestätigter Stand {self.metrics.observed_at} · Aktualisierung fehlgeschlagen · — = unbekannt")
        else:
            self.context.setText("Binär-Build-Zähler konnten nicht geladen werden.")
