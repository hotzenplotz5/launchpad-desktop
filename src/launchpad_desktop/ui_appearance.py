"""Native Qt appearance controls and read-only dashboard metric cards."""
from PySide6.QtCore import QSize, Qt, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QLabel, QStyle, QVBoxLayout, QWidget

from .dashboard_metrics import COUNTERS, theme_preference
from .ui_help import set_help


def apply_theme(value):
    scheme = {"system": Qt.ColorScheme.Unknown, "light": Qt.ColorScheme.Light,
              "dark": Qt.ColorScheme.Dark}[theme_preference(value)]
    QApplication.instance().styleHints().setColorScheme(scheme)


def decorate_navigation(widget):
    icons = ("SP_ComputerIcon", "SP_DirIcon", "SP_FileIcon", "SP_BrowserReload",
             "SP_DriveHDIcon", "SP_FileDialogDetailedView", "SP_DirLinkIcon", "SP_DriveNetIcon")
    widget.setIconSize(QSize(20, 20))
    for i, name in enumerate(icons):
        item = widget.item(i)
        item.setIcon(widget.style().standardIcon(getattr(QStyle.StandardPixmap, name)))
        item.setSizeHint(QSize(0, max(36, widget.fontMetrics().height() + 16)))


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
        self.context.setText(f"{metrics.ppa} · Binär-Builds · Stand {metrics.observed_at} · — = unbekannt")
        for label, value in zip(self.values, metrics.display_values()):
            label.setText(value)

    def mark_stale(self):
        if self.metrics is not None:
            self.context.setText(f"{self.metrics.ppa} · Letzter bestätigter Stand {self.metrics.observed_at} · Aktualisierung fehlgeschlagen · — = unbekannt")
        else:
            self.context.setText("Binär-Build-Zähler konnten nicht geladen werden.")
