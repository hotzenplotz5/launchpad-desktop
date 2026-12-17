"""Modeless desktop projection of existing job owners; no API or write authority."""
from dataclasses import dataclass
import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton,
                               QPlainTextEdit, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QHeaderView, QWidget, QProgressBar)

from .i18n import tr
from .package_overview import archive_policy_name, project_package_rows
from .preflight import package_chain_page, _chain_steps
from .chain_execution import load_execution
from .repair_tracking import load_tracking, tracking_key


def chain_key(account):
    return "package_chain/v1/" + account.casefold()


def archive_label(archive):
    return archive_policy_name(archive) or archive


@dataclass(frozen=True)
class JobRow:
    kind: str
    key: tuple
    name: str
    target: str
    status: str
    detail: str
    payload: object
    phase: str = ""


def job_rows(window):
    """Separate rows by evidence type; no inferred publication or merged jobs."""
    rows = []
    account = window.active_account
    if not account:
        return rows
    if window.setup_jobs_account == account:
        labels = {"waiting": "Wartet", "error": "Fehler", "unconfirmed": "Unbestätigt",
                  "conflict": "Konflikt", "complete": "Einrichtung bestätigt", "cancelled": "Angehalten"}
        for job in window.home_panel.setup_jobs:
            p = job.progress
            linked = window.setup_job_repair(job) if job.sync_build else None
            repair_note = ("\n" + tr("Reparaturstatus: ") + linked[1] + " · " + linked[0].commit) if linked else ""
            rows.append(JobRow("setup", ("setup", account, p.job_id), job.github, archive_label(job.archive),
                               tr("Commit bestätigt" if job.sync_commit else "Veröffentlicht" if job.repair_receipt and p.state == "complete" else "Build beauftragt" if job.sync_recipe and p.state == "complete" else labels.get(p.state, p.state)),
                               job.branch + "\n" + p.message + "\n" +
                               "\n".join(step + " · " + state for step, state, _ in p.steps) + repair_note,
                               job, p.state))
    context = window.repair_tracking_context()
    if context:
        labels = {"waiting": "Wird verfolgt", "paused": "Pausiert", "published": "Veröffentlicht",
                  "failed": "Fehlgeschlagen", "stopped": "Ziel erneut prüfen"}
        for receipt, phase, signature in reversed(load_tracking(window.settings, context[0])):
            p = receipt.repair
            detail = p.repository + " · " + p.branch + "\n" + receipt.commit
            if p.failure_signature:
                detail += "\n" + tr("Fehlersignatur: ") + p.failure_signature + "\n" + p.failure_kind + " · " + p.failure_architecture
                detail += "\n" + tr("Ursprünglicher Build: ") + p.failure_build
                if phase == "published":
                    detail += "\n" + tr("Als erfolgreich veröffentlicht belegte Korrektur; vor Wiederverwendung erneut prüfen.")
                if p.fix_digest:
                    detail += "\n" + tr("Änderungsfingerabdruck: ") + p.fix_digest
            if signature:
                try:
                    steps, message = json.loads(signature)[:2]
                    detail += "\n\n" + str(message) + "\n" + "\n".join(
                        str(state) + " · " + str(label) for state, label in steps)
                except (ValueError, TypeError):
                    pass
            rows.append(JobRow("repair", ("repair", context[0], *tracking_key(receipt)), p.repository,
                               archive_label(p.archive) + " · " + p.series.rstrip("/").rsplit("/", 1)[-1],
                               tr(labels[phase]), detail, (context, receipt), phase))
    raw = window.settings.value(chain_key(account), "", type=str)
    if raw:
        checked = getattr(window, "job_chain_observation", None)
        fresh = checked[2] if checked and checked[:2] == (account, raw) else None
        page = fresh.page if fresh else package_chain_page(raw)
        execution = load_execution(window.settings, account, raw)
        phase = execution["phase"]
        automatic = window.job_chain_auto_active(raw)
        labels = {"draft": "Vorschlag", "active": "Aktiver Plan", "paused": "Plan pausiert", "complete": "Kette abgeschlossen"}
        states = {"published": "Veröffentlicht", "ready": "Einzelschritt bereit",
                  "dependency_wait": "Wartet auf Vorgänger", "repair": "Reparaturbeleg",
                  "build_receipt": "Buildbeleg", "import_receipt": "Importbeleg", "setup": "Einrichtungsbeleg",
                  "unknown": "Nicht bestätigt", "changed": "Plan geändert",
                  "checked": "Geprüft", "saved": "Ungeprüft", "unconfirmed": "Auftrag erneut prüfen",
                  "failed": "Fehlgeschlagen"}
        try:
            _, steps = _chain_steps(raw)
        except (ValueError, TypeError, KeyError):
            steps = []
        order = sorted(range(len(steps)), key=lambda i: (steps[i]["layer"] or 99, i))
        saved = {s["index"]: s for s in execution["steps"]}
        current = {s.index: s for s in fresh.steps} if fresh else {}
        if not page.rows:
            rows.append(JobRow("chain", ("chain", account, raw, -1), tr("Paketkettenplan"), "",
                               tr("Nicht bestätigt"), page.summary, (raw, -1, "", "unknown"), phase))
        for index, row in zip(order, page.rows):
            observed = current.get(index)
            previous = saved.get(index, {})
            state = observed.state if observed else previous.get("state", "saved")
            status = tr(states.get(state, "Nicht bestätigt"))
            if not observed and previous:
                status = tr("Zuletzt: ") + status
            detail = tr(labels[phase]) + " · " + page.summary + "\n\n" + row.cells[3]
            evidence = observed.evidence if observed else previous.get("evidence", "")
            if evidence:
                detail += "\n" + str(evidence)
            if execution["checked_at"]:
                detail += "\n" + tr("Letzte Prüfung: ") + execution["checked_at"]
            if automatic:
                detail = tr("Automatische Ausführung aktiv") + "\n" + detail
            elif phase == "active":
                detail = tr("Manueller Plan · keine automatische Ausführung") + "\n" + detail
            if execution.get("message"):
                detail += "\n" + str(execution["message"])
            action = observed.action if observed and phase == "active" and not automatic else ""
            rows.append(JobRow("chain", ("chain", account, raw, index), row.cells[0], row.cells[1],
                               status, detail, (raw, index, action, state), phase))
    project = window.project_profiles.selected
    if project and window.home_panel.project is not None and window.home_panel.project.id == project.id:
        for github, name, archive, series, state, target, evidence, _ in project_package_rows(
                project.repositories, window.home_panel.project_reviews):
            if target is None or state not in ("building", "import_waiting", "publishing", "failed", "publication_unknown"):
                continue
            labels = {"building": "Paketbau läuft / wartet", "import_waiting": "Import ausstehend",
                      "publishing": "Veröffentlichung ausstehend", "failed": "Fehlgeschlagen",
                      "publication_unknown": "Veröffentlichung unbestätigt"}
            if target.recipe_check == "stale":
                status = tr("Zuletzt beobachtet: ") + tr(labels[state])
            else:
                status = tr(labels[state])
            rows.append(JobRow("project", ("project", account, window.home_panel.project_identity, target.recipe, target.archive, target.series),
                               github, archive_label(archive) + " · " + series, status,
                               name + "\n" + evidence, (window.home_panel.project_identity, target), state))
    return rows


