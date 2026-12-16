"""Opt-in desktop integration; no new worker or polling."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMenu, QPushButton, QSystemTrayIcon

from .i18n import tr
from .app_brand import app_icon

from .build_notices import BuildNoticeTracker
from .ui_help import set_help


class DesktopIntegration:
    def __init__(self, window, settings):
        self.window = window
        self.settings = settings
        self.exit_requested = False
        self.tracker = BuildNoticeTracker()
        self.tray = QSystemTrayIcon(window)
        icon = window.windowIcon()
        self.tray.setIcon(app_icon() if icon.isNull() else icon)
        self.tray.setToolTip("Launchpad App")
        self.tray_menu = QMenu(window)
        self.tray_menu.addAction(tr("Fenster öffnen"), self.restore)
        self.tray_menu.addAction(tr("Beenden"), self.request_exit)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self.activated)
        self.tray.messageClicked.connect(self.restore)
        self.button = QPushButton("Desktop")
        set_help(self.button, "Optionaler Infobereich und Build-Benachrichtigungen. Kein Autostart; Monitoring bleibt auf der zuletzt geladenen Build-Seite.")
        self.menu = QMenu(self.button)
        self.keep_open = self.menu.addAction(tr("Beim Schließen im Infobereich weiterlaufen"))
        self.keep_open.setCheckable(True)
        self.keep_open.setChecked(settings.value("desktop/keep_open", False, type=bool))
        self.notices = self.menu.addAction(tr("Build-Benachrichtigungen"))
        self.notices.setCheckable(True)
        self.notices.setChecked(settings.value("desktop/build_notices", False, type=bool))
        self.pr_notices = self.menu.addAction(tr("Pull-Request-Benachrichtigungen"))
        self.pr_notices.setCheckable(True)
        self.pr_notices.setChecked(settings.value("desktop/pr_notices", True, type=bool))
        self.pr_notices.toggled.connect(self.configure)
        self.menu.addSeparator()
        self.menu.addAction(tr("Fensterposition zurücksetzen"), self.reset_window)
        self.menu.addAction(tr("Beenden"), self.request_exit)
        self.menu.aboutToShow.connect(self.configure)
        self.keep_open.toggled.connect(self.configure)
        self.notices.toggled.connect(self.change_notices)
        self.button.setMenu(self.menu)
        self.configure()

    def configure(self, *_):
        available = QSystemTrayIcon.isSystemTrayAvailable()
        messages = available and QSystemTrayIcon.supportsMessages()
        self.keep_open.setEnabled(available)
        self.notices.setEnabled(messages)
        self.pr_notices.setEnabled(messages)
        self.settings.setValue("desktop/pr_notices", self.pr_notices.isChecked())
        self.settings.setValue("desktop/keep_open", self.keep_open.isChecked())
        self.settings.setValue("desktop/build_notices", self.notices.isChecked())
        self.tray.setVisible(available and (self.keep_open.isChecked()
                                            or (messages and (self.notices.isChecked() or self.pr_notices.isChecked()))))

    def change_notices(self, *_):
        self.tracker.reset()
        self.configure()

    def should_hide(self):
        return (not self.exit_requested and self.keep_open.isChecked()
                and self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable()
                and QApplication.activeModalWidget() is None)

    def restore(self):
        self.window.setWindowState(self.window.windowState() & ~Qt.WindowState.WindowMinimized)
        self.window.show()
        layout = getattr(self.window, "window_layout", None)
        if layout is not None:
            layout.ensure_visible()
        self.window.raise_()
        self.window.activateWindow()

    def reset_window(self):
        self.keep_open.setChecked(False)
        self.window.window_layout.reset()
        self.restore()

    def activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore()

    def request_exit(self):
        self.restore()
        if self.window.write_in_progress():
            return
        self.exit_requested = True
        self.window.close()

    def observe(self, context, rows):
        if not (self.notices.isChecked() and self.tray.isVisible()
                and QSystemTrayIcon.isSystemTrayAvailable() and QSystemTrayIcon.supportsMessages()):
            self.tracker.reset()
            return
        notice = self.tracker.observe(context, rows)
        if notice.succeeded or notice.failed:
            icon = (QSystemTrayIcon.MessageIcon.Warning if notice.failed
                    else QSystemTrayIcon.MessageIcon.Information)
            self.tray.showMessage("Launchpad App · Build-Status",
                                  f"{notice.succeeded} erfolgreich · {notice.failed} fehlgeschlagen\n"
                                  "Beobachtete Statuswechsel auf der geladenen Build-Seite.", icon)

    def notify_pr(self, repository, changes):
        if (self.pr_notices.isChecked() and self.tray.isVisible()
                and QSystemTrayIcon.isSystemTrayAvailable() and QSystemTrayIcon.supportsMessages()):
            self.tray.showMessage("Launchpad App · Pull Requests", repository + "\n" + "\n".join(changes[:5]),
                                  QSystemTrayIcon.MessageIcon.Information)

    def notify_repair(self, repository, phase):
        if not (self.notices.isChecked() and self.tray.isVisible()
                and QSystemTrayIcon.isSystemTrayAvailable() and QSystemTrayIcon.supportsMessages()):
            return
        failed = phase == "failed"
        self.tray.showMessage("Launchpad App · Reparatur", repository + "\n" +
                              ("Paketbau erneut fehlgeschlagen." if failed else "Paketveröffentlichung bestätigt."),
                              QSystemTrayIcon.MessageIcon.Warning if failed else
                              QSystemTrayIcon.MessageIcon.Information)

    def close(self):
        self.tray.hide()
        self.tracker.reset()
