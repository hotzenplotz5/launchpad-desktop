"""Local mobile project workspace using the existing shared profile contract."""
import re

from PySide6.QtCore import QObject, Property, Signal, Slot

from launchpad_desktop.project_profiles import (
    LP, load_profiles, profile, resource_entries, save_profiles,
    save_selection, selected_profile,
)


class Workspace(QObject):
    changed = Signal()
    errorChanged = Signal()

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self._account = ""
        self._profiles = ()
        self._selected = None
        self._error = ""
        saved = settings.value("mobile/workspace_account", "", type=str)
        if saved:
            self.openWorkspace(saved)

    def _set_error(self, message):
        self._error = message
        self.errorChanged.emit()

    @Property(str, notify=changed)
    def account(self):
        return self._account

    @Property(str, notify=errorChanged)
    def error(self):
        return self._error

    @Property("QVariantList", notify=changed)
    def projects(self):
        return [
            {"id": p.id, "name": p.name, "resourceCount": len(resource_entries(p)),
             "selected": self._selected is not None and p.id == self._selected.id}
            for p in self._profiles
        ]

    @Property(str, notify=changed)
    def selectedName(self):
        return self._selected.name if self._selected else ""

    @Property("QVariantList", notify=changed)
    def resources(self):
        return [
            {"label": label, "kind": kind, "value": value}
            for label, kind, value in resource_entries(self._selected)
        ]

    @Slot(str, result=bool)
    def openWorkspace(self, account):
        account = account.strip().casefold()
        if not re.fullmatch(LP, account):
            self._set_error("invalid_account")
            return False
        self._account = account
        self._profiles = load_profiles(self.settings, account)
        self._selected = selected_profile(self.settings, account, self._profiles)
        self.settings.setValue("mobile/workspace_account", account)
        self._set_error("")
        self.changed.emit()
        return True

    @Slot(str, str, str, str, result=bool)
    def addProject(self, name, repositories, projects, ppas):
        if not self._account:
            self._set_error("invalid_account")
            return False
        try:
            created = profile(name, repositories.splitlines(), projects.splitlines(),
                              ppas.splitlines())
        except ValueError:
            self._set_error("invalid_project")
            return False
        self._profiles += (created,)
        save_profiles(self.settings, self._account, self._profiles)
        self.selectProject(created.id)
        return True

    @Slot(str, result=bool)
    def selectProject(self, identity):
        selected = next((p for p in self._profiles if p.id == identity), None)
        if selected is None:
            return False
        self._selected = selected
        save_selection(self.settings, self._account, selected)
        self._set_error("")
        self.changed.emit()
        return True
