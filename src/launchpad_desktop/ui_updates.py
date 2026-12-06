"""Non-blocking update notice using the existing single I/O worker."""
from datetime import datetime, timezone
import platform
import struct
import sys
import time

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMenu, QPushButton

from . import __version__
from .updates import check_due
from .ui_help import set_help


class UpdateIntegration:
    def __init__(self, window, settings):
        self.window, self.settings = window, settings
        self.available = None
        self.manual_pending = False
        self.manual_running = False
        self.button = QPushButton("Updates")
        set_help(self.button, "Nach neueren verfügbaren privaten Testinstallern suchen; kein automatisches Installieren.")
        self.menu = QMenu(self.button)
        self.check = self.menu.addAction("Nach Updates suchen", self.manual_check)
        self.auto = self.menu.addAction("Automatisch nach Updates suchen")
        self.auto.setCheckable(True)
        self.auto.setChecked(settings.value("updates/automatic", True, type=bool))
        self.auto.toggled.connect(lambda checked: settings.setValue("updates/automatic", checked))
        self.download = self.menu.addAction("Installer herunterladen", self.open_download)
        self.download.setEnabled(False)
        self.details = self.menu.addAction("Build und Änderungen ansehen", self.open_run)
        self.details.setEnabled(False)
        self.button.setMenu(self.menu)
        self.supported = (sys.platform == "win32" and platform.machine().lower() in ("amd64", "x86_64")
                          and struct.calcsize("P") == 8)
        self.timer = QTimer(window)
        self.timer.setInterval(30000)
        self.timer.timeout.connect(self.tick)
        if self.supported:
            self.timer.start()
            QTimer.singleShot(5000, self.tick)
        else:
            self.button.setEnabled(False)

    def owner(self):
        return (self.window.github_owner.text().strip() or self.window.active_account or "").casefold()

    def manual_check(self):
        self.manual_pending = True
        self.tick()

    def tick(self):
        w = self.window
        if not self.supported or w.closing or QApplication.activeModalWidget() is not None:
            return
        owner = self.owner()
        manual = self.manual_pending
        if not owner:
            if manual:
                self.manual_pending = False
                w.status.setText("Für private Updates zuerst GitHub verbinden.")
            return
        if not manual and not self.auto.isChecked():
            return
        last_owner = self.settings.value("updates/last_owner", "", type=str)
        last = self.settings.value("updates/last_check", 0, type=int) if last_owner == owner else 0
        if not manual and not check_due(last, int(time.time())):
            return
        if w.job is not None or w.pending is not None or w.pending_account is not None:
            return
        self.manual_pending = False
        self.manual_running = manual
        # Does not change the view, generation or active Launchpad identity.
        w.pending = (w.generation, w.active_account, owner, 0, "updates_check", "", "")
        w.start_pending()
        if manual:
            w.status.setText("Suche nach neuer verfügbarer Version …")

    def receive(self, owner, result):
        self.settings.setValue("updates/last_owner", owner)
        self.settings.setValue("updates/last_check", int(time.time()))
        update, error = result
        manual, self.manual_running = self.manual_running, False
        if error:
            if manual:
                self.window.status.setText(error)
            self.button.setToolTip(error)
            return
        self.available = update
        self.download.setEnabled(update is not None)
        self.details.setEnabled(update is not None)
        if update is None:
            self.button.setText("Updates")
            self.button.setToolTip("Keine neuere verfügbare Testversion gefunden.")
            if manual:
                self.window.status.setText("Keine neuere verfügbare Testversion gefunden.")
            return
        self.button.setText("Update " + update.version + " verfügbar")
        self.button.setToolTip("Installiert: " + __version__ + " · Verfügbar: " + update.version
                               + " · Privater Windows-Testinstaller")
        previous = self.settings.value("updates/notified_version", "", type=str)
        if manual or previous != update.version:
            self.window.status.setText("Neue Version " + update.version + " verfügbar (installiert: "
                                       + __version__ + "). Menü Updates öffnen.")
            self.settings.setValue("updates/notified_version", update.version)

    def current(self):
        if self.available is not None and self.available.expires_at > datetime.now(timezone.utc):
            return self.available
        self.available = None
        self.button.setText("Updates")
        self.download.setEnabled(False)
        self.details.setEnabled(False)
        self.window.status.setText("Update nicht mehr verfügbar. Erneut nach Updates suchen.")
        return None

    def open_download(self):
        update = self.current()
        if update is not None:
            QDesktopServices.openUrl(QUrl(update.download_url))

    def open_run(self):
        update = self.current()
        if update is not None:
            QDesktopServices.openUrl(QUrl(update.run_url))
