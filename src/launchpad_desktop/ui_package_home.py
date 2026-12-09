"""Native package-centric landing page; no provider I/O in widgets."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QHeaderView, QVBoxLayout, QWidget)
from .i18n import tr
from .package_overview import overview_counts
from .package_refresh import COMPARISON_LABELS
from .ui_appearance import navigation_icon, NAV_GLYPHS


class PackageHome(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setObjectName("packageHome")
        self.setStyleSheet("QFrame#overviewCard { border: 1px solid palette(midlight); border-radius: 9px; }"
                           "QPushButton#overviewPrimary { background: #1264cf; color: white; border-radius: 7px; padding: 9px 16px; }"
                           "QTableWidget { gridline-color: palette(midlight); }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        top = QHBoxLayout()
        heading = QLabel(tr("Meine Entwicklungsprojekte"))
        font = heading.font()
        font.setPointSize(21)
        font.setBold(True)
        heading.setFont(font)
        top.addWidget(heading, 1)
        check = QPushButton(tr("Eigene Pakete prüfen"))
        check.setObjectName("overviewPrimary")
        check.setIcon(navigation_icon("M20 7A9 9 0 1 0 21 15 M20 3V8H15", self.palette()))
        check.setToolTip(tr("Offene Paketstände der geladenen persönlichen Rezeptseite prüfen"))
        check.clicked.connect(window.check_home_packages)
        top.addWidget(check)
        update = QPushButton(tr("Aktualisieren"))
        update.clicked.connect(window.update_home_packages)
        top.addWidget(update)
        refresh = QPushButton(tr("Übersicht laden"))
        refresh.clicked.connect(window.open_home)
        top.addWidget(refresh)
        layout.addLayout(top)
        layout.addWidget(QLabel(tr("GitHub-Repositories und Launchpad-Pakete im Überblick")))
        self.metrics = QHBoxLayout()
        self.values = {}
        for key, title, color in (("total", "Geladene Rezepte", ""), ("package_current", "Aktuell", "#18834b"),
                                  ("available", "Aktualisierbar", "#1264cf"), ("building", "Build läuft", "#b66a14"), ("failed", "Buildfehler", "#c63741"),
                                  ("unknown", "Ungeprüft / veraltet", "")):
            card = QFrame()
            card.setObjectName("overviewCard")
            column = QVBoxLayout(card)
            value = QLabel("—")
            font = value.font()
            font.setBold(True)
            font.setPointSize(19)
            value.setFont(font)
            if color:
                value.setStyleSheet("color:" + color)
            column.addWidget(value)
            caption = QLabel(tr(title))
            caption.setWordWrap(True)
            column.addWidget(caption)
            self.metrics.addWidget(card, 1)
            self.values[key] = value
        layout.addLayout(self.metrics)
        self.note = QLabel(tr("Die Übersicht verwendet überprüfte Daten und gekennzeichnete Auszüge."))
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.full_inventory = QPushButton(tr("Gesamten Rezeptbestand laden"))
        self.full_inventory.setVisible(False)
        self.full_inventory.clicked.connect(window.load_full_home_inventory)
        layout.addWidget(self.full_inventory)
        self.tables = {}
        for kind, title, glyph, action in (
                ("github", "GitHub-Repositories · Meine Projekte", 7, window.open_personal_package_tasks),
                ("recipes", "Meine Launchpad-Pakete", 2, window.open_home_recipes),
                ("team", "Teampakete", 1, window.open_team_package_tasks)):
            card = QFrame()
            card.setObjectName("overviewCard")
            column = QVBoxLayout(card)
            row = QHBoxLayout()
            icon = QLabel()
            icon.setPixmap(navigation_icon(NAV_GLYPHS[glyph], self.palette()).pixmap(24, 24))
            row.addWidget(icon)
            label = QLabel(tr(title))
            label.setWordWrap(True)
            font = label.font()
            font.setBold(True)
            font.setPointSize(13)
            label.setFont(font)
            row.addWidget(label, 1)
            all_button = QPushButton(tr("Alle anzeigen"))
            all_button.clicked.connect(action)
            row.addWidget(all_button)
            column.addLayout(row)
            status = QLabel(tr("Noch nicht geladen"))
            status.setWordWrap(True)
            column.addWidget(status)
            table = QTableWidget(0, 5)
            table.setHorizontalHeaderLabels([tr("Name"), tr("Ziel-PPA"), tr("Letzte Prüfung"), tr("Status"), tr("Aktion")])
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.verticalHeader().hide()
            table.setAlternatingRowColors(True)
            table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            for i in range(1, 5):
                table.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
            table.setMinimumHeight(80)
            column.addWidget(table)
            layout.addWidget(card)
            self.tables[kind] = (status, table)
        self.team_bar = QHBoxLayout()
        layout.addLayout(self.team_bar)
        layout.addStretch()
        self.scope = None
        self.groups = {}

    def begin(self, scope):
        if scope != self.scope:
            self.scope = scope
            self.groups.clear()
            self.render([])
        self.note.setText(tr("Übersicht wird geladen · letzter verfügbarer Stand bleibt sichtbar."))
        self.full_inventory.setEnabled(False)

    def render(self, groups):
        for group in groups:
            key = group["kind"]
            previous = self.groups.get(key)
            if group["error"] and previous and previous["owner"] == group["owner"]:
                counts = previous.get("counts", {})
                if counts:
                    counts = dict(counts, package_current=0, available=0, building=0, failed=0, unknown=counts["total"])
                group = dict(previous, error=group["error"], counts=counts, entries=[dict(e, stale=True) if "state" in e else e for e in previous["entries"]])
            self.groups[key] = group
        group = self.groups.get("recipes", {})
        entries = group.get("entries", [])
        counts = group.get("counts") or overview_counts(entries)
        loaded = bool(group and (not group.get("error") or entries))
        for key, label in self.values.items():
            label.setText(str(counts[key]) if loaded else "—")
        self.full_inventory.setVisible(bool(loaded and counts.get("partial")))
        self.full_inventory.setEnabled(True)
        self.note.setText(tr("Geladener Rezeptbestand · weitere Seiten vorhanden.") if counts.get("partial") else
                          tr("Eigener Rezeptbestand · GitHub-Repositories werden nicht doppelt gezählt.") if loaded else
                          tr("Rezeptbestand noch nicht geladen."))
        for kind, (status, table) in self.tables.items():
            group = self.groups.get(kind, {})
            rows = group.get("entries", [])
            owner = group.get("owner", "")
            text = owner + (" · " if owner else "") + (tr("Auszug") if group.get("more") else tr("Geladene Einträge"))
            if not group:
                text = tr("Kein Arbeitsbereich geladen")
            if group.get("error"):
                text += " · " + tr("Abruf fehlgeschlagen: ") + group["error"]
            if group and kind == "github":
                text += " · " + tr("Eigene freigegebene Repositories" if group.get("authenticated") else "Nur öffentliche Repositories")
            status.setText(text)
            table.setRowCount(len(rows))
            for i, entry in enumerate(rows):
                state = entry["state"]
                label = tr(COMPARISON_LABELS.get(state, ("", "Ungeprüft"))[1])
                if entry["stale"]:
                    label += " · " + tr("veraltet")
                name = entry["name"] + (" · " + tr("Privat") if entry.get("private") else "")
                for col, value in enumerate((name, entry["ppa"] or "—", entry["checked"] or "—", label)):
                    item = QTableWidgetItem(value)
                    if col == 3 and not entry["stale"]:
                        color = {"available":"#b66a14", "package_current":"#18834b", "failed":"#c63741", "building":"#b66a14"}.get(state)
                        if color:
                            item.setForeground(QColor(color))
                    table.setItem(i, col, item)
                button = QPushButton(tr("Prüfen") if kind == "github" else tr("Paketstatus"))
                if kind == "github":
                    button.clicked.connect(lambda _, key=entry["key"]: self.window.open_home_repository(key))
                else:
                    button.clicked.connect(lambda _, owner=owner, key=entry["key"]: self.window.open_home_recipe(owner, key))
                table.setCellWidget(i, 4, button)
                table.setRowHeight(i, max(36, button.sizeHint().height() + 2))
            table.setMaximumHeight(max(80, table.horizontalHeader().height() + sum(table.rowHeight(i) for i in range(len(rows))) + 8))
        while self.team_bar.count():
            item = self.team_bar.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for team in self.groups.get("memberships", {}).get("entries", [])[:8]:
            button = QPushButton(team["name"])
            button.clicked.connect(lambda _, owner=team["key"]: self.window.open_home_team(owner))
            self.team_bar.addWidget(button)
        self.team_bar.addStretch()