class JobCenter(QDialog):
    def __init__(self, window, *, parent=None, embedded=False, chain_only=False):
        super().__init__(parent or window)
        self.window = window
        self.embedded = embedded
        self.chain_only = chain_only
        if embedded:
            self.setWindowFlags(Qt.WindowType.Widget)
        self.setObjectName("jobCenter")
        self.setWindowTitle(tr("Auftragszentrum"))
        if not embedded:
            self.resize(1000, 620)
        layout = QVBoxLayout(self)
        if embedded:
            layout.setContentsMargins(0, 0, 0, 0)
        self.summary = QLabel()
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.coverage = QLabel()
        self.coverage.setWordWrap(True)
        layout.addWidget(self.coverage)
        bar = QHBoxLayout()
        self.filter = QComboBox()
        self.kinds = {"setup": tr("Einrichtung"), "repair": tr("Reparatur"),
                      "chain": tr("Paketkette"), "project": tr("Projektstatus")}
        self.filter.addItem(tr("Alle Einträge"), "")
        for kind, label in self.kinds.items():
            self.filter.addItem(label, kind)
        bar.addWidget(self.filter)
        load = QPushButton(tr("Aufträge aktualisieren"))
        load.clicked.connect(window.load_job_center)
        bar.addWidget(load)
        bar.addStretch()
        layout.addLayout(bar)
        if chain_only:
            self.filter.setCurrentIndex(self.filter.findData("chain"))
            self.filter.hide()
            load.hide()
        self.table = QTableWidget(0, 4)
        self.table.setObjectName("chainExecutionTable" if chain_only else "jobCenterTable")
        self.table.setHorizontalHeaderLabels([tr("Paket / Reihenfolge"), tr("Ziel"), tr("Abhängig von"), tr("Status")] if chain_only
            else [tr("Typ"), tr("Paket / Quelle"), tr("Ziel"), tr("Stand")])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        if chain_only:
            self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.graph = None
        self.graph_raw = ""
        if chain_only:
            self.progress = QProgressBar()
            self.progress.setFormat(tr("%v / %m veröffentlicht"))
            self.progress.setTextVisible(True)
            layout.addWidget(self.progress)
            self.graph_panel = QWidget()
            self.graph_layout = QVBoxLayout(self.graph_panel)
            self.graph_layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(self.graph_panel, 1)
            self.table_toggle = QPushButton(tr("Listenansicht"))
            self.table_toggle.setCheckable(True)
            self.table_toggle.toggled.connect(self.switch_chain_view)
            layout.addWidget(self.table_toggle, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.table, 1)
        self.detail_toggle = QPushButton(tr("Technische Details anzeigen"))
        self.detail_toggle.setCheckable(True)
        layout.addWidget(self.detail_toggle, alignment=Qt.AlignmentFlag.AlignLeft)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setMaximumHeight(155)
        layout.addWidget(self.detail)
        self.detail.hide()
        self.detail_toggle.toggled.connect(self.detail.setVisible)
        actions = QHBoxLayout()
        self.primary = QPushButton(tr("Status prüfen"))
        self.secondary = QPushButton(tr("Anhalten"))
        self.execute = QPushButton(tr("Einzelschritt ausführen"))
        self.execute.clicked.connect(self.execute_selected)
        self.auto = QPushButton(tr("Automatisch abarbeiten"))
        self.auto.setObjectName("automaticChainAction")
        self.auto.clicked.connect(self.auto_selected)
        self.repair = QPushButton(tr("Buildfehler reparieren"))
        self.repair.setObjectName("chainRepairAction")
        self.repair.clicked.connect(self.repair_selected)
        self.adopt = QPushButton(tr("Reparaturstand übernehmen"))
        self.adopt.setObjectName("chainAdoptRepairAction")
        self.adopt.clicked.connect(self.adopt_selected)
        self.primary.clicked.connect(self.open_selected)
        self.secondary.clicked.connect(self.toggle_selected)
        if chain_only:
            self.auto.setProperty("primaryAction", True)
            actions.addWidget(self.auto)
            actions.addWidget(self.primary)
            actions.addWidget(self.repair)
            actions.addWidget(self.adopt)
            actions.addStretch()
            layout.addLayout(actions)
            manual = QHBoxLayout()
            manual.addWidget(self.secondary)
            manual.addWidget(self.execute)
            manual.addStretch()
            layout.addLayout(manual)
        else:
            actions.addWidget(self.primary)
            actions.addWidget(self.secondary)
            actions.addWidget(self.execute)
            actions.addWidget(self.auto)
            actions.addWidget(self.repair)
            actions.addWidget(self.adopt)
            actions.addStretch()
            if not embedded:
                close = QPushButton(tr("Schließen"))
                close.clicked.connect(self.close)
                actions.addWidget(close)
            layout.addLayout(actions)
        self.rows = []
        self.table.itemSelectionChanged.connect(self.update_selection)
        self.filter.currentIndexChanged.connect(self.reload)
        self.reload()

    def reload(self, *_):
        previous = self.selected()
        previous_key = previous.key if previous else None
        rows = job_rows(self.window)
        account = self.window.active_account or "—"
        self.summary.setText(tr("Konto: ") + account + "  ·  " + "  |  ".join(
            label + ": " + str(sum(r.kind == kind for r in rows)) for kind, label in self.kinds.items()))
        notes = [tr("Letzte bekannte Belege; Projektstatus nur für geladenes Projekt. "
                    "Einträge unterschiedlicher Typen können dasselbe Paket betreffen.")]
        if self.window.setup_jobs_account != self.window.active_account or not self.window.setup_jobs_known:
            notes.append(tr("Einrichtungsaufträge noch nicht geladen."))
        if not self.window.repair_tracking_context():
            notes.append(tr("Reparaturen: Launchpad und GitHub verbinden."))
        self.coverage.setText(" ".join(notes))
        kind = "chain" if self.chain_only else self.filter.currentData()
        self.rows = [row for row in rows if not kind or row.kind == kind]
        if self.chain_only:
            raw = self.window.settings.value(chain_key(account), "", type=str) if account != "—" else ""
            try:
                plan, steps = _chain_steps(raw)
            except (ValueError, TypeError, KeyError):
                plan, steps = {}, []
            execution = load_execution(self.window.settings, account, raw)
            published = sum(row.payload[3] == "published" for row in self.rows)
            phase = execution["phase"]
            automatic = bool(raw and self.window.job_chain_auto_active(raw))
            label = tr("Automatik läuft") if automatic else tr({
                "draft": "Bereit zur Prüfung", "active": "Manueller Plan",
                "paused": "Pausiert", "complete": "Abgeschlossen"}.get(phase, phase))
            self.summary.setText((str(plan.get("scope", "")) + " · " + label + " · " +
                str(published) + "/" + str(len(steps)) + " " + tr("zuletzt bestätigt veröffentlicht")) if steps
                else tr("Noch keine Paketkette geplant."))
            self.coverage.setText((str(execution.get("message", "")) or
                tr("Neue Builds erst nach bestätigter Veröffentlichung der Vorgänger.")) if steps
                else tr("Wähle oben PPA und Ubuntu-Version und plane die Build-Reihenfolge."))
            if plan.get("skipped"):
                self.coverage.setText(self.coverage.text() + " · " + str(plan["skipped"]) + " " + tr("nicht geprüfte Ziele"))
            self.progress.setVisible(bool(steps))
            self.progress.setRange(0, max(1, len(steps)))
            self.progress.setValue(published)
            self.progress.setFormat(tr("%v / %m zuletzt bestätigt veröffentlicht"))
            if raw != self.graph_raw:
                if self.graph is not None:
                    self.graph_layout.removeWidget(self.graph)
                    self.graph.deleteLater()
                    self.graph = None
                if steps:
                    from .ui_dependency_graph import DependencyGraphWidget
                    self.graph = DependencyGraphWidget.from_saved_plan(steps, self.graph_panel)
                    self.graph.indexSelected.connect(self.select_chain_node)
                    self.graph_layout.addWidget(self.graph)
                self.graph_raw = raw
            if self.graph is not None:
                self.graph.update_statuses({r.payload[1]: (r.status, r.payload[3]) for r in self.rows})
            self.switch_chain_view()
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows))
        selected = -1
        for index, row in enumerate(self.rows):
            if self.chain_only:
                step_index = row.payload[1]
                waiting = ", ".join(steps[p]["name"] for p in steps[step_index]["needs"]) if 0 <= step_index < len(steps) else ""
                values = (row.name, row.target, waiting or "—", row.status)
            else:
                values = (self.kinds[row.kind], row.name, row.target, row.status)
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(row.detail)
                self.table.setItem(index, col, item)
            if row.key == previous_key:
                selected = index
        self.table.clearSelection()
        if self.rows:
            self.table.selectRow(selected if selected >= 0 else 0)
        self.table.blockSignals(False)
        self.update_selection()

    def switch_chain_view(self, *_):
        if self.chain_only:
            self.graph_panel.setVisible(self.graph is not None and not self.table_toggle.isChecked())
            self.table.setVisible(self.graph is None and bool(self.rows) or self.table_toggle.isChecked())
            self.table_toggle.setVisible(self.graph is not None)

    def select_chain_node(self, index):
        row = next((i for i, r in enumerate(self.rows) if r.kind == "chain" and r.payload[1] == index), -1)
        if row >= 0 and self.table.currentRow() != row:
            self.table.selectRow(row)

    def selected(self):
        index = self.table.currentRow()
        return self.rows[index] if 0 <= index < len(self.rows) else None

    def update_selection(self):
        row = self.selected()
        if self.chain_only and self.graph is not None and row is not None:
            self.graph.select_index(row.payload[1])
        self.detail.setPlainText(row.detail if row else tr("Keine Einträge in dieser Auswahl."))
        self.primary.setEnabled(row is not None)
        self.primary.setVisible(row is not None or not self.chain_only)
        self.detail_toggle.setVisible(row is not None)
        if row is None:
            self.detail.hide()
        else:
            self.detail.setVisible(self.detail_toggle.isChecked())
        self.primary.setText(tr("Status prüfen"))
        self.secondary.setVisible(False)
        self.execute.setVisible(False)
        self.auto.setVisible(False)
        self.repair.setVisible(False)
        self.adopt.setVisible(False)
        if row is None:
            return
        if row.kind == "setup":
            self.primary.setText(tr("Fortsetzen / erneut prüfen"))
            active = row.phase not in ("complete", "cancelled")
            history = bool(row.payload.sync_commit or row.payload.repair_receipt or (row.payload.sync_recipe and not active))
            if history:
                self.primary.setText(tr("Rezepte prüfen") if row.payload.sync_commit else tr("Reparaturstatus öffnen") if row.payload.repair_receipt else tr("Rezept-Builds öffnen"))
            self.primary.setEnabled(history or (active and self.window.authenticated))
            direct = bool(not active and row.payload.sync_build)
            self.secondary.setVisible(active or direct)
            self.secondary.setText(tr("Build-Details öffnen") if direct else tr("Auftrag anhalten"))
            self.repair.setText(tr("Reparaturstatus öffnen"))
            self.repair.setVisible(bool(direct and self.window.setup_job_repair(row.payload)))
        elif row.kind == "repair":
            self.secondary.setVisible(row.phase in ("waiting", "paused", "stopped"))
            self.secondary.setText(tr("Verfolgung pausieren") if row.phase == "waiting" else
                                   tr("Statusverfolgung fortsetzen"))
        elif row.kind == "chain":
            self.primary.setText(tr("Paketstände prüfen") if self.chain_only else tr("Paketkettenplan prüfen"))
            self.secondary.setVisible(row.payload[1] >= 0)
            self.secondary.setText(tr("Plan pausieren") if row.phase == "active" else
                                   tr("Plan fortsetzen") if row.phase == "paused" else tr("Ausführungsplan aktivieren"))
            self.execute.setVisible(bool(row.payload[2]))
            self.execute.setEnabled(bool(self.window.authenticated))
            automatic = self.window.job_chain_auto_active(row.payload[0])
            self.auto.setVisible(row.payload[1] >= 0 and row.phase != "complete")
            self.auto.setText(tr("Automatik anhalten") if automatic else tr("Automatisch abarbeiten"))
            self.auto.setEnabled(bool(self.window.authenticated))
            state = row.payload[3]
            self.repair.setText(tr("Buildfehler reparieren"))
            self.repair.setVisible(state == "failed")
            self.adopt.setVisible(state in ("failed", "changed", "repair"))
        elif row.kind == "project":
            self.primary.setText(tr("Rezept-Builds öffnen"))

    def current_selected(self):
        row = self.selected()
        if row is None:
            return None
        # Resolve against current account, selection and local evidence, never
        # execute an action from a stale row retained across a context change.
        return next((r for r in job_rows(self.window) if r.key == row.key), None)

    def open_selected(self):
        row = self.current_selected()
        w = self.window
        if row is None:
            self.reload()
            return
        if row.kind == "repair":
            context, receipt = row.payload
            w.open_tracked_repair(context, receipt)
            return
        if w.write_in_progress():
            return
        if row.kind == "setup" and (row.payload.sync_commit or row.payload.repair_receipt or (row.phase in ("complete", "cancelled") and row.payload.sync_recipe)):
            w.setup_job_action("history", row.payload.progress.job_id)
            if not self.embedded:
                self.hide()
        elif row.kind == "setup" and row.phase not in ("complete", "cancelled") and w.authenticated:
            w.setup_job_action("advance", row.payload.progress.job_id)
        elif row.kind == "chain":
            w.check_job_chain(row.payload[0])
        elif row.kind == "project":
            identity, target = row.payload
            if w.home_panel.project_identity == identity:
                w.request_detail("recipe_builds", target.recipe, 0)
                if not self.embedded:
                    self.hide()

    def toggle_selected(self):
        row = self.current_selected()
        w = self.window
        if row is None:
            self.reload()
            return
        if row.kind == "setup" and row.phase in ("complete", "cancelled") and row.payload.sync_build and not w.write_in_progress():
            w.setup_job_action("build", row.payload.progress.job_id)
        elif row.kind == "setup" and row.phase not in ("complete", "cancelled") and not w.write_in_progress():
            w.setup_job_action("cancel", row.payload.progress.job_id)
        elif row.kind == "repair":
            context, receipt = row.payload
            w.toggle_tracked_repair(context, receipt, row.phase)
        elif row.kind == "chain" and row.payload[1] >= 0:
            w.toggle_job_chain(row.payload[0])
        self.reload()

    def execute_selected(self):
        row = self.current_selected()
        if row and row.kind == "chain" and row.payload[2]:
            self.window.execute_job_chain_step(row.payload[0], row.payload[1])

    def auto_selected(self):
        row = self.current_selected()
        if row and row.kind == "chain" and row.payload[1] >= 0:
            self.window.start_job_chain_auto(row.payload[0])
            self.reload()

    def repair_selected(self):
        row = self.current_selected()
        if row and row.kind == "setup":
            self.window.setup_job_action("repair", row.payload.progress.job_id)
        elif row and row.kind == "chain" and row.payload[3] == "failed":
            self.window.request_chain_repair(row.payload[0], row.payload[1])

    def adopt_selected(self):
        row = self.current_selected()
        if row and row.kind == "chain" and row.payload[3] in ("failed", "changed", "repair"):
            self.window.request_chain_repair(row.payload[0], row.payload[1], adopt=True)
