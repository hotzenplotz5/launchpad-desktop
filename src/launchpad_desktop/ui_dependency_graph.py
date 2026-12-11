"""Native presentation of the existing advisory dependency graph; no I/O."""
from math import hypot

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QBrush, QFontMetrics, QPainter, QPainterPath, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import (QGraphicsItem, QGraphicsScene, QGraphicsView, QHBoxLayout,
                               QLabel, QPushButton, QVBoxLayout, QWidget)

from .i18n import tr
from .package_overview import project_archive_label


class DependencyGraphWidget(QWidget):
    navigate = Signal(str, object)
    card_width = 264
    card_height = 106

    def __init__(self, reports, graph, parent=None):
        super().__init__(parent)
        self.reports = tuple(reports)
        self.nodes = {}
        self.setObjectName("projectDependencyGraphVisual")
        layout = QVBoxLayout(self)
        legend = QLabel(tr("Anbieter → Verbraucher · vorgeschlagene Reihenfolge, keine APT-Auflösung. Knoten auswählen, um das Paket zu öffnen."))
        legend.setWordWrap(True)
        layout.addWidget(legend)
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setObjectName("dependencyGraphCanvas")
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setAccessibleName(tr("Paketabhängigkeiten"))
        self.view.setMinimumHeight(210)
        layout.addWidget(self.view, 1)
        self.selection = QLabel(tr("Kein Paket ausgewählt"))
        self.selection.setTextFormat(Qt.TextFormat.PlainText)
        self.selection.setWordWrap(True)
        layout.addWidget(self.selection)
        actions = QHBoxLayout()
        self.buttons = {}
        for key, label in (("package", "Paketstatus"), ("recipe", "Rezept bearbeiten"), ("builds", "Build-Historie")):
            button = QPushButton(tr(label))
            button.setObjectName("dependencyGraph_" + key)
            button.clicked.connect(lambda _, action=key: self._navigate(action))
            actions.addWidget(button)
            self.buttons[key] = button
        actions.addStretch()
        layout.addLayout(actions)
        self._draw(graph)
        self.scene.selectionChanged.connect(self._selection_changed)
        self._selection_changed()

    def _label(self, text, x, y, color, *, parent=None, bold=False, limit=None):
        if parent is None:
            label = self.scene.addSimpleText(text)
        else:
            from PySide6.QtWidgets import QGraphicsSimpleTextItem
            label = QGraphicsSimpleTextItem(text, parent)
            label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        font = self.font()
        font.setBold(bold)
        label.setFont(font)
        if limit is not None:
            label.setText(QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, limit))
        label.setBrush(QBrush(color))
        label.setPos(x, y)
        return label

    def _draw(self, graph):
        palette = self.palette()
        role = QPalette.ColorRole
        foreground = palette.color(role.Text)
        line = palette.color(role.Link)
        edge_pen = QPen(line, 1.8)
        columns = [(tr("Stufe") + " " + str(i + 1), nodes)
                   for i, nodes in enumerate(graph.layers)]
        if graph.cycles:
            columns.append((tr("Zyklische Abhängigkeiten"), graph.cycles))
        if graph.blocked:
            columns.append((tr("Von Zyklen abhängige Ziele"), graph.blocked))
        included = {i for _, nodes in columns for i in nodes}
        unknown = tuple(i for i in range(len(self.reports)) if i not in included)
        if unknown:
            columns.append((tr("Unbestätigt"), unknown))
        unresolved = {i for i, _, _ in graph.unresolved}
        positions = {}
        for column, (heading, nodes) in enumerate(columns):
            x = 20 + column * 350
            self._label(heading, x, 12, foreground, bold=True, limit=330)
            for row, i in enumerate(nodes):
                y = 44 + row * 136
                positions[i] = (x, y)
                report = self.reports[i]
                target = report.target
                border = QPen(palette.color(role.Mid), 1.5)
                if i in graph.cycles or i in graph.blocked or i in unresolved:
                    border.setStyle(Qt.PenStyle.DashLine)
                card = self.scene.addRect(0, 0, self.card_width, self.card_height, border,
                                          QBrush(palette.color(role.Base)))
                card.setPos(x, y)
                card.setZValue(1)
                card.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
                card.setData(0, i)
                full = target.github + "\n" + target.recipe + "\n" + target.archive + "\n" + target.series
                card.setToolTip(full)
                self.nodes[i] = card
                self._label(report.source or target.name, 9, 8, foreground, parent=card, bold=True,
                            limit=self.card_width - 18)
                self._label(target.github, 9, 31, foreground, parent=card, limit=self.card_width - 18)
                scope = project_archive_label(target.archive) + " · " + target.series.rsplit("/", 1)[-1]
                self._label(scope, 9, 52, foreground, parent=card, limit=self.card_width - 18)
                detail = (tr("Zyklus") if i in graph.cycles else tr("Von Zyklus abhängig") if i in graph.blocked
                          else tr("Offene Abhängigkeiten") if i in unresolved else tr("Direkte Beziehungen beobachtet"))
                self._label(detail, 9, 76, foreground, parent=card, limit=self.card_width - 18)
        # Draw edges below cards; the textual evidence tab retains every label.
        for provider, consumer, dependency in graph.edges:
            x1, y1 = positions[provider]
            x2, y2 = positions[consumer]
            start = QPointF(x1 + self.card_width, y1 + self.card_height / 2)
            if x2 > x1:
                end = QPointF(x2, y2 + self.card_height / 2)
                middle = (start.x() + end.x()) / 2
                first = QPointF(middle, start.y())
                last = QPointF(middle, end.y())
            else:
                end = QPointF(x2 + self.card_width, y2 + 24)
                margin = max(start.x(), end.x()) + 50
                first = QPointF(margin, start.y())
                last = QPointF(margin, end.y())
            path = QPainterPath(start)
            path.cubicTo(first, last, end)
            edge = self.scene.addPath(path, edge_pen)
            edge.setToolTip(dependency)
            edge.setData(1, (provider, consumer, dependency))
            dx, dy = end.x() - last.x(), end.y() - last.y()
            length = hypot(dx, dy) or 1
            ux, uy = dx / length, dy / length
            arrow = QPolygonF([end, QPointF(end.x() - 10 * ux + 5 * uy, end.y() - 10 * uy - 5 * ux),
                               QPointF(end.x() - 10 * ux - 5 * uy, end.y() - 10 * uy + 5 * ux)])
            self.scene.addPolygon(arrow, QPen(Qt.PenStyle.NoPen), QBrush(line))
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-12, -12, 12, 12))

    def selected_target(self):
        items = self.scene.selectedItems()
        if len(items) != 1:
            return None
        index = items[0].data(0)
        return self.reports[index].target if isinstance(index, int) and 0 <= index < len(self.reports) else None

    def _selection_changed(self):
        target = self.selected_target()
        self.selection.setText(target.github + " · " + target.name + " · " + target.archive + " · " + target.series
                               if target else tr("Kein Paket ausgewählt"))
        for key, button in self.buttons.items():
            button.setEnabled(bool(target and (key == "package" or target.recipe)))

    def _navigate(self, action):
        target = self.selected_target()
        if target is not None and (action == "package" or target.recipe):
            self.navigate.emit(action, target)
