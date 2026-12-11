"""Optional ChatGPT plan setup in the existing desktop settings dialog."""
import json
from uuid import uuid4

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QVBoxLayout)
from .chatgpt_auth import USAGE_URL
from .i18n import tr


class AIActionButton(QPushButton):
    """Visible optional feature; unavailable means setup, never a hidden action."""
    def __init__(self, label, request, open_settings, action, *, german=True, parent=None):
        super().__init__(parent)
        self.label, self.request_config = label, request
        self.open_setup, self.action = open_settings, action
        self.german = german
        self.clicked.connect(self.activate)
        self.refresh()

    def refresh(self, *_):
        available = bool(self.request_config())
        self.setText(self.label if available else self.label +
                     (" · KI erforderlich" if self.german else " · AI required"))
        self.setToolTip("" if available else ("Optionale KI in den Einstellungen einrichten."
                        if self.german else "Configure optional AI in Settings."))

    def activate(self):
        config = self.request_config()
        self.refresh()
        if config:
            self.action(config)
        else:
            self.open_setup()


class CodexControls:
    def __init__(self, window, settings, layout, *, template_layout=None):
        self.window, self.settings = window, settings
        self.group = QGroupBox("ChatGPT · Codex")
        content = QVBoxLayout(self.group)
        self.accounts = QComboBox()
        self.accounts.setObjectName("codexAccount")
        try:
            self.saved = json.loads(str(settings.value("codex/accounts", "[]")))
            if not isinstance(self.saved, list):
                self.saved = []
        except ValueError:
            self.saved = []
        self.saved = [item for item in self.saved if isinstance(item, dict)
                      and isinstance(item.get("client"), str) and item["client"]]
        self.reload(str(settings.value("codex/selected", "")))
        content.addWidget(self.accounts)
        buttons = QHBoxLayout()
        login = QPushButton("Continue with ChatGPT")
        login.setObjectName("codexLogin")
        login.clicked.connect(lambda: self.account_action("login"))
        buttons.addWidget(login)
        logout = QPushButton("Abmelden")
        logout.clicked.connect(lambda: self.account_action("logout"))
        buttons.addWidget(logout)
        usage = QPushButton("Nutzung verwalten")
        usage.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(USAGE_URL)))
        buttons.addWidget(usage)
        content.addLayout(buttons)
        self.executable = QLineEdit(str(settings.value("codex/executable", "")))
        self.executable.setPlaceholderText("Codex CLI automatisch finden")
        self.executable.editingFinished.connect(lambda: settings.setValue("codex/executable", self.executable.text().strip()))
        path_row = QHBoxLayout()
        path_row.addWidget(self.executable)
        browse = QPushButton("…")
        def select():
            value, _ = QFileDialog.getOpenFileName(window, "Codex CLI auswählen")
            if value:
                self.executable.setText(value)
                settings.setValue("codex/executable", value)
        browse.clicked.connect(select)
        path_row.addWidget(browse)
        content.addLayout(path_row)
        self.enabled = QCheckBox(tr("Optionale KI-Aktionen aktivieren · Zusatzcredits deaktiviert"))
        self.enabled.setObjectName("codexEnabled")
        self.enabled.setChecked(settings.value("codex/enabled", False, type=bool))
        self.enabled.toggled.connect(lambda checked: settings.setValue("codex/enabled", checked))
        content.addWidget(self.enabled)
        self.note = QLabel("Nur aktivieren, wenn Zusatzcredits für diese App in ChatGPT deaktiviert sind. "
                           "Die App kann diese Einstellung nicht selbst prüfen. Buildfehler und ausgewählte "
                           "Paketierungsbelege sowie ausgewählte öffentliche GitHub-/Paketdateien werden an OpenAI gesendet. Kein API-Key-Fallback.")
        self.note.setWordWrap(True)
        content.addWidget(self.note)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        content.addWidget(self.status)
        self.accounts.currentIndexChanged.connect(self.selection_changed)
        layout.addWidget(self.group)

        from .packaging_templates import DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES
        self.templates = QGroupBox(tr("Paketvorlagen · ohne KI"))
        templates_layout = QVBoxLayout(self.templates)
        templates_layout.addWidget(QLabel(tr("Bevorzugte Paketvorlagen (Launchpad-Konten oder owner/PPA)")))
        self.template_sources = QLineEdit(str(settings.value("packaging/template_sources", DEFAULT_SOURCES)))
        self.template_sources.setObjectName("packagingTemplateSources")
        self.template_sources.editingFinished.connect(lambda: settings.setValue(
            "packaging/template_sources", self.template_sources.text().strip()))
        templates_layout.addWidget(self.template_sources)
        templates_layout.addWidget(QLabel(tr("Bevorzugte GitHub-Paketierungsquellen (Owner oder owner/repository)")))
        self.github_template_sources = QLineEdit(str(settings.value(
            "packaging/github_template_sources", DEFAULT_GITHUB_SOURCES)))
        self.github_template_sources.setObjectName("packagingGitHubTemplateSources")
        self.github_template_sources.editingFinished.connect(lambda: settings.setValue(
            "packaging/github_template_sources", self.github_template_sources.text().strip()))
        templates_layout.addWidget(self.github_template_sources)
        (template_layout if template_layout is not None else layout).addWidget(self.templates)

    def action_button(self, label, action, *, german=True, parent=None):
        button = AIActionButton(label, self.request, self.window.open_ai_settings,
                                action, german=german, parent=parent)
        self.enabled.toggled.connect(button.refresh)
        self.accounts.currentIndexChanged.connect(button.refresh)
        return button

    def reload(self, selected):
        self.accounts.blockSignals(True)
        self.accounts.clear()
        for item in self.saved:
            label = str(item.get("label") or "ChatGPT") + (" · gespeichert" if item.get("connected") else " · abgemeldet")
            self.accounts.addItem(label, item["client"])
        self.accounts.addItem("Weiteres ChatGPT-Konto", "")
        index = self.accounts.findData(selected)
        self.accounts.setCurrentIndex(index if index >= 0 else self.accounts.count() - 1)
        self.accounts.blockSignals(False)

    def selection_changed(self):
        self.settings.setValue("codex/selected", self.accounts.currentData() or "")
        self.enabled.setChecked(False)

    def account_action(self, action):
        client = self.accounts.currentData() or ""
        if action == "logout" and not client:
            return
        host = str(self.settings.value("codex/host_id", ""))
        if not host:
            host = "urn:uuid:" + str(uuid4())
            self.settings.setValue("codex/host_id", host)
            self.settings.sync()
        self.status.setText("ChatGPT-Anmeldung läuft …" if action == "login" else "ChatGPT-Abmeldung läuft …")
        self.window.enqueue_detail("codex_account", (action, host, client))

    def receive(self, result):
        client, label, connected, message = result
        self.status.setText(message)
        if connected is None:
            return
        self.saved = [item for item in self.saved if item["client"] != client]
        if client:
            self.saved.append({"client": client, "label": label, "connected": connected})
        self.settings.setValue("codex/accounts", json.dumps(self.saved, ensure_ascii=True))
        self.settings.setValue("codex/selected", client)
        self.reload(client)
        self.enabled.setChecked(False)

    def request(self):
        client = self.accounts.currentData() or ""
        if (self.enabled.isChecked() and any(item["client"] == client and item.get("connected")
                                             for item in self.saved)):
            return client, self.executable.text().strip()
        return None
