"""Non-blocking update notice using the existing single I/O worker."""
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import tempfile
import platform
import struct
import sys
import time

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QPushButton, QMessageBox

from .i18n import tr
from . import __version__
from .updates import check_due
from .ui_help import set_help
from .ui_appearance import ConnectionMark


class UpdateIntegration:
    def __init__(self, window, settings):
        self.window, self.settings = window, settings
        self.available = None
        self.downloaded = None
        self.requested = None
        self.manual_pending = False
        self.manual_running = False
        self.button = QPushButton("Updates")
        self.mark = ConnectionMark()
        self.set_access_state("unknown")
        set_help(self.button, "Nach neueren verfügbaren privaten Testinstallern suchen; kein automatisches Installieren.")
        self.menu = QMenu(self.button)
        self.installed_version = self.menu.addAction(tr("Installierte Version: ") + __version__)
        self.installed_version.setEnabled(False)
        self.access = self.menu.addAction(tr("Update-Zugang: noch nicht geprüft"))
        self.access.setEnabled(False)
        self.menu.addSeparator()
        self.check = self.menu.addAction(tr("Nach Updates suchen"), self.manual_check)
        self.permissions = self.menu.addAction(tr("GitHub-Token-Berechtigungen prüfen …"), self.open_permissions)
        self.menu.addAction(tr("Windows-Builds im Browser öffnen"), self.open_builds)
        self.auto = self.menu.addAction(tr("Automatisch nach Updates suchen"))
        self.auto.setCheckable(True)
        self.auto.setChecked(settings.value("updates/automatic", True, type=bool))
        self.auto.toggled.connect(lambda checked: settings.setValue("updates/automatic", checked))
        self.integrated = self.menu.addAction(tr("Jetzt aktualisieren"), self.start_download)
        self.integrated.setEnabled(False)
        self.download = self.menu.addAction(tr("Installer im Browser herunterladen"), self.open_download)
        self.download.setEnabled(False)
        self.notes = self.menu.addAction(tr("Was ist neu? …"), self.open_notes)
        self.notes.setEnabled(False)
        self.details = self.menu.addAction(tr("Build auf GitHub ansehen"), self.open_run)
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

    def set_access_state(self, state):
        self.mark.set_state(state)
        self.button.setIcon(QIcon(self.mark.pixmap()))

    def open_permissions(self):
        QDesktopServices.openUrl(QUrl("https://github.com/settings/personal-access-tokens"))

    def open_builds(self):
        QDesktopServices.openUrl(QUrl("https://github.com/hotzenplotz5/launchpad-desktop/actions"))

    def owner(self):
        return self.window.github_connection.owner()

    def connection_changed(self):
        # One initial check after a connection check, then at most daily in
        # a running session. An explicit connection change may check again.
        self.settings.remove("updates/last_check")
        self.settings.remove("updates/last_owner")
        self.requested = None
        if self.downloaded is not None:
            self.discard_download(self.downloaded)
            self.downloaded = None
        self.available = None
        self.download.setEnabled(False)
        self.integrated.setEnabled(False)
        self.details.setEnabled(False)
        self.notes.setEnabled(False)
        self.button.setText("Updates")
        self.set_access_state("unknown")
        self.access.setText("Update-Zugang: " + (self.owner() or "kein bestätigter GitHub-Zugang"))

    def manual_check(self):
        self.manual_pending = True
        self.tick()

    def tick(self):
        w = self.window
        if not self.supported or w.closing or QApplication.activeModalWidget() is not None:
            return
        if self.requested is not None:
            self.advance_update()
            return
        owner = self.owner()
        manual = self.manual_pending
        if not owner:
            if manual:
                if w.github_connection.busy():
                    w.status.setText("GitHub-Zugang wird geprüft; Update-Suche vorgemerkt.")
                else:
                    self.manual_pending = False
                    w.status.setText("Updates: GitHub-Zugang oben prüfen. Browser-Anmeldung allein reicht nicht.")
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
        self.set_access_state("pending")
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
            self.access.setText(error)
            self.set_access_state("unverified")
            self.button.setText(tr("Updates: Zugriff prüfen"))
            self.button.setToolTip(error)
            if manual:
                self.window.status.setText(error)
            return
        self.set_access_state("connected")
        self.access.setText("Update-Zugang: " + owner + " · bestätigt")
        self.available = update
        self.download.setEnabled(update is not None)
        self.integrated.setEnabled(update is not None and self.requested is None)
        self.integrated.setText(tr("Jetzt aktualisieren") + (" · " + update.version if update else ""))
        self.details.setEnabled(update is not None)
        self.notes.setEnabled(update is not None)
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
        self.integrated.setEnabled(False)
        self.details.setEnabled(False)
        self.notes.setEnabled(False)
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

    def open_notes(self):
        w = self.window
        update = self.current()
        if update is None:
            return
        if w.job is not None or w.pending is not None or w.pending_account is not None:
            w.status.setText("Bitte laufenden Auftrag abschließen; dann Änderungen laden.")
            return
        owner = self.owner()
        if not owner:
            w.status.setText("Updates: GitHub-Zugang oben prüfen. Browser-Anmeldung allein reicht nicht.")
            return
        w.pending = (w.generation, w.active_account, (owner, update), 0,
                     "updates_notes", "", "")
        w.start_pending()
        w.status.setText("Änderungen werden geladen …")

    def receive_notes(self, result):
        version, notes, error = result
        if error:
            self.window.status.setText(error)
            return
        dialog = QMessageBox(self.window)
        dialog.setWindowTitle("Was ist neu? · " + version)
        from PySide6.QtCore import Qt
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText("Version " + version)
        dialog.setInformativeText(notes or "Für diese ältere Testversion sind keine eigenen Release Notes hinterlegt.")
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
        dialog.exec()

    def start_download(self):
        # The explicit version-labelled action authorizes both download and install.
        # Automatic discovery never calls this method.
        if not self.supported or self.requested is not None:
            return
        update = self.current()
        if update is None:
            return
        owner = self.owner()
        if not owner:
            self.window.status.setText("Updates: GitHub-Zugang oben prüfen. Browser-Anmeldung allein reicht nicht.")
            return
        self.requested = (owner, update)
        self.integrated.setEnabled(False)
        self.window.status.setText(tr("Update vorgemerkt. Laufende Aufträge werden zuerst abgeschlossen."))
        self.advance_update()

    def advance_update(self):
        w = self.window
        if self.requested is None or w.closing or QApplication.activeModalWidget() is not None:
            return
        if w.job is not None or w.pending is not None or w.pending_account is not None:
            return
        owner, update = self.requested
        if owner != self.owner():
            self.cancel_update(tr("Update abgebrochen: GitHub-Konto geändert."))
            return
        if self.downloaded is not None:
            self.install_download()
            return
        if update.expires_at <= datetime.now(timezone.utc):
            self.cancel_update(tr("Update nicht mehr verfügbar. Erneut nach Updates suchen."))
            return
        directory = Path(tempfile.gettempdir()) / "LaunchpadDesktop-updates"
        w.pending = (w.generation, w.active_account, (owner, update, directory), 0,
                     "updates_download", "", "")
        w.start_pending()
        w.status.setText(tr("Update wird heruntergeladen und geprüft …"))

    def discard_download(self, downloaded):
        shutil.rmtree(downloaded.path.parent, ignore_errors=True)

    def cancel_update(self, message):
        self.requested = None
        if self.downloaded is not None:
            self.discard_download(self.downloaded)
            self.downloaded = None
        self.integrated.setEnabled(self.available is not None)
        self.window.status.setText(message)

    def receive_download(self, result):
        downloaded, error = result
        if error:
            self.cancel_update(error + " · Browser-Download bleibt verfügbar.")
            return
        if self.requested is None or downloaded is None or downloaded.version != self.requested[1].version:
            if downloaded is not None:
                self.discard_download(downloaded)
            self.cancel_update(tr("Update abgebrochen."))
            return
        self.downloaded = downloaded
        self.window.status.setText(tr("Installer geprüft. Installation startet nach laufenden Aufträgen …"))

    def download_finished(self, cancelled=False):
        if self.requested is not None and (cancelled or self.downloaded is None):
            self.cancel_update(tr("Update abgebrochen. Erneut auswählen, um es zu starten."))

    def install_download(self):
        w = self.window
        downloaded = self.downloaded
        if self.requested is None or downloaded is None:
            return
        if w.job is not None or w.pending is not None or w.pending_account is not None or w.write_in_progress():
            return
        try:
            from .update_download import verify_file
            verify_file(downloaded.path, downloaded.sha256)
            # Preserve Windows shell and internet-origin protection. /SILENT
            # shows progress without the ordinary wizard; OS prompts/errors
            # are not suppressed. The opt-in installer restarts on success.
            os.startfile(str(downloaded.path), "open", "/SILENT /NORESTART /LPDUPDATE=1")
        except (OSError, ValueError) as exc:
            self.cancel_update("Installer konnte nicht gestartet werden: " + type(exc).__name__)
            return
        self.downloaded = None
        self.requested = None
        self.integrated.setEnabled(False)
        w.desktop.exit_requested = True
        w.close()

    def close(self):
        self.timer.stop()
        if self.downloaded is not None:
            self.discard_download(self.downloaded)
            self.downloaded = None
