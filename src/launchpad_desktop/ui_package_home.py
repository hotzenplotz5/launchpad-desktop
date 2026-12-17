"""Native package-centric landing page; no provider I/O in widgets."""
from time import monotonic
from datetime import datetime, timezone
from collections import deque
import re
import json
from PySide6.QtCore import Qt, QTimer, QMimeData
from PySide6.QtGui import QColor, QBrush, QPalette, QDrag
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QHeaderView, QVBoxLayout, QWidget, QApplication,
                               QListWidget, QListWidgetItem, QLineEdit, QComboBox, QDialog, QDialogButtonBox, QMessageBox, QProgressBar, QPlainTextEdit, QTabWidget, QSplitter, QScrollArea)
from .i18n import tr
from .package_overview import overview_counts, stale_overview_group
from .package_refresh import COMPARISON_LABELS
from .ui_appearance import navigation_icon, NAV_GLYPHS, status_color


SETUP_MIME = "application/x-launchpad-desktop-github-source"


class SetupSourceList(QListWidget):
    def __init__(self, branch):
        super().__init__()
        self.branch = branch
        self.setDragEnabled(True)

    def startDrag(self, supported_actions):
        item = self.currentItem()
        if item is None:
            return
        mime = QMimeData()
        mime.setData(SETUP_MIME, json.dumps([item.text(), self.branch.text().strip()]).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.CopyAction)


class SetupTargetList(QListWidget):
    def __init__(self, source, submit):
        super().__init__()
        self.source, self.submit = source, submit
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDropIndicatorShown(True)

    def dragEnterEvent(self, event):
        if event.source() is self.source and event.mimeData().hasFormat(SETUP_MIME):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        if event.source() is self.source and event.mimeData().hasFormat(SETUP_MIME) and item is not None:
            self.setCurrentItem(item)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        if event.source() is not self.source or item is None or not event.mimeData().hasFormat(SETUP_MIME):
            event.ignore()
            return
        try:
            github, branch = json.loads(bytes(event.mimeData().data(SETUP_MIME)))
        except (ValueError, TypeError):
            event.ignore()
            return
        if not any(self.source.item(i).text() == github for i in range(self.source.count())):
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.submit(github, item.data(Qt.ItemDataRole.UserRole) or "", branch)


