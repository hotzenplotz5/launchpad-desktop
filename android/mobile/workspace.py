"""Local mobile project workspace using the existing shared profile contract."""
import re
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import (QBuffer, QFile, QIODevice, QLocale, QObject, Property,
                            QSaveFile, QSize, QStandardPaths, Qt, QUrl, Signal, Slot)
from PySide6.QtGui import QImageReader

from launchpad_desktop.packaging_templates import DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES
from launchpad_desktop.project_profiles import (
    LP, load_profiles, move_profile, profile, resource_entries, save_profiles,
    save_selection, selected_profile, load_owner_workspace, save_owner_workspace, owner_workspace,
)


class Workspace(QObject):
    changed = Signal()
    errorChanged = Signal()
    appearanceChanged = Signal()
    packagePreferencesChanged = Signal()

    def __init__(self, settings, logo_dir=None):
        super().__init__()
        self.settings = settings
        self.logo_dir = Path(logo_dir) if logo_dir is not None else Path(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        ) / "project-logos"
        self._language = settings.value("mobile/language", "de" if QLocale.system().name().startswith("de") else "en", type=str)
        self._theme = settings.value("mobile/theme", "system", type=str)
        if self._language not in ("en", "de"):
            self._language = "en"
        if self._theme not in ("system", "light", "dark"):
            self._theme = "system"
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

    @Property(bool, notify=packagePreferencesChanged)
    def autoPackageCheck(self):
        return self.settings.value("mobile/auto_package_check", True, type=bool)

    @Slot(bool)
    def setAutoPackageCheck(self, enabled):
        if enabled != self.autoPackageCheck:
            self.settings.setValue("mobile/auto_package_check", enabled)
            self.packagePreferencesChanged.emit()

    @Property(str, notify=packagePreferencesChanged)
    def templateSources(self):
        return self.settings.value("packaging/template_sources", DEFAULT_SOURCES, type=str)

    @Property(str, notify=packagePreferencesChanged)
    def githubTemplateSources(self):
        return self.settings.value("packaging/github_template_sources", DEFAULT_GITHUB_SOURCES, type=str)

    @Slot(str, str)
    def saveTemplateSources(self, launchpad, github):
        if (launchpad, github) != (self.templateSources, self.githubTemplateSources):
            self.settings.setValue("packaging/template_sources", launchpad)
            self.settings.setValue("packaging/github_template_sources", github)
            self.packagePreferencesChanged.emit()

    @Slot()
    def resetTemplateSources(self):
        self.saveTemplateSources(DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES)

    @Property(str, notify=appearanceChanged)
    def language(self):
        return self._language

    @Property(str, notify=appearanceChanged)
    def theme(self):
        return self._theme

    @Slot(str)
    def setLanguage(self, value):
        if value in ("en", "de") and value != self._language:
            self._language = value
            self.settings.setValue("mobile/language", value)
            self.appearanceChanged.emit()

    @Slot(str)
    def setTheme(self, value):
        if value in ("system", "light", "dark") and value != self._theme:
            self._theme = value
            self.settings.setValue("mobile/theme", value)
            self.appearanceChanged.emit()

    def _logo_url(self, icon):
        return QUrl.fromLocalFile(icon).toString() if icon and Path(icon).is_file() else ""

    def _save_logo(self, url):
        if url.isEmpty():
            return ""
        if url.scheme() not in ("file", "content"):
            raise ValueError("invalid logo scheme")
        path = url.toLocalFile() if url.isLocalFile() else url.toString()
        source = QFile(path)
        if not source.open(QIODevice.OpenModeFlag.ReadOnly):
            raise ValueError("unreadable logo")
        try:
            payload = source.read(8 * 1024 * 1024 + 1)
        finally:
            source.close()
        if len(payload) > 8 * 1024 * 1024:
            raise ValueError("logo too large")
        buffer = QBuffer()
        buffer.setData(payload)
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        reader = QImageReader(buffer)
        reader.setAutoTransform(True)
        size = reader.size()
        if (not size.isValid() or size.width() <= 0 or size.height() <= 0
                or size.width() * size.height() > 16_000_000):
            raise ValueError("invalid logo dimensions")
        if max(size.width(), size.height()) > 256:
            size.scale(QSize(256, 256), Qt.AspectRatioMode.KeepAspectRatio)
            reader.setScaledSize(size)
        image = reader.read()
        if image.isNull():
            raise ValueError("invalid logo")
        self.logo_dir.mkdir(parents=True, exist_ok=True)
        target = self.logo_dir / (uuid4().hex + ".png")
        out = QSaveFile(str(target))
        if not out.open(QIODevice.OpenModeFlag.WriteOnly):
            raise ValueError("logo storage unavailable")
        if not image.save(out, "PNG"):
            out.cancelWriting()
            raise ValueError("logo encoding failed")
        if not out.commit():
            raise ValueError("logo storage failed")
        return str(target)

    @Property("QVariantMap", notify=changed)
    def ownerContext(self):
        value = load_owner_workspace(self.settings, self._account)
        return {"name": value.name, "github": value.github, "launchpad": value.launchpad, "team": value.team}

    @Slot(str, str, str, bool, result=bool)
    def selectOwnerContext(self, name, github, launchpad, team):
        if not self._account:
            return False
        try:
            value = owner_workspace(name, github, launchpad, team)
        except ValueError:
            self._set_error("invalid_project")
            return False
        save_owner_workspace(self.settings, self._account, value)
        self._set_error("")
        self.changed.emit()
        return True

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
             "repositoryCount": len(p.repositories), "recipeCount": len(p.recipes), "ppaCount": len(p.ppas),
             "logo": self._logo_url(p.icon), "selected": self._selected is not None and p.id == self._selected.id}
            for p in self._profiles
        ]

    def repository_profile(self, identity):
        return next((p for p in self._profiles if p.id == identity), None)

    @Property("QVariantMap", notify=changed)
    def selectedProject(self):
        p = self._selected
        if p is None:
            return {}
        return {"id": p.id, "name": p.name, "repositories": "\n".join(p.repositories),
                "projects": "\n".join(p.projects), "ppas": "\n".join(p.ppas), "recipes": "\n".join(p.recipes),
                "icon": p.icon, "logo": self._logo_url(p.icon)}

    @Property(bool, notify=changed)
    def canMoveEarlier(self):
        return self._selected is not None and self._profiles.index(self._selected) > 0

    @Property(bool, notify=changed)
    def canMoveLater(self):
        return self._selected is not None and self._profiles.index(self._selected) < len(self._profiles) - 1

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
    @Slot(str, str, str, str, QUrl, result=bool)
    @Slot(str, str, str, str, QUrl, str, result=bool)
    def addProject(self, name, repositories, projects, ppas, logo=None, recipes=""):
        if not self._account:
            self._set_error("invalid_account")
            return False
        try:
            created = profile(name, repositories.splitlines(), projects.splitlines(),
                              ppas.splitlines(), recipes=recipes.splitlines())
            if logo is not None and not logo.isEmpty():
                created = profile(created.name, created.repositories, created.projects,
                                  created.ppas, self._save_logo(logo), created.id, created.recipes)
        except (ValueError, OSError):
            self._set_error("invalid_project")
            return False
        self._profiles += (created,)
        save_profiles(self.settings, self._account, self._profiles)
        self.selectProject(created.id)
        return True

    @Slot(str, str, str, str, str, result=bool)
    @Slot(str, str, str, str, str, QUrl, bool, result=bool)
    @Slot(str, str, str, str, str, QUrl, bool, str, result=bool)
    def editProject(self, identity, name, repositories, projects, ppas, logo=None, clear_logo=False, recipes=None):
        existing = next((p for p in self._profiles if p.id == identity), None)
        if existing is None:
            self._set_error("invalid_project")
            return False
        try:
            updated = profile(name, repositories.splitlines(), projects.splitlines(),
                              ppas.splitlines(), existing.icon, existing.id, existing.recipes if recipes is None else recipes.splitlines())
            if clear_logo or (logo is not None and not logo.isEmpty()):
                updated = profile(updated.name, updated.repositories, updated.projects, updated.ppas,
                                  self._save_logo(logo) if logo is not None and not logo.isEmpty() else "", updated.id, updated.recipes)
        except (ValueError, OSError):
            self._set_error("invalid_project")
            return False
        self._profiles = tuple(updated if p.id == identity else p for p in self._profiles)
        if self._selected == existing:
            self._selected = updated
        save_profiles(self.settings, self._account, self._profiles)
        self._set_error("")
        self.changed.emit()
        return True

    @Slot(str, result=bool)
    def removeProject(self, identity):
        existing = next((p for p in self._profiles if p.id == identity), None)
        if existing is None:
            return False
        self._profiles = tuple(p for p in self._profiles if p.id != identity)
        if self._selected == existing:
            self._selected = None
        save_profiles(self.settings, self._account, self._profiles)
        save_selection(self.settings, self._account, self._selected)
        self._set_error("")
        self.changed.emit()
        return True

    @Slot(int, result=bool)
    def moveProject(self, delta):
        if self._selected is None or delta not in (-1, 1):
            return False
        updated = move_profile(self._profiles, self._selected, delta)
        if updated == self._profiles:
            return False
        self._profiles = updated
        save_profiles(self.settings, self._account, self._profiles)
        self.changed.emit()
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
