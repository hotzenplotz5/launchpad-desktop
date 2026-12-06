"""Global GitHub connection controls; the browsing filter is not authentication."""
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QLabel, QHBoxLayout, QPushButton

from .i18n import tr
from .github_connection import ACCOUNT_KEY, GitHubConnection, account_candidates
from .ui_help import set_help
from .ui_appearance import ConnectionMark


class GitHubConnectionControls:
    def __init__(self, window, settings):
        self.window, self.settings = window, settings
        self.state = GitHubConnection()
        self.mark = ConnectionMark()
        self.label = QLabel(tr("GitHub: Zugang noch nicht geprüft"))
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(False)
        self.connect = QPushButton(tr("GitHub verbinden …"))
        self.connect.clicked.connect(window.open_github_connection)
        self.disconnect = QPushButton(tr("GitHub abmelden"))
        self.disconnect.clicked.connect(window.disconnect_github)
        self.disconnect.setEnabled(False)
        self.check = QPushButton(tr("Zugang prüfen"))
        self.check.clicked.connect(lambda: self.request())
        self.layout = QHBoxLayout()
        self.layout.addWidget(self.label, 1)
        self.layout.addWidget(self.connect)
        self.layout.addWidget(self.check)
        self.layout.addWidget(self.disconnect)
        set_help(self.label, "Separater GitHub-Zugang für private Repositories, Actions und Updates. Nicht die Launchpad-Anmeldung.")
        self.timer = QTimer(window)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        self.requested = None

    def candidates(self):
        configured = self.settings.value(ACCOUNT_KEY, "", type=str) if self.settings.contains(ACCOUNT_KEY) else None
        return account_candidates(configured, self.settings.value("github_owner", "", type=str),
                                  self.settings.value("account", "", type=str))

    def owner(self):
        return self.state.owner if self.state.state in ("connected", "unverified") else ""

    def request(self, explicit=None):
        self.requested = (explicit.strip().casefold(),) if explicit else self.candidates()
        self.timer.start()
        self.tick()

    def tick(self):
        w = self.window
        if w.closing:
            self.timer.stop()
            return
        if self.requested is None or w.job is not None or w.pending is not None or w.pending_account is not None:
            return
        candidates, self.requested = self.requested, None
        self.timer.stop()
        self.label.setText(tr("GitHub: Zugang wird geprüft …"))
        self.mark.set_state("pending")
        w.pending = (w.generation, w.active_account, candidates, 0, "github_connection_status", "", "")
        w.start_pending()

    def busy(self):
        job = self.window.job
        return self.requested is not None or (job is not None and job.mode == "github_connection_status")

    def finished(self, candidates, cancelled):
        # Navigation cancels low-priority reads. Retry this global probe after
        # the latest view finishes; never override a newer explicit request.
        if cancelled and not self.window.closing and self.requested is None:
            self.requested = candidates
            self.timer.start()

    def receive(self, state):
        self.state = state
        self.mark.set_state(state.state)
        owner = state.owner
        if state.state == "connected":
            self.settings.setValue(ACCOUNT_KEY, owner)
            self.label.setText("GitHub: " + owner + " · verbunden")
        elif state.state == "unverified":
            self.settings.setValue(ACCOUNT_KEY, owner)
            self.label.setText("GitHub: " + owner + " · gespeichert, nicht bestätigt")
        elif state.state == "invalid":
            self.label.setText("GitHub: " + owner + " · Token prüfen")
        elif state.state == "missing":
            self.label.setText("GitHub: kein gespeicherter Zugang" + (" für " + owner if owner else ""))
        else:
            self.label.setText("GitHub: " + (state.detail or tr("Zugang nicht bestätigt")))
        self.label.setToolTip(state.detail or self.label.text())
        self.connect.setText(tr("GitHub-Zugang ändern …") if self.owner() else tr("GitHub verbinden …"))
        self.disconnect.setEnabled(bool(owner) and state.state in ("connected", "unverified", "invalid"))

    def connected(self, owner):
        self.requested = None
        self.timer.stop()
        self.receive(GitHubConnection(owner, "connected"))

    def disconnected(self):
        self.requested = None
        self.timer.stop()
        self.settings.setValue(ACCOUNT_KEY, "")
        self.receive(GitHubConnection("", "missing"))

    def close(self):
        self.timer.stop()
        self.requested = None