class PackageHome(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setObjectName("packageHome")
        self.dark = False
        self.header_icons = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)
        self.legacy = QWidget()
        layout = QVBoxLayout(self.legacy)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        top = QHBoxLayout()
        heading = QLabel(tr("Meine Entwicklungsprojekte"))
        font = heading.font()
        font.setPointSize(21)
        font.setBold(True)
        heading.setFont(font)
        top.addWidget(heading, 1)
        check = QPushButton(tr("Pakete prüfen"))
        check.setObjectName("overviewPrimary")
        self.check_button = check
        check.setToolTip(tr("Eigene Paketstände direkt hier prüfen; größere Bestände in der Paketliste prüfen."))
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
        self.cards = {}
        for kind, title, glyph, action in (
                ("github", "GitHub-Repositories · Meine Projekte", 7, window.open_personal_package_tasks),
                ("recipes", "Meine Launchpad-Pakete", 2, window.open_home_recipes),
                ("team", "Teampakete", 1, window.open_team_package_tasks)):
            card = QFrame()
            card.setObjectName("overviewCard")
            column = QVBoxLayout(card)
            row = QHBoxLayout()
            icon = QLabel()
            self.header_icons.append((icon, glyph))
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
            font = table.font()
            font.setPointSize(max(10, font.pointSize()))
            table.setFont(font)
            table.horizontalHeader().setStretchLastSection(False)
            for i, width in ((1, 150), (2, 150), (3, 210), (4, 110)):
                table.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
                table.setColumnWidth(i, width)
            column.addWidget(table)
            layout.addWidget(card)
            self.tables[kind] = (status, table)
            self.cards[kind] = card
            if kind == "team":
                card.hide()
        self.team_bar = QHBoxLayout()
        layout.addLayout(self.team_bar)
        layout.addStretch()
        outer.addWidget(self.legacy)
        self.legacy.hide()
        self.build_project_workspace(outer)
        self.scope = None
        self.groups = {}
        self.apply_appearance(QApplication.instance().palette().color(QPalette.ColorRole.Window).lightness() < 128)

    def build_project_workspace(self, outer):
        self.project = None
        self.project_identity = None
        self.project_reviews = {}
        self.project_pr_watches = {}
        self.project_pr_errors = {}
        self.project_observed_at = {}
        self.project_check_refs = ()
        self.project_check_done = set()
        self.project_check_active = ""
        self.workspace = QWidget()
        column = QVBoxLayout(self.workspace)
        column.setContentsMargins(0, 0, 0, 0)
        heading = QHBoxLayout()
        self.project_title = QLabel(tr("Projekt auswählen"))
        font = self.project_title.font()
        font.setPointSize(20)
        font.setBold(True)
        self.project_title.setFont(font)
        heading.addWidget(self.project_title, 1)
        self.project_add = QPushButton(tr("+ GitHub-Repositories"))
        self.project_add.clicked.connect(lambda: self.window.open_project_picker(self.project))
        heading.addWidget(self.project_add)
        self.project_policy = QPushButton(tr("Soll-Konfiguration"))
        self.project_policy.clicked.connect(self.edit_project_policy)
        self.project_refresh = QPushButton(tr("Paketstände prüfen"))
        self.project_refresh.clicked.connect(self.window.refresh_selected_project)
        self.project_refresh.setObjectName("overviewPrimary")
        heading.addWidget(self.project_refresh)
        self.project_pr_refresh = QPushButton(tr("PRs prüfen"))
        self.project_pr_refresh.clicked.connect(self.window.monitor_project_prs)
        heading.addWidget(self.project_pr_refresh)
        self.project_pr_ack = QPushButton(tr("PR-Meldungen gelesen"))
        self.project_pr_ack.clicked.connect(self.window.acknowledge_project_prs)
        self.project_pr_ack.setToolTip(tr("Nur die sichtbaren Meldungen des ausgewählten Repositorys quittieren"))
        heading.addWidget(self.project_pr_ack)
        self.project_log_button = QPushButton(tr("Prüfprotokoll"))
        self.project_log_button.setCheckable(True)
        self.project_update = QPushButton(tr("Pakete aktualisieren"))
        self.project_update.clicked.connect(self.window.open_project_package_batch)
        column.addLayout(heading)
        self.project_overview_bar = QHBoxLayout()
        self.project_overview_values = {}
        for key, label in (("current", "Aktuell"), ("available", "Updates"), ("failed", "Probleme"), ("pending", "Läuft"), ("unknown", "Ungeprüft")):
            card = QFrame()
            card.setObjectName("overviewCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 6, 12, 6)
            value = QLabel("—")
            font = value.font()
            font.setPointSize(19)
            font.setBold(True)
            value.setFont(font)
            card_layout.addWidget(value)
            card_layout.addWidget(QLabel(tr(label)))
            self.project_overview_values[key] = value
            self.project_overview_bar.addWidget(card, 1)
        self.project_overview_widget = QWidget()
        self.project_overview_widget.setLayout(self.project_overview_bar)
        column.addWidget(self.project_overview_widget)
        self.project_note = QLabel()
        self.project_note.setWordWrap(True)
        self.project_note.setTextFormat(Qt.TextFormat.PlainText)
        column.addWidget(self.project_note)
        self.project_progress = QProgressBar()
        self.project_progress.setTextVisible(True)
        self.project_progress.hide()
        column.addWidget(self.project_progress)
        self.project_log_lines = deque(maxlen=1500)
        self.project_log_box = QWidget()
        log_layout = QVBoxLayout(self.project_log_box)
        log_layout.setContentsMargins(0, 0, 0, 0)
        self.project_log = QPlainTextEdit()
        self.project_log.setReadOnly(True)
        self.project_log.setMaximumHeight(210)
        self.project_log.document().setMaximumBlockCount(1500)
        log_layout.addWidget(self.project_log)
        copy_log = QPushButton(tr("Prüfprotokoll kopieren"))
        copy_log.clicked.connect(lambda: QApplication.clipboard().setText("\n".join(self.project_log_lines)))
        log_layout.addWidget(copy_log)
        column.addWidget(self.project_log_box)
        self.project_log_box.hide()
        self.project_log_button.toggled.connect(self.project_log_box.setVisible)
        self.project_phase_text = ""
        self.project_phase_started = self.project_check_started = 0.0
        self.project_phase_timer = QTimer(self)
        self.project_phase_timer.setInterval(1000)
        self.project_phase_timer.timeout.connect(self.update_project_phase_clock)
        self.project_tabs = QTabWidget()
        self.project_tabs.setDocumentMode(True)
        self.project_tab_history = []
        self.last_project_tab = None
        self.project_tab_restoring = False
        self.editor_page = None
        self.log_page = None
        self.status_page = None
        self.build_page = None
        self.analysis_page = None
        self.recipe_page = None
        self.config_page = None
        self.repair_page = None
        self.package_workspace = None
        self.package_workspace_key = None
        self.build_output_contexts = {}
        self.deb_page = None
        self.deb_context = None
        self.github_source = None
        self.github_source_context = None
        self.packages_tab = QWidget()
        packages_layout = QVBoxLayout(self.packages_tab)
        packages_layout.setContentsMargins(0, 8, 0, 0)
        monitor_row = QHBoxLayout()
        self.project_monitor = QComboBox()
        for label, seconds in (("Paketverfolgung: aus", 0), ("Paketverfolgung: 60 s", 60),
                               ("Paketverfolgung: 120 s", 120), ("Paketverfolgung: 300 s", 300)):
            self.project_monitor.addItem(tr(label), seconds)
        interval = self.window.settings.value("project_monitor_seconds", 60, type=int)
        self.project_monitor.setCurrentIndex(max(0, self.project_monitor.findData(interval)))
        self.project_monitor.setToolTip(tr("Laufende Paketziele und PRs der ausgewählten Repositories abwechselnd prüfen. Keine automatische Build-Anforderung."))
        monitor_row.addWidget(self.project_monitor)
        self.project_monitor_note = QLabel()
        self.project_monitor_note.setWordWrap(True)
        monitor_row.addWidget(self.project_monitor_note, 1)
        self.project_monitor_panel = QWidget()
        self.project_monitor_panel.setLayout(monitor_row)
        self.policy_summary = QLabel()
        self.policy_summary.setTextFormat(Qt.TextFormat.PlainText)
        self.policy_summary.setWordWrap(True)
        self.policy_summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        packages_layout.addWidget(self.policy_summary)
        self.policy_summary.hide()
        self.picker = QWidget()
        picker_layout = QVBoxLayout(self.picker)
        picker_layout.setContentsMargins(0, 0, 0, 0)
        self.picker_owner = QLabel()
        picker_layout.addWidget(self.picker_owner)
        self.picker_search = QLineEdit()
        self.picker_search.setPlaceholderText(tr("GitHub-Repositories suchen"))
        picker_layout.addWidget(self.picker_search)
        self.picker_list = QListWidget()
        self.picker_list.setMinimumHeight(140)
        self.picker_list.setMaximumHeight(260)
        picker_layout.addWidget(self.picker_list)
        self.picker_message = QLabel()
        self.picker_message.setTextFormat(Qt.TextFormat.PlainText)
        self.picker_message.setWordWrap(True)
        picker_layout.addWidget(self.picker_message)
        actions = QHBoxLayout()
        retry = QPushButton(tr("Repository-Liste neu laden"))
        retry.clicked.connect(lambda: self.window.open_project_picker(self.project, reload=True))
        actions.addWidget(retry)
        actions.addStretch()
        close = QPushButton(tr("Schließen"))
        close.clicked.connect(self.close_project_picker)
        actions.addWidget(close)
        self.picker_save = QPushButton(tr("Ausgewählte hinzufügen"))
        self.picker_save.setObjectName("overviewPrimary")
        self.picker_save.clicked.connect(self.save_project_choices)
        actions.addWidget(self.picker_save)
        picker_layout.addLayout(actions)
        self.picker_search.textChanged.connect(self.filter_project_choices)
        self.picker_list.itemChanged.connect(self.update_picker_save)
        column.addWidget(self.picker)
        self.picker.hide()
        self.setup_archives = ()
        self.setup_archive_account = ""
        self.setup_panel = QWidget()
        setup_row = QHBoxLayout(self.setup_panel)
        setup_row.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        left.addWidget(QLabel("GitHub"))
        self.setup_branch = QLineEdit()
        self.setup_branch.setPlaceholderText(tr("Quellbranch (leer = Standardbranch)"))
        self.setup_sources = SetupSourceList(self.setup_branch)
        self.setup_sources.setMinimumHeight(140)
        left.addWidget(self.setup_sources)
        left.addWidget(self.setup_branch)
        right = QVBoxLayout()
        target_heading = QHBoxLayout()
        target_heading.addWidget(QLabel("Launchpad · " + tr("Ziel-PPA")), 1)
        load_targets = QPushButton(tr("PPAs laden"))
        load_targets.clicked.connect(lambda: self.window.load_setup_targets())
        target_heading.addWidget(load_targets)
        right.addLayout(target_heading)
        self.setup_targets = SetupTargetList(self.setup_sources, self.submit_setup)
        self.setup_targets.setMinimumHeight(140)
        right.addWidget(self.setup_targets)
        self.setup_add = QPushButton(tr("Zu Launchpad hinzufügen"))
        self.setup_add.clicked.connect(self.setup_selected)
        right.addWidget(self.setup_add)
        setup_row.addLayout(left, 1)
        setup_row.addLayout(right, 1)
        self.setup_tab = QWidget()
        setup_layout = QVBoxLayout(self.setup_tab)
        setup_layout.setContentsMargins(0, 8, 0, 0)
        setup_hint = QLabel(tr("GitHub-Quelle und Ziel-PPA auswählen, anschließend Paket einrichten. Bereits vorhandene Ressourcen werden geprüft."))
        setup_hint.setWordWrap(True)
        setup_layout.addWidget(setup_hint)
        setup_layout.addWidget(self.setup_panel)
        setup_layout.addStretch()
        self.setup_jobs = ()
        self.setup_job_panel = QWidget()
        job_layout = QVBoxLayout(self.setup_job_panel)
        job_layout.setContentsMargins(0, 0, 0, 0)
        job_bar = QHBoxLayout()
        job_bar.addWidget(QLabel(tr("Paketierungsaufträge")))
        self.setup_interval = QComboBox()
        for seconds in (30, 60, 120, 300):
            self.setup_interval.addItem(str(seconds) + " s", seconds)
        interval = self.window.settings.value("package_setup_seconds", 30, type=int)
        self.setup_interval.setCurrentIndex(max(0, self.setup_interval.findData(interval)))
        self.setup_interval.setToolTip(tr("Intervall der automatischen Fortsetzung; bei Wartezeit oder Fehlern Backoff."))
        job_bar.addWidget(self.setup_interval)
        refresh_jobs = QPushButton(tr("Aufträge laden"))
        refresh_jobs.clicked.connect(lambda: self.window.poll_setup_jobs(force=True))
        job_bar.addWidget(refresh_jobs)
        job_layout.addLayout(job_bar)
        self.setup_job_list = QListWidget()
        self.setup_job_list.setMinimumHeight(100)
        job_layout.addWidget(self.setup_job_list)
        self.setup_job_status = QLabel()
        self.setup_job_status.setWordWrap(True)
        self.setup_job_status.setTextFormat(Qt.TextFormat.PlainText)
        self.setup_job_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        job_layout.addWidget(self.setup_job_status)
        job_actions = QHBoxLayout()
        self.setup_job_check = QPushButton(tr("Fortsetzen / erneut prüfen"))
        self.setup_job_cancel = QPushButton(tr("Auftrag anhalten"))
        self.setup_job_check.clicked.connect(lambda: self.setup_job_action("advance"))
        self.setup_job_cancel.clicked.connect(lambda: self.setup_job_action("cancel"))
        job_actions.addWidget(self.setup_job_check)
        job_actions.addWidget(self.setup_job_cancel)
        self.setup_job_repair = QPushButton(tr("Reparaturstatus öffnen"))
        self.setup_job_repair.clicked.connect(lambda: self.setup_job_action("repair"))
        job_actions.addWidget(self.setup_job_repair)
        self.setup_job_repair.hide()
        job_layout.addLayout(job_actions)
        self.setup_job_list.currentRowChanged.connect(self.show_setup_job)
        self.jobs_tab = QWidget()
        jobs_layout = QVBoxLayout(self.jobs_tab)
        jobs_layout.setContentsMargins(0, 8, 0, 0)
        self.activity_layout = jobs_layout
        self.activity_center = None
        self.setup_job_panel.hide()
        self.setup_tab.layout().insertWidget(2, self.setup_job_panel)
        self.chain_tab = QWidget()
        self.chain_tab.setObjectName("projectChainTab")
        self.chain_layout = QVBoxLayout(self.chain_tab)
        self.chain_layout.setContentsMargins(0, 8, 0, 0)
        self.chain_center = None
        self.chain_preview_raw = ""
        self.chain_preview_identity = None
        self.chain_targets = ()
        self.chain_heading = QLabel(tr("Build-Reihenfolge planen"))
        font = self.chain_heading.font()
        font.setPointSize(15)
        font.setBold(True)
        self.chain_heading.setFont(font)
        self.chain_layout.addWidget(self.chain_heading)
        plan_bar = QHBoxLayout()
        self.chain_scope = QComboBox()
        self.chain_scope.setObjectName("projectChainScope")
        self.chain_scope.currentIndexChanged.connect(self.update_chain_scope)
        plan_bar.addWidget(self.chain_scope, 1)
        self.chain_plan_button = QPushButton(tr("Paketkette planen"))
        self.chain_plan_button.setObjectName("projectChainPlan")
        self.chain_plan_button.clicked.connect(self.plan_project_chain)
        plan_bar.addWidget(self.chain_plan_button)
        self.chain_layout.addLayout(plan_bar)
        self.chain_hint = QLabel()
        self.chain_hint.setWordWrap(True)
        self.chain_hint.setTextFormat(Qt.TextFormat.PlainText)
        self.chain_layout.addWidget(self.chain_hint)
        self.chain_preview = QWidget()
        self.chain_preview_layout = QVBoxLayout(self.chain_preview)
        self.chain_preview_layout.setContentsMargins(0, 0, 0, 0)
        self.chain_graph = None
        self.chain_preview_note = QLabel()
        self.chain_preview_note.setWordWrap(True)
        self.chain_preview_layout.addWidget(self.chain_preview_note)
        preview_actions = QHBoxLayout()
        self.chain_save = QPushButton(tr("Plan übernehmen"))
        self.chain_save.setObjectName("saveInlineChainPlan")
        self.chain_save.clicked.connect(self.accept_project_chain)
        preview_actions.addWidget(self.chain_save)
        discard = QPushButton(tr("Vorschlag verwerfen"))
        discard.clicked.connect(self.clear_chain_preview)
        preview_actions.addWidget(discard)
        preview_actions.addStretch()
        self.chain_preview_layout.addLayout(preview_actions)
        self.chain_layout.addWidget(self.chain_preview, 1)
        self.chain_preview.hide()
        self.package_heading = QLabel(tr("Paketübersicht"))
        font = self.package_heading.font()
        font.setPointSize(15)
        font.setBold(True)
        self.package_heading.setFont(font)
        packages_layout.addWidget(self.package_heading)
        self.project_tasks = QWidget()
        task_layout = QVBoxLayout(self.project_tasks)
        task_layout.setContentsMargins(0, 0, 0, 0)
        self.project_task_summary = QLabel()
        self.project_task_summary.setWordWrap(True)
        self.project_task_summary.setObjectName("projectTaskSummary")
        self.project_task_summary.hide()
        self.project_task_summary.setTextFormat(Qt.TextFormat.PlainText)
        task_layout.addWidget(self.project_task_summary)
        filters = QHBoxLayout()
        self.project_task_filter = QComboBox()
        self.project_task_filter.setObjectName("projectTaskFilter")
        self.project_task_filter.addItem(tr("Alle Aufgaben"), "")
        for key, label in (("failed", "Probleme"), ("available", "Aktualisieren / Erstbau"),
                           ("pending", "Laufende Vorgänge"), ("current", "Veröffentlichung bestätigt"),
                           ("unknown", "Unbestätigt / nicht geprüft"), ("github_only", "Nur GitHub")):
            self.project_task_filter.addItem(tr(label), key)
        self.project_ppa_filter = QComboBox()
        self.project_ppa_filter.setObjectName("projectPPAFilter")
        self.project_series_filter = QComboBox()
        self.project_series_filter.setObjectName("projectSeriesFilter")
        self.project_task_search = QLineEdit()
        self.project_task_search.setObjectName("projectTaskSearch")
        self.project_task_search.setPlaceholderText(tr("Projektpakete suchen"))
        # Existing category selector remains the sole filter state; task buttons
        # only select its existing values, without triggering provider reads.
        self.project_task_buttons = {}
        task_buttons = QGridLayout()
        for index, (key, label) in enumerate((
                ("", "Alle"), ("failed", "Probleme prüfen"), ("available", "Pakete aktualisieren"),
                ("pending", "Laufende Builds"), ("unknown", "Paketstände prüfen"),
                ("current", "Aktuelle Pakete"), ("github_only", "Nur GitHub"))):
            button = QPushButton(tr(label))
            button.setObjectName("projectTask_" + (key or "all"))
            button.setCheckable(True)
            button.clicked.connect(lambda _, k=key: self.select_project_task(k))
            self.project_task_buttons[key] = (button, label)
            task_buttons.addWidget(button, index // 4, index % 4)
        # One filter row instead of seven duplicated action-like buttons.
        for button, _ in self.project_task_buttons.values():
            button.hide()
        filters.addWidget(self.project_task_filter)
        filters.addWidget(self.project_ppa_filter)
        filters.addWidget(self.project_series_filter)
        filters.addWidget(self.project_task_search, 1)
        task_layout.addLayout(filters)
        action_bar = QHBoxLayout()
        action_bar.addWidget(self.project_update)
        chain_shortcut = QPushButton(tr("Paketkette planen"))
        chain_shortcut.setProperty("primaryAction", True)
        chain_shortcut.setObjectName("openProjectChain")
        chain_shortcut.clicked.connect(lambda: self.project_tabs.setCurrentWidget(self.chain_tab))
        chain_shortcut.hide()
        self.debian_editor_button = QPushButton(tr("Debian-Dateien bearbeiten"))
        self.debian_editor_button.setObjectName("openDebianEditor")
        self.debian_editor_button.setToolTip(tr("Paket in der Liste auswählen, dann dessen Debian-Dateien öffnen."))
        self.debian_editor_button.setEnabled(False)
        self.debian_editor_button.clicked.connect(self.open_selected_debian_editor)
        action_bar.addStretch()
        task_layout.addLayout(action_bar)
        self.project_tools_toggle = QPushButton(tr("Technische Werkzeuge"))
        self.project_tools_toggle.setObjectName("projectToolsToggle")
        self.project_tools_toggle.setCheckable(True)
        task_layout.addWidget(self.project_tools_toggle, alignment=Qt.AlignmentFlag.AlignLeft)
        self.project_tools = QWidget()
        tools_layout = QHBoxLayout(self.project_tools)
        tools_layout.setContentsMargins(0, 0, 0, 0)
        self.project_matrix_button = QPushButton(tr("Buildstatus nach Ubuntu-Version"))
        self.project_matrix_button.setObjectName("projectCompatibilityMatrix")
        self.project_matrix_button.clicked.connect(self.show_project_matrix)
        tools_layout.addWidget(self.project_matrix_button)
        self.project_failures_button = QPushButton(tr("Fehler vergleichen"))
        self.project_failures_button.setObjectName("projectFailureGroups")
        self.project_failures_button.clicked.connect(self.compare_project_failures)
        tools_layout.addWidget(self.project_failures_button)
        self.project_preflight_button = QPushButton(tr("Build-Vorabprüfung"))
        self.project_preflight_button.setObjectName("projectPreflight")
        self.project_preflight_button.clicked.connect(self.check_project_preflight)
        tools_layout.addWidget(self.project_preflight_button)
        tools_layout.addWidget(self.project_policy)
        tools_layout.addWidget(self.project_log_button)
        tools_layout.addStretch()
        task_layout.addWidget(self.project_tools)
        task_layout.addWidget(self.project_monitor_panel)
        self.project_monitor_panel.hide()
        self.project_tools_toggle.toggled.connect(self.project_monitor_panel.setVisible)
        self.project_tools.hide()
        self.project_tools_toggle.toggled.connect(self.project_tools.setVisible)
        self.project_task_feedback = QLabel()
        self.project_task_feedback.setWordWrap(True)
        task_layout.addWidget(self.project_task_feedback)
        packages_layout.addWidget(self.project_tasks)
        self.project_table = QTableWidget(0, 6)
        self.project_table.setHorizontalHeaderLabels([tr("GitHub-Repository"), tr("Paket / Rezept"),
                                                       tr("Ubuntu"), tr("Rezeptprüfung"), tr("Status"), tr("Letzte Prüfung")])
        self.project_table.setShowGrid(False)
        self.project_table.setObjectName("workspacePackageTable")
        self.project_table.verticalHeader().hide()
        self.project_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.project_table.setAlternatingRowColors(True)
        self.project_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.project_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.project_table.currentCellChanged.connect(self.update_debian_editor_action)
        self.project_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.project_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.project_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        for index, width in ((3, 135), (4, 155), (5, 120)):
            self.project_table.horizontalHeader().setSectionResizeMode(index, QHeaderView.ResizeMode.Interactive)
            self.project_table.setColumnWidth(index, width)
        self.project_table.setColumnHidden(5, True)
        self.project_table.setMinimumWidth(240)
        self.project_table.cellDoubleClicked.connect(lambda *_: self.open_package_workspace())
        package_split = QSplitter(Qt.Orientation.Horizontal)
        package_split.setChildrenCollapsible(False)
        package_split.addWidget(self.project_table)
        package_split.addWidget(self.build_package_inspector())
        package_split.setStretchFactor(0, 3)
        package_split.setStretchFactor(1, 2)
        package_split.setSizes([650, 310])
        packages_layout.addWidget(package_split, 1)
        for control in (self.project_task_filter, self.project_ppa_filter, self.project_series_filter):
            control.currentIndexChanged.connect(lambda _: self.render_project_packages())
        self.project_task_search.textChanged.connect(lambda _: self.render_project_packages())
        self.project_tabs.addTab(self.packages_tab, tr("Pakete"))
        self.project_tabs.addTab(self.chain_tab, tr("Paketketten"))
        self.project_tabs.addTab(self.jobs_tab, tr("Aktivität"))
        self.project_tabs.addTab(self.setup_tab, tr("Paket einrichten"))
        self.package_navigation = QWidget()
        navigation = QHBoxLayout(self.package_navigation)
        navigation.setContentsMargins(0, 0, 0, 0)
        self.package_workspace_nav = {}
        for label, action in (("Übersicht", ""), ("GitHub-Quelle", "github_source"), ("Quelle", "source"), ("Patches", "patches"),
                              ("Builds", "builds"), ("Logs", "log"), ("DEB-Inspektion", "deb")):
            button = QPushButton(tr(label))
            button.setObjectName("packageSection_" + (action or "overview"))
            button.setCheckable(True)
            button.clicked.connect(lambda _, key=action: self.navigate_package_section(key))
            navigation.addWidget(button)
            self.package_workspace_nav[action] = button
        navigation.addStretch(1)
        self.package_workspace_nav["deb"].setToolTip(tr("Lokale DEB-Datei öffnen"))
        self.package_navigation.hide()
        column.addWidget(self.package_navigation)
        self.project_tabs.currentChanged.connect(self.project_tab_changed)
        column.addWidget(self.project_tabs, 1)
        self.set_setup_jobs(())
        outer.addWidget(self.workspace, 1)
        self.show_project(None, None)

    def build_package_inspector(self):
        frame = QFrame()
        frame.setObjectName("packageInspector")
        frame.setMinimumWidth(235)
        frame.setMaximumWidth(440)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(9)
        eyebrow = QLabel(tr("Ausgewähltes Paket"))
        eyebrow.setObjectName("inspectorEyebrow")
        layout.addWidget(eyebrow)
        self.inspector_title = QLabel()
        self.inspector_title.setObjectName("inspectorTitle")
        self.inspector_title.setWordWrap(True)
        self.inspector_title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.inspector_title)
        self.inspector_status = QLabel()
        self.inspector_status.setWordWrap(True)
        self.inspector_status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.inspector_status)
        self.inspector_facts = QLabel()
        self.inspector_facts.setWordWrap(True)
        self.inspector_facts.setTextFormat(Qt.TextFormat.PlainText)
        self.inspector_facts.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.inspector_facts)
        self.inspector_open = QPushButton(tr("Paketübersicht öffnen"))
        self.inspector_open.setObjectName("openPackageWorkspace")
        self.inspector_open.clicked.connect(self.open_package_workspace)
        layout.addWidget(self.inspector_open)
        self.inspector_source = QPushButton(tr("GitHub-Arbeitsbereich öffnen"))
        self.inspector_source.clicked.connect(lambda: self.open_repository_workspace(self.selected_package_row()))
        layout.addWidget(self.inspector_source)
        self.inspector_primary = QPushButton(tr("Paket öffnen"))
        self.inspector_primary.setObjectName("overviewPrimary")
        self.inspector_primary.clicked.connect(lambda: self.activate_selected_package("primary"))
        layout.addWidget(self.inspector_primary)
        self.inspector_details = QPushButton(tr("Status und Buildverlauf"))
        self.inspector_details.clicked.connect(lambda: self.activate_selected_package("details"))
        layout.addWidget(self.inspector_details)
        layout.addWidget(self.debian_editor_button)
        self.inspector_history = QPushButton(tr("Build-Historie"))
        self.inspector_history.clicked.connect(lambda: self.activate_selected_package("history"))
        layout.addWidget(self.inspector_history)
        self.inspector_recipe = QPushButton(tr("Rezept bearbeiten"))
        self.inspector_recipe.clicked.connect(lambda: self.activate_selected_package("recipe"))
        layout.addWidget(self.inspector_recipe)
        self.inspector_github = QPushButton(tr("GitHub-Repository öffnen"))
        self.inspector_github.clicked.connect(lambda: self.activate_selected_package("github"))
        layout.addWidget(self.inspector_github)
        layout.addStretch(1)
        self.inspector_note = QLabel()
        self.inspector_note.setTextFormat(Qt.TextFormat.PlainText)
        self.inspector_note.setWordWrap(True)
        layout.addWidget(self.inspector_note)
        scroll = QScrollArea()
        scroll.setObjectName("workspaceInspectorScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(245)
        scroll.setMaximumWidth(450)
        scroll.setWidget(frame)
        return scroll

    def selected_package_row(self):
        item = self.project_table.item(self.project_table.currentRow(), 0)
        return item.data(Qt.ItemDataRole.UserRole + 2) if item else None

    def update_package_inspector(self):
        row = self.selected_package_row()
        watch = self.project_pr_watches.get(row[0].casefold()) if row else None
        self.project_pr_ack.setEnabled(bool(watch and watch.unread))
        self.inspector_open.setEnabled(bool(row))
        self.inspector_open.setText(tr("Repository-Übersicht öffnen") if row and not row[5] and not row[7]
                                    else tr("Paketübersicht öffnen"))
        self.inspector_source.setEnabled(bool(row and row[0]))
        self.inspector_source.setVisible(bool(row and row[0] and row[4] != "github_only"))
        actions = (self.inspector_primary, self.inspector_details, self.inspector_history,
                   self.inspector_recipe, self.inspector_github)
        if not row:
            self.inspector_title.setText(tr("Paket auswählen"))
            self.inspector_status.clear()
            self.inspector_facts.clear()
            self.inspector_note.setText(tr("Wähle ein Paket aus der Liste, um dessen Status und Aktionen zu sehen."))
            for button in actions:
                button.setEnabled(False)
                button.setVisible(button is self.inspector_primary)
            self.inspector_primary.setText(tr("Paket öffnen"))
            return
        repo, name, archive, series, state, target, note, link, diagnostic, correction, action_state, label, rejection = row
        self.inspector_title.setText(target.name if target else repo.rsplit("/", 1)[-1])
        self.inspector_status.setText(tr(label))
        color = status_color(state, self.dark)
        self.inspector_status.setStyleSheet("font-weight: bold;" + ("color:" + color + ";" if color else ""))
        from .package_overview import project_archive_label
        facts = [("GitHub", repo), (tr("Ziel-PPA"), project_archive_label(archive)),
                 ("Ubuntu", series), (tr("Rezeptprüfung"), tr(diagnostic))]
        if target:
            facts.extend(((tr("Branch"), target.branch or "—"),
                          (tr("Quellcommit"), target.github_sha[:12] or "—"),
                          (tr("PPA-Quellversion"), target.publication_version_label or "—")))
        self.inspector_facts.setText("\n".join(key + ": " + value for key, value in facts))
        if correction and (state in ("unmapped", "unknown", "unchecked", "recipe_error") or diagnostic == "Soll-Abweichung"):
            primary_label = {"assistant": "Paket einrichten", "recheck": "Paketstand prüfen",
                             "recipe_editor": "Rezept korrigieren"}.get(correction, "Paket öffnen")
        elif state == "github_only":
            primary_label = "GitHub-Arbeitsbereich öffnen"
        elif action_state == "available":
            primary_label = "Quellcode importieren" if target and target.state == "import_available" else "Paketbau starten"
        elif action_state == "failed":
            primary_label = "Buildfehler analysieren"
        elif action_state == "details":
            primary_label = "Paketstatus öffnen"
        else:
            primary_label = "Rezept öffnen" if target or link else "GitHub-Repository öffnen"
        self.inspector_primary.setText(tr(primary_label))
        self.inspector_primary.setEnabled(True)
        self.inspector_details.setText(tr("Buildfehler analysieren") if rejection or state == "failed" else tr("Paketstatus öffnen"))
        self.inspector_details.setEnabled(bool(target or link))
        self.inspector_details.setVisible(bool(target or link) and primary_label not in ("Paketstatus öffnen", "Buildfehler analysieren"))
        self.inspector_history.setEnabled(bool(target and target.recipe))
        self.inspector_history.setVisible(bool(target and target.recipe))
        self.inspector_recipe.setEnabled(bool(target and target.recipe))
        self.inspector_recipe.setVisible(bool(target and target.recipe) and primary_label != "Rezept öffnen")
        self.inspector_github.setEnabled(bool(repo))
        self.inspector_github.setVisible(bool(repo) and primary_label != "GitHub-Repository öffnen")
        observed = self.project_observed_at.get(repo.casefold())
        self.inspector_note.setText((tr("Letzter Prüfversuch (UTC)") + ": " + observed) if observed else tr("Noch nicht geprüft"))
        self.inspector_status.setToolTip(note)

    def activate_selected_package(self, action):
        self.activate_package_row(self.selected_package_row(), action)

    def activate_package_row(self, row, action):
        if not row:
            return
        repo, name, archive, series, state, target, note, link, diagnostic, correction, action_state, label, rejection = row
        if action == "primary":
            if correction and state in ("unmapped", "unknown", "unchecked", "recipe_error"):
                self.window.open_project_correction(repo, link, correction)
            elif state == "github_only":
                self.open_repository_workspace(row)
            elif correction and diagnostic == "Soll-Abweichung":
                self.window.open_project_correction(repo, link, correction)
            else:
                self.window.open_project_package_target(repo, target, action_state, link)
        elif action == "details":
            self.window.open_project_package_target(repo, target, "failed" if rejection else "details", link)
        elif action == "github":
            self.window.open_home_repository(repo)
        elif target and target.recipe and not self.window.write_in_progress():
            if action == "history":
                self.window.request_detail("recipe_builds", target.recipe, 0)
            elif action == "recipe":
                self.window.enqueue_detail("recipe_details", target.recipe)

    @staticmethod
    def package_row_key(row):
        return (row[0], row[2], row[3], row[7]) if row else None

    def workspace_package_row(self):
        if self.package_workspace_key is None:
            return None
        # The table already contains the current observed projection. Never
        # redirect an open package page to an unrelated newly selected row.
        for index in range(self.project_table.rowCount()):
            item = self.project_table.item(index, 0)
            row = item.data(Qt.ItemDataRole.UserRole + 2) if item else None
            if self.package_row_key(row) == self.package_workspace_key:
                return row
        return None

    def open_repository_workspace(self, row):
        if not row or not row[0] or self.window.write_in_progress():
            return
        self.show_package_workspace(row)
        self.navigate_package_section("github_source")

    def open_package_workspace(self):
        self.show_package_workspace(self.selected_package_row())

    def show_package_workspace(self, row):
        if not row:
            return
        self.package_workspace_key = self.package_row_key(row)
        if self.package_workspace is None:
            self.package_workspace = self.build_package_workspace()
            self.project_tabs.addTab(self.package_workspace, tr("Paketübersicht"))
        self.update_package_workspace()
        if self.package_workspace is not None:
            self.project_tabs.setCurrentWidget(self.package_workspace)
        self.sync_package_navigation()

    def close_package_workspace(self):
        self.package_workspace_key = None
        page, self.package_workspace = self.package_workspace, None
        if page is not None:
            index = self.project_tabs.indexOf(page)
            if index >= 0:
                self.project_tabs.removeTab(index)
            page.deleteLater()

    def workspace_action(self, action):
        row = self.workspace_package_row()
        if not row or self.window.write_in_progress():
            return
        repo, name, archive, series, state, target, note, link, diagnostic, correction, action_state, label, rejection = row
        if action == "refresh":
            self.window.refresh_project_sources((repo,), known=True)
        elif action == "github_source":
            self.open_repository_workspace(row)
        elif action == "patches":
            from .packaging_draft import editor_target_supported
            if editor_target_supported(target):
                self.window.open_debian_editor(target)
        elif action == "build":
            if action_state == "available":
                self.window.open_project_package_target(repo, target, action_state, link)
        elif action == "log":
            if target:
                self.window.open_project_observed_build(repo, target, "log")
        elif action == "last_build":
            if target:
                self.window.open_project_observed_build(repo, target, "details")
        else:
            # Delegate through the existing exact row owner, without changing
            # the visible table selection or using a stale reviewed target.
            self.activate_package_row(row, action)

    def build_package_workspace(self):
        page = QWidget()
        page.setObjectName("packageWorkspace")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 8, 12, 12)
        layout.setSpacing(10)

        breadcrumb = QHBoxLayout()
        back = QPushButton(tr("‹ Pakete"))
        back.setObjectName("packageWorkspaceBack")
        back.clicked.connect(lambda: self.project_tabs.setCurrentWidget(self.packages_tab))
        breadcrumb.addWidget(back)
        self.package_breadcrumb = QLabel()
        self.package_breadcrumb.setTextFormat(Qt.TextFormat.PlainText)
        breadcrumb.addWidget(self.package_breadcrumb, 1)
        close = QPushButton(tr("Schließen"))
        close.clicked.connect(self.close_package_workspace)
        breadcrumb.addWidget(close)
        layout.addLayout(breadcrumb)

        header = QFrame()
        header.setObjectName("overviewCard")
        head = QHBoxLayout(header)
        head.setContentsMargins(14, 12, 14, 12)
        name_col = QVBoxLayout()
        self.package_workspace_title = QLabel()
        self.package_workspace_title.setObjectName("packageWorkspaceTitle")
        self.package_workspace_title.setTextFormat(Qt.TextFormat.PlainText)
        self.package_workspace_title.setWordWrap(True)
        name_col.addWidget(self.package_workspace_title)
        self.package_workspace_subtitle = QLabel()
        self.package_workspace_subtitle.setWordWrap(True)
        self.package_workspace_subtitle.setTextFormat(Qt.TextFormat.PlainText)
        name_col.addWidget(self.package_workspace_subtitle)
        head.addLayout(name_col, 2)
        self.package_version_chip = QLabel()
        self.package_version_chip.setObjectName("packageVersionChip")
        self.package_version_chip.setWordWrap(True)
        self.package_version_chip.setTextFormat(Qt.TextFormat.PlainText)
        head.addWidget(self.package_version_chip, 1)
        self.package_status_chip = QLabel()
        self.package_status_chip.setWordWrap(True)
        self.package_status_chip.setTextFormat(Qt.TextFormat.PlainText)
        head.addWidget(self.package_status_chip, 1)
        self.package_build_action = QPushButton(tr("Paketbau starten"))
        self.package_build_action.setObjectName("overviewPrimary")
        self.package_build_action.clicked.connect(lambda: self.workspace_action("build"))
        head.addWidget(self.package_build_action)
        layout.addWidget(header)


        def card(title):
            frame = QFrame()
            frame.setObjectName("overviewCard")
            column = QVBoxLayout(frame)
            column.setContentsMargins(14, 10, 14, 12)
            column.setSpacing(8)
            heading = QLabel(tr(title))
            heading.setObjectName("packageCardHeading")
            column.addWidget(heading)
            return frame, column

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        info, info_layout = card("Paketinformationen")
        info_grid = QGridLayout()
        self.package_info_labels = {}
        for i, (key, label) in enumerate((("name", "Paketname"), ("version", "PPA-Quellversion"),
                ("archive", "Ziel-PPA"), ("series", "Ubuntu-Serie"), ("branch", "Branch"),
                ("commit", "Quellcommit"), ("repo", "GitHub"), ("recipe", "Rezeptprüfung"))):
            key_label = QLabel(tr(label))
            key_label.setObjectName("inspectorEyebrow")
            value = QLabel()
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            info_grid.addWidget(key_label, i, 0)
            info_grid.addWidget(value, i, 1)
            self.package_info_labels[key] = value
        info_grid.setColumnStretch(1, 1)
        info_layout.addLayout(info_grid)
        info_layout.addStretch(1)
        grid.addWidget(info, 0, 0)

        status, status_layout = card("Status & Quelle")
        self.package_stage_labels = []
        for i in range(4):
            value = QLabel()
            value.setWordWrap(True)
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            status_layout.addWidget(value)
            self.package_stage_labels.append(value)
        self.package_observation = QLabel()
        self.package_observation.setTextFormat(Qt.TextFormat.PlainText)
        self.package_observation.setWordWrap(True)
        status_layout.addWidget(self.package_observation)
        status_layout.addStretch(1)
        grid.addWidget(status, 0, 1)

        quick, quick_layout = card("Schnellaktionen")
        quick_grid = QGridLayout()
        self.package_quick_actions = {}
        for i, (label, action) in enumerate((("Paketstand prüfen", "refresh"), ("Paketstatus öffnen", "details"),
                ("Patches", "patches"), ("Rezept bearbeiten", "recipe"),
                ("GitHub-Repository öffnen", "github"), ("Build-Historie", "history"),
                ("GitHub-Arbeitsbereich öffnen", "github_source"))):
            button = QPushButton(tr(label))
            button.setMinimumHeight(42)
            button.clicked.connect(lambda _, key=action: self.workspace_action(key))
            quick_grid.addWidget(button, i // 2, i % 2)
            self.package_quick_actions[action] = button
        quick_layout.addLayout(quick_grid)
        quick_layout.addStretch(1)
        grid.addWidget(quick, 1, 0)

        activity, activity_layout = card("Letzte Beobachtungen")
        self.package_activity = QLabel()
        self.package_activity.setWordWrap(True)
        self.package_activity.setTextFormat(Qt.TextFormat.PlainText)
        self.package_activity.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        activity_layout.addWidget(self.package_activity)
        activity_layout.addStretch(1)
        grid.addWidget(activity, 1, 1)

        history, history_layout = card("Build-Historie")
        self.package_build_table = QTableWidget(0, 3)
        self.package_build_table.setHorizontalHeaderLabels([tr("Build-Typ"), tr("Architektur"), tr("Status")])
        self.package_build_table.verticalHeader().hide()
        self.package_build_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.package_build_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.package_build_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.package_build_table.setShowGrid(False)
        self.package_build_table.setMinimumHeight(135)
        history_layout.addWidget(self.package_build_table)
        self.package_history_note = QLabel()
        self.package_history_note.setWordWrap(True)
        history_layout.addWidget(self.package_history_note)
        history_button = QPushButton(tr("Beobachteten Build öffnen"))
        history_button.clicked.connect(lambda: self.workspace_action("last_build"))
        self.package_last_build_button = history_button
        history_layout.addWidget(history_button)
        grid.addWidget(history, 2, 0, 1, 2)
        layout.addLayout(grid)
        layout.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll)
        return page

    def update_package_workspace(self):
        if self.package_workspace is None:
            self.sync_package_navigation()
            return
        row = self.workspace_package_row()
        if not row:
            self.close_package_workspace()
            return
        from .package_overview import project_archive_label
        from .package_refresh import package_stage_summary
        from .packaging_draft import editor_target_supported
        repo, name, archive, series, state, target, note, link, diagnostic, correction, action_state, label, rejection = row
        name = target.name if target else repo.rsplit("/", 1)[-1]
        version = target.publication_version_label if target else ""
        repository_only = not target and not link
        self.package_breadcrumb.setText((self.project.name if self.project else "") + "  ›  " +
                                        tr("Repositorys" if repository_only else "Pakete") + "  ›  " + name)
        self.package_workspace_title.setText(name)
        self.package_workspace_subtitle.setText(repo if repository_only else
                                               repo + " · " + project_archive_label(archive) + " · " + series)
        index = self.project_tabs.indexOf(self.package_workspace)
        if index >= 0:
            self.project_tabs.setTabText(index, tr("Repository-Übersicht" if repository_only else "Paketübersicht"))
        self.package_version_chip.setText(version or tr("Version nicht bestätigt"))
        self.package_status_chip.setText(tr(label))
        color = status_color(state, self.dark)
        self.package_status_chip.setStyleSheet("font-weight: bold; padding: 6px; border-radius: 6px;" +
            ("color:" + color + ";" if color else ""))
        self.package_build_action.setText(tr("Quellcode importieren") if target and target.state == "import_available" else tr("Paketbau starten"))
        self.package_build_action.setEnabled(bool(target and action_state == "available"))
        self.package_build_action.setVisible(not repository_only)
        values = {"name": name, "version": version, "archive": project_archive_label(archive),
                  "series": series, "branch": target.branch if target else "",
                  "commit": target.github_sha if target else "", "repo": repo, "recipe": tr(diagnostic)}
        for key, value in values.items():
            self.package_info_labels[key].setText(value or "—")
        from PySide6.QtCore import QLocale
        from .i18n import resolved_language
        german = resolved_language(self.window.settings.value("appearance/language", "system", type=str),
                                   QLocale.system().name()) != "en"
        stages = package_stage_summary(target, german).splitlines() if target else []
        stale = target and target.recipe_check == "stale"
        stale_note = stages.pop(0) if stale and stages else ""
        for i, value in enumerate(self.package_stage_labels):
            value.setText(stages[i] if i < len(stages) else tr("Nicht bestätigt"))
        observed = self.project_observed_at.get(repo.casefold())
        observation = (tr("Letzter Prüfversuch (UTC)") + ": " + observed) if observed else tr("Noch nicht geprüft")
        self.package_observation.setText((stale_note + "\n" if stale_note else "") + observation)
        activity = []
        if target:
            for title, value in (("Quellcommit", target.head_date), ("Letzter Build", target.last_build_date)):
                if value:
                    activity.append(tr(title) + ": " + value)
        if observed:
            activity.append(tr("Letzter Prüfversuch (UTC)") + ": " + observed)
        self.package_activity.setText("\n\n".join(activity) or tr("Keine beobachtete Aktivität."))
        builds = []
        if target:
            if target.observed_recipe_build:
                builds.append((tr("Quellpaketbau"), "—", target.observed_recipe_state))
            for architecture, build_state, build_link in target.binary_builds:
                builds.append((tr("Binär-Build"), architecture, build_state))
        self.package_build_table.setRowCount(len(builds))
        for index, build in enumerate(builds):
            for col, value in enumerate(build):
                self.package_build_table.setItem(index, col, QTableWidgetItem(tr(value) if value else "—"))
        self.package_history_note.setText(tr("Beobachtete Buildversuche des ausgewählten Paketziels; keine vollständige Historie.") if builds else tr("Keine Buildversuche nachgewiesen."))
        can_recipe = bool(target and target.recipe)
        can_patch = editor_target_supported(target)
        can_observed = bool(target and (target.failed_builds or target.observed_recipe_build or target.binary_builds))
        self.package_last_build_button.setEnabled(can_observed)
        self.sync_package_navigation()
        for action, enabled in (("refresh", bool(repo)), ("details", bool(target or link)), ("patches", can_patch),
                                ("recipe", can_recipe), ("github", bool(repo)), ("history", can_recipe),
                                ("github_source", bool(repo))):
            self.package_quick_actions[action].setEnabled(enabled)

    def exact_package_row(self, target=None, context=None):
        rows = []
        for index in range(self.project_table.rowCount()):
            item = self.project_table.item(index, 0)
            row = item.data(Qt.ItemDataRole.UserRole + 2) if item else None
            candidate = row[5] if row else None
            if candidate is None:
                continue
            if target is not None and candidate.identity == getattr(target, "identity", None):
                rows.append(row)
            elif context is not None and (candidate.github, candidate.recipe,
                    candidate.archive, candidate.series) == (context.github, context.recipe,
                    context.archive, context.series):
                observed = {(build.kind, build.link) for build in candidate.failed_builds}
                observed.add(("recipe", candidate.observed_recipe_build))
                observed.update(("binary", link) for _, _, link in candidate.binary_builds)
                if context.build.link and (context.build.kind, context.build.link) in observed:
                    rows.append(row)
        return rows[0] if len(rows) == 1 else None

    def package_row_for_key(self, key):
        if key is None:
            return None
        for index in range(self.project_table.rowCount()):
            item = self.project_table.item(index, 0)
            row = item.data(Qt.ItemDataRole.UserRole + 2) if item else None
            if row and self.package_row_key(row) == key:
                return row
        return None

    def package_navigation_context(self):
        tab = self.project_tabs.currentWidget()
        if self.project is None:
            return None, None, None
        if tab is self.package_workspace and tab is not None:
            row = self.workspace_package_row()
            return row, row[5] if row else None, "" if row else None
        if tab is self.github_source and tab is not None and self.github_source_context is not None:
            scope, key = self.github_source_context
            if scope == self.window.debian_editor_context():
                row = self.package_row_for_key(key)
                if row:
                    return row, row[5], "github_source"
        if tab is self.deb_page and tab is not None and self.deb_context is not None:
            scope, key = self.deb_context
            if scope == self.window.debian_editor_context():
                row = self.package_row_for_key(key)
                if row:
                    return row, row[5], "deb"
        editor = self.editor_page
        if tab is editor and editor is not None and editor.context_valid:
            target = editor.snapshot.target
            return self.exact_package_row(target=target), target, editor.workspace_section()
        for slot, section in (("build_page", "builds"), ("log_page", "log"), ("analysis_page", "log")):
            if tab is not None and tab is getattr(self, slot):
                context = self.build_output_contexts.get(slot)
                if context is not None and context.identity == self.project_identity:
                    row = self.exact_package_row(context=context)
                    if row:
                        return row, row[5], section
        return None, None, None

    def sync_package_navigation(self, *_):
        from .packaging_draft import editor_target_supported
        row, target, section = self.package_navigation_context()
        self.package_navigation.setVisible(section is not None and self.picker.isHidden())
        editor = self.editor_page
        active_editor = editor is not None and self.project_tabs.currentWidget() is editor
        can_edit = bool(target and (active_editor or editor_target_supported(target)))
        can_patch = can_edit and (not active_editor or bool(editor.series_path.count()))
        observed = bool(target and (getattr(target, "failed_builds", ())
                        or getattr(target, "observed_recipe_build", "")
                        or getattr(target, "binary_builds", ())))
        for action, enabled in (("", row is not None), ("github_source", row is not None), ("source", can_edit),
                                ("patches", can_patch), ("builds", observed),
                                ("log", observed), ("deb", row is not None)):
            button = self.package_workspace_nav[action]
            button.setEnabled(enabled)
            button.setChecked(section == action)

    def navigate_package_section(self, action):
        row, target, section = self.package_navigation_context()
        if section is None or self.window.write_in_progress():
            self.sync_package_navigation()
            return
        if action == "":
            self.show_package_workspace(row)
        elif action == "github_source" and row is not None:
            if self.github_source is not None and self.github_source_context == (self.window.debian_editor_context(), self.package_row_key(row)):
                self.project_tabs.setCurrentWidget(self.github_source)
            else:
                self.window.open_github_source()
        elif action == "deb" and row is not None:
            if self.deb_page is not None and self.deb_context == (self.window.debian_editor_context(), self.package_row_key(row)):
                self.project_tabs.setCurrentWidget(self.deb_page)
            else:
                self.window.open_deb_inspection()
        elif action in ("source", "patches") and target is not None:
            editor = self.editor_page
            if editor is not None and editor.context_valid and self.project_tabs.currentWidget() is editor:
                editor.set_workspace_section(action)
            else:
                self.window.open_debian_editor(target, section=action)
        elif action in ("builds", "log") and target is not None:
            editor = self.editor_page
            slot = "build_page" if action == "builds" else "log_page"
            if (editor is not None and editor.context_valid
                    and self.project_tabs.currentWidget() is editor
                    and slot in editor.output_pages):
                editor.output_tabs.setCurrentWidget(editor.output_pages[slot][1])
            else:
                self.window.open_project_observed_build(target.github, target,
                    "details" if action == "builds" else "log")
        self.sync_package_navigation()

    def attach_editor(self, editor):
        self.editor_page = editor
        editor.section_changed.connect(self.sync_package_navigation)
        editor.setWindowFlags(Qt.WindowType.Widget)
        editor.workspace_closed = lambda: self.detach_editor(editor)
        self.project_tabs.addTab(editor, tr("Debian / Patches"))
        self.project_tabs.setCurrentWidget(editor)
        editor.show()

    def detach_editor(self, editor):
        if self.editor_page is not editor:
            return
        self.editor_page = None
        editor.section_changed.disconnect(self.sync_package_navigation)
        index = self.project_tabs.indexOf(editor)
        if index >= 0:
            self.project_tabs.removeTab(index)
        editor.deleteLater()
        self.project_tabs.setCurrentWidget(self.packages_tab)

    def detach_read_page(self, slot, dialog):
        if getattr(self, slot) is not dialog:
            return
        setattr(self, slot, None)
        self.build_output_contexts.pop(slot, None)
        if slot == "deb_page":
            self.deb_context = None
        if slot == "github_source":
            self.github_source_context = None
        was_current = self.project_tabs.currentWidget() is dialog
        index = self.project_tabs.indexOf(dialog)
        if index >= 0:
            self.project_tabs.removeTab(index)
        if was_current:
            self.project_tabs.setCurrentWidget(self.packages_tab)

    def dismiss_read_page(self, slot):
        dialog = getattr(self, slot)
        if dialog is None:
            return
        # A QDialog hidden by QTabWidget may not emit finished on close().
        # Detach explicitly, then reject (never accept a pending action).
        self.detach_read_page(slot, dialog)
        dialog.reject()

    def attach_read_page(self, slot, dialog, title):
        replacing = getattr(self, slot) is self.project_tabs.currentWidget() and getattr(self, slot) is not None
        restoring = self.project_tab_restoring
        if replacing:
            self.project_tab_restoring = True
        try:
            self.dismiss_read_page(slot)
            setattr(self, slot, dialog)
            dialog.setWindowFlags(Qt.WindowType.Widget)
            dialog.finished.connect(lambda *_: self.detach_read_page(slot, dialog))
            self.project_tabs.addTab(dialog, title)
            self.project_tabs.setCurrentWidget(dialog)
            dialog.show()
        finally:
            self.project_tab_restoring = restoring

    def attach_build_output(self, slot, dialog, title, context):
        editor = self.editor_page
        if (editor is not None and context is not None
                and context.identity == self.project_identity
                and self.project_tabs.currentWidget() is editor
                and editor.matches_observed_build(context)):
            editor.attach_output_page(slot, dialog, title)
        else:
            self.attach_read_page(slot, dialog, title)
            if context is not None:
                self.build_output_contexts[slot] = context
            self.sync_package_navigation()

    def attach_github_source(self, dialog, scope, key):
        self.attach_read_page("github_source", dialog, tr("GitHub-Quelle"))
        self.github_source_context = (scope, key)
        self.sync_package_navigation()

    def attach_deb_inspection(self, dialog, scope, key):
        self.attach_read_page("deb_page", dialog, tr("DEB-Inspektion"))
        self.deb_context = (scope, key)
        self.sync_package_navigation()

    def attach_build_log(self, dialog, context=None):
        self.attach_build_output("log_page", dialog, tr("Build-Log"), context)

    def attach_package_status(self, dialog):
        self.attach_read_page("status_page", dialog, tr("Paketstatus"))

    def attach_build_details(self, dialog, context=None):
        self.attach_build_output("build_page", dialog, tr("Build-Details"), context)

    def attach_repair_analysis(self, dialog, context=None):
        self.attach_build_output("analysis_page", dialog, tr("Reparaturanalyse"), context)

    def attach_recipe_editor(self, dialog):
        self.attach_read_page("recipe_page", dialog, tr("Rezept bearbeiten"))

    def attach_recipe_config(self, dialog):
        self.attach_read_page("config_page", dialog, tr("Daily / Ubuntu"))

    def attach_repair_status(self, dialog):
        self.attach_read_page("repair_page", dialog, tr("Reparaturstatus"))

    def sync_workspace_tree(self):
        from .ui_project_profiles import ProjectProfilesPanel
        panel = getattr(self.window, "project_profiles", None)
        if not isinstance(panel, ProjectProfilesPanel):
            return
        editor = self.editor_page
        active = (editor is not None and editor.context_valid
                  and self.window.view_mode == "home"
                  and self.project_tabs.currentWidget() is editor
                  and self.project is not None and self.project == panel.selected)
        panel.set_workspace_editor(editor if active else None)

    def sync_editor_context(self):
        if self.github_source_context is not None and self.github_source_context[0] != self.window.debian_editor_context():
            self.dismiss_read_page("github_source")
        if self.deb_context is not None and self.deb_context[0] != self.window.debian_editor_context():
            self.dismiss_read_page("deb_page")
        if self.editor_page is not None:
            self.editor_page.set_context_valid(self.editor_page.context == self.window.debian_editor_context())
        self.sync_workspace_tree()
        self.sync_package_navigation()
        for page in (self.recipe_page, self.config_page):
            if page is not None:
                page.sync_context()

    def show_project(self, project, identity):
        changed = identity != self.project_identity
        self.project = project
        self.project_identity = identity
        if changed:
            self.project_tab_history.clear()
            self.close_package_workspace()
            for slot in ("log_page", "status_page", "build_page", "analysis_page", "repair_page", "deb_page", "github_source"):
                self.dismiss_read_page(slot)
            self.project_reviews.clear()
            self.project_pr_watches.clear()
            self.project_pr_errors.clear()
            self.project_observed_at.clear()
            self.project_table.setCurrentCell(-1, -1)
            for control in (self.project_task_filter, self.project_ppa_filter, self.project_series_filter):
                control.blockSignals(True)
                control.setCurrentIndex(0)
                control.blockSignals(False)
            self.project_task_search.blockSignals(True)
            self.project_task_search.clear()
            self.project_task_search.blockSignals(False)
            self.project_check_refs = ()
            self.project_check_done.clear()
            self.project_check_active = ""
            self.project_progress.hide()
            self.project_phase_timer.stop()
            self.project_log_lines.clear()
            self.project_log.clear()
            self.project_phase_text = ""
            self.picker.hide()
            self.clear_chain_preview()
            self.project_tabs.setCurrentIndex(0)
            self.project_tab_history.clear()
            self.last_project_tab = self.project_tabs.currentWidget()
            self.project_tools_toggle.setChecked(False)
        self.project_title.setText(project.name if project else tr("Projekt auswählen"))
        self.project_add.setVisible(project is not None)
        self.project_overview_widget.setVisible(project is not None)
        self.project_refresh.setVisible(bool(project and project.repositories))
        self.project_pr_refresh.setVisible(bool(project and project.repositories))
        self.project_pr_ack.setVisible(bool(project and project.repositories))
        has_sources = bool(project and any(not ref.endswith("/*") for ref in project.repositories))
        self.project_log_button.setVisible(has_sources)
        self.project_log_box.setVisible(has_sources and self.project_log_button.isChecked())
        self.project_policy.setVisible(has_sources)
        self.project_update.setVisible(has_sources)
        self.project_monitor.setVisible(has_sources)
        self.project_monitor_note.setVisible(has_sources)
        self.package_heading.setVisible(has_sources)
        self.project_table.setVisible(has_sources)
        self.project_tasks.setVisible(has_sources)
        self.project_tabs.setVisible(bool(project) and self.picker.isHidden())
        self.project_tabs.setTabEnabled(self.project_tabs.indexOf(self.setup_tab), has_sources)
        self.setup_panel.setVisible(has_sources)
        self.setup_job_panel.setVisible(bool(project))
        self.render_setup_choices()
        if not project:
            self.project_note.setText(tr("Wähle links ein Projekt oder lege ein neues Projekt an."))
        elif not has_sources:
            self.project_note.setText(tr("Noch keine GitHub-Quellen hinzugefügt."))
        elif changed:
            self.project_note.setText(tr("Launchpad-Pakete zu den ausgewählten GitHub-Quellen"))
        self.render_project_packages()
        self.sync_editor_context()

    def set_setup_jobs(self, jobs):
        item = self.setup_job_list.currentItem()
        previous = item.data(Qt.ItemDataRole.UserRole) if item else None
        self.setup_jobs = tuple(jobs)
        self.project_tabs.setTabText(self.project_tabs.indexOf(self.jobs_tab), tr("Aktivität"))
        self.setup_job_list.clear()
        labels = {"waiting": "Wartet", "error": "Fehler", "unconfirmed": "Unbestätigt",
                  "conflict": "Konflikt", "complete": "Einrichtung bestätigt", "cancelled": "Angehalten"}
        for job in self.setup_jobs:
            progress = job.progress
            item = QListWidgetItem(job.github + " · " + job.branch + " · " + tr("Commit bestätigt" if job.sync_commit else "Veröffentlicht" if job.repair_receipt and progress.state == "complete" else "Build beauftragt" if job.sync_recipe and progress.state == "complete" else labels.get(progress.state, progress.state)))
            item.setData(Qt.ItemDataRole.UserRole, progress.job_id)
            self.setup_job_list.addItem(item)
            if progress.job_id == previous:
                self.setup_job_list.setCurrentItem(item)
        if self.setup_job_list.count() and self.setup_job_list.currentRow() < 0:
            self.setup_job_list.setCurrentRow(0)
        self.show_setup_job(self.setup_job_list.currentRow())

    def show_setup_job(self, index):
        job = self.setup_jobs[index] if 0 <= index < len(self.setup_jobs) else None
        active = bool(job and job.progress.state not in ("complete", "cancelled"))
        history = bool(job and (job.sync_commit or job.repair_receipt or (job.sync_recipe and not active)))
        self.setup_job_check.setText(tr("Rezepte prüfen") if job and job.sync_commit else tr("Reparaturstatus öffnen") if history and job.repair_receipt else tr("Rezept-Builds öffnen") if history else tr("Fortsetzen / erneut prüfen"))
        self.setup_job_check.setEnabled(active or history)
        direct = bool(job and job.sync_build and not active)
        self.setup_job_cancel.setText(tr("Build-Details öffnen") if direct else tr("Auftrag anhalten"))
        self.setup_job_cancel.setEnabled(active or direct)
        self.setup_job_repair.setVisible(bool(direct and self.window.setup_job_repair(job)))
        if job is None:
            self.setup_job_status.setText(tr("Keine bestätigten Paketierungsaufträge geladen."))
        else:
            self.setup_job_status.setText(job.archive + "\n" + job.progress.message + "\n" +
                "\n".join(step + " · " + state + (" · " + link if link else "")
                          for step, state, link in job.progress.steps))

    def setup_job_action(self, action):
        index = self.setup_job_list.currentRow()
        if 0 <= index < len(self.setup_jobs):
            job = self.setup_jobs[index]
            if action == "advance" and (job.sync_commit or job.repair_receipt):
                action = "history"
            elif job.progress.state in ("complete", "cancelled"):
                if action == "advance" and job.sync_recipe:
                    action = "history"
                elif action == "cancel" and job.sync_build:
                    action = "build"
            self.window.setup_job_action(action, job.progress.job_id)

    def set_setup_archives(self, account, archives):
        self.setup_archive_account = account
        self.setup_archives = tuple(archives)
        self.render_setup_choices()

    def render_setup_choices(self):
        previous = self.setup_sources.currentItem()
        name = previous.text() if previous else ""
        self.setup_sources.clear()
        if self.project:
            self.setup_sources.addItems([ref for ref in self.project.repositories if not ref.endswith("/*")])
        matches = self.setup_sources.findItems(name, Qt.MatchFlag.MatchExactly)
        if matches:
            self.setup_sources.setCurrentItem(matches[0])
        elif self.setup_sources.count():
            self.setup_sources.setCurrentRow(0)
        previous = self.setup_targets.currentItem()
        target = previous.data(Qt.ItemDataRole.UserRole) if previous else ""
        self.setup_targets.clear()
        item = QListWidgetItem(tr("Hier ablegen · Ziel auswählen"))
        item.setData(Qt.ItemDataRole.UserRole, "")
        self.setup_targets.addItem(item)
        account = getattr(self.window, "active_account", None)
        if account:
            names = set()
            observed = set()
            if self.setup_archive_account == account:
                observed.update(a.name for a in self.setup_archives)
                names.update(observed)
            if self.project:
                names.update(value.split("/", 1)[1] for value in self.project.ppas
                             if value.split("/", 1)[0].casefold() == account.casefold())
            for name in sorted(names):
                item = QListWidgetItem("~" + account + "/" + name + ("" if name in observed else " · " + tr("Profilziel")) )
                item.setData(Qt.ItemDataRole.UserRole,
                             "https://api.launchpad.net/devel/~" + account + "/+archive/ubuntu/" + name)
                self.setup_targets.addItem(item)
        self.setup_targets.setCurrentRow(0)
        for i in range(self.setup_targets.count()):
            if self.setup_targets.item(i).data(Qt.ItemDataRole.UserRole) == target:
                self.setup_targets.setCurrentRow(i)
                break

    def submit_setup(self, github, target, branch):
        self.window.open_dashboard_package_setup(github, target, branch)

    def setup_selected(self):
        item, target = self.setup_sources.currentItem(), self.setup_targets.currentItem()
        if item is not None:
            self.submit_setup(item.text(), target.data(Qt.ItemDataRole.UserRole) if target else "",
                              self.setup_branch.text().strip())

    def begin_project_picker(self, owner):
        self.picker_owner.setText("GitHub · " + owner if owner else tr("GitHub-Konto verbinden"))
        self.picker_list.clear()
        self.picker_message.setText(tr("GitHub-Repositories werden geladen …") if owner else tr("Bitte GitHub in den Einstellungen verbinden."))
        self.picker_save.setEnabled(False)
        self.project_tabs.hide()
        self.package_navigation.hide()
        self.picker.show()

    def close_project_picker(self):
        self.picker.hide()
        self.project_tabs.setVisible(self.project is not None)
        self.sync_package_navigation()

    def receive_project_choices(self, choices, partial, error):
        if self.picker.isHidden() or self.project is None:
            return
        existing = {v.casefold() for v in self.project.repositories}
        checked = {self.picker_list.item(i).text().casefold() for i in range(self.picker_list.count())
                   if self.picker_list.item(i).checkState() == Qt.CheckState.Checked}
        self.picker_list.blockSignals(True)
        self.picker_list.clear()
        for repo in choices:
            item = QListWidgetItem(repo)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if repo.casefold() in existing | checked else Qt.CheckState.Unchecked)
            if repo.casefold() in existing:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            self.picker_list.addItem(item)
        self.picker_list.blockSignals(False)
        self.picker_message.setText(error or (tr("Weitere Repositories möglich; geladene Einträge sind auswählbar.") if partial else tr("Repositories auswählen und hinzufügen.")))
        self.filter_project_choices(self.picker_search.text())
        self.update_picker_save()

    def filter_project_choices(self, query):
        for i in range(self.picker_list.count()):
            item = self.picker_list.item(i)
            item.setHidden(query.casefold() not in item.text().casefold())

    def selected_project_choices(self):
        return tuple(self.picker_list.item(i).text() for i in range(self.picker_list.count())
                     if self.picker_list.item(i).checkState() == Qt.CheckState.Checked
                     and self.picker_list.item(i).flags() & Qt.ItemFlag.ItemIsEnabled)

    def update_picker_save(self, *_):
        self.picker_save.setEnabled(bool(self.selected_project_choices()))

    def save_project_choices(self):
        choices = self.selected_project_choices()
        if self.project and choices:
            self.close_project_picker()
            self.window.add_project_sources(self.project, choices)

    def begin_project_check(self, refs):
        self.project_check_refs = tuple(ref.casefold() for ref in refs)
        self.project_check_done.clear()
        self.project_check_active = ""
        self.project_progress.setRange(0, len(refs))
        self.project_progress.setValue(0)
        self.project_progress.setFormat(tr("Geprüfte GitHub-Quellen") + " %v/%m")
        self.project_progress.show()
        self.project_check_started = monotonic()
        self.project_phase_text = ""
        self.append_project_log(f"--- Neuer Prüfauftrag · {len(refs)} Quellen ---")
        self.set_project_phase(tr("Paketprüfung vorbereitet …"))
        self.project_phase_timer.start()
        self.update_project_check_rows()

    def append_project_log(self, line):
        self.project_log_lines.append(line)
        self.project_log.appendPlainText(line)

    def close_project_phase(self, timestamp=None):
        if not self.project_phase_text:
            return
        now = monotonic() if timestamp is None else timestamp
        elapsed = max(0, now - self.project_check_started)
        duration = max(0, now - self.project_phase_started)
        self.append_project_log(f"+{elapsed:7.2f} s | {duration:6.2f} s | {self.project_phase_text}")
        self.project_phase_text = ""

    def set_project_phase(self, message, timestamp=None):
        now = monotonic() if timestamp is None else timestamp
        self.close_project_phase(now)
        self.project_phase_text = message
        self.project_phase_started = now
        self.update_project_phase_clock()

    def update_project_phase_clock(self):
        if not self.project_check_refs:
            return
        now = monotonic()
        phase_seconds = max(0, int(now - self.project_phase_started))
        total_seconds = max(0, int(now - self.project_check_started))
        # Measured time only, no guessed remaining time or percentage.
        self.project_note.setText(self.project_phase_text + f" · {phase_seconds} s " +
                                  tr("Schritt") + f" / {total_seconds} s " + tr("gesamt"))

    def set_project_check_active(self, name):
        self.project_check_active = name.casefold()
        self.update_project_check_rows()

    def update_project_check_rows(self):
        for index in range(self.project_table.rowCount()):
            item = self.project_table.item(index, 0)
            if item is None:
                continue
            identity = item.data(Qt.ItemDataRole.UserRole)
            if not identity:
                continue
            name, original = identity
            if not original:
                continue
            key = name.casefold()
            active = key == self.project_check_active
            pending = key in self.project_check_refs and key not in self.project_check_done
            suffix = " · " + tr("wird geprüft …") if active else " · " + tr("wartet") if pending else ""
            item.setText(original + suffix)
            font = item.font()
            font.setBold(active)
            item.setFont(font)

    def finish_project_check(self, cancelled=False):
        self.project_check_refs = ()
        self.project_check_active = ""
        self.project_phase_timer.stop()
        self.close_project_phase()
        self.append_project_log("--- " + tr("Abgebrochen" if cancelled else "Prüfauftrag beendet") + " ---")
        if cancelled:
            self.project_progress.setFormat(tr("Abgebrochen") + " · %v/%m")
        self.update_project_check_rows()

    def receive_pr_watch(self, watch):
        key = watch.repository.casefold()
        self.project_pr_watches[key] = watch
        self.project_pr_errors.pop(key, None)
        if watch.changes:
            self.append_project_log("PR | " + watch.repository + " | " + " / ".join(watch.changes))
        self.render_project_packages()

    def receive_pr_watch_error(self, repository, error):
        self.project_pr_errors[repository.casefold()] = error
        self.render_project_packages()

    def receive_project_review(self, name, reviews, done, total):
        from .package_overview import merge_project_reviews
        key = name.casefold()
        self.project_reviews[key] = merge_project_reviews(self.project_reviews.get(key, ()), reviews)
        self.project_observed_at[key] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.project_check_done.add(key)
        self.project_check_active = ""
        self.project_progress.setValue(done)
        self.close_project_phase()
        from .package_refresh import RefreshRow
        for review in reviews:
            targets = [row.reviewed for row in review.page.rows if isinstance(row, RefreshRow) and row.reviewed]
            if not targets:
                self.append_project_log(f"ERGEBNIS | {name} | {review.state}")
            for target in targets:
                # Only bounded status values and sanitized error classes, not
                # remote log contents, URLs, credentials or arbitrary bodies.
                codes = ", ".join(dict.fromkeys(re.findall(r"HTTP [1-5][0-9]{2}|TimeoutError|URLError|Anfragelimit erreicht", target.evidence)))
                self.append_project_log(f"ERGEBNIS | {name} | {target.name} | {target.series.rsplit('/', 1)[-1]} | {target.state}" + (f" | {codes}" if codes else ""))
        message = f"{done}/{total} · " + tr("GitHub-Quellen auf Launchpad-Pakete geprüft")
        if done == total:
            self.project_phase_timer.stop()
            seconds = max(0, int(monotonic() - self.project_check_started)) if self.project_check_started else 0
            self.project_note.setText(message + f" · {seconds} s " + tr("gesamt"))
        else:
            self.set_project_phase(message)
        self.render_project_packages()

    def edit_project_policy(self, checked=False, *, project=None, repository="", seed_branch="", context_valid=None):
        from .project_profiles import (PackageExpectation, load_package_expectations, save_package_expectations,
                                       save_repository_expectations)
        from .package_overview import project_package_rows, observed_package_expectations
        project, account = project or self.project, self.window.active_account
        if not project or not account:
            return
        members = tuple(r for r in project.repositories if not r.endswith("/*")
                        and (not repository or r.casefold() == repository.casefold()))
        if not members:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Soll-Konfiguration") + " · " + project.name)
        dialog.resize(1050, 480)
        layout = QVBoxLayout(dialog)
        hint = QLabel(tr("Optional: erwartete Ziele festlegen oder gefundene Ziele übernehmen. Nur GitHub = kein Paket vorgesehen. Eine Zeile pro Ubuntu-Ziel. Keine Änderung auf Launchpad."))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        if seed_branch:
            branch_hint = QLabel(tr("Ausgewählter Branch: ") + seed_branch)
            branch_hint.setTextFormat(Qt.TextFormat.PlainText)
            branch_hint.setWordWrap(True)
            layout.addWidget(branch_hint)
        table = QTableWidget(0, 6)
        table.setHorizontalHeaderLabels([tr("Repository"), tr("Erwartung"), tr("Rezept"), "PPA (owner/name)", "Ubuntu", "Branch"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().hide()
        layout.addWidget(table)

        def append(rule):
            index = table.rowCount()
            table.insertRow(index)
            repo = QComboBox()
            repo.addItems(members)
            repo.setCurrentText(rule.repository)
            table.setCellWidget(index, 0, repo)
            mode = QComboBox()
            mode.addItem(tr("Paket erwartet"), "package")
            mode.addItem(tr("Nur GitHub"), "github_only")
            mode.setCurrentIndex(mode.findData(rule.mode))
            table.setCellWidget(index, 1, mode)
            for col, value in enumerate((rule.recipe, rule.ppa, rule.series, rule.branch), 2):
                table.setItem(index, col, QTableWidgetItem(value))

        def values():
            return [PackageExpectation(table.cellWidget(i, 0).currentText(),
                      table.cellWidget(i, 1).currentData(),
                      *(table.item(i, col).text() for col in range(2, 6)))
                    for i in range(table.rowCount())]

        for rule in load_package_expectations(self.window.settings, account, project):
            if rule.repository in members:
                append(rule)
        controls = QHBoxLayout()
        add = QPushButton(tr("+ Erwartung"))
        add.clicked.connect(lambda: append(PackageExpectation(members[0], branch=seed_branch)))
        controls.addWidget(add)
        adopt = QPushButton(tr("Gefundene Ziele übernehmen"))
        def adopt_observed():
            observed = observed_package_expectations(project_package_rows(project.repositories, self.project_reviews))
            existing = values()
            for rule in observed:
                if not any(r.repository == rule.repository and (r.mode == "github_only" or
                           (r.recipe, r.ppa, r.series) == (rule.recipe, rule.ppa, rule.series)) for r in existing):
                    append(rule)
        adopt.clicked.connect(adopt_observed)
        if not repository:
            controls.addWidget(adopt)
        else:
            adopt.hide()
        remove = QPushButton(tr("Zeile entfernen"))
        remove.clicked.connect(lambda: table.removeRow(table.currentRow()) if table.currentRow() >= 0 else None)
        controls.addWidget(remove)
        controls.addStretch()
        layout.addLayout(controls)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        def save():
            valid = context_valid() if repository and context_valid else self.project == project
            if self.window.active_account != account or not valid:
                QMessageBox.warning(dialog, tr("Soll-Konfiguration"), tr("Projektkontext hat sich geändert."))
                return
            try:
                if repository:
                    save_repository_expectations(self.window.settings, account, project.id, repository, values())
                else:
                    save_package_expectations(self.window.settings, account, project, values())
            except ValueError as exc:
                QMessageBox.warning(dialog, tr("Soll-Konfiguration"), str(exc))
                return
            dialog.accept()
            if self.project == project:
                self.render_project_packages()
        buttons.accepted.connect(save)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()

    @staticmethod
    def fill_project_filter(control, choices, all_label):
        selected = control.currentData()
        control.blockSignals(True)
        control.clear()
        control.addItem(tr(all_label), "")
        for key, label in choices:
            control.addItem(label, key)
        control.setCurrentIndex(max(0, control.findData(selected)))
        control.blockSignals(False)

    def render_project_packages(self):
        from .package_overview import (project_package_rows, project_package_groups, project_package_counts,
                                       project_recipe_check, project_archive_label, project_correction_action, project_actionable_targets)
        entries = project_package_rows(self.project.repositories if self.project else (), self.project_reviews)
        from .project_profiles import load_package_expectations
        from .package_overview import project_policy_results, archive_policy_name
        rules = load_package_expectations(self.window.settings, getattr(self.window, "active_account", None), self.project)
        audit = project_policy_results(rules, self.project_reviews)
        self.policy_summary.setVisible(bool(audit))
        failures = [(rule, state, detail) for rule, state, detail in audit if state != "ok"]
        self.policy_summary.setText("Soll-Ist · " + str(len(audit) - len(failures)) + " bestätigt · " +
            str(sum(s == "abweichung" for _, s, _ in failures)) + " Abweichungen · " +
            str(sum(s == "offen" for _, s, _ in failures)) + " offen" +
            "".join("\n" + r.repository + " · " + " / ".join(v for v in (r.recipe, r.ppa, r.series) if v) +
                    ": " + d for r, _, d in failures))
        count = len(project_actionable_targets(self.project.repositories if self.project else (), self.project_reviews))
        self.project_update.setText(tr("Pakete aktualisieren") + f" ({count})")
        self.project_update.setEnabled(bool(count))
        from .package_overview import project_monitor_sources
        monitored = len(project_monitor_sources(self.project.repositories if self.project else (), self.project_reviews))
        self.project_monitor_note.setText(str(monitored) + " · " + tr("GitHub-Quellen mit laufenden oder angeforderten Paketvorgängen")
            + " · " + str(sum(w.open_count for w in self.project_pr_watches.values())) + " beobachtete offene PRs")
        from .package_overview import project_task_rows, project_task_counts
        from .package_refresh import observed_upload_rejection
        github_only = {rule.repository.casefold() for rule, state, _ in audit
                       if rule.mode == "github_only" and state == "ok"}
        counts = project_task_counts(entries, github_only)
        for key, value in self.project_overview_values.items():
            value.setText(str(counts[key]))
            color = status_color({"current": "package_current", "available": "available", "failed": "failed",
                                  "pending": "building", "unknown": "unknown"}[key], getattr(self, "dark", False))
            if color:
                value.setStyleSheet("color:" + color)
        self.project_task_summary.setText(tr("Letzter bekannter Stand · ein Paketziel kann zugleich ein Update und ein Problem haben."))
        self.update_chain_targets(entries)
        selected = self.project_task_filter.currentData() or ""
        for key, (button, label) in self.project_task_buttons.items():
            button.setText(tr(label) + " (" + str(counts[key] if key else len(entries)) + ")")
            button.setChecked(key == selected)
        self.fill_project_filter(self.project_ppa_filter,
            [(key, tr(project_archive_label(key))) for key in sorted({row[2] for row in entries})],
            "Alle PPAs")
        self.fill_project_filter(self.project_series_filter,
            [(key, key) for key in sorted({row[3] for row in entries})], "Alle Ubuntu-Serien")
        shown = project_task_rows(entries, category=self.project_task_filter.currentData() or "",
            archive=self.project_ppa_filter.currentData() or "", series=self.project_series_filter.currentData() or "",
            query=self.project_task_search.text(), github_only=github_only)
        self.project_task_feedback.setText(f"{len(shown)} / {len(entries)} · " + tr("Paketziele und Quellen; Updates und Probleme können gleichzeitig vorliegen."))
        self.project_matrix_rows = shown
        self.project_matrix_button.setEnabled(bool(shown))
        from .package_overview import project_failure_candidates
        self.project_failure_targets = project_failure_candidates(shown)
        self.project_failures_button.setEnabled(bool(self.project_failure_targets))
        from .preflight import target_candidates
        self.project_preflight_targets = target_candidates(shown)
        self.project_preflight_button.setEnabled(bool(self.project_preflight_targets))
        groups = project_package_groups(shown)
        recipes, ppas = project_package_counts(entries)
        if self.project and hasattr(self.window, "project_profiles"):
            self.window.project_profiles.set_discovered_counts(self.project, recipes, ppas, bool(self.project_reviews))
        old_selection = self.selected_package_row()
        selected_key = (old_selection[0], old_selection[2], old_selection[3], old_selection[7]) if old_selection else None
        next_selection = first_package_row = -1
        previous_signals = self.project_table.blockSignals(True)
        self.project_table.clearSpans()
        self.project_table.setRowCount(0)
        for archive, rows in groups:
            if archive != "—" or len(groups) > 1:
                index = self.project_table.rowCount()
                self.project_table.insertRow(index)
                heading = QTableWidgetItem(tr(project_archive_label(archive)))
                font = heading.font()
                font.setBold(True)
                heading.setFont(font)
                heading.setBackground(QBrush(QApplication.instance().palette().color(QPalette.ColorRole.Button)))
                self.project_table.setItem(index, 0, heading)
                self.project_table.setSpan(index, 0, 1, 6)
                self.project_table.setRowHeight(index, 32)
            previous = None
            for row in rows:
                repo, name, _, series, state, target, note, recipe_link = row
                observed = self.project_observed_at.get(repo.casefold())
                if observed:
                    note += "\n" + tr("Letzter Prüfversuch (UTC)") + ": " + observed
                index = self.project_table.rowCount()
                self.project_table.insertRow(index)
                shown_repo = repo if previous != (repo, recipe_link) else ""
                previous = (repo, recipe_link)
                watch = self.project_pr_watches.get(repo.casefold())
                pr_error = self.project_pr_errors.get(repo.casefold(), "")
                if watch and watch.fork:
                    if shown_repo:
                        shown_repo += "  [" + watch.label + (" · veraltet" if pr_error else "") + "]"
                    note += "\nPR: " + watch.label + " · " + watch.checked_at
                    note += "".join("\n" + message for _, _, message in watch.unread)
                    note += "".join("\n" + r[0] + "#" + r[1] + " · " + r[3] + " · " + r[4] for r in watch.rows[:12])
                if pr_error:
                    note += "\nPR-Prüfung: " + pr_error
                diagnostic = project_recipe_check(row)
                relevant = [(rule, state, detail) for rule, state, detail in audit if rule.repository.casefold() == repo.casefold() and
                            (rule.mode == "github_only" or (target and rule.recipe == target.name and
                             (state == "abweichung" or (rule.ppa == archive_policy_name(target.archive) and rule.series == series))))]
                if relevant:
                    if any(s == "abweichung" for _, s, _ in relevant):
                        diagnostic = "Soll-Abweichung"
                    elif all(s == "ok" for _, s, _ in relevant):
                        diagnostic = "Soll bestätigt" if target else "Nur GitHub vorgesehen"
                        if not target and state == "unmapped":
                            state = "github_only"
                    note += "\n" + "\n".join(d for _, _, d in relevant)
                correction = project_correction_action(state, recipe_link, diagnostic)
                for col, value in enumerate((shown_repo, name, series, tr(diagnostic))):
                    item = QTableWidgetItem(value)
                    item.setToolTip(repo + "\n" + note)
                    if col == 0:
                        item.setData(Qt.ItemDataRole.UserRole, (repo, shown_repo))
                        item.setData(Qt.ItemDataRole.UserRole + 1, target)
                    self.project_table.setItem(index, col, item)
                label = {"package_current": "✓ Aktuell", "available": "↑ Aktualisieren",
                         "publishing": "Publikation offen", "publication_unknown": "Publikation unbestätigt",
                         "failed": "✗ Buildfehler – Reparieren", "building": "Build läuft",
                         "not_built": "Noch nicht gebaut", "no_success": "Kein erfolgreicher Build",
                         "recipe_error": "Rezept prüfen", "unknown": "Prüfung unbestätigt",
                         "github_only": "Nur GitHub", "unmapped": "Keine Zuordnung bestätigt", "unchecked": "Noch nicht geprüft"}.get(state,
                         COMPARISON_LABELS.get(state, ("", "Paketstand unbekannt"))[1])
                action_state = "details" if state in ("publishing", "publication_unknown") else state
                if target and target.state == "import_available":
                    label = "↑ Git-Import aktualisieren"
                    if target.build_history == "failed":
                        label += " · alter Buildfehler"
                    action_state = "available"
                elif target and target.state == "import_waiting":
                    label = "Import angefordert · erneut prüfen"
                elif state == "unknown":
                    if "Anfragelimit erreicht" in note:
                        label = "API-Anfragelimit erreicht"
                    elif "HTTP 403" in note:
                        label = "API-Zugriff verweigert"
                    elif "HTTP 401" in note:
                        label = "API-Anmeldung fehlgeschlagen"
                    elif "HTTP 504" in note or "TimeoutError" in note:
                        label = "API-Zeitüberschreitung"
                if state in ("not_built", "no_success") and target and target.state in ("import_available", "build_available"):
                    label += " · ↑ Aktualisieren"
                    action_state = "available"
                color = status_color("failed" if state == "recipe_error" else "building" if state in ("not_built", "no_success", "publishing") else "unknown" if state == "publication_unknown" else state, self.dark)
                status_item = QTableWidgetItem(tr(label))
                if color:
                    status_item.setForeground(QBrush(QColor(color)))
                status_item.setToolTip(note)
                self.project_table.setItem(index, 4, status_item)
                self.project_table.setItem(index, 5, QTableWidgetItem(observed or "—"))
                rejection = observed_upload_rejection(target)
                item = self.project_table.item(index, 0)
                item.setData(Qt.ItemDataRole.UserRole + 2,
                    (repo, name, row[2], series, state, target, note, recipe_link,
                     diagnostic, correction, action_state, label, rejection))
                self.project_table.setRowHeight(index, 36)
                if first_package_row < 0:
                    first_package_row = index
                if selected_key == (repo, row[2], series, recipe_link):
                    next_selection = index
        if next_selection < 0:
            next_selection = first_package_row
        if next_selection >= 0:
            self.project_table.setCurrentCell(next_selection, 0)
        self.project_table.blockSignals(previous_signals)
        self.update_project_check_rows()
        self.update_debian_editor_action()
        self.update_package_workspace()

    def selected_debian_target(self):
        item = self.project_table.item(self.project_table.currentRow(), 0)
        return item.data(Qt.ItemDataRole.UserRole + 1) if item else None

    def update_debian_editor_action(self, *_):
        from .packaging_draft import editor_target_supported
        supported = editor_target_supported(self.selected_debian_target())
        self.debian_editor_button.setEnabled(supported)
        self.debian_editor_button.setVisible(self.selected_package_row() is not None)
        self.update_package_inspector()

    def open_selected_debian_editor(self):
        from .packaging_draft import editor_target_supported
        target = self.selected_debian_target()
        if editor_target_supported(target):
            self.window.open_debian_editor(target)

    def select_project_task(self, key):
        index = self.project_task_filter.findData(key)
        if index < 0:
            return
        if index == self.project_task_filter.currentIndex():
            self.render_project_packages()
        else:
            self.project_task_filter.setCurrentIndex(index)

    def navigate_back(self):
        if not self.picker.isHidden():
            self.close_project_picker()
            return True
        current = self.project_tabs.currentWidget()
        if current is self.github_source and self.window.back_github_source():
            return True
        editor = self.editor_page
        if editor is not None and current is editor:
            if editor.navigate_back():
                return True
            if editor.output_tabs.currentIndex() > 0:
                editor.output_tabs.setCurrentIndex(0)
                return True
        while self.project_tab_history:
            identity, previous = self.project_tab_history.pop()
            if identity != self.project_identity or previous is current:
                continue
            # Closed/deleted tabs must never be dereferenced or resurrected.
            if not any(previous is self.project_tabs.widget(i) for i in range(self.project_tabs.count())):
                continue
            self.project_tab_restoring = True
            try:
                self.project_tabs.setCurrentWidget(previous)
            finally:
                self.project_tab_restoring = False
            return True
        if current is not None and current is not self.packages_tab:
            self.project_tab_restoring = True
            try:
                self.project_tabs.setCurrentWidget(self.packages_tab)
            finally:
                self.project_tab_restoring = False
            return True
        return False

    def project_tab_changed(self, *_):
        current = self.project_tabs.currentWidget()
        previous = self.last_project_tab
        self.last_project_tab = current
        if (not self.project_tab_restoring and previous is not None and previous is not current
                and any(previous is self.project_tabs.widget(i) for i in range(self.project_tabs.count()))):
            self.project_tab_history.append((self.project_identity, previous))
            del self.project_tab_history[:-32]
        self.sync_editor_context()
        # MainWindow creates the shared job owners after the home widget.
        tab = self.project_tabs.currentWidget()
        self.project_overview_widget.setVisible(self.project is not None and tab not in
                                               (self.package_workspace, self.editor_page, self.github_source))
        if not hasattr(self.window, "setup_jobs_known"):
            return
        if tab is self.chain_tab or tab is self.jobs_tab:
            self.ensure_job_views()
            (self.chain_center if tab is self.chain_tab else self.activity_center).reload()
            if tab is self.jobs_tab and not self.window.setup_jobs_known:
                self.window.load_job_center()

    def ensure_job_views(self):
        from .ui_job_center import JobCenter
        if self.chain_center is None:
            self.chain_center = JobCenter(self.window, parent=self.chain_tab, embedded=True, chain_only=True)
            self.chain_layout.addWidget(self.chain_center, 1)
            self.chain_center.setVisible(not self.chain_preview_raw)
        if self.activity_center is None:
            self.activity_center = JobCenter(self.window, parent=self.jobs_tab, embedded=True)
            self.activity_layout.addWidget(self.activity_center, 1)

    def update_chain_targets(self, entries):
        from .preflight import target_candidates
        from .package_overview import project_archive_label
        self.chain_targets = target_candidates(entries)
        selected = self.chain_scope.currentData()
        self.chain_scope.blockSignals(True)
        self.chain_scope.clear()
        self.chain_scope.addItem(tr("Alle Paketziele des Projekts"), None)
        for archive, series in sorted({(t.archive, t.series) for t in self.chain_targets}):
            self.chain_scope.addItem(project_archive_label(archive) + " · " + series.rsplit("/", 1)[-1],
                                     (archive, series))
        self.chain_scope.setCurrentIndex(max(0, self.chain_scope.findData(selected)))
        self.chain_scope.blockSignals(False)
        self.update_chain_scope()

    def selected_chain_targets(self):
        selected = self.chain_scope.currentData()
        return tuple(t for t in self.chain_targets if selected is None or (t.archive, t.series) == tuple(selected))

    def update_chain_scope(self, *_):
        targets = self.selected_chain_targets()
        self.chain_plan_button.setEnabled(bool(targets))
        self.chain_hint.setText((str(len(targets)) + " " + tr("Paketziele mit bekanntem Quellstand.") +
            (" " + tr("Die ersten 8 werden untersucht; wähle bei Bedarf eine PPA und Ubuntu-Version.") if len(targets) > 8 else ""))
            if targets else tr("Noch keine Paketziele mit bekanntem Quellstand. Zuerst oben Paketstände prüfen."))

    def clear_chain_preview(self):
        self.chain_preview_raw = ""
        self.chain_preview_identity = None
        if self.chain_graph is not None:
            self.chain_preview_layout.removeWidget(self.chain_graph)
            self.chain_graph.deleteLater()
            self.chain_graph = None
        self.chain_preview.hide()
        if self.chain_center is not None:
            self.chain_center.show()

    def plan_project_chain(self):
        targets = self.selected_chain_targets()
        if not targets or self.window.write_in_progress():
            return
        self.clear_chain_preview()
        self.chain_hint.setText(tr("Abhängigkeiten und Build-Reihenfolge werden ermittelt …"))
        self.chain_plan_button.setEnabled(False)
        connection = self.window.github_connection
        actor = connection.owner() if connection.state.state == "connected" else ""
        self.window.enqueue_detail("project_preflight", targets, source_name=("chain", self.project_identity), build_state=actor)

    def show_inline_chain_preview(self, data):
        from .preflight import project_dependency_graph, package_chain_draft
        from .ui_dependency_graph import DependencyGraphWidget
        reports, skipped = data
        self.clear_chain_preview()
        self.update_chain_scope()
        if not reports or not self.project or not self.window.active_account:
            self.chain_hint.setText(tr("Keine Paketziele für einen Plan bestätigt."))
            return
        graph = project_dependency_graph(reports)
        self.chain_preview_raw = package_chain_draft(reports, graph, skipped, self.project.name)
        self.chain_preview_identity = (self.window.active_account, self.project_identity)
        self.chain_graph = DependencyGraphWidget(reports, graph, self.chain_preview)
        self.chain_preview_layout.insertWidget(1, self.chain_graph, 1)
        self.chain_graph.navigate.connect(self.open_chain_graph_target)
        from .ui_job_center import chain_key
        existing = self.window.settings.value(chain_key(self.window.active_account), "", type=str)
        self.chain_save.setText(tr("Gespeicherten Plan ersetzen") if existing else tr("Plan übernehmen"))
        self.chain_preview_note.setText(str(len(reports)) + " " + tr("Paketziele") + " · " + str(len(graph.layers)) +
            " " + tr("Build-Stufen") + " · " + str(len(graph.unresolved)) + " " + tr("offene Abhängigkeiten")
            + (" · " + str(skipped) + " " + tr("nicht geprüfte Ziele") if skipped else "")
            + ("\n" + tr("Ein gespeicherter Plan wird bei Übernahme ersetzt.") if existing else ""))
        self.ensure_job_views()
        self.chain_center.hide()
        self.chain_preview.show()

    def open_chain_graph_target(self, action, target):
        if self.chain_preview_identity != (self.window.active_account, self.project_identity):
            return
        if action == "package":
            self.window.show_project_package_chain(target.github, target)
        elif action == "recipe":
            self.window.request_detail("recipe_details", target.recipe, 0)
        elif action == "builds":
            self.window.request_detail("recipe_builds", target.recipe, 0)

    def accept_project_chain(self):
        if (not self.chain_preview_raw or self.chain_preview_identity != (self.window.active_account, self.project_identity)
                or self.window.write_in_progress()):
            return
        raw = self.chain_preview_raw
        self.clear_chain_preview()
        self.window.save_job_chain(raw, self.window.active_account)
        self.window.check_job_chain(raw)

    def check_project_preflight(self):
        if not self.project_preflight_targets or self.window.write_in_progress():
            return
        from PySide6.QtWidgets import QInputDialog
        targets = self.project_preflight_targets
        labels = [str(i + 1) + ". " + t.github + " · " + t.name + " · " + t.series.rsplit("/", 1)[-1]
                  + " · " + t.archive for i, t in enumerate(targets)]
        all_label = tr("Sichtbare Ziele prüfen (bis zu 8)")
        label, ok = QInputDialog.getItem(self, tr("Build-Vorabprüfung"), tr("Prüfumfang"),
                                         [all_label, *labels], 0, False)
        if not ok:
            return
        chosen = targets if label == all_label else (targets[labels.index(label)],)
        connection = self.window.github_connection
        actor = connection.owner() if connection.state.state == "connected" else ""
        self.window.enqueue_detail("project_preflight", chosen, source_name=self.project_identity,
                                   build_state=actor)

    def _project_advice_button(self, dialog, kind, data, evidence, identity, account):
        codex = getattr(self.window, "codex", None)
        if codex is None:
            return None
        from PySide6.QtCore import QLocale
        from .i18n import resolved_language
        german = resolved_language(self.window.settings.value("appearance/language", "system", type=str),
                                   QLocale.system().name()) != "en"
        label = ("Mit KI erklären …" if german else "Explain with AI …") if kind == "preflight" else (
                 "Mit KI zusammenfassen …" if german else "Summarize with AI …")
        def advise(config):
            if (self.project_identity != identity or self.window.active_account != account
                    or self.window.write_in_progress()):
                return
            dialog.accept()
            self.window.enqueue_detail("project_advice", (kind, data, evidence, config, german),
                                       source_name=identity)
        button = codex.action_button(label, advise, german=german, parent=dialog)
        def setup():
            dialog.reject()
            self.window.open_ai_settings()
        button.open_setup = setup
        button.setObjectName("projectPreflightAI" if kind == "preflight" else "projectFailureGroupsAI")
        return button

    def show_project_preflight(self, data, explanation=""):
        reports, skipped = data
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Build-Vorabprüfung"))
        dialog.resize(1000, 660)
        layout = QVBoxLayout(dialog)
        note = QLabel(tr("Statische Vorabprüfung des beobachteten Rezeptstands. Keine Build-Garantie, keine Pflichtprüfung und keine Änderungen."))
        note.setWordWrap(True)
        layout.addWidget(note)
        report = QPlainTextEdit()
        report.setObjectName("projectPreflightReport")
        report.setReadOnly(True)
        labels = {"observed": tr("Beobachtet"), "warning": tr("Hinweis"), "unknown": tr("Unbestätigt")}
        blocks = []
        for result in reports:
            t = result.target
            blocks.append(t.github + " · " + t.name + "\n" + t.archive + " · " + t.series + "\n"
                          + "\n".join(labels[state] + " | " + subject + " | " + detail
                                      for state, subject, detail in result.checks))
        if skipped:
            blocks.append(tr("Weitere Ziele nicht geprüft") + ": " + str(skipped))
        report.setPlainText("\n\n".join(blocks))
        tabs = QTabWidget(dialog)
        from .preflight import project_dependency_graph, preflight_findings
        graph = project_dependency_graph(reports)
        overview = QTableWidget(len(reports), 6, dialog)
        overview.setObjectName("projectPreflightOverview")
        overview.setHorizontalHeaderLabels([tr("Paket"), tr("Ziel-PPA"), tr("Ubuntu-Serie"),
            tr("Geprüfte Metadaten"), tr("Hinweise / offene Prüfpunkte"), tr("Offene Abhängigkeiten")])
        overview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        overview.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        overview.verticalHeader().hide()
        overview.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        overview.horizontalHeader().setStretchLastSection(True)
        from .package_overview import archive_policy_name
        for index, result in enumerate(reports):
            target = result.target
            findings = preflight_findings(result, graph, index)
            values = (result.source or target.name, archive_policy_name(target.archive) or target.archive,
                      target.series.rstrip("/").rsplit("/", 1)[-1],
                      tr("Beobachtet") if result.control_verified else tr("Metadaten unbestätigt"),
                      str(findings["warnings"]) + " / " + str(findings["unknown"]),
                      str(findings["unresolved"]))
            for col, value in enumerate(values):
                overview.setItem(index, col, QTableWidgetItem(value))
        overview_page = QWidget(dialog)
        overview_layout = QVBoxLayout(overview_page)
        overview_layout.addWidget(overview)
        if skipped:
            overview_layout.addWidget(QLabel(tr("Weitere Ziele nicht geprüft") + ": " + str(skipped)))
        if graph.cycles or graph.blocked:
            overview_layout.addWidget(QLabel(tr("Reihenfolge durch Zyklus eingeschränkt")))
        tabs.addTab(overview_page, tr("Überblick"))
        tabs.addTab(report, tr("Technische Prüfbelege"))
        graph_text = QPlainTextEdit()
        graph_text.setObjectName("projectDependencyGraph")
        graph_text.setReadOnly(True)
        def name(i):
            t = reports[i].target
            return reports[i].source + " · " + t.github + " · " + t.name + " · " + t.archive + " · " + t.series
        lines = [tr("Vorgeschlagene Reihenfolge der beobachteten direkten Abhängigkeiten, keine APT-Auflösung."), "",
                 tr("Abhängigkeiten (Anbieter → Verbraucher)")]
        lines.extend(name(p) + " → " + name(c) + " [" + dep + "]" for p, c, dep in graph.edges)
        if not graph.edges:
            lines.append(tr("Keine eindeutigen projektinternen Kanten beobachtet."))
        lines.extend(("", tr("Mögliche Build-Reihenfolge")))
        for stage, nodes in enumerate(graph.layers, 1):
            lines.append(str(stage) + ". " + "\n   ".join(name(i) for i in nodes))
        if graph.cycles:
            lines.extend(("", tr("Zyklische Abhängigkeiten"), *(name(i) for i in graph.cycles)))
        if graph.blocked:
            lines.extend(("", tr("Von Zyklen abhängige Ziele"), *(name(i) for i in graph.blocked)))
        lines.extend(("", tr("Ungeklärte Abhängigkeiten")))
        lines.extend(name(i) + " | " + dep + " | " + reason for i, dep, reason in graph.unresolved)
        if skipped:
            lines.append(tr("Weitere Ziele nicht geprüft") + ": " + str(skipped))
        graph_text.setPlainText("\n".join(lines))
        from .ui_dependency_graph import DependencyGraphWidget
        visual = DependencyGraphWidget(reports, graph, dialog)
        identity = self.project_identity
        account = self.window.active_account
        navigation = []
        saved_chain = []
        def navigate(action, target):
            if (self.project_identity == identity and self.window.active_account == account
                    and not self.window.write_in_progress() and target in self.project_preflight_targets):
                navigation[:] = [action, target]
                dialog.accept()
        visual.navigate.connect(navigate)
        tabs.addTab(visual, tr("Abhängigkeitsgraph"))
        tabs.addTab(graph_text, tr("Abhängigkeiten · Details"))
        if explanation:
            advice = QPlainTextEdit()
            advice.setReadOnly(True)
            advice.setPlainText(explanation)
            tabs.addTab(advice, "KI / AI · " + tr("Unbestätigt"))
            tabs.setCurrentWidget(advice)
        layout.addWidget(tabs, 1)
        ai_button = self._project_advice_button(dialog, "preflight", data,
                                                report.toPlainText() + "\n\n" + graph_text.toPlainText(),
                                                identity, account)
        if ai_button is not None:
            layout.addWidget(ai_button)
        if reports:
            from .preflight import package_chain_draft
            from .ui_job_center import chain_key
            existing_plan = self.window.settings.value(chain_key(account), "", type=str) if account else ""
            save_chain = QPushButton(tr("Paketkettenplan ersetzen") if existing_plan else tr("Paketkettenplan speichern"))
            save_chain.setObjectName("saveDesktopChainPlan")
            save_chain.setEnabled(bool(account))
            def save():
                if self.project_identity == identity and self.window.active_account == account:
                    scope = self.project.name if self.project is not None else account
                    saved_chain.append(package_chain_draft(reports, graph, skipped, scope))
                    dialog.accept()
            save_chain.clicked.connect(save)
            layout.addWidget(save_chain)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        dialog.exec()
        if saved_chain and self.project_identity == identity and self.window.active_account == account:
            self.window.save_job_chain(saved_chain[0], account)
        if navigation and self.project_identity == identity and self.window.active_account == account:
            action, target = navigation
            if not self.window.write_in_progress() and target in self.project_preflight_targets:
                if action == "package":
                    self.window.show_project_package_chain(target.github, target)
                elif action == "recipe":
                    self.window.enqueue_detail("recipe_details", target.recipe)
                elif action == "builds":
                    self.window.request_detail("recipe_builds", target.recipe, 0)

    def compare_project_failures(self):
        if not self.project_failure_targets or self.window.write_in_progress():
            return
        self.window.enqueue_detail("project_failure_groups", self.project_failure_targets,
                                   source_name=self.project_identity)

    def show_project_failure_groups(self, data, explanation=""):
        groups, unresolved, skipped = data
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Buildfehler vergleichen"))
        dialog.resize(1000, 620)
        layout = QVBoxLayout(dialog)
        note = QLabel(tr("Gleiche beobachtete Logmeldungen im selben Quell- und Zielkontext. Keine gemeinsame Reparaturfreigabe."))
        note.setWordWrap(True)
        layout.addWidget(note)
        table = QTableWidget(0, 5, dialog)
        table.setHorizontalHeaderLabels([tr("Gruppe"), tr("Paket / Rezept"), tr("Ubuntu"), tr("Architektur"), tr("Build-Details")])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        identity = self.project_identity
        account = self.window.active_account
        evidence_blocks = []
        def add_row(label, context, build, evidence):
            index = table.rowCount()
            table.insertRow(index)
            repo, recipe, archive, series, sha, publication, version = context
            evidence_blocks.append(" | ".join((label, repo, recipe, archive, series, sha,
                                                publication, version, build.architecture, build.link)) + "\n" + evidence)
            for col, value in enumerate((label, repo + " · " + version, series.rsplit("/", 1)[-1], build.architecture)):
                item = QTableWidgetItem(value)
                item.setToolTip("\n".join((recipe, archive, sha, publication, evidence)))
                table.setItem(index, col, item)
            button = QPushButton(tr("Details"))
            def open_build():
                if self.project_identity == identity and not self.window.write_in_progress():
                    dialog.accept()
                    self.window.enqueue_detail("build_details", (build.link, "binary"))
            button.clicked.connect(open_build)
            table.setCellWidget(index, 4, button)
        for number, (context, signature, builds) in enumerate(groups, 1):
            evidence = "\n".join(code + ": " + line for code, line in signature)
            for build in builds:
                add_row(str(number) + " · " + str(len(builds)), context, build, evidence)
        for context, build, reason in unresolved:
            add_row(tr("Unbestätigt"), context, build, reason)
        layout.addWidget(table, 1)
        if skipped:
            layout.addWidget(QLabel(tr("Weitere Logs nicht geprüft") + ": " + str(skipped)))
            evidence_blocks.append("Omitted logs: " + str(skipped))
        if explanation:
            advice = QPlainTextEdit()
            advice.setReadOnly(True)
            advice.setPlainText("KI / AI · " + tr("Unbestätigt") + "\n\n" + explanation)
            layout.addWidget(advice, 1)
        ai_button = self._project_advice_button(dialog, "failure_groups", data, "\n\n".join(evidence_blocks),
                                                identity, account)
        if ai_button is not None:
            layout.addWidget(ai_button)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        dialog.exec()

    def show_project_matrix(self):
        from .package_overview import project_compatibility_matrix, project_archive_label
        from .build_management import FAILED_BUILD_STATES
        architecture, entries = project_compatibility_matrix(self.project_matrix_rows)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Buildstatus nach Ubuntu-Version"))
        dialog.resize(1080, 620)
        layout = QVBoxLayout(dialog)
        note = QLabel(tr("Beobachtete Builds zum exakten veröffentlichten Quellcommit. Fehlende Architekturbelege sind unbekannt. Die Matrix ist kein Nachweis aller erwarteten Binärpakete."))
        note.setWordWrap(True)
        layout.addWidget(note)
        table = QTableWidget(len(entries), 4 + len(architecture), dialog)
        table.setObjectName("projectCompatibilityTable")
        table.setHorizontalHeaderLabels([tr("GitHub-Repository"), tr("Paket / Rezept"), "PPA", tr("Ubuntu"), *architecture])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        for index, (row, cells) in enumerate(entries):
            repo, name, archive, series, _, target, evidence, _ = row
            for col, value in enumerate((repo, name, project_archive_label(archive), series)):
                item = QTableWidgetItem(value)
                item.setToolTip(evidence)
                table.setItem(index, col, item)
            for col, arch in enumerate(architecture, 4):
                attempts = cells.get(arch, ())
                label = " / ".join(dict.fromkeys(state for state, _ in attempts)) if attempts else tr("Unbekannt")
                item = QTableWidgetItem(label)
                if attempts:
                    item.setData(Qt.ItemDataRole.UserRole, attempts)
                    item.setToolTip("\n".join(state + " · " + link for state, link in attempts))
                    states = {state for state, _ in attempts}
                    if len(attempts) == 1:
                        category = ("failed" if states.intersection(FAILED_BUILD_STATES) else
                                    "package_current" if states == {"Successfully built"} else
                                    "building" if states.intersection({"Needs building", "Currently building", "Uploading build", "Gathering build output"}) else "unknown")
                        color = status_color(category, self.dark)
                        if color:
                            item.setForeground(QBrush(QColor(color)))
                else:
                    item.setToolTip(tr("Keine bestätigte Architekturbeobachtung"))
                table.setItem(index, col, item)
        identity = self.project_identity
        def open_build(index, col):
            if self.project_identity != identity or self.window.write_in_progress() or col < 4:
                return
            item = table.item(index, col)
            attempts = item.data(Qt.ItemDataRole.UserRole) if item else None
            if not attempts:
                return
            # Reuse exact build identities; no inferred architecture or new read owner.
            link = attempts[0][1]
            if len(attempts) > 1:
                from PySide6.QtWidgets import QInputDialog
                labels = [str(i + 1) + ". " + state + " · " + url for i, (state, url) in enumerate(attempts)]
                label, ok = QInputDialog.getItem(dialog, tr("Build auswählen"), tr("Beobachtete Builds"), labels, 0, False)
                if not ok:
                    return
                link = attempts[labels.index(label)][1]
            dialog.accept()
            self.window.enqueue_detail("build_details", (link, "binary"))
        table.cellDoubleClicked.connect(open_build)
        layout.addWidget(table, 1)
        if not architecture:
            layout.addWidget(QLabel(tr("Noch keine bestätigten Architektur-Builds für diese Auswahl.")))
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        dialog.exec()

    def apply_appearance(self, dark):
        self.dark = dark
        palette = QApplication.instance().palette()
        def c(role):
            return palette.color(role).name()
        r = QPalette.ColorRole
        window, ink = c(r.Window), c(r.WindowText)
        base, alternate, text = c(r.Base), c(r.AlternateBase), c(r.Text)
        border, button, button_text = c(r.Midlight), c(r.Button), c(r.ButtonText)
        disabled = palette.color(QPalette.ColorGroup.Disabled, r.ButtonText).name()
        self.setStyleSheet(
            f"QWidget#packageHome {{ background: {window}; color: {ink}; }}"
            f"QFrame#overviewCard, QFrame#packageInspector {{ background: {base}; border: 1px solid {border}; border-radius: 8px; }}"
            f"QLabel#inspectorTitle {{ font-size: 17pt; font-weight: bold; color: {ink}; }}"
            f"QLabel#packageWorkspaceTitle {{ font-size: 23pt; font-weight: bold; color: {ink}; }}"
            f"QLabel#packageCardHeading {{ font-size: 13pt; font-weight: bold; color: {ink}; }}"
            f"QLabel#packageVersionChip {{ background: {alternate}; border-radius: 8px; padding: 6px; font-weight: bold; }}"
            f"QLabel#inspectorEyebrow {{ font-weight: bold; color: {c(r.PlaceholderText)}; }}"
            f"QTabWidget::pane {{ border: 0; }} QTabBar::tab {{ padding: 10px 16px; border: 0; color: {ink}; }}"
            f"QTabBar::tab:selected {{ border-bottom: 3px solid {c(r.Highlight)}; font-weight: bold; }}"
            f"QTableWidget#workspacePackageTable {{ border: 1px solid {border}; border-radius: 5px; }}"
            f"QLabel {{ color: {ink}; }}"
            f"QTableWidget {{ background: {base}; alternate-background-color: {alternate}; color: {text}; "
            f"gridline-color: {border}; selection-background-color: {c(r.Highlight)}; selection-color: {c(r.HighlightedText)}; }}"
            f"QHeaderView::section {{ background: {button}; color: {button_text}; border: 0; padding: 6px; }}"
            f"QPushButton {{ background: {button}; color: {button_text}; border: 1px solid {border}; border-radius: 6px; padding: 5px 9px; }}"
            f"QPushButton:disabled {{ color: {disabled}; }}"
            f"QPushButton:hover:enabled {{ border-color: {c(r.Link)}; }}"
            f"QPushButton:checked {{ border: 2px solid {c(r.Link)}; font-weight: bold; }}"
            "QPushButton#overviewPrimary:enabled, QPushButton[primaryAction=true]:enabled { background: #1264cf; color: #ffffff; border-radius: 7px; padding: 9px 16px; }"
        )
        for key, label in self.values.items():
            label.setStyleSheet("color:" + (status_color(key, dark) or ink))
        for icon, glyph in self.header_icons:
            icon.setPixmap(navigation_icon(NAV_GLYPHS[glyph], palette).pixmap(24, 24))
        primary_palette = QPalette(palette)
        primary_palette.setColor(r.Text, QColor("#ffffff"))
        self.check_button.setIcon(navigation_icon("M20 7A9 9 0 1 0 21 15 M20 3V8H15", primary_palette))
        self.render_project_packages()
        for _, table in self.tables.values():
            for i in range(table.rowCount()):
                item = table.item(i, 3)
                if item:
                    color = status_color(item.data(Qt.ItemDataRole.UserRole), dark)
                    item.setForeground(QBrush(QColor(color or text)))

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
                group = stale_overview_group(previous, group["error"])
            self.groups[key] = group
        group = self.groups.get("recipes", {})
        entries = group.get("entries", [])
        counts = group.get("counts") or overview_counts(entries)
        loaded = bool(group and (not group.get("error") or entries))
        for key, label in self.values.items():
            label.setText(str(counts[key]) if loaded else "—")
        self.full_inventory.setVisible(bool(loaded and counts.get("partial")))
        self.full_inventory.setEnabled(True)
        self.note.setText((tr("Abruf fehlgeschlagen: ") + group["error"] + " · " + tr("Letzter bekannter Stand")
                           if loaded and group.get("error") else
                           tr("Geladener Rezeptbestand · weitere Seiten vorhanden.") if counts.get("partial") else
                           tr("Eigener Rezeptbestand · GitHub-Repositories werden nicht doppelt gezählt.") if loaded else
                           tr("Rezeptbestand noch nicht geladen.")))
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
            if kind == "team":
                self.cards[kind].setVisible(bool(rows or group.get("error")))
            table.setRowCount(len(rows))
            for i, entry in enumerate(rows):
                state = entry["state"]
                label = tr(COMPARISON_LABELS.get(state, ("", "Ungeprüft"))[1])
                if not entry["stale"]:
                    label = {"package_current": "✓ ", "available": "↑ ", "failed": "✗ ", "building": "↻ "}.get(state, "") + label
                if entry["stale"]:
                    label += " · " + tr("veraltet")
                if entry.get("uploadRejected"):
                    label += " · " + tr("Letztes Quellpaket vom PPA abgelehnt")
                name = entry["name"] + (" · " + tr("Privat") if entry.get("private") else "")
                for col, value in enumerate((name, entry["ppa"] or "—", entry["checked"] or "—", label)):
                    item = QTableWidgetItem(value)
                    if col == 3:
                        item.setToolTip(entry.get("evidence", label))
                    if col == 3 and not entry["stale"]:
                        item.setData(Qt.ItemDataRole.UserRole, state)
                        color = status_color(state, self.dark)
                        if color:
                            item.setForeground(QColor(color))
                    table.setItem(i, col, item)
                button = QPushButton(tr("Prüfen") if kind == "github" else tr("Paketstatus"))
                if kind == "github":
                    button.clicked.connect(lambda _, key=entry["key"]: self.window.open_home_repository(key))
                else:
                    button.clicked.connect(lambda _, owner=owner, key=entry["key"]: self.window.open_home_recipe(owner, key))
                table.setCellWidget(i, 4, button)
                table.setRowHeight(i, max(38, button.sizeHint().height() + 2))
            height = max(80, table.horizontalHeader().height() + sum(table.rowHeight(i) for i in range(len(rows))) + 8)
            table.setFixedHeight(min(height, 320))
        while self.team_bar.count():
            item = self.team_bar.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for team in self.groups.get("memberships", {}).get("entries", [])[:8]:
            button = QPushButton(team["name"])
            button.clicked.connect(lambda _, owner=team["key"]: self.window.open_home_team(owner))
            self.team_bar.addWidget(button)
        self.team_bar.addStretch()
