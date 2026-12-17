"""Native composition root and first real PPA workflow."""
import sys
import json
import re
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Event

from PySide6.QtCore import QLocale, QUrl, QRegularExpression, QObject, QRunnable, QSettings, QStandardPaths, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QDesktopServices, QSyntaxHighlighter, QTextCharFormat, QColor, QTextCursor, QPalette, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QGridLayout, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QSplitter,
    QComboBox, QDialog, QPlainTextEdit, QDialogButtonBox, QCheckBox, QListWidget, QInputDialog, QMessageBox, QFileDialog, QListWidgetItem, QScrollArea, QMenu, QFrame, QTabWidget, QGroupBox, QSizePolicy, QStackedWidget, QButtonGroup,
)

from .i18n import tr, language_preference, install_language, resolved_language
from . import __version__
from .application import refresh_archives, fetch_sources, fetch_detail, account_action
from .cache import Cache
from .launchpad import (PAGE_SIZE, configure_public_cache, format_build_log_findings,
                        format_build_log_repair_hints, build_log_search_needle, upload_collision_summary,
                        build_log_problem_summary)
from .operations import CopyRequest
from .build_management import FailedBuild, FAILED_BUILD_STATES
from .recipe_admin import RecipeSettings, CreateRecipe, CreateImport
from .repository_preferences import read_association, save_association, forget_association
from .ui_help import MAIN_HELP, NAV_HELP, PPA_MODES, GIT_SCOPES, apply_help, dynamic_help, set_help
from .dashboard_metrics import THEMES, theme_preference
from .ui_appearance import DashboardPanel, ConnectionMark, NavigationList, apply_theme, refresh_theme_palette, decorate_navigation, navigation_icon
from .ui_package_home import PackageHome
from .ui_layout import WindowLayout, status_item
from .ui_tables import ResultTable
from .table_state import detail_identity, unique_index
from .ui_desktop import DesktopIntegration
from .app_brand import app_icon
from .ui_updates import UpdateIntegration
from .ui_github_connection import GitHubConnectionControls
from .ui_codex import CodexControls
from .ui_action_menu import ContextActionMenu, button_menu
from .ui_project_profiles import ProjectProfilesPanel
from .project_profiles import resource_entries, single_navigation_resource, load_owner_workspace, save_owner_workspace, owner_workspace


PACKAGE_STATUS_TEXT = {
    "import_available": "Neuer Quellcode verfügbar – zuerst importieren.",
    "import_waiting": "Import angefordert – Bestätigung steht aus.",
    "build_available": "Ein neuer Paketbau ist erforderlich.",
    "building": "Paketbau läuft oder wartet.",
    "failed": "Der letzte Paketbau ist fehlgeschlagen.",
    "package_current": "Aktuelle Paketveröffentlichung bestätigt.",
    "publishing": "Paket gebaut – Veröffentlichung steht aus.",
    "publication_unknown": "Paketbau bestätigt – Veröffentlichung nicht nachgewiesen.",
    "import_current": "Quellcode importiert – aktuelles Paket nicht bestätigt.",
    "diverged": "Quellstände weichen ab – Aktualisierungsrichtung unklar.",
}


def compact_package_status(target):
    from .package_refresh import RefreshRow, package_status_card
    from .package_overview import archive_policy_name
    card = package_status_card(RefreshRow((), reviewed=target))
    status = tr(PACKAGE_STATUS_TEXT.get(card["state"], "Aktueller Paketstand nicht bestätigt."))
    version = card["version"] or "—"
    if card["version"] and not card["versionConfirmed"]:
        version += " · " + tr("Keine Zuordnung zum Quellstand")
    return (target.name, archive_policy_name(target.archive) or card["archive"],
            card["series"], version, status)


def package_status_action(target):
    return tr({"import_available": "Quellcode importieren", "build_available": "Paketbau starten"}.get(
        target.state, "Paket aktualisieren"))


LOG_ERROR_PATTERN = r"(?i)\b(error|fatal|failed|failure|undefined reference|traceback)\b"
BUILD_LOG_VIEWS = frozenset(("dashboard", "dashboard_multi", "profile_ppa", "builds",
                             "recipe_builds", "source_chain_builds"))
PPA_WORKSPACE_VIEWS = ("profile_ppa", "profile_ppa_sources", "profile_ppa_binaries", "profile_ppa_details")


@dataclass(frozen=True)
class DashboardBuildContext:
    identity: tuple
    github: str
    recipe: str
    archive: str
    series: str
    build: FailedBuild


class LogHighlighter(QSyntaxHighlighter):
    def highlightBlock(self, text):
        match = re.search(LOG_ERROR_PATTERN, text)
        if match:
            fmt = QTextCharFormat()
            fmt.setBackground(QColor("#f8d7da"))
            fmt.setForeground(QColor("#842029"))
            self.setFormat(0, len(text), fmt)


class WorkerSignals(QObject):
    result = Signal(int, str, object)
    finished = Signal(int)


class RefreshJob(QRunnable):
    def __init__(self, generation, account, cache, ppa=None, offset=0,
                 mode='sources', source_name='', build_state=''):
        super().__init__()
        self.generation = generation
        self.account = account
        self.cache = cache
        self.ppa = ppa
        self.offset = offset
        self.mode = mode
        self.source_name = source_name
        self.build_state = build_state
        self.cancelled = Event()
        self.signals = WorkerSignals()

    def run(self):
        try:
            def publish(kind, data):
                self.signals.result.emit(self.generation, kind, data)
            if self.mode == "archives":
                try:
                    publish("copies_loaded", self.cache.load_copies(self.account))
                except Exception as exc:
                    publish("warning", "Kopieraufträge konnten nicht gelesen werden: " + type(exc).__name__)
                refresh_archives(self.account, self.cache, self.cancelled, publish)
                if not self.cancelled.is_set() and self.source_name != "deferred":
                    account_action("resume", self.account, self.cancelled, publish)
            elif self.mode in ("resume", "login", "logout"):
                account_action(self.mode, self.account, self.cancelled, publish)
            elif self.mode == "github_connection_status":
                from .github_connection import connection_action
                connection_action(self.ppa, self.cancelled, publish)
            elif self.mode == "updates_check":
                from .updates import check_update_action
                check_update_action(self.ppa, __version__, self.cancelled, publish)
            elif self.mode == "updates_notes":
                from .update_download import notes_action
                owner, update = self.ppa
                notes_action(owner, __version__, update, self.cancelled, publish)
            elif self.mode == "updates_download":
                from .update_download import download_action
                owner, update, directory = self.ppa
                download_action(owner, __version__, update, self.cancelled, directory, publish)
            elif self.mode == "sources":
                fetch_sources(self.account, self.ppa, self.offset, self.cancelled, publish)
            else:
                fetch_detail(self.mode, self.account, self.ppa, self.offset,
                             self.source_name, self.build_state, self.cancelled, publish, self.cache)
        finally:
            self.signals.finished.emit(self.generation)


class MainWindow(QMainWindow):
    def __init__(self, cache, settings, *, startup_home=False):
        super().__init__()
        self.cache = cache
        self.settings = settings
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.job = None
        self.pending = None
        self.pending_account = None
        self.deferred_archives = None
        self.generation = 0
        self.active_account = None
        self.authenticated = False
        self.closing = False
        self.data_stamp = None
        self.cache_warning = None
        self.detail_ppa = None
        self.detail_query = None
        self.navigation_history = []
        self.navigation_restoring = False
        self.github_source_history = []
        self.github_source_observation = None
        self.github_source_restoring = False
        self.detail_rows = ()
        self.source_rows = ()
        self.copy_results = {}
        self.copy_store_warning = ""
        self.copy_rows = ()
        self.monitor_cursor = 0
        self.monitor_backoff = 1
        self.build_backoff = 1
        self.detail_offset = 0
        self.detail_has_next = False
        self.github_log_dialog = None
        self.repo_inline_reviews = {}
        self.repo_cached_statuses = {}
        self.package_page_headers = ()
        self.package_page_rows = ()
        self.repo_mapping_candidate = None
        self.project_assistant_dialog = None
        self.project_correction_readback = None
        self.setWindowTitle(f"Launchpad App {__version__}")
        self.resize(1160, 800)

        central = QWidget()
        outer = QVBoxLayout(central)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(8)
        self.navigation_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.navigation_splitter.setChildrenCollapsible(False)
        outer.addWidget(self.navigation_splitter, 1)
        self.navigation = NavigationList()
        self.navigation.addItems([tr(label) for label, _ in NAV_HELP])
        for i, (_, hint) in enumerate(NAV_HELP):
            item = self.navigation.item(i)
            item.setToolTip(tr(hint))
            item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, tr(hint))
        self.navigation.setMinimumWidth(175)
        self.navigation.setMaximumWidth(360)
        decorate_navigation(self.navigation)
        self.navigation.setCurrentRow(1)
        navigation_rail = QWidget()
        navigation_rail.setObjectName("primaryRail")
        self.navigation_rail = navigation_rail
        nav_palette = self.navigation.palette()
        rail = self.rail_layout = QVBoxLayout(navigation_rail)
        rail.setContentsMargins(10, 12, 10, 10)
        rail.setSpacing(6)
        self.home_button = QPushButton(tr("Start"))
        self.home_button.setCheckable(True)
        self.home_button.setObjectName("packageHomeNavigation")
        self.home_button.setIcon(navigation_icon("M3 11L12 3L21 11 M5 10V21H10V15H14V21H19V10", nav_palette))
        self.home_button.clicked.connect(self.open_start)
        rail.addWidget(self.home_button)
        self.github_area_button = QPushButton("GitHub")
        self.github_area_button.setObjectName("githubAreaNavigation")
        self.github_area_button.setCheckable(True)
        self.github_area_button.clicked.connect(self.open_start_github)
        rail.addWidget(self.github_area_button)
        self.launchpad_area_button = QPushButton("Launchpad")
        self.launchpad_area_button.setObjectName("launchpadAreaNavigation")
        self.launchpad_area_button.setCheckable(True)
        self.launchpad_area_button.clicked.connect(self.open_start_launchpad)
        rail.addWidget(self.launchpad_area_button)
        resources_heading = QLabel(tr("Ressourcen"))
        resources_heading.setObjectName("railHeading")
        rail.addWidget(resources_heading)
        # Keep resources immediately below projects and give them the free height.
        rail.addWidget(self.navigation, 1)
        self.navigation_splitter.addWidget(navigation_rail)
        content = QWidget()
        self.content_stack = QStackedWidget()
        self.content_stack.addWidget(content)
        self.home_panel = PackageHome(self)
        self.content_stack.addWidget(self.home_panel)
        self.start_panel = QWidget()
        self.start_panel.setObjectName("workspaceStart")
        self.content_stack.addWidget(self.start_panel)
        self.build_start_page()
        self.github_workspace = QWidget()
        self.github_workspace.setObjectName("standaloneGithubWorkspace")
        self.github_workspace_layout = QVBoxLayout(self.github_workspace)
        self.github_workspace_layout.setContentsMargins(16, 16, 16, 16)
        self.github_workspace_repository = ""
        self.github_workspace_scope = None
        self.content_stack.addWidget(self.github_workspace)
        self.launchpad_workspace = QWidget()
        self.launchpad_workspace.setObjectName("standaloneLaunchpadWorkspace")
        self.content_stack.addWidget(self.launchpad_workspace)
        self.build_launchpad_workspace()
        self.home_pending = False
        self.home_check_pending = False
        self.home_auto_checked = set()
        # A wide contextual toolbar must not resize the native window off-screen.
        self.content_scroll = QScrollArea()
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setMinimumWidth(0)
        self.content_scroll.setWidget(self.content_stack)
        self.navigation_splitter.addWidget(self.content_scroll)
        self.navigation_splitter.setStretchFactor(1, 1)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        title = QLabel("Launchpad App")
        font = title.font()
        font.setPointSize(18)
        font.setBold(True)
        title.setFont(font)
        heading_row = QHBoxLayout()
        self.back_button = QPushButton(tr("← Zurück"))
        self.back_button.setObjectName("workspaceBack")
        self.back_button.setToolTip(tr("Zur vorherigen Ansicht (Alt+Links)"))
        self.back_button.clicked.connect(self.navigate_back)
        heading_row.addWidget(self.back_button)
        self.back_shortcut = QShortcut(QKeySequence("Alt+Left"), self)
        self.back_shortcut.activated.connect(self.navigate_back)
        heading_row.addWidget(title, 1)
        self.version_label = QLabel(f"Version {__version__}")
        self.version_label.setTextFormat(Qt.TextFormat.PlainText)
        set_help(self.version_label, "Aktuell installierte Programmversion.")
        heading_row.addWidget(self.version_label)
        self.theme_choice = QComboBox()
        for key, label in THEMES:
            self.theme_choice.addItem(tr(label), key)
        saved_theme = theme_preference(settings.value("appearance/theme", "system", type=str))
        self.theme_choice.setCurrentIndex(self.theme_choice.findData(saved_theme))
        set_help(self.theme_choice, "Farbschema wählen: System, Hell oder Dunkel. Die Unterstützung hängt vom Qt-Plattformstil ab.")
        self.theme_choice.currentIndexChanged.connect(self.change_theme)
        self.desktop = DesktopIntegration(self, settings)
        self.updates = UpdateIntegration(self, settings)
        heading_row.addWidget(self.updates.button)
        self.settings_button = QPushButton(tr("Einstellungen …"))
        heading_row.addWidget(self.settings_button)
        header = QWidget(central)
        header.setObjectName("mainHeader")
        header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        header.setLayout(heading_row)
        heading_row.setContentsMargins(0, 0, 0, 0)
        outer.insertWidget(0, header, 0)
        self.change_theme()
        QApplication.instance().styleHints().colorSchemeChanged.connect(self.system_theme_changed)

        self.settings_dialog = QDialog(self)
        self.settings_dialog.setWindowTitle(tr("Launchpad App · Einstellungen"))
        self.settings_dialog.resize(640, 380)
        settings_layout = QVBoxLayout(self.settings_dialog)
        self.settings_tabs = QTabWidget()
        settings_layout.addWidget(self.settings_tabs)
        self.account_panel = QWidget()
        account_layout = QVBoxLayout(self.account_panel)
        self.settings_tabs.addTab(self.account_panel, tr("Konten"))
        launchpad_group = QGroupBox("Launchpad")
        launchpad_layout = QVBoxLayout(launchpad_group)
        account_layout.addWidget(launchpad_group)
        controls = QHBoxLayout()
        controls.addWidget(QLabel(tr("Launchpad-Konto:")))
        self.account = QLineEdit(str(settings.value("account", "")))
        self.account.setPlaceholderText(tr("Launchpad-Benutzername"))
        self.account.returnPressed.connect(self.refresh)
        controls.addWidget(self.account, 1)
        button = QPushButton(tr("Aktualisieren"))
        button.clicked.connect(self.refresh)
        controls.addWidget(button)
        launchpad_layout.addLayout(controls)
        auth_controls = QHBoxLayout()
        self.auth_mark = ConnectionMark()
        self.auth_label = QLabel(tr("Launchpad: nicht angemeldet"))
        self.auth_label.setTextFormat(Qt.TextFormat.PlainText)
        self.auth_label.setWordWrap(False)
        login_button = QPushButton(tr("Launchpad anmelden"))
        login_button.clicked.connect(self.sign_in)
        auth_controls.addWidget(login_button)
        logout_button = QPushButton(tr("Launchpad abmelden"))
        logout_button.clicked.connect(lambda: self.account_command("logout"))
        auth_controls.addWidget(logout_button)
        cancel_button = QPushButton(tr("Anmeldung abbrechen"))
        cancel_button.clicked.connect(self.cancel_login)
        auth_controls.addWidget(cancel_button)
        launchpad_layout.addLayout(auth_controls)
        self.github_connection = GitHubConnectionControls(self, settings)
        self.github_connection.layout.removeWidget(self.github_connection.label)
        github_group = QGroupBox(tr("GitHub"))
        github_layout = QVBoxLayout(github_group)
        github_layout.addLayout(self.github_connection.layout)
        account_layout.addWidget(github_group)
        account_layout.addStretch()
        self.github_connect = self.github_connection.connect
        self.github_disconnect = self.github_connection.disconnect
        general_panel = QWidget()
        general_layout = QVBoxLayout(general_panel)
        self.settings_tabs.addTab(general_panel, tr("Darstellung & Automatik"))
        preferences = QHBoxLayout()
        preferences.addWidget(QLabel(tr("Design:")))
        preferences.addWidget(self.theme_choice)
        preferences.addWidget(self.desktop.button)
        preferences.addStretch()
        general_layout.addLayout(preferences)
        language_row = QHBoxLayout()
        language_row.addWidget(QLabel(tr("Sprache:")))
        self.language_choice = QComboBox()
        for value, label in (("system", "System"), ("de", "Deutsch"), ("en", "Englisch (Vorschau)")):
            self.language_choice.addItem(tr(label), value)
        saved_language = language_preference(settings.value("appearance/language", "system", type=str))
        self.language_choice.setCurrentIndex(self.language_choice.findData(saved_language))
        self.language_choice.currentIndexChanged.connect(
            lambda _: settings.setValue("appearance/language", self.language_choice.currentData()))
        language_row.addWidget(self.language_choice)
        language_row.addStretch()
        general_layout.addLayout(language_row)
        language_hint = QLabel(tr("Sprachwechsel nach Neustart; Englisch ist noch nicht vollständig übersetzt."))
        language_hint.setWordWrap(True)
        general_layout.addWidget(language_hint)
        project_assistant_button = QPushButton(tr("+ Projekt neu"))
        project_assistant_button.clicked.connect(self.open_project_assistant)
        self.project_assistant_button = project_assistant_button
        account_status = QHBoxLayout()
        account_status.setSpacing(6)
        account_status.addWidget(self.auth_mark)
        account_status.addWidget(self.auth_label)
        account_status.addSpacing(20)
        account_status.addWidget(self.github_connection.mark)
        account_status.addWidget(self.github_connection.label)
        account_status.addStretch()
        self.connection_bar = QWidget(central)
        self.connection_bar.setObjectName("connectionBar")
        self.connection_bar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.connection_bar.setLayout(account_status)
        account_status.setContentsMargins(0, 0, 0, 0)
        outer.insertWidget(1, self.connection_bar, 0)
        self.auth_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.github_connection.label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        template_panel = QWidget()
        template_layout = QVBoxLayout(template_panel)
        codex_panel = QWidget()
        codex_layout = QVBoxLayout(codex_panel)
        self.codex = CodexControls(self, settings, codex_layout, template_layout=template_layout)
        template_layout.addStretch()
        self.settings_tabs.addTab(template_panel, tr("Paketvorlagen"))
        codex_layout.addStretch()
        self.ai_settings_index = self.settings_tabs.addTab(codex_panel, tr("KI"))
        close_settings = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_settings.rejected.connect(self.settings_dialog.reject)
        settings_layout.addWidget(close_settings)
        self.settings_button.clicked.connect(self.open_settings)
        self.page_heading = QLabel()
        self.page_heading.setTextFormat(Qt.TextFormat.PlainText)
        self.page_heading.setWordWrap(True)
        page_font = self.page_heading.font()
        page_font.setPointSize(15)
        page_font.setBold(True)
        self.page_heading.setFont(page_font)
        page_header = QHBoxLayout()
        page_header.addWidget(self.page_heading, 1)
        self.project_context = QComboBox()
        self.project_context.setToolTip(tr("Aktiven Projektkontext wechseln; Ressourcen bleiben unverändert."))
        self.project_context.hide()
        page_header.addWidget(self.project_context)
        self.project_github_button = QPushButton("GitHub")
        self.project_github_button.clicked.connect(lambda: self.open_project_github(self.project_profiles.selected))
        self.project_github_button.hide()
        page_header.addWidget(self.project_github_button)
        self.project_recipe_button = QPushButton("Launchpad")
        self.project_recipe_button.clicked.connect(lambda: self.open_project_recipes(self.project_profiles.selected))
        self.project_recipe_button.hide()
        page_header.addWidget(self.project_recipe_button)
        self.owner_context = QPushButton(tr("Arbeitsbereich: Meine Projekte"))
        self.owner_context.setToolTip(tr("Persönlichen oder Team-Arbeitsbereich wählen und konfigurieren."))
        self.owner_context.setObjectName("ownerContext")
        self.owner_context.clicked.connect(self.configure_owner_context)
        page_header.addWidget(self.owner_context)
        self.provider_owner_button = QPushButton()
        self.provider_owner_button.setObjectName("providerOwner")
        self.provider_owner_button.clicked.connect(self.choose_provider_owner)
        page_header.addWidget(self.provider_owner_button)
        self.provider_list_switch = QPushButton()
        self.provider_list_switch.setObjectName("providerListSwitch")
        self.provider_list_switch.clicked.connect(self.switch_launchpad_list)
        page_header.addWidget(self.provider_list_switch)
        self.provider_refresh_button = QPushButton(tr("Aktualisieren"))
        self.provider_refresh_button.setObjectName("providerRefresh")
        self.provider_refresh_button.clicked.connect(self.refresh_git_scope)
        page_header.addWidget(self.provider_refresh_button)
        self.ppa_links_button = QPushButton(tr("GitHub-Quellen und Ziele"))
        self.ppa_links_button.setObjectName("ppaRepositoryLinks")
        self.ppa_links_button.clicked.connect(self.open_ppa_repository_links)
        page_header.addWidget(self.ppa_links_button)
        self.ppa_link_recipe_button = QPushButton(tr("Projektkette prüfen"))
        self.ppa_link_recipe_button.clicked.connect(self.open_project_overview)
        page_header.addWidget(self.ppa_link_recipe_button)
        self.ppa_link_status_button = QPushButton(tr("Paketstatus prüfen"))
        self.ppa_link_status_button.setObjectName("ppaLinkPackageStatus")
        self.ppa_link_status_button.clicked.connect(self.open_ppa_link_package_status)
        page_header.addWidget(self.ppa_link_status_button)
        self.ppa_link_github_button = QPushButton(tr("GitHub-Repository öffnen"))
        self.ppa_link_github_button.clicked.connect(self.open_ppa_link_github)
        page_header.addWidget(self.ppa_link_github_button)
        self.project_resource_menu = QPushButton(tr("Projektressourcen …"))
        self.project_resource_menu.setMenu(QMenu(self.project_resource_menu))
        self.project_resource_menu.setToolTip(tr("Explizit verknüpfte Ressourcen des aktiven Projekts öffnen."))
        self.project_resource_menu.hide()
        page_header.addWidget(self.project_resource_menu)
        self.resource_new = QPushButton()
        self.resource_new.clicked.connect(self.open_context_new)
        page_header.addWidget(self.resource_new)
        page_header.addWidget(project_assistant_button)
        layout.addLayout(page_header)

        self.ppa_workspace_nav = QWidget()
        self.ppa_workspace_nav.setObjectName("ppaWorkspaceNavigation")
        ppa_nav = QHBoxLayout(self.ppa_workspace_nav)
        ppa_nav.setContentsMargins(0, 0, 0, 0)
        self.ppa_workspace_identity = QLabel()
        self.ppa_workspace_identity.setTextFormat(Qt.TextFormat.PlainText)
        self.ppa_workspace_identity.setWordWrap(True)
        self.ppa_workspace_identity.setObjectName("ppaWorkspaceIdentity")
        ppa_nav.addWidget(self.ppa_workspace_identity, 1)
        self.ppa_workspace_buttons = {}
        for mode, label in zip(PPA_WORKSPACE_VIEWS, ("Dashboard", "Quellpakete", "Binärpakete", "PPA-Einstellungen")):
            button = QPushButton(tr(label))
            button.setObjectName("ppaWorkspace_" + mode)
            button.clicked.connect(lambda _, mode=mode: self.open_ppa_workspace_section(mode))
            self.ppa_workspace_buttons[mode] = button
            ppa_nav.addWidget(button)
        self.ppa_workspace_nav.hide()
        layout.addWidget(self.ppa_workspace_nav)

        self.ppa_splitter = QSplitter(Qt.Orientation.Vertical)
        self.ppa_splitter.setChildrenCollapsible(False)
        layout.addWidget(self.ppa_splitter, 1)
        self.ppa_pane = QWidget()
        ppa_layout = QVBoxLayout(self.ppa_pane)
        ppa_layout.setContentsMargins(0, 0, 0, 0)
        self.ppa_splitter.addWidget(self.ppa_pane)
        self.count = QLabel(tr("Noch keine Daten geladen"))
        ppa_toolbar = QHBoxLayout()
        self.dashboard_ppa_label = QLabel(tr("Ziel-PPA"))
        self.dashboard_ppa = QComboBox()
        self.dashboard_ppa.setObjectName("dashboardPpaSelector")
        self.dashboard_ppa.setMinimumContentsLength(18)
        self.dashboard_ppa.activated.connect(self.select_dashboard_ppa)
        self.dashboard_ppa_label.hide()
        self.dashboard_ppa.hide()
        ppa_toolbar.addWidget(self.dashboard_ppa_label)
        ppa_toolbar.addWidget(self.dashboard_ppa)
        ppa_toolbar.addWidget(self.count, 1)
        ppa_settings = QPushButton(tr("PPA-Einstellungen"))
        set_help(ppa_settings, "Einstellungen, Architekturen und Abhängigkeiten der gewählten öffentlichen PPA anzeigen.")
        ppa_settings.clicked.connect(self.open_ppa_settings)

        architectures = QPushButton(tr("Architekturen"))
        set_help(architectures, "Aktive Build-Architekturen der PPA anzeigen und bei Anmeldung ändern.")
        architectures.clicked.connect(lambda: self.open_ppa_configuration("ppa_architectures"))

        dependencies = QPushButton(tr("Abhängigkeiten"))
        set_help(dependencies, "Build-Abhängigkeiten zwischen öffentlichen Ubuntu-PPAs und deren Pin-Prioritäten verwalten.")
        dependencies.clicked.connect(lambda: self.open_ppa_configuration("ppa_dependencies"))

        self.ppa_menu = button_menu(tr("PPA verwalten …"), (ppa_settings, architectures, dependencies), self.ppa_pane)
        ppa_toolbar.addWidget(self.ppa_menu)
        ppa_layout.addLayout(ppa_toolbar)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([tr("PPA"), tr("Bezeichnung")])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        ppa_layout.addWidget(self.table, 1)
        self.table.cellClicked.connect(self.ppa_clicked)
        details_pane = QWidget()
        self.ppa_splitter.addWidget(details_pane)
        self.ppa_splitter.setStretchFactor(1, 1)
        layout = QVBoxLayout(details_pane)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        detail_controls = QHBoxLayout()
        self.open_button = QPushButton(tr("Pakete aktualisieren"))
        self.open_button.clicked.connect(self.open_packages)
        self.detail_title = QLabel(tr("Veröffentlichte Quellpakete"))
        self.detail_title.setTextFormat(Qt.TextFormat.PlainText)
        detail_controls.addWidget(self.detail_title, 1)
        self.previous_button = QPushButton(tr("Zurück"))
        self.next_button = QPushButton(tr("Weiter"))
        self.previous_button.clicked.connect(lambda: self.turn_page(-1))
        self.next_button.clicked.connect(lambda: self.turn_page(1))
        detail_controls.addWidget(self.previous_button)
        detail_controls.addWidget(self.next_button)
        reset_columns = QPushButton(tr("Spalten zurücksetzen"))
        set_help(reset_columns, "Spaltenbreiten dieser Ansicht auf automatische Werte zurücksetzen.")
        reset_columns.clicked.connect(lambda: self.result_table.reset_widths())

        layout.addLayout(detail_controls)
        build_controls = QHBoxLayout()
        recipes_button = QPushButton(tr("Rezepte"))
        recipes_button.clicked.connect(lambda: self.request_detail("recipes", None, 0))
        builds_button = QPushButton(tr("Builds aktualisieren"))
        builds_button.clicked.connect(self.open_builds)
        build_controls.addWidget(builds_button)
        self.source_filter = QLineEdit()
        self.source_filter.setPlaceholderText(tr("Exakter Paketname (optional)"))
        self.source_filter.returnPressed.connect(self.open_filtered)
        build_controls.addWidget(self.source_filter, 1)
        self.state_filter = QComboBox()
        self.state_filter.addItem(tr("Alle Build-Zustände"), "")
        for state in ("Needs building", "Successfully built", "Failed to build",
                      "Dependency wait", "Chroot problem", "Build for superseded Source",
                      "Currently building", "Failed to upload", "Uploading build",
                      "Cancelling build", "Cancelled build", "Gathering build output"):
            self.state_filter.addItem(state, state)
        build_controls.addWidget(self.state_filter)
        self.binary_status = QComboBox()
        for state in ("Published", "Pending", "Superseded", "Deleted", "Obsolete", ""):
            self.binary_status.addItem(state or tr("Alle Publikationszustände"), state)
        build_controls.addWidget(self.binary_status)
        self.git_scope = QComboBox()
        for label, mode in GIT_SCOPES[6]:
            self.git_scope.addItem(tr(label), mode)
        build_controls.addWidget(self.git_scope)
        self.github_owner = QLineEdit(str(settings.value("github_owner", "")))
        self.github_owner.setPlaceholderText(tr("Öffentliche Repositories: Eigentümer"))
        self.github_owner.returnPressed.connect(self.open_git_scope)
        build_controls.addWidget(self.github_owner, 1)
        self.git_search = QLineEdit()
        self.git_search.setPlaceholderText(tr("Diese Seite durchsuchen"))
        self.git_search.textChanged.connect(self.filter_git_page)
        build_controls.addWidget(self.git_search, 1)
        build_controls.addWidget(self.open_button)
        build_controls.addWidget(recipes_button)
        self.exact_repo_button = QPushButton(tr("Repository direkt öffnen"))
        self.exact_repo_button.clicked.connect(self.open_exact_repository)
        self.exact_repo_button.hide()
        build_controls.addWidget(self.exact_repo_button)
        self.public_repo_button = QPushButton(tr("Öffentliche eigene Repositories"))
        self.public_repo_button.clicked.connect(self.open_public_repositories)
        self.public_repo_button.hide()
        build_controls.addWidget(self.public_repo_button)
        self.package_filter = QComboBox()
        self.package_filter.setObjectName("packageStatusFilter")
        for label, key in (("Alle Pakete", "all"), ("Aktualisierbar", "available"),
                           ("Aktuell", "package_current"), ("Build läuft / wartet", "building"),
                           ("Build fehlgeschlagen", "failed"), ("Einrichtung / Zuordnung offen", "setup"),
                           ("Paketstand unbekannt", "unknown")):
            self.package_filter.addItem(tr(label), key)
        self.package_filter.currentIndexChanged.connect(self.filter_git_page)
        self.package_filter.hide()
        build_controls.addWidget(self.package_filter)
        self.package_sort = QComboBox()
        self.package_sort.setObjectName("packageSort")
        for label, key in (("Standard", "provider"), ("Name A–Z", "asc"), ("Name Z–A", "desc")):
            self.package_sort.addItem(tr(label), key)
        self.package_sort.currentIndexChanged.connect(self.sort_package_page)
        self.package_sort.hide()
        build_controls.addWidget(self.package_sort)
        self.branch_sort = QComboBox()
        self.branch_sort.setObjectName("branchSort")
        for label, key in (("Neueste Commits zuerst", "newest"), ("Älteste Commits zuerst", "oldest"), ("Name A–Z", "name")):
            self.branch_sort.addItem(tr(label), key)
        self.branch_sort.currentIndexChanged.connect(self.sort_branch_page)
        self.branch_sort.hide()
        build_controls.addWidget(self.branch_sort)
        self.shared_repositories_button = QPushButton(tr("Freigegebene Repositories"))
        self.shared_repositories_button.clicked.connect(self.open_shared_repositories)
        self.shared_repositories_button.hide()
        build_controls.addWidget(self.shared_repositories_button)
        self.github_repository_menu = button_menu(tr("Repository-Auswahl …"), (), details_pane)
        self.github_repository_actions = QWidget(details_pane)
        self.github_repository_actions.hide()
        for button in (self.exact_repo_button, self.public_repo_button, self.shared_repositories_button):
            build_controls.removeWidget(button)
            button.setParent(self.github_repository_actions)
        self.github_repository_menu.menu().aboutToShow.connect(self.populate_github_repository_menu)
        build_controls.addWidget(self.github_repository_menu)
        self.git_project = QLineEdit(str(settings.value("git_project", "")))
        self.git_project.setPlaceholderText(tr("Launchpad-Projektname"))
        self.git_project.returnPressed.connect(self.open_git_project)
        build_controls.addWidget(self.git_project, 1)
        self.git_load = QPushButton(tr("Aktualisieren"))
        self.git_load.clicked.connect(self.refresh_git_scope)
        build_controls.addWidget(self.git_load)
        layout.addLayout(build_controls)
        self.package_action_bar = QWidget(details_pane)
        package_actions_layout = QHBoxLayout(self.package_action_bar)
        package_actions_layout.setContentsMargins(0, 0, 0, 0)
        self.compare_page_button = QPushButton(tr("Paketstände prüfen"))
        self.compare_page_button.setObjectName("compareRepositoryPage")
        self.compare_page_button.clicked.connect(self.compare_repository_page)
        self.update_packages_button = QPushButton(tr("Pakete gesammelt aktualisieren"))
        self.update_packages_button.clicked.connect(self.open_package_batch)
        package_actions_layout.addWidget(self.compare_page_button)
        package_actions_layout.addWidget(self.update_packages_button)
        package_actions_layout.addStretch()
        self.package_action_bar.hide()
        layout.addWidget(self.package_action_bar)
        row_actions = QHBoxLayout()
        secondary_actions = QHBoxLayout()
        history_button = QPushButton(tr("Rezept-Builds anzeigen"))
        history_button.clicked.connect(self.open_recipe_builds)
        row_actions.addWidget(history_button)
        self.package_history_button = QPushButton(tr("Build-Historie"))
        self.package_history_button.clicked.connect(self.open_package_build_history)
        row_actions.addWidget(self.package_history_button)
        project_button = QPushButton(tr("Projektkette"))
        project_button.clicked.connect(self.open_project_overview)
        row_actions.addWidget(project_button)
        self.project_refresh = QPushButton(tr("Projektkette aktualisieren"))
        self.project_refresh.clicked.connect(self.refresh_project_overview)
        row_actions.addWidget(self.project_refresh)
        edit_button = QPushButton(tr("Rezeptdetails / Ziel-PPA"))
        edit_button.clicked.connect(self.open_recipe_editor)
        secondary_actions.addWidget(edit_button)
        config_button = QPushButton(tr("Daily-Einstellungen"))
        config_button.clicked.connect(self.open_recipe_config)
        secondary_actions.addWidget(config_button)
        create_button = QPushButton(tr("Rezept erstellen"))
        create_button.clicked.connect(self.open_recipe_creation)
        secondary_actions.addWidget(create_button)
        manual_build = QPushButton(tr("Build anfordern"))
        manual_build.clicked.connect(self.open_build_request)
        secondary_actions.addWidget(manual_build)
        copy_package = QPushButton(tr("Paket kopieren"))
        copy_package.clicked.connect(self.open_copy)
        secondary_actions.addWidget(copy_package)
        copy_multiple = QPushButton(tr("Mehrere Pakete kopieren"))
        set_help(copy_multiple, "Pakete der aktuellen Quellpaketseite für ein gemeinsames Ziel auswählen und einzeln kopieren.")
        copy_multiple.clicked.connect(self.open_copy_batch)
        secondary_actions.addWidget(copy_multiple)
        copy_status = QPushButton(tr("Kopierstatus prüfen"))
        copy_status.clicked.connect(self.open_copy_status)
        row_actions.addWidget(copy_status)
        compare = QPushButton(tr("Veröffentlichungen vergleichen"))
        compare.clicked.connect(self.open_comparison)
        row_actions.addWidget(compare)
        chain_button = QPushButton(tr("Paketkette"))
        chain_button.clicked.connect(self.open_publication_chain)
        row_actions.addWidget(chain_button)
        self.chain_switch = QPushButton(tr("Binärpublikationen anzeigen"))
        self.chain_switch.clicked.connect(self.switch_publication_chain)
        row_actions.addWidget(self.chain_switch)
        self.chain_back = QPushButton(tr("Zurück zu Quellpaketen"))
        self.chain_back.clicked.connect(self.back_publication_chain)
        row_actions.addWidget(self.chain_back)
        self.chain_refresh = QPushButton(tr("Paketkette aktualisieren"))
        self.chain_refresh.clicked.connect(self.refresh_publication_chain)
        row_actions.addWidget(self.chain_refresh)
        remove = QPushButton(tr("Paket entfernen"))
        remove.clicked.connect(self.open_remove)
        secondary_actions.addWidget(remove)
        self.binary_refresh = QPushButton(tr("Binärpakete aktualisieren"))
        self.binary_refresh.clicked.connect(self.open_binaries)
        build_controls.addWidget(self.binary_refresh)
        self.order_refresh = QPushButton(tr("Auftrag prüfen"))
        self.order_refresh.clicked.connect(self.check_selected_copy)
        row_actions.addWidget(self.order_refresh)
        self.order_details = QPushButton(tr("Binärstatus anzeigen"))
        self.order_details.clicked.connect(self.show_selected_copy)
        row_actions.addWidget(self.order_details)
        self.monitor_interval = QComboBox()
        for label, seconds in (("Auto: aus", 0), ("Auto: 60 s", 60), ("Auto: 120 s", 120), ("Auto: 300 s", 300)):
            self.monitor_interval.addItem(label, seconds)
        saved = settings.value("copy_monitor_seconds", 60, type=int)
        self.monitor_interval.setCurrentIndex(max(0, self.monitor_interval.findData(saved)))
        monitor_settings = QHBoxLayout()
        monitor_settings.addWidget(QLabel(tr("Kopierstatus:")))
        monitor_settings.addWidget(self.monitor_interval)
        log_button = QPushButton(tr("Build-Log anzeigen"))
        log_button.clicked.connect(self.open_log)
        row_actions.addWidget(log_button)
        copy_button = QPushButton(tr("Log-Link kopieren"))
        copy_button.clicked.connect(self.copy_log_link)
        row_actions.addWidget(copy_button)
        self.build_details = QPushButton(tr("Build-Details"))
        self.build_details.clicked.connect(self.open_build_details)
        row_actions.addWidget(self.build_details)
        self.build_refresh = QPushButton(tr("Builds aktualisieren"))
        self.build_refresh.clicked.connect(self.refresh_build_view)
        row_actions.addWidget(self.build_refresh)
        self.multi_dashboard_button = QPushButton(tr("Mehrere PPAs"))
        set_help(self.multi_dashboard_button, "Öffentliche PPAs für eine gemeinsame Build-Vorschau und Zählerübersicht auswählen.")
        self.multi_dashboard_button.clicked.connect(self.open_multi_dashboard)
        row_actions.addWidget(self.multi_dashboard_button)
        self.single_dashboard_button = QPushButton(tr("Einzel-PPA"))
        set_help(self.single_dashboard_button, "Zur vollständigen Build-Historie der gewählten einzelnen PPA zurückkehren.")
        self.single_dashboard_button.clicked.connect(self.open_dashboard)
        row_actions.addWidget(self.single_dashboard_button)
        self.build_interval = QComboBox()
        for label, seconds in (("Build-Auto: aus", 0), ("Build-Auto: 60 s", 60),
                               ("Build-Auto: 120 s", 120), ("Build-Auto: 300 s", 300)):
            self.build_interval.addItem(label, seconds)
        interval = settings.value("build_monitor_seconds", 60, type=int)
        self.build_interval.setCurrentIndex(max(0, self.build_interval.findData(interval)))
        monitor_settings.addWidget(QLabel(tr("Build-Status:")))
        monitor_settings.addWidget(self.build_interval)
        monitor_settings.addStretch()
        general_layout.addLayout(monitor_settings)
        general_layout.addStretch()
        self.git_open_project = QPushButton(tr("Projekt öffnen"))
        self.git_open_project.clicked.connect(self.open_selected_project)
        row_actions.addWidget(self.git_open_project)
        self.open_ppa_workspace_button = QPushButton(tr("PPA öffnen"))
        self.open_ppa_workspace_button.clicked.connect(self.open_selected_ppa_workspace)
        row_actions.addWidget(self.open_ppa_workspace_button)
        self.lp_bug_action = QPushButton(tr("Launchpad Bugs"))
        self.lp_bug_action.clicked.connect(self.open_launchpad_bugs)
        row_actions.addWidget(self.lp_bug_action)
        self.lp_bug_extra = QPushButton(tr("Alle Status"))
        self.lp_bug_extra.clicked.connect(self.launchpad_bug_extra)
        row_actions.addWidget(self.lp_bug_extra)
        self.lp_bug_edit = QPushButton(tr("Bug bearbeiten"))
        self.lp_bug_edit.clicked.connect(lambda: self.launchpad_bug_command("edit"))
        row_actions.addWidget(self.lp_bug_edit)
        self.lp_bug_task = QPushButton(tr("Status / Zuweisung"))
        self.lp_bug_task.clicked.connect(lambda: self.launchpad_bug_command("task"))
        row_actions.addWidget(self.lp_bug_task)
        self.lp_bug_comment = QPushButton(tr("Kommentar verfassen"))
        self.lp_bug_comment.clicked.connect(lambda: self.launchpad_bug_command("comment"))
        row_actions.addWidget(self.lp_bug_comment)
        self.lp_bug_create = QPushButton(tr("Projekt-Bug erstellen"))
        self.lp_bug_create.clicked.connect(self.create_launchpad_bug_dialog)
        row_actions.addWidget(self.lp_bug_create)
        self.lp_bug_milestone = QPushButton(tr("Meilenstein zuweisen"))
        self.lp_bug_milestone.clicked.connect(lambda: self.launchpad_bug_command("milestone"))
        row_actions.addWidget(self.lp_bug_milestone)
        self.github_branches = QPushButton(tr("Branches / Commits"))
        self.github_branches.clicked.connect(self.open_selected_github_workspace)
        self.github_branches.setText(tr("Repository öffnen"))
        row_actions.addWidget(self.github_branches)
        self.github_actions = QPushButton("GitHub Actions")
        self.github_actions.clicked.connect(self.open_actions)
        row_actions.addWidget(self.github_actions)
        self.actions_next = QPushButton(tr("Runs anzeigen"))
        self.actions_next.clicked.connect(self.open_actions_selection)
        row_actions.addWidget(self.actions_next)
        self.actions_command = QPushButton(tr("Workflow starten"))
        self.actions_command.clicked.connect(self.open_actions_command)
        secondary_actions.addWidget(self.actions_command)
        self.actions_attempt = QPushButton(tr("Älterer Versuch"))
        self.actions_attempt.clicked.connect(self.open_actions_attempt)
        secondary_actions.addWidget(self.actions_attempt)
        self.actions_compare = QPushButton(tr("Runs / Versuche vergleichen"))
        self.actions_compare.clicked.connect(self.open_actions_comparison)
        secondary_actions.addWidget(self.actions_compare)
        self.actions_artifacts = QPushButton(tr("Artefakte anzeigen"))
        self.actions_artifacts.clicked.connect(self.open_actions_artifacts)
        row_actions.addWidget(self.actions_artifacts)
        self.actions_artifact_export = QPushButton(tr("Artefakt herunterladen …"))
        self.actions_artifact_export.clicked.connect(self.open_actions_artifact_export)
        row_actions.addWidget(self.actions_artifact_export)
        self.actions_back = QPushButton(tr("Eine Ebene zurück"))
        self.actions_back.clicked.connect(self.back_actions)
        row_actions.addWidget(self.actions_back)
        self.actions_refresh = QPushButton(tr("Actions aktualisieren"))
        self.actions_refresh.clicked.connect(self.refresh_actions)
        row_actions.addWidget(self.actions_refresh)
        self.actions_steps = QPushButton(tr("Schritte anzeigen"))
        self.actions_steps.clicked.connect(self.show_actions_steps)
        row_actions.addWidget(self.actions_steps)
        self.actions_log = QPushButton(tr("Job-Log anzeigen"))
        self.actions_log.clicked.connect(self.open_actions_log)
        row_actions.addWidget(self.actions_log)
        self.actions_job_rerun = QPushButton(tr("Job wiederholen"))
        self.actions_job_rerun.clicked.connect(self.open_actions_job_rerun)
        secondary_actions.addWidget(self.actions_job_rerun)
        self.github_edit = QPushButton(tr("Beschreibung bearbeiten"))
        self.github_edit.clicked.connect(self.edit_github_description)
        secondary_actions.addWidget(self.github_edit)
        self.github_archive = QPushButton(tr("Archivieren / reaktivieren …"))
        self.github_archive.clicked.connect(self.open_github_archive)
        secondary_actions.addWidget(self.github_archive)
        self.repository_delete = QPushButton(tr("Repository löschen …"))
        self.repository_delete.clicked.connect(self.open_repository_delete)
        secondary_actions.addWidget(self.repository_delete)
        self.github_create = QPushButton(tr("Repository erstellen"))
        self.github_create.clicked.connect(self.new_github_repository)
        secondary_actions.addWidget(self.github_create)
        self.git_details = QPushButton(tr("Importdetails"))
        self.git_details.clicked.connect(self.open_import_details)
        row_actions.addWidget(self.git_details)
        self.repo_recipes = QPushButton(tr("Projektverwaltung"))
        self.repo_recipes.clicked.connect(self.open_repository_recipes)
        row_actions.addWidget(self.repo_recipes)
        self.repo_package_refresh = QPushButton(tr("Paketstatus / aktualisieren"))
        self.repo_package_refresh.clicked.connect(self.open_package_refresh)
        row_actions.addWidget(self.repo_package_refresh)
        self.repo_mapping_edit = QPushButton(tr("Zuordnung ändern"))
        self.repo_mapping_edit.clicked.connect(self.open_repository_mapping)
        secondary_actions.addWidget(self.repo_mapping_edit)
        self.repo_mapping_save = QPushButton(tr("Zuordnung merken"))
        self.repo_mapping_save.setEnabled(False)
        self.repo_mapping_save.clicked.connect(self.remember_repository_mapping)
        secondary_actions.addWidget(self.repo_mapping_save)
        self.repo_recipe_chain = QPushButton(tr("Projektkette"))
        self.repo_recipe_chain.clicked.connect(self.open_repository_recipe_chain)
        row_actions.addWidget(self.repo_recipe_chain)
        self.repo_recipe_ppa = QPushButton(tr("Ziel-PPA öffnen"))
        self.repo_recipe_ppa.setObjectName("repositoryRecipePpa")
        self.repo_recipe_ppa.clicked.connect(self.open_repository_recipe_ppa)
        row_actions.addWidget(self.repo_recipe_ppa)
        self.repo_recipe_status = QPushButton(tr("Paketstatus prüfen"))
        self.repo_recipe_status.setObjectName("repositoryRecipeStatus")
        self.repo_recipe_status.clicked.connect(lambda: self.open_repository_recipe_ppa(status=True))
        row_actions.addWidget(self.repo_recipe_status)
        self.repo_recipe_back = QPushButton(tr("Eine Ebene zurück"))
        self.repo_recipe_back.clicked.connect(self.back_repository_recipes)
        row_actions.addWidget(self.repo_recipe_back)
        self.repo_recipe_refresh = QPushButton(tr("Aktualisieren"))
        self.repo_recipe_refresh.clicked.connect(self.refresh_repository_recipes)
        row_actions.addWidget(self.repo_recipe_refresh)
        self.git_path = QPushButton(tr("Repository-Pfad öffnen"))
        self.git_path.clicked.connect(self.open_import_path)
        row_actions.addWidget(self.git_path)
        self.git_create = QPushButton(tr("Git-Import erstellen"))
        self.git_create.clicked.connect(self.open_import_creation)
        secondary_actions.addWidget(self.git_create)
        # Existing buttons retain their callbacks and dynamic labels; non-primary
        # operations live in a context menu, not a second toolbar.
        self.context_actions = ContextActionMenu(row_actions, secondary_actions,
                                                 reset_columns, details_pane)
        row_actions.addStretch()
        row_actions.addWidget(self.context_actions.button)
        layout.addLayout(row_actions)
        self.recipe_actions = (history_button, project_button, edit_button, config_button, create_button, manual_build)
        self.package_actions = (self.open_button, copy_package, copy_multiple, copy_status, compare, chain_button, remove)
        self.build_filters = (self.source_filter, self.state_filter, builds_button)
        self.log_actions = (log_button, copy_button)
        self.recipes_button = recipes_button
        self.recipes_button.setText(tr("Zurück zu Rezepten"))
        self.navigation.currentRowChanged.connect(self.navigate)
        self.git_scope.currentIndexChanged.connect(self.open_git_scope)
        self.description = QLabel()
        self.description.setTextFormat(Qt.TextFormat.PlainText)
        self.description.setWordWrap(True)
        self.description.hide()
        layout.addWidget(self.description)
        self.package_status_details = QPushButton(tr("Technische Paketdetails"))
        self.package_status_details.setObjectName("packageStatusTechnical")
        self.package_status_details.clicked.connect(self.show_package_status_technical)
        self.package_status_details.hide()
        self._package_status_summary = ""
        layout.addWidget(self.package_status_details)
        self.project_profiles = ProjectProfilesPanel(settings, self.open_profile_resource, self)
        self.project_profiles.selection_changed.connect(self.sync_project_context)
        self.project_profiles.selection_changed.connect(self.render_start_projects)
        self.project_profiles.project_opened.connect(self.open_workspace_project)
        self.project_profiles.sources_requested.connect(self.open_project_picker)
        self.project_profiles.inventory_changed.connect(self.home_panel.receive_project_choices)
        self.project_profiles.repository_choices = self.project_repository_choices
        self.project_profiles.request_repository_choices = self.load_project_repository_choices
        self.project_inventory = None
        self.project_profiles.request_launchpad_choices = self.load_project_launchpad_choices
        self.project_context.currentIndexChanged.connect(self.change_project_context)
        self.rail_layout.insertWidget(3, self.project_profiles)
        self.project_profiles.set_home_mode(True)
        self.dashboard_panel = DashboardPanel()
        layout.addWidget(self.dashboard_panel)
        self.dashboard_filter_bar = QWidget(details_pane)
        dashboard_actions = QVBoxLayout(self.dashboard_filter_bar)
        dashboard_actions.setContentsMargins(0, 4, 0, 0)
        dashboard_title_row = QHBoxLayout()
        dashboard_heading = QLabel(tr("Buildübersicht"))
        heading_font = dashboard_heading.font()
        heading_font.setBold(True)
        heading_font.setPointSize(12)
        dashboard_heading.setFont(heading_font)
        dashboard_title_row.addWidget(dashboard_heading)
        dashboard_title_row.addStretch()
        self.dashboard_scope = QComboBox()
        self.dashboard_scope.setObjectName("dashboardBuildScope")
        self.dashboard_scope.addItem(tr("Aktuelle Builds"), "current")
        self.dashboard_scope.addItem(tr("Buildhistorie"), "history")
        self.dashboard_scope.setToolTip(tr("Aktuelle Paketversion je PPA, Ubuntu-Serie und Architektur oder vollständige Buildhistorie."))
        self.dashboard_scope.activated.connect(self.change_dashboard_scope)
        dashboard_title_row.addWidget(self.dashboard_scope)
        self.dashboard_refresh = QPushButton(tr("Aktualisieren"))
        self.dashboard_refresh.clicked.connect(self.refresh_build_view)
        dashboard_title_row.addWidget(self.dashboard_refresh)
        dashboard_actions.addLayout(dashboard_title_row)
        dashboard_filters = QHBoxLayout()
        self.dashboard_filter_group = QButtonGroup(self)
        self.dashboard_filter_group.setExclusive(True)
        self.dashboard_filters = {}
        for key, label in (("all", "Alle"), ("active", "Wartend / laufend"),
                           ("failed", "Fehler / Abhängigkeiten"), ("success", "Erfolgreich")):
            button = QPushButton(tr(label))
            button.setCheckable(True)
            button.setObjectName("dashboardFilter_" + key)
            button.setMinimumHeight(30)
            self.dashboard_filter_group.addButton(button)
            button.clicked.connect(self.filter_dashboard_rows)
            self.dashboard_filters[key] = button
            dashboard_filters.addWidget(button)
        self.dashboard_filters["all"].setChecked(True)
        dashboard_filters.addStretch()
        self.dashboard_filter_count = QLabel()
        self.dashboard_filter_count.setToolTip(tr("Filter gilt nur für die geladene Ergebnisseite, nicht für die Gesamtzähler."))
        dashboard_filters.addWidget(self.dashboard_filter_count)
        dashboard_actions.addLayout(dashboard_filters)
        self.dashboard_filter_bar.hide()
        layout.addWidget(self.dashboard_filter_bar)
        self.sources = QTableWidget(0, 5)
        self.sources.setHorizontalHeaderLabels([tr("Quellpaket"), tr("Version"), tr("Ubuntu-Serie"), tr("Pocket"), tr("Status")])
        self.sources.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sources.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.sources.setAlternatingRowColors(True)
        self.sources.verticalHeader().hide()
        self.result_table = ResultTable(self.sources, settings)
        self.sources.cellDoubleClicked.connect(self.open_git_selection)
        self.sources.itemSelectionChanged.connect(self.update_package_status_action)
        layout.addWidget(self.sources, 2)
        self.package_empty = QLabel(tr("PPA auswählen, um veröffentlichte Pakete zu laden."))
        self.package_empty.setTextFormat(Qt.TextFormat.PlainText)
        self.package_empty.setWordWrap(True)
        self.package_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.package_empty.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.package_empty, 2)
        self.github_list_message = QLabel()
        self.github_list_message.setTextFormat(Qt.TextFormat.PlainText)
        self.github_list_message.setWordWrap(True)
        self.github_list_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.github_list_message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.github_list_message.hide()
        layout.addWidget(self.github_list_message, 2)
        self.update_page_buttons()
        self.status = QLabel(tr("Einstellungen öffnen und Launchpad-Konto eingeben."))
        self.status.setWordWrap(False)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.statusBar().addWidget(self.status, 1)
        self.repair_tracking_button = QPushButton("Reparaturen")
        self.repair_tracking_button.setObjectName("repairTracking")
        self.repair_tracking_button.clicked.connect(self.open_repair_tracking)
        self.statusBar().addPermanentWidget(self.repair_tracking_button)
        self.job_center_button = QPushButton(tr("Auftragszentrum"))
        self.job_center_button.setObjectName("openJobCenter")
        self.job_center_button.clicked.connect(self.open_job_center)
        self.statusBar().addPermanentWidget(self.job_center_button)
        self.job_center = None
        self.job_chain_observation = None
        self.job_chain_auto = None
        self.job_chain_attempted = ()
        self.job_chain_next = 0.0
        self.job_chain_backoff = 60
        self.background_chain_turn = True
        self.repair_cycle_active = False
        self.repair_tracking_cursor = 0
        self.repair_tracking_timer = QTimer(self)
        self.repair_tracking_timer.timeout.connect(self.monitor_background_jobs)
        self.repair_tracking_timer.start(60000)
        apply_help({**vars(self), **locals()}, MAIN_HELP)
        self.setCentralWidget(central)
        self.window_layout = WindowLayout(self, settings, self.navigation_splitter, self.ppa_splitter, self.ppa_pane)
        self.set_view("sources")
        self.window_layout.restore()
        self.copy_timer = QTimer(self)
        self.copy_timer.timeout.connect(self.monitor_copies)
        self.monitor_interval.currentIndexChanged.connect(self.configure_monitor)
        self.configure_monitor()
        self.build_timer = QTimer(self)
        self.build_timer.timeout.connect(self.monitor_builds)
        self.build_interval.currentIndexChanged.connect(self.configure_build_monitor)
        self.configure_build_monitor()
        self.project_monitor_timer = QTimer(self)
        self.project_monitor_timer.timeout.connect(self.monitor_project_packages)
        self.home_panel.project_monitor.currentIndexChanged.connect(self.configure_project_monitor)
        self.configure_project_monitor()
        self.setup_jobs_account = None
        self.setup_jobs_known = False
        self.setup_jobs_active = False
        self.setup_timer = QTimer(self)
        self.setup_timer.timeout.connect(self.poll_setup_jobs)
        self.home_panel.setup_interval.currentIndexChanged.connect(self.configure_setup_timer)
        self.configure_setup_timer()
        if self.account.text().strip():
            # Initialize the account and queue I/O before the first navigation event.
            self.refresh(startup_home=startup_home)
        if startup_home:
            self.open_start()

    def build_start_page(self):
        layout = QVBoxLayout(self.start_panel)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)
        header = QHBoxLayout()
        heading = QLabel("Launchpad App")
        font = heading.font()
        font.setPointSize(23)
        font.setBold(True)
        heading.setFont(font)
        header.addWidget(heading, 1)
        settings = QPushButton(tr("Einstellungen"))
        settings.clicked.connect(self.open_settings)
        header.addWidget(settings)
        layout.addLayout(header)
        welcome = QLabel(tr("Womit möchtest du arbeiten?"))
        font = welcome.font()
        font.setPointSize(16)
        welcome.setFont(font)
        layout.addWidget(welcome)
        providers = QHBoxLayout()
        for name, description, label, callback, key in (
            ("GitHub", "Repositories des Benutzers oder der Organisation",
             "Repositories öffnen", self.open_start_github, "github"),
            ("Launchpad", "PPAs und Projekte des Launchpad-Kontos",
             "PPAs öffnen", self.open_start_launchpad, "launchpad"),
        ):
            card = QFrame()
            card.setObjectName("overviewCard")
            column = QVBoxLayout(card)
            column.setContentsMargins(18, 18, 18, 18)
            title = QLabel(name)
            font = title.font()
            font.setPointSize(19)
            font.setBold(True)
            title.setFont(font)
            column.addWidget(title)
            owner_label = QLabel()
            owner_label.setTextFormat(Qt.TextFormat.PlainText)
            owner_label.setWordWrap(True)
            owner_label.setObjectName("startOwner_" + key)
            if key == "github":
                self.start_github_owner = owner_label
            else:
                self.start_launchpad_owner = owner_label
            column.addWidget(owner_label)
            detail = QLabel(tr(description))
            detail.setWordWrap(True)
            column.addWidget(detail)
            column.addStretch(1)
            button = QPushButton(tr(label) + " →")
            button.setObjectName("startProvider_" + key)
            button.setMinimumHeight(40)
            button.clicked.connect(callback)
            column.addWidget(button)
            if key == "launchpad":
                projects = QPushButton(tr("Launchpad-Projekte öffnen") + " →")
                projects.setObjectName("startLaunchpadProjects")
                projects.clicked.connect(lambda: self.open_launchpad_section("projects"))
                column.addWidget(projects)
                tools = QPushButton(tr("Weitere Launchpad-Werkzeuge"))
                tools.setObjectName("startLaunchpadTools")
                tools.clicked.connect(self.open_launchpad_tools)
                column.addWidget(tools)
            providers.addWidget(card, 1)
        layout.addLayout(providers)
        project_header = QHBoxLayout()
        title = QLabel(tr("Lokale Projekte"))
        font = title.font()
        font.setPointSize(16)
        font.setBold(True)
        title.setFont(font)
        project_header.addWidget(title, 1)
        create = QPushButton(tr("+ Neues Projekt"))
        create.setObjectName("startNewProject")
        create.clicked.connect(self.create_start_project)
        project_header.addWidget(create)
        layout.addLayout(project_header)
        explanation = QLabel(tr("GitHub- und Launchpad-Ressourcen in gemeinsamen Projekten organisieren."))
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        self.start_projects = QVBoxLayout()
        layout.addLayout(self.start_projects)
        activity = QPushButton(tr("Aufgaben und laufende Builds") + " →")
        activity.setObjectName("startActivity")
        activity.setMinimumHeight(40)
        activity.clicked.connect(self.open_job_center)
        layout.addWidget(activity)
        layout.addStretch(1)

    def render_start_projects(self, *_):
        while self.start_projects.count():
            item = self.start_projects.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for project in self.project_profiles.profiles:
            button = QPushButton(project.name + "  ›")
            button.setObjectName("startProject_" + project.id)
            button.setMinimumHeight(44)
            button.setToolTip(tr("Projektarbeitsbereich öffnen"))
            button.clicked.connect(lambda checked=False, p=project: self.project_profiles.open_project(p))
            self.start_projects.addWidget(button)
        if not self.project_profiles.profiles:
            hint = QLabel(tr("Noch keine Projekte. GitHub und Launchpad können auch direkt geöffnet werden."))
            hint.setWordWrap(True)
            self.start_projects.addWidget(hint)

    def create_start_project(self):
        if not self.active_account:
            self.open_settings()
            return
        self.project_profiles.create_project()

    def update_start_provider_owners(self):
        actor = self.github_connection.owner()
        connected = bool(actor and self.github_connection.state.state == "connected")
        github = actor if connected else self.github_owner.text().strip() or self.active_account
        unset = tr("Konto in Einstellungen auswählen")
        self.start_github_owner.setText(github or unset)
        self.start_launchpad_owner.setText(self.active_account or unset)

    def browse_provider_owner(self, provider, owner, *, projects=False):
        if self.write_in_progress() or not self.active_account or not owner.strip():
            return
        try:
            scope = owner_workspace(github=owner) if provider == "github" else owner_workspace(launchpad=owner)
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        if provider == "github":
            actor = self.github_connection.owner()
            own = bool(actor and self.github_connection.state.state == "connected" and actor.casefold() == scope.github)
            self.request_detail("github_private_repositories" if own else "github_repositories",
                                actor if own else scope.github, 0)
        elif provider == "launchpad":
            self.request_detail("owned_projects" if projects else "team_archives", scope.launchpad, 0)

    @Slot()
    def choose_provider_owner(self):
        if not self.detail_query or self.write_in_progress():
            return
        mode, target = self.detail_query[:2]
        github = mode in ("github_repositories", "github_private_repositories")
        if not github and mode not in ("team_archives", "owned_projects"):
            return
        label = "GitHub-Benutzer oder Organisation" if github else "Launchpad-Benutzer oder Team"
        owner, ok = QInputDialog.getText(self, tr(label), tr(label), text=target or self.active_account or "")
        if ok:
            self.browse_provider_owner("github" if github else "launchpad", owner, projects=mode == "owned_projects")

    @Slot()
    def switch_launchpad_list(self):
        if self.detail_query and self.detail_query[0] in ("team_archives", "owned_projects"):
            mode, owner = self.detail_query[:2]
            self.browse_provider_owner("launchpad", owner or self.active_account, projects=mode == "team_archives")

    def open_start_github(self):
        if self.write_in_progress():
            return
        if not self.active_account:
            self.open_settings()
            return
        actor = self.github_connection.owner()
        connected = bool(actor and self.github_connection.state.state == "connected")
        owner = actor if connected else self.github_owner.text().strip() or self.active_account
        self.request_detail("github_private_repositories" if connected else "github_repositories", owner, 0)

    def build_launchpad_workspace(self):
        layout = QVBoxLayout(self.launchpad_workspace)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        heading = QHBoxLayout()
        back = QPushButton(tr("← Zurück"))
        back.clicked.connect(self.navigate_back)
        heading.addWidget(back)
        title = QLabel("Launchpad")
        font = title.font()
        font.setPointSize(23)
        font.setBold(True)
        title.setFont(font)
        heading.addWidget(title, 1)
        layout.addLayout(heading)
        self.launchpad_workspace_owner = QLabel()
        self.launchpad_workspace_owner.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.launchpad_workspace_owner)
        grid = QGridLayout()
        for index, (key, name, description) in enumerate((
            ("ppas", "PPAs", "Archive öffnen, veröffentlichte Pakete und PPA-Bugs ansehen"),
            ("recipes", "Rezepte", "Build-Rezepte bearbeiten und Rezept-Builds öffnen"),
            ("builds", "Builds", "Build-Status, Verlauf und Logs einer PPA"),
            ("projects", "Projekte und Bugs", "Launchpad-Projekte und ihre Bug-Tracker öffnen"),
            ("packages", "Paketverwaltung", "Quellpakete, Binärpakete und PPA-Konfiguration"),
            ("imports", "Git-Importe", "Launchpad-Repositories und ihre Importe verwalten"),
            ("copies", "Kopieraufträge", "Paketkopien und deren Status verfolgen"),
            ("create", "Neue PPA", "Öffentliches Paketarchiv anlegen"),
        )):
            card = QFrame()
            card.setObjectName("overviewCard")
            column = QVBoxLayout(card)
            label = QLabel(tr(name))
            font = label.font()
            font.setPointSize(15)
            font.setBold(True)
            label.setFont(font)
            column.addWidget(label)
            detail = QLabel(tr(description))
            detail.setWordWrap(True)
            column.addWidget(detail)
            column.addStretch(1)
            button = QPushButton(tr("Öffnen") + " →")
            button.setObjectName("launchpadSection_" + key)
            button.setMinimumHeight(36)
            button.clicked.connect(lambda checked=False, k=key: self.open_launchpad_section(k))
            column.addWidget(button)
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch(1)

    def open_launchpad_section(self, key):
        if self.write_in_progress():
            return
        if not self.active_account:
            self.open_settings()
            return
        if key == "ppas":
            self.request_detail("team_archives", self.active_account, 0)
        elif key == "recipes":
            self.request_detail("recipes", None, 0)
        elif key == "projects":
            self.request_detail("owned_projects", self.active_account, 0)
        elif key == "imports":
            self.request_detail("personal_repositories", None, 0)
        elif key == "copies":
            self.open_orders()
        elif key == "create":
            self.open_ppa_creation()
        elif key in ("packages", "builds"):
            self.remember_navigation()
            self.clear_details()
            self.set_view("sources" if key == "packages" else "dashboard")
            if self.table.currentRow() >= 0:
                self.open_selected_ppa()
            elif not self.load_deferred_archives():
                self.status.setText(tr("Bitte eine PPA auswählen."))

    def open_start_launchpad(self):
        self.open_launchpad_section("ppas")

    def open_launchpad_tools(self):
        if self.write_in_progress():
            return
        if self.view_mode != "launchpad_workspace":
            self.remember_navigation()
        if self.view_mode == "github_workspace":
            self.clear_standalone_github()
        self.home_pending = False
        self.home_check_pending = False
        self.view_mode = "launchpad_workspace"
        self.sync_main_area(self.view_mode)
        previous = self.navigation.blockSignals(True)
        self.navigation.setCurrentRow(-1)
        self.navigation.blockSignals(previous)
        self.launchpad_workspace_owner.setText(self.active_account or tr("Konto in Einstellungen auswählen"))
        self.content_stack.setCurrentWidget(self.launchpad_workspace)
        self.home_panel.sync_workspace_tree()

    @Slot()
    def open_start(self):
        if self.write_in_progress():
            return
        if self.view_mode != "start":
            self.remember_navigation()
        if self.view_mode == "github_workspace":
            self.clear_standalone_github()
        self.home_pending = False
        self.home_check_pending = False
        self.view_mode = "start"
        self.sync_main_area(self.view_mode)
        blocked = self.navigation.blockSignals(True)
        self.navigation.setCurrentRow(-1)
        self.navigation.blockSignals(blocked)
        self.content_stack.setCurrentWidget(self.start_panel)
        self.update_start_provider_owners()
        self.render_start_projects()
        self.home_panel.sync_workspace_tree()

    def open_workspace_project(self, selected):
        if not self.active_account or self.write_in_progress():
            return
        if selected is None:
            if self.view_mode == "home":
                self.home_panel.show_project(None, None)
            return
        if self.view_mode == "home":
            self.show_home_project(selected)
        else:
            self.open_home()

    def remember_navigation(self):
        if self.navigation_restoring or not self.active_account:
            return
        scope = self.home_preview_scope()
        if self.view_mode == "start":
            route = ("start", None, 0)
        elif self.view_mode == "launchpad_workspace":
            route = ("launchpad_workspace", None, 0)
        elif self.view_mode == "github_workspace" and self.github_workspace_repository:
            route = ("github_workspace", self.github_workspace_repository, 0)
        elif self.view_mode == "home":
            route = ("home", None, 0)
        elif self.detail_query and self.detail_query[0] == self.view_mode:
            route = ("resource", self.detail_query, self.detail_offset)
        else:
            return
        entry = (scope, route)
        if not self.navigation_history or self.navigation_history[-1] != entry:
            self.navigation_history.append(entry)
            del self.navigation_history[:-32]

    @Slot()
    def navigate_back(self):
        if self.write_in_progress():
            return
        if self.view_mode == "home" and self.home_panel.navigate_back():
            return
        if self.view_mode == "github_workspace" and self.back_github_source():
            return
        scope = self.home_preview_scope() if self.active_account else None
        while self.navigation_history:
            recorded_scope, (kind, query, offset) = self.navigation_history.pop()
            if recorded_scope != scope:
                continue
            if (kind in ("start", "home", "launchpad_workspace") and self.view_mode == kind) or (
                    kind == "resource" and query[0] == self.view_mode and
                    query == self.detail_query and offset == self.detail_offset):
                continue
            self.navigation_restoring = True
            try:
                if kind == "start":
                    self.open_start()
                elif kind == "home":
                    self.open_home()
                elif kind == "launchpad_workspace":
                    self.open_launchpad_tools()
                elif kind == "github_workspace":
                    self.open_standalone_github(query)
                else:
                    mode, target, source_name, build_state = query
                    self.request_detail(mode, target, offset, source_name, build_state)
            finally:
                self.navigation_restoring = False
            return
        self.status.setText(tr("Keine vorherige Ansicht."))

    @Slot()
    def open_home(self):
        if self.write_in_progress():
            return
        if self.view_mode != "home":
            self.remember_navigation()
        if self.view_mode == "github_workspace":
            self.clear_standalone_github()
        self.home_check_pending = False
        self.view_mode = "home"
        self.sync_main_area(self.view_mode)
        blocked = self.navigation.blockSignals(True)
        self.navigation.setCurrentRow(-1)
        self.navigation.blockSignals(blocked)
        self.content_stack.setCurrentWidget(self.home_panel)
        self.home_identity_changed()
        if not self.active_account:
            self.home_panel.show_project(None, None)
            self.home_panel.project_note.setText(tr("Konten in den Einstellungen verbinden."))
            return
        self.home_pending = True
        if self.job is None and self.pending is None and self.pending_account is None:
            self.load_home_preview()
        else:
            project = self.project_profiles.selected
            if project:
                identity = (self.home_preview_scope(), project.id, project.repositories)
                self.home_panel.show_project(project, identity)
                refs = tuple(r for r in project.repositories if not r.endswith("/*"))
                if refs and not self.home_panel.project_reviews and not self.home_panel.project_check_refs:
                    self.home_panel.begin_project_check(refs)
                    self.home_panel.project_refresh.setText(tr("Prüfung abbrechen"))
                    self.home_panel.set_project_phase(self.project_worker_wait_text())

    def project_worker_wait_text(self):
        mode = self.job.mode if self.job is not None else ""
        label = {
            "archives": "PPA-Bestand wird geladen",
            "resume": "Launchpad-Anmeldung wird überprüft",
            "login": "Launchpad-Anmeldung läuft",
            "logout": "Launchpad-Abmeldung läuft",
            "github_connection_status": "GitHub-Zugang wird überprüft",
            "updates_check": "Update-Suche läuft",
            "updates_download": "Installer wird heruntergeladen",
            "home_project": "Vorherige Projektprüfung wird beendet",
        }.get(mode)
        if label:
            return tr("Paketprüfung wartet: ") + tr(label)
        return tr("Paketprüfung wird gestartet …") if not mode else tr("Paketprüfung wartet: laufende Abfrage") + " (" + mode + ")"

    def home_preview_scope(self):
        context = load_owner_workspace(self.settings, self.active_account)
        actor = self.github_connection.owner()
        github = actor or self.github_owner.text().strip()
        verified = bool(actor and self.github_connection.state.state == "connected")
        return (self.active_account, github, context.launchpad, verified)

    def home_identity_changed(self, *, probe=False):
        self.update_start_provider_owners()
        if getattr(self, "view_mode", "") == "github_workspace" and self.github_workspace_scope is not None:
            if self.github_source_context() is None:
                self.github_source_history.clear()
                self.github_source_observation = None
                self.github_workspace_scope = None
                self.github_workspace_repository = ""
                self.clear_standalone_github()
                label = QLabel(tr("GitHub-Konto geändert. Repository erneut auswählen."))
                label.setWordWrap(True)
                self.github_workspace_layout.addWidget(label)
                button = QPushButton(tr("Zu GitHub-Repositories"))
                button.clicked.connect(self.open_start_github)
                self.github_workspace_layout.addWidget(button)
                self.github_workspace_layout.addStretch(1)
        session = getattr(self, "job_chain_auto", None)
        if session is not None and session != self.job_chain_session_context(session[2]):
            self.stop_job_chain_auto()
        scope = self.home_preview_scope() if self.active_account else None
        if scope != self.home_panel.scope:
            self.home_panel.begin(scope)
            if self.view_mode == "home" and self.active_account:
                identity = self.home_panel.project_identity
                project = self.project_profiles.selected
                if probe and identity and project and identity[1:] == (project.id, project.repositories):
                    previous = identity[0]
                    # A late connection probe can upgrade anonymous evidence,
                    # but must not expose observations from another authenticated actor.
                    if previous and previous[0] == scope[0] and (
                            not previous[3] or (scope[3] and previous[1].casefold() == scope[1].casefold())):
                        self.home_panel.project_identity = (scope, project.id, project.repositories)
                        self.home_panel.sync_editor_context()
                        return
                self.home_pending = True
        self.home_panel.sync_editor_context()

    def load_home_preview(self):
        resume_wait = bool(self.home_pending and self.home_panel.project_check_refs)
        self.home_pending = False
        project = self.project_profiles.selected
        self.show_home_project(project, pick_empty=False, resume_wait=resume_wait)

    def show_home_project(self, project, pick_empty=True, *, resume_wait=False):
        if self.write_in_progress():
            return
        scope = self.home_preview_scope() if self.active_account else None
        identity = (scope, project.id, project.repositories) if project else None
        already_observed = (not resume_wait and identity is not None and identity == self.home_panel.project_identity and
                            bool(self.home_panel.project_reviews or self.home_panel.project_check_refs))
        self.home_panel.show_project(project, identity)
        if already_observed:
            return
        if not project:
            return
        if not project.repositories:
            if pick_empty:
                self.open_project_picker(project)
            return
        if not any(not ref.endswith("/*") for ref in project.repositories):
            self.home_panel.project_note.setText(tr("Einzelne GitHub-Repositories für die automatische Paketprüfung hinzufügen."))
            return
        self.refresh_selected_project(cancel_if_running=False, resume_wait=resume_wait)

    def open_project_picker(self, project, reload=False):
        if not project or self.write_in_progress():
            return
        if self.view_mode != "home":
            self.open_home()
        if self.project_profiles.selected != project:
            self.project_profiles.select(project)
        identity = (self.home_preview_scope(), project.id, project.repositories)
        self.home_panel.show_project(project, identity)
        self.home_pending = False
        owner = self.github_connection.owner()
        connected = bool(owner and self.github_connection.state.state == "connected")
        self.home_panel.begin_project_picker(owner if connected else "")
        if not connected:
            return
        if not reload and self.project_inventory and self.project_inventory[0] == (owner, True):
            self.home_panel.receive_project_choices(self.project_inventory[1], self.project_inventory[2], "")
            return
        self.load_project_repository_choices()

    def add_project_sources(self, project, choices):
        if self.project_profiles.selected != project or self.write_in_progress():
            return
        from .project_profiles import profile
        updated = profile(project.name, (*project.repositories, *choices), project.projects,
                          project.ppas, project.icon, project.id, project.recipes)
        self.project_profiles.store([updated if p.id == updated.id else p
                                     for p in self.project_profiles.profiles], updated)
        self.show_home_project(updated)

    def refresh_selected_project(self, checked=False, *, cancel_if_running=True, resume_wait=False):
        project = self.project_profiles.selected
        if not project or not project.repositories or self.write_in_progress():
            return
        refs = tuple(r for r in project.repositories if not r.endswith("/*"))
        if not refs:
            return
        request = (project.id, refs)
        if self.job is not None and self.job.mode == "home_project" and (self.job.ppa == request or (cancel_if_running and self.job.ppa[0] == project.id)) and not self.job.cancelled.is_set():
            if cancel_if_running:
                self.job.cancelled.set()
            return
        if cancel_if_running and (self.home_pending or (self.pending is not None and
                self.pending[4] == "home_project" and self.pending[2][0] == project.id)):
            self.home_pending = False
            if self.pending is not None and self.pending[4] == "home_project" and self.pending[2][0] == project.id:
                self.pending = None
            self.home_panel.finish_project_check(True)
            self.home_panel.project_refresh.setText(tr("Paketstände prüfen"))
            self.home_panel.project_note.setText(tr("Prüfung abgebrochen. Bereits geprüfte Ergebnisse bleiben sichtbar."))
            return
        self.home_pending = False
        if not resume_wait or self.home_panel.project_check_refs != tuple(r.casefold() for r in refs):
            self.home_panel.begin_project_check(refs)
        self.home_panel.set_project_phase(self.project_worker_wait_text())
        self.home_panel.project_refresh.setText(tr("Prüfung abbrechen"))
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        self.enqueue_detail("home_project", request, build_state=actor)

    def refresh_project_repository(self, github):
        self.refresh_project_sources((github,))

    def refresh_project_sources(self, githubs, *, known=False, monitor=False):
        project = self.project_profiles.selected
        if (self.view_mode != "home" or not self.active_account or not project
                or self.write_in_progress()):
            return
        refs = tuple(r for r in project.repositories if r in githubs and not r.endswith("/*"))
        if not refs:
            return
        request = (project.id, refs)
        if known:
            from .package_overview import project_known_recipe_index
            index = project_known_recipe_index(refs, self.home_panel.project_reviews)
            if index is not None:
                request += (index,)
            elif monitor:
                return
        self.home_pending = False
        self.home_panel.begin_project_check(refs)
        self.home_panel.set_project_phase(self.project_worker_wait_text() + " · " + ", ".join(refs))
        self.home_panel.project_refresh.setText(tr("Prüfung abbrechen"))
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        self.enqueue_detail("home_project", request, source_name="project_monitor" if monitor else "", build_state=actor)

    def open_project_package_batch(self):
        if self.view_mode != "home" or self.write_in_progress():
            return
        if not self.authenticated:
            self.status.setText(tr("Bitte zuerst bei Launchpad anmelden."))
            return
        project = self.project_profiles.selected
        if not project:
            return
        from .package_overview import project_actionable_targets
        targets = project_actionable_targets(project.repositories, self.home_panel.project_reviews)
        if targets:
            self.show_package_batch_dialog(self.active_account, targets, select_all=True)

    def open_project_correction(self, github, recipe_link, action):
        project = self.project_profiles.selected
        if (self.view_mode != "home" or not project or github not in project.repositories
                or not self.active_account or self.write_in_progress()):
            return
        if action == "assistant":
            self.open_project_assistant(github=github, package_setup=True, dashboard=True)
        elif action == "recipe_editor" and recipe_link:
            self.enqueue_detail("recipe_details", recipe_link)
        elif action == "recheck":
            self.refresh_project_repository(github)

    def show_project_package_chain(self, github, target):
        from .package_refresh import package_chain_summary, package_stage_summary
        from .package_overview import archive_policy_name
        from .launchpad import SourcePublication
        if self.view_mode != "home" or self.write_in_progress():
            return
        identity = self.home_panel.project_identity
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Paketstatus"))
        dialog.resize(780, 520)
        layout = QVBoxLayout(dialog)
        name, archive_label, series, version, status = compact_package_status(target)
        title = QLabel(name)
        title.setObjectName("inspectorTitle")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        layout.addWidget(title)
        subtitle = QLabel(github + "  ·  " + archive_label + "  ·  " + series)
        subtitle.setTextFormat(Qt.TextFormat.PlainText)
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        overview = QLabel(status + "\n" + tr("PPA-Quellversion") + ": " + version)
        overview.setObjectName("projectPackageStatusOverview")
        overview.setTextFormat(Qt.TextFormat.PlainText)
        overview.setWordWrap(True)
        layout.addWidget(overview)
        german = resolved_language(self.settings.value("appearance/language", "system", type=str),
                                   QLocale.system().name()) != "en"
        stages = QWidget()
        stages.setObjectName("projectPackageStages")
        grid = QGridLayout(stages)
        grid.setContentsMargins(0, 0, 0, 0)
        lines = package_stage_summary(target, german).splitlines()
        if target.recipe_check == "stale" and lines:
            warning = QLabel(lines.pop(0))
            warning.setWordWrap(True)
            warning.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(warning)
        for i, line in enumerate(lines):
            label, _, value = line.partition(": ")
            card = QFrame()
            card.setObjectName("overviewCard")
            card_layout = QVBoxLayout(card)
            heading = QLabel(label)
            heading.setObjectName("inspectorEyebrow")
            heading.setWordWrap(True)
            heading.setTextFormat(Qt.TextFormat.PlainText)
            card_layout.addWidget(heading)
            observation = QLabel(value)
            observation.setTextFormat(Qt.TextFormat.PlainText)
            observation.setWordWrap(True)
            card_layout.addWidget(observation)
            grid.addWidget(card, i // 2, i % 2)
        layout.addWidget(stages)
        disclosure = QGroupBox(tr("Technische Details"))
        disclosure.setCheckable(True)
        disclosure.setChecked(False)
        detail_layout = QVBoxLayout(disclosure)
        fields = QPlainTextEdit("\n\n".join(label + ": " + value for label, value in package_chain_summary(target))
                                + ("\n\n" + target.evidence if target.evidence else ""))
        fields.setReadOnly(True)
        detail_layout.addWidget(fields)
        fields.hide()
        disclosure.toggled.connect(fields.setVisible)
        layout.addWidget(disclosure)
        layout.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        for label, code in (("Erneut prüfen", 2), ("Rezept bearbeiten", 3), ("Build-Historie", 4)):
            button = buttons.addButton(tr(label), QDialogButtonBox.ButtonRole.ActionRole)
            button.clicked.connect(lambda _, value=code: dialog.done(value))
        archive = archive_policy_name(target.archive)
        publication = buttons.addButton(tr("Binärpublikationen"), QDialogButtonBox.ButtonRole.ActionRole)
        publication.setEnabled(bool(target.source_publication_link and target.source_publication_name
                                    and target.published_version and archive
                                    and archive.split("/", 1)[0].casefold() == self.active_account.casefold()))
        publication.clicked.connect(lambda: dialog.done(5))
        requested_link = target.build_receipt[1] if target.build_receipt and target.build_receipt[0] == "accepted" else ""
        if requested_link.startswith("https://api.launchpad.net/devel/"):
            requested = buttons.addButton(tr("Angeforderter Build"), QDialogButtonBox.ButtonRole.ActionRole)
            requested.clicked.connect(lambda: dialog.done(6))
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        publication_available = publication.isEnabled()
        account = self.active_account
        def handle_answer(answer):
            if (self.view_mode != "home" or self.home_panel.project_identity != identity
                    or self.active_account != account or self.write_in_progress()):
                return
            if answer == 2:
                self.refresh_project_sources((github,), known=True)
            elif answer == 3:
                self.enqueue_detail("recipe_details", target.recipe)
            elif answer == 4:
                self.request_detail("recipe_builds", target.recipe, 0)
            elif answer == 5 and publication_available:
                source = SourcePublication(target.source_publication_name, target.published_version,
                    target.series.rstrip("/").rsplit("/", 1)[-1], "Release", "Published", target.source_publication_link)
                self.request_detail("source_chain_binaries", (archive.split("/", 1)[1], source, 0), 0)
            elif answer == 6 and requested_link:
                attempt = FailedBuild("recipe", requested_link, "", target.requested_build_state)
                context = DashboardBuildContext(identity, github, target.recipe, target.archive, target.series, attempt)
                self.enqueue_detail("build_details", (requested_link, "recipe"), source_name=context)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.home_panel.attach_package_status(dialog)
        dialog.finished.connect(handle_answer)

    def github_source_context(self):
        if self.view_mode == "github_workspace":
            repository = self.github_workspace_repository
            actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
            scope = (self.active_account, actor, ("github_workspace", repository))
            if repository and scope == self.github_workspace_scope:
                return scope, repository, repository
        elif self.view_mode == "home":
            row, _, _ = self.home_panel.package_navigation_context()
            if row is not None:
                return self.debian_editor_context(), self.home_panel.package_row_key(row), row[0]
        return None

    def github_source_matches(self, scope, key, repository):
        return self.github_source_context() == (scope, key, repository) and not self.write_in_progress()

    def clear_standalone_github(self):
        while self.github_workspace_layout.count():
            item = self.github_workspace_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def open_standalone_github(self, repository):
        if self.write_in_progress() or not repository:
            return
        if self.view_mode != "github_workspace":
            self.remember_navigation()
        self.home_pending = False
        self.home_check_pending = False
        self.github_source_history.clear()
        self.github_source_observation = None
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        self.github_workspace_repository = repository
        self.github_workspace_scope = (self.active_account, actor, ("github_workspace", repository))
        self.view_mode = "github_workspace"
        self.sync_main_area(self.view_mode)
        previous = self.navigation.blockSignals(True)
        self.navigation.setCurrentRow(7)
        self.navigation.blockSignals(previous)
        self.content_stack.setCurrentWidget(self.github_workspace)
        self.home_panel.sync_workspace_tree()
        self.clear_standalone_github()
        heading = QLabel(repository)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        self.github_workspace_layout.addWidget(heading)
        self.github_workspace_layout.addWidget(QLabel(tr("Repository wird geladen …")))
        self.github_workspace_layout.addStretch(1)
        self.request_github_source(self.github_workspace_scope, repository, repository, "", "tree", "", 0)

    def open_standalone_target_editor(self, scope, key, repository, *, branch="", observation=None):
        def valid():
            return (self.view_mode == "github_workspace" and self.github_source_matches(scope, key, repository)
                    and (observation is None or self.github_source_observation == (scope, key, observation)))
        if not valid():
            return
        from .project_profiles import repository_policy_projects
        choices = repository_policy_projects(self.settings, self.active_account, repository)
        if not choices:
            if QMessageBox.question(self, tr("Paketierungsziele"),
                    tr("Dieses Repository gehört noch zu keinem lokalen Projekt. Neues lokales Projekt dafür anlegen?")) == QMessageBox.StandardButton.Yes:
                if valid():
                    self.project_profiles.edit_profile(None, seed_repository=repository)
            return
        project = choices[0]
        if len(choices) > 1:
            labels = [str(i + 1) + ". " + p.name for i, p in enumerate(choices)]
            value, ok = QInputDialog.getItem(self, tr("Paketierungsziele"), tr("Lokales Projekt auswählen"), labels, 0, False)
            if not ok:
                return
            project = choices[labels.index(value)]
        if valid():
            self.home_panel.edit_project_policy(project=project, repository=repository,
                seed_branch=branch, context_valid=valid)

    def open_standalone_launchpad_links(self, scope, key, repository):
        if self.view_mode != "github_workspace" or not self.github_source_matches(scope, key, repository):
            return
        actor = scope[1]
        owner = repository.split("/", 1)[0]
        if self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories"):
            mode, target = self.detail_query[:2]
        else:
            mode, target = ("github_private_repositories", actor) if actor else ("github_repositories", owner)
        parent = (mode, target, self.detail_offset)
        source = read_association(self.settings, (self.active_account, target, repository))
        self.request_detail("repository_recipes", ((source, repository), parent), 0)

    @Slot()
    def open_selected_github_workspace(self):
        row = self.selected_detail()
        if (row is None or not row.github_name or not self.detail_query
                or self.detail_query[0] not in ("github_repositories", "github_private_repositories", "team_github")):
            self.status.setText(tr("Bitte ein GitHub-Repository auswählen."))
            return
        self.open_standalone_github(row.github_name)

    def open_github_source(self):
        row, target, _ = self.home_panel.package_navigation_context()
        if self.view_mode != "home" or row is None or self.write_in_progress():
            return
        scope = self.debian_editor_context()
        key = self.home_panel.package_row_key(row)
        head = getattr(target, "github_sha", "") if target is not None else ""
        self.request_github_source(scope, key, row[0], head, "tree", "", 0)

    def request_github_source(self, scope, key, repository, head, kind, path, offset):
        if not self.github_source_matches(scope, key, repository):
            return
        self.enqueue_detail("github_source_page", (repository, head, kind, path, offset, scope[1]),
                            source_name=("github_source_page", scope, key))

    def github_pull_command(self, data, scope, key, action, selected=None):
        if not self.github_source_matches(scope, key, data.repository):
            return
        if not scope[1]:
            self.status.setText(tr("Bitte zuerst GitHub verbinden."))
            return
        creating = action in ("create", "create_upstream")
        if action == "create_upstream" and (data.kind != "upstreams" or selected not in data.rows):
            return
        if action == "inline":
            from .git_discovery import pull_diff_lines
            if data.kind != "pull_files" or selected not in data.rows:
                return
            anchors = pull_diff_lines(selected[2])
            if not anchors:
                self.status.setText(tr("Keine kommentierbare Diff-Zeile verfügbar."))
                return
        dialog = QDialog(self)
        labels = {"create": "Pull Request erstellen", "create_upstream": "Pull Request zum Upstream erstellen",
                  "inline": "Inline-Kommentar verfassen", "comment": "Kommentar verfassen",
                  "review": "Review abgeben", "merge": "Pull Request mergen"}
        dialog.setWindowTitle(tr(labels[action]))
        dialog.resize(640, 380)
        layout = QVBoxLayout(dialog)
        target = QLabel(data.repository + (" → " + selected[1] if action == "create_upstream"
                        else " · #" + data.path.split("@")[0] if not creating else ""))
        target.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(target)
        fields = {}
        def field(name, initial=""):
            layout.addWidget(QLabel(tr(name)))
            entry = QLineEdit(initial)
            layout.addWidget(entry)
            fields[name] = entry
        if creating:
            if action == "create":
                field("Quellrepository (owner/name)", data.repository)
            field("Quellbranch")
            field("Zielbranch", selected[2] if action == "create_upstream" else "")
            field("Titel")
            draft = QCheckBox(tr("Als Entwurf erstellen"))
            layout.addWidget(draft)
        if action == "inline":
            filename = QLabel(selected[0])
            filename.setTextFormat(Qt.TextFormat.PlainText)
            filename.setWordWrap(True)
            layout.addWidget(filename)
            anchor = QComboBox()
            for side, line, content in anchors:
                anchor.addItem(f"{side} {line}: {content}", (side, line, content))
            layout.addWidget(anchor)
        if creating or action in ("comment", "review", "inline"):
            layout.addWidget(QLabel(tr("Beschreibung" if creating else "Kommentar")))
            editor = QPlainTextEdit()
            layout.addWidget(editor, 1)
        if action in ("review", "merge"):
            choice = QComboBox()
            options = (("Approve", "APPROVE"), ("Comment", "COMMENT"), ("Request changes", "REQUEST_CHANGES")) if action == "review" else (
                ("Merge commit", "merge"), ("Squash", "squash"), ("Rebase", "rebase"))
            for label, value in options:
                choice.addItem(tr(label), value)
            layout.addWidget(choice)
        if not creating:
            detail = QLabel(data.path)
            detail.setTextFormat(Qt.TextFormat.PlainText)
            detail.setWordWrap(True)
            layout.addWidget(detail)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        submit = buttons.addButton(tr(labels[action]), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if creating:
            def update():
                submit.setEnabled(all(entry.text().strip() for entry in fields.values()))
            for entry in fields.values():
                entry.textChanged.connect(update)
            update()
        elif action in ("comment", "inline"):
            def update():
                submit.setEnabled(bool(editor.toPlainText().strip()))
            editor.textChanged.connect(update)
            update()
        elif action == "review":
            def update():
                submit.setEnabled(choice.currentData() == "APPROVE" or bool(editor.toPlainText().strip()))
            editor.textChanged.connect(update)
            choice.currentIndexChanged.connect(update)
            update()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        if not self.github_source_matches(scope, key, data.repository):
            return
        if creating:
            values = (*[entry.text().strip() for entry in fields.values()], editor.toPlainText(), draft.isChecked())
            if action == "create_upstream":
                values = (selected[0], selected[1], *values)
        elif action == "inline":
            values = (selected[0], data.offset, *anchor.currentData(), editor.toPlainText())
        elif action == "comment":
            values = (editor.toPlainText(),)
        elif action == "review":
            values = (choice.currentData(), editor.toPlainText())
        else:
            values = (choice.currentData(),)
        self.enqueue_detail("github_pull_write", (data.repository, data.head, data.path, scope[1], action, values),
                            source_name=("github_source_page", scope, key))

    def github_issue_command(self, data, scope, key, action):
        def same_context():
            return self.github_source_matches(scope, key, data.repository)

        if not same_context():
            return
        if not scope[1]:
            self.status.setText(tr("Bitte zuerst GitHub verbinden."))
            return
        creating = action == "create"
        if creating and data.kind != "issues":
            return
        if not creating and (data.kind != "issue_detail" or len(data.rows) != 1):
            return
        observed = data.rows[0] if not creating else None
        labels = {"create": "Issue erstellen", "edit": "Issue bearbeiten",
                  "comment": "Kommentar verfassen", "close": "Issue schließen",
                  "reopen": "Issue wieder öffnen"}
        if action not in labels:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr(labels[action]))
        dialog.resize(640, 380)
        layout = QVBoxLayout(dialog)
        target = QLabel(data.repository + (" · #" + data.path + " · " + observed[1] if observed else ""))
        target.setTextFormat(Qt.TextFormat.PlainText)
        target.setWordWrap(True)
        layout.addWidget(target)
        if action in ("create", "edit"):
            layout.addWidget(QLabel(tr("Titel")))
            title = QLineEdit(observed[1] if observed else "")
            layout.addWidget(title)
        if action in ("create", "edit", "comment"):
            layout.addWidget(QLabel(tr("Kommentar" if action == "comment" else "Beschreibung")))
            body = QPlainTextEdit()
            if action == "edit":
                body.setPlainText(observed[10])
            layout.addWidget(body, 1)
        if action in ("close", "reopen"):
            layout.addWidget(QLabel(tr("Aktueller Status") + ": " + observed[2]))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        submit = buttons.addButton(tr(labels[action]), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if action in ("create", "edit"):
            def update():
                submit.setEnabled(bool(title.text().strip()))
            title.textChanged.connect(update)
            update()
        elif action == "comment":
            def update():
                submit.setEnabled(bool(body.toPlainText().strip()))
            body.textChanged.connect(update)
            update()
        if dialog.exec() != QDialog.DialogCode.Accepted or not same_context():
            return
        if action == "create":
            values = (title.text().strip(), body.toPlainText())
        elif action == "edit":
            values = (observed[1], observed[10], title.text().strip(), body.toPlainText())
        elif action == "comment":
            values = (body.toPlainText(),)
        else:
            values = (observed[2], "closed" if action == "close" else "open")
            action = "state"
        self.enqueue_detail("github_issue_write",
                            (data.repository, data.head, data.path, scope[1], action, values),
                            source_name=("github_source_page", scope, key))

    def github_catalog_command(self, data, scope, key, previous=()):
        def same_context():
            return self.github_source_matches(scope, key, data.repository)
        if not same_context() or (previous and previous not in data.rows):
            return
        if not scope[1]:
            self.status.setText(tr("Bitte zuerst GitHub verbinden."))
            return
        label = data.kind == "repo_labels"
        dialog = QDialog(self)
        heading = ("Label bearbeiten" if previous else "Label erstellen") if label else (
            "Meilenstein bearbeiten" if previous else "Meilenstein erstellen")
        dialog.setWindowTitle(tr(heading))
        dialog.resize(560, 340)
        layout = QVBoxLayout(dialog)
        target = QLabel(data.repository + (" · " + previous[0] if previous else ""))
        target.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(target)
        layout.addWidget(QLabel(tr("Name" if label else "Titel")))
        name = QLineEdit(previous[0] if previous else "")
        layout.addWidget(name)
        layout.addWidget(QLabel(tr("Beschreibung")))
        description = QPlainTextEdit()
        description.setPlainText(previous[1] if previous else "")
        layout.addWidget(description, 1)
        if label:
            layout.addWidget(QLabel(tr("Farbe (HEX, sechs Stellen)")))
            color = QLineEdit(previous[2] if previous else "ededed")
            layout.addWidget(color)
        else:
            layout.addWidget(QLabel(tr("Status")))
            state = QComboBox()
            state.addItem(tr("Offen"), "open")
            state.addItem(tr("Geschlossen"), "closed")
            if previous:
                state.setCurrentIndex(state.findData(previous[2]))
            layout.addWidget(state)
            layout.addWidget(QLabel(tr("Fällig am (JJJJ-MM-TT, vorhandenen Wert unverändert lassen oder neues Datum eingeben)")))
            due = QLineEdit(previous[3] if previous else "")
            layout.addWidget(due)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        submit = buttons.addButton(tr(heading), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        name.textChanged.connect(lambda value: submit.setEnabled(bool(value.strip())))
        submit.setEnabled(bool(name.text().strip()))
        if dialog.exec() != QDialog.DialogCode.Accepted or not same_context():
            return
        fields = {"name": name.text().strip(), "description": description.toPlainText()}
        if label:
            fields["color"] = color.text()
        else:
            fields.update(state=state.currentData(), due=due.text())
        self.enqueue_detail("github_issue_write", (data.repository, data.head, "", scope[1], "catalog",
                            (data.kind, data.offset, previous, fields)), source_name=("github_source_page", scope, key))

    def back_github_source(self):
        current = self.github_source_observation
        if current is None or not self.github_source_matches(current[0], current[1], current[2].repository):
            return False
        if self.view_mode == "home" and self.home_panel.project_tabs.currentWidget() is not self.home_panel.github_source:
            return False
        scope, key = current[:2]
        while self.github_source_history:
            previous = self.github_source_history.pop()
            if previous[:2] != (scope, key):
                continue
            self.github_source_restoring = True
            try:
                self.show_github_source(previous[2], scope, key)
            finally:
                self.github_source_restoring = False
            return True
        return False

    def show_github_source(self, data, scope, key):
        previous = self.github_source_observation
        context = (scope, key)
        if previous is None or previous[:2] != context:
            self.github_source_history.clear()
        elif not self.github_source_restoring:
            old = previous[2]
            if (old.repository, old.head, old.kind, old.path, old.offset) != (
                    data.repository, data.head, data.kind, data.path, data.offset):
                self.github_source_history.append(previous)
                del self.github_source_history[:-16]
        self.github_source_observation = (scope, key, data)
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        layout = QVBoxLayout(dialog)
        from .git_discovery import ISSUE_METADATA_VIEWS, ISSUE_CATALOG_VIEWS
        issue_view = data.kind in ("issues", "issue_detail", "issue_comments", *ISSUE_METADATA_VIEWS, *ISSUE_CATALOG_VIEWS)
        title = QLabel(data.repository + (" · Issues" if issue_view else "\n" + data.head)
                       + ("\n" + data.path if data.path else ""))
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(title)
        nav = QGridLayout()
        layout.addLayout(nav)

        def request(kind, path="", offset=0, head=data.head):
            self.request_github_source(scope, key, data.repository, head, kind, path, offset)

        def add_nav(control):
            position = nav.count()
            nav.addWidget(control, position // 4, position % 4)

        def button(label, callback, enabled=True):
            control = QPushButton(tr(label))
            control.setEnabled(enabled)
            control.clicked.connect(lambda _: callback())
            add_nav(control)

        def menu_button(label, name, entries):
            control = QPushButton(tr(label))
            control.setObjectName(name)
            menu = QMenu(control)
            for entry, callback in entries:
                action = menu.addAction(tr(entry))
                action.triggered.connect(lambda _checked=False, callback=callback: callback())
            control.setMenu(menu)
            add_nav(control)

        standalone = self.view_mode == "github_workspace"
        if standalone and data.kind == "tree" and not data.path:
            guided = QWidget(dialog)
            guided_layout = QVBoxLayout(guided)
            guided_layout.setContentsMargins(0, 0, 0, 0)
            heading = QLabel(tr("Was möchtest du als Nächstes tun?"))
            heading.setObjectName("guidedRepositoryHeading")
            guided_layout.addWidget(heading)
            choices = (
                ("existing", "Vorhandenes Paket aktualisieren", "Zugeordnete Launchpad-Rezepte und Paketstatus prüfen",
                 lambda: self.open_standalone_launchpad_links(scope, key, data.repository)),
                ("setup", "Paketierung übernehmen oder neues Paket erstellen", "Ziel-PPA wählen und vorhandene Paketierung suchen",
                 lambda: self.open_dashboard_package_setup(data.repository)),
                ("upstream", "Mit Upstream vergleichen / Pull Request erstellen", "Fork-Herkunft prüfen und Änderungen upstream anbieten", lambda: request("upstreams")),
                ("fork_pulls", "Pull Requests des Forks", "Eingehende und ausgehende PRs sowie Upstream-Reaktionen prüfen", lambda: request("fork_pulls")),
                ("targets", "Paketierungsziele verwalten", "Repository, Branch, Rezept und PPA zuordnen",
                 lambda: self.open_standalone_target_editor(scope, key, data.repository)),
            )
            for action, label, description, callback in choices:
                card = QPushButton(tr(label) + "\n" + tr(description) + "  ›", guided)
                card.setObjectName("guidedRepository_" + action)
                card.setMinimumHeight(54)
                card.setEnabled(bool(self.active_account) or action in ("upstream", "fork_pulls"))
                card.clicked.connect(lambda _, callback=callback: callback() if self.github_source_matches(scope, key, data.repository) else None)
                guided_layout.addWidget(card)
            layout.insertWidget(1, guided)
        button("← Zurück", self.navigate_back)
        button("Repository-Wurzel", lambda: request("tree"))
        can_go_up = bool(data.path) and data.kind in ("tree", "blob")
        if not standalone or can_go_up:
            button("Übergeordnet", lambda: request("tree", data.path.rpartition("/")[0]), can_go_up)
        button("Branches", lambda: request("branches"))
        if not standalone:
            button("Tags", lambda: request("tags"))
            button("Upstream", lambda: request("upstreams"))
        button("Pull Requests", lambda: request("pulls"))
        button("Fork-PRs", lambda: request("fork_pulls"))
        button("Issues", lambda: request("issues"))
        if standalone:
            button("Actions", lambda: self.request_detail("github_private_workflows" if scope[1] else "github_workflows",
                                                            (scope[1] or None, data.repository), 0))
        button("Commit-Historie", lambda: request("history"))
        check_entries = (
            ("Checks", lambda: request("checks", head=data.path if data.kind == "commit" else data.head)),
            ("Standardbranch neu laden", lambda: request("tree", head="")),
        )
        if standalone:
            menu_button("Weitere GitHub-Funktionen …", "repositoryMoreFunctions", (
                ("Tags", lambda: request("tags")),
                ("Upstream", lambda: request("upstreams")),
                *check_entries,
            ))
            menu_button("Launchpad …", "repositoryLaunchpadMenu", (
                ("Launchpad-Zuordnungen", lambda: self.open_standalone_launchpad_links(scope, key, data.repository)),
                ("Paketierungsziele", lambda: self.open_standalone_target_editor(scope, key, data.repository)),
            ))
        else:
            for label, callback in check_entries:
                button(label, callback)
        if data.kind.startswith("pull_"):
            button("PR-Übersicht", lambda: request("pull_detail", data.path.split("@")[0]))
            button("Dateien", lambda: request("pull_files", data.path))
            button("Reviews", lambda: request("pull_reviews", data.path))
            button("Kommentare", lambda: request("pull_comments", data.path))
            button("Inline-Kommentare", lambda: request("pull_inline", data.path))
        if data.kind in ("pulls", "issues"):
            for label, state in (("Offen", "open"), ("Geschlossen", "closed"), ("Alle", "all")):
                button(label, lambda state=state: request(data.kind, state), data.path != state)
        if data.kind in ("issues", *ISSUE_CATALOG_VIEWS):
            button("Repository-Labels", lambda: request("repo_labels"), data.kind != "repo_labels")
            button("Repository-Meilensteine", lambda: request("repo_milestones"), data.kind != "repo_milestones")
        if data.kind in ISSUE_CATALOG_VIEWS:
            button("Aktualisieren", lambda: request(data.kind, "", data.offset))
        if data.kind in ("issue_detail", "issue_comments", *ISSUE_METADATA_VIEWS):
            button("Issue-Details", lambda: request("issue_detail", data.path), data.kind != "issue_detail")
            button("Kommentare", lambda: request("issue_comments", data.path), data.kind != "issue_comments")
            button("Aktualisieren", lambda: request(data.kind, data.path, data.offset))
        if data.kind in ("history", "commit", "branches", "tags", "pulls", "pull_files",
                         "pull_reviews", "pull_comments", "pull_inline", "checks", "annotations", "issues", "issue_comments", *ISSUE_METADATA_VIEWS, *ISSUE_CATALOG_VIEWS):
            step = 50 if data.kind == "commit" else PAGE_SIZE
            button("Vorherige Seite", lambda: request(data.kind, data.path, max(0, data.offset-step)), data.offset > 0)
            button("Nächste Seite", lambda: request(data.kind, data.path, data.offset+step), data.has_next)
        if not standalone:
            close = QPushButton(tr("Schließen"))
            close.clicked.connect(dialog.reject)
            add_nav(close)

        if data.kind in ("issues", "issue_detail"):
            actions = QHBoxLayout()
            layout.addLayout(actions)
            commands = (("Issue erstellen", "create"),) if data.kind == "issues" else (
                ("Issue bearbeiten", "edit"), ("Kommentar verfassen", "comment"))
            if data.kind == "issue_detail" and data.rows:
                if data.rows[0][2] == "open":
                    commands += (("Issue schließen", "close"),)
                elif data.rows[0][2] == "closed":
                    commands += (("Issue wieder öffnen", "reopen"),)
            for label, action in commands:
                control = QPushButton(tr(label))
                control.clicked.connect(lambda _, action=action: self.github_issue_command(data, scope, key, action))
                actions.addWidget(control)
            if data.kind == "issue_detail":
                for label, kind in (("Labels", "issue_labels"), ("Zuweisungen", "issue_assignees"),
                                    ("Meilensteine", "issue_milestones")):
                    control = QPushButton(tr(label))
                    control.clicked.connect(lambda _, kind=kind: request(kind, data.path))
                    actions.addWidget(control)
            actions.addStretch(1)

        if data.kind == "pulls" or data.kind.startswith("pull_"):
            actions = QHBoxLayout()
            layout.addLayout(actions)
            commands = (("Pull Request erstellen", "create"),) if data.kind == "pulls" else (
                ("Kommentar verfassen", "comment"), ("Review abgeben", "review"), ("Pull Request mergen", "merge"))
            for label, action in commands:
                control = QPushButton(tr(label))
                control.clicked.connect(lambda _, action=action: self.github_pull_command(data, scope, key, action))
                actions.addWidget(control)
            actions.addStretch(1)

        if data.kind == "upstream_created":
            destination, number = data.rows[0]
            button("Pull Request auf GitHub öffnen",
                   lambda: QDesktopServices.openUrl(QUrl("https://github.com/" + destination + "/pull/" + number)))
        if data.kind == "issue_detail":
            row = data.rows[0]
            editor = QPlainTextEdit()
            editor.setReadOnly(True)
            fields = ("Nummer", "Titel", "Status", "Autor", "Labels", "Zuweisungen", "Meilenstein",
                      "Geändert", "Kommentare", "Statusgrund")
            editor.setPlainText("\n".join(tr(label) + ": " + value for label, value in zip(fields, row))
                                + "\n\n" + data.text)
            layout.addWidget(editor, 1)
        elif data.kind in ("blob", "pull_detail", "upstream_created"):
            editor = QPlainTextEdit()
            editor.setReadOnly(True)
            editor.setPlainText(data.text)
            layout.addWidget(editor, 1)
        else:
            table = QTableWidget()
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            headers = (("Name", "Typ", "Modus", "Größe") if data.kind == "tree"
                       else ("Commit", "Datum", "Autor", "Nachricht") if data.kind == "history"
                       else ("Name", "Commit", "Letzter Commit (UTC)") if data.kind == "branches"
                       else ("Name", "Commit") if data.kind == "tags"
                       else ("Beziehung", "Repository", "Branch") if data.kind == "upstreams"
                       else ("PR", "Titel", "Status", "Autor", "Geändert", "Draft") if data.kind == "pulls"
                       else ("Zielrepository", "PR", "Richtung", "Status", "Review", "Titel", "Geändert") if data.kind == "fork_pulls"
                       else ("Autor", "Status / Datei", "Datum") if data.kind in ("pull_reviews", "pull_comments", "pull_inline")
                       else ("ID", "Check", "Status", "Ergebnis", "Annotationen", "Beendet") if data.kind == "checks"
                       else ("Stufe", "Datei", "Von Zeile", "Bis Zeile", "Titel") if data.kind == "annotations"
                       else ("Nr.", "Titel", "Status", "Autor", "Labels", "Zuweisungen", "Meilenstein", "Geändert", "Kommentare", "Statusgrund") if data.kind == "issues"
                       else ("Name", "Beschreibung", "Farbe") if data.kind == "repo_labels"
                       else ("Titel", "Beschreibung", "Status", "Fällig am") if data.kind == "repo_milestones"
                       else ("Name", "Zugeordnet", "Information") if data.kind in ISSUE_METADATA_VIEWS
                       else ("Autor", "Erstellt", "Geändert") if data.kind == "issue_comments"
                       else ("Datei", "Status"))
            table.setColumnCount(len(headers))
            table.setHorizontalHeaderLabels([tr(label) for label in headers])
            table.setRowCount(len(data.rows))
            table.horizontalHeader().setStretchLastSection(True)
            for i, row in enumerate(data.rows):
                for col, value in enumerate(row[:len(headers)]):
                    table.setItem(i, col, QTableWidgetItem("" if value is None else str(value)))
            layout.addWidget(table, 1)
            if data.kind == "tree":
                def activate(index, _column):
                    name, kind, mode, size, _sha = data.rows[index]
                    path = (data.path + "/" if data.path else "") + name
                    if kind == "tree":
                        request("tree", path)
                    elif kind == "blob" and mode in ("100644", "100755"):
                        request("blob", path)
                    else:
                        self.status.setText(tr("Keine reguläre Datei oder Verzeichnis."))
                table.cellDoubleClicked.connect(activate)
            elif data.kind in ("checks", "annotations"):
                detail = QPlainTextEdit()
                detail.setReadOnly(True)
                layout.addWidget(detail, 1)
                def show_check(index, *_):
                    if index < 0:
                        detail.clear()
                        return
                    row = data.rows[index]
                    if data.kind == "checks":
                        detail.setPlainText("\n\n".join(part for part in row[6:9] if part))
                    else:
                        columns = ("Spalten: " + row[7] + "–" + row[8] + "\n\n") if row[7] else ""
                        detail.setPlainText(columns + "\n\n".join(part for part in row[4:7] if part))
                table.currentCellChanged.connect(show_check)
                if data.kind == "checks":
                    def annotations():
                        index = table.currentRow()
                        if index >= 0:
                            request("annotations", data.rows[index][0])
                    table.cellDoubleClicked.connect(lambda *_: annotations())
                    annotation_button = QPushButton(tr("Annotationen anzeigen"))
                    annotation_button.setEnabled(bool(data.rows))
                    annotation_button.clicked.connect(annotations)
                    layout.addWidget(annotation_button)
                if data.rows:
                    table.setCurrentCell(0, 0)
                else:
                    detail.setPlainText(tr("Keine Einträge in der API-Antwort."))
            elif data.kind in ISSUE_CATALOG_VIEWS:
                actions = QHBoxLayout()
                layout.addLayout(actions)
                create = QPushButton(tr("Label erstellen" if data.kind == "repo_labels" else "Meilenstein erstellen"))
                edit = QPushButton(tr("Bearbeiten"))
                create.clicked.connect(lambda: self.github_catalog_command(data, scope, key))
                edit.clicked.connect(lambda: self.github_catalog_command(data, scope, key, data.rows[table.currentRow()])
                                     if table.currentRow() >= 0 else None)
                table.currentCellChanged.connect(lambda index, *_: edit.setEnabled(index >= 0))
                table.cellDoubleClicked.connect(lambda index, _: self.github_catalog_command(data, scope, key, data.rows[index]))
                actions.addWidget(create)
                actions.addWidget(edit)
                actions.addStretch(1)
                edit.setEnabled(bool(data.rows))
                if data.rows:
                    table.setCurrentCell(0, 0)
            elif data.kind in ISSUE_METADATA_VIEWS:
                apply_metadata = QPushButton()
                def selection_changed(index, *_):
                    selected = data.rows[index] if index >= 0 else None
                    if not selected:
                        apply_metadata.setText(tr("Eintrag auswählen"))
                        apply_metadata.setEnabled(False)
                        return
                    milestone = data.kind == "issue_milestones"
                    apply_metadata.setText(tr("Meilenstein übernehmen" if milestone else
                                              "Entfernen" if selected[1] == "yes" else "Hinzufügen"))
                    apply_metadata.setEnabled(not milestone or selected[1] != "yes")
                def apply_selection():
                    index = table.currentRow()
                    if index < 0 or not self.github_source_matches(scope, key, data.repository):
                        return
                    if not scope[1]:
                        self.status.setText(tr("Bitte zuerst GitHub verbinden."))
                        return
                    selected = data.rows[index]
                    self.enqueue_detail("github_issue_write", (data.repository, data.head, data.path, scope[1],
                                        "metadata", (data.kind, data.offset, selected)),
                                        source_name=("github_source_page", scope, key))
                table.currentCellChanged.connect(selection_changed)
                apply_metadata.clicked.connect(apply_selection)
                layout.addWidget(apply_metadata)
                if data.rows:
                    table.setCurrentCell(0, 0)
                else:
                    selection_changed(-1)
            elif data.kind == "issues":
                table.cellDoubleClicked.connect(lambda index, _: request("issue_detail", data.rows[index][0]))
                open_issue = QPushButton(tr("Issue öffnen"))
                open_issue.setEnabled(bool(data.rows))
                open_issue.clicked.connect(lambda: request("issue_detail", data.rows[table.currentRow()][0])
                                           if table.currentRow() >= 0 else None)
                layout.addWidget(open_issue)
                if data.rows:
                    table.setCurrentCell(0, 0)
                else:
                    layout.addWidget(QLabel(tr("Keine Issues auf dieser API-Seite; Pull Requests sind ausgefiltert.")))
            elif data.kind == "issue_comments":
                detail = QPlainTextEdit()
                detail.setReadOnly(True)
                layout.addWidget(detail, 1)
                table.currentCellChanged.connect(lambda index, *_: detail.setPlainText(data.rows[index][3])
                                                 if index >= 0 else detail.clear())
                if data.rows:
                    table.setCurrentCell(0, 0)
            elif data.kind == "fork_pulls":
                summary = QLabel(data.text)
                summary.setTextFormat(Qt.TextFormat.PlainText)
                layout.addWidget(summary)
                def open_watched_pr(index, *_):
                    target, number = data.rows[index][:2]
                    QDesktopServices.openUrl(QUrl("https://github.com/" + target + "/pull/" + number))
                table.cellDoubleClicked.connect(open_watched_pr)
                action = QPushButton(tr("Pull Request öffnen"))
                action.setEnabled(bool(data.rows))
                action.clicked.connect(lambda: open_watched_pr(table.currentRow()) if table.currentRow() >= 0 else None)
                layout.addWidget(action)
                if data.rows:
                    table.setCurrentCell(0, 0)
            elif data.kind == "pulls":
                table.cellDoubleClicked.connect(lambda index, _: request("pull_detail", data.rows[index][0]))
            elif data.kind in ("pull_files", "pull_reviews", "pull_comments", "pull_inline"):
                detail = QPlainTextEdit()
                detail.setReadOnly(True)
                layout.addWidget(detail, 1)
                def show_pr_row(index, *_):
                    if index < 0:
                        return
                    row = data.rows[index]
                    if data.kind == "pull_files":
                        detail.setPlainText(row[2] or tr("Kein Textdiff verfügbar."))
                    else:
                        detail.setPlainText(("Commit: " + row[4] + "\n\n" if row[4] else "") + row[3])
                table.currentCellChanged.connect(show_pr_row)
                if data.kind == "pull_files":
                    from .git_discovery import pull_diff_lines
                    inline = QPushButton(tr("Inline-Kommentar verfassen"))
                    def update_inline(index, *_):
                        inline.setEnabled(index >= 0 and bool(pull_diff_lines(data.rows[index][2])))
                    table.currentCellChanged.connect(update_inline)
                    inline.clicked.connect(lambda: self.github_pull_command(data, scope, key, "inline",
                                            data.rows[table.currentRow()]) if table.currentRow() >= 0 else None)
                    update_inline(table.currentRow())
                    layout.addWidget(inline)
                if data.rows:
                    table.setCurrentCell(0, 0)
            elif data.kind == "upstreams":
                summary = QLabel(tr("Direkter Upstream (parent) und ursprüngliches Repository (source).")
                                 if data.rows else tr("Keine Upstream-Beziehung durch GitHub bestätigt."))
                summary.setWordWrap(True)
                layout.addWidget(summary)
                table.cellDoubleClicked.connect(lambda index, _: request("upstream_compare", data.rows[index][0]))
                compare = QPushButton(tr("Upstream mit aktuellem Commit vergleichen"))
                compare.setEnabled(bool(data.rows))
                compare.clicked.connect(lambda: request("upstream_compare", data.rows[table.currentRow()][0])
                                        if table.currentRow() >= 0 else None)
                layout.addWidget(compare)
                outgoing = QPushButton(tr("Pull Request zum Upstream erstellen"))
                outgoing.setEnabled(False)
                table.currentCellChanged.connect(lambda index, *_: outgoing.setEnabled(index >= 0))
                outgoing.clicked.connect(lambda: self.github_pull_command(data, scope, key, "create_upstream",
                                          data.rows[table.currentRow()]) if table.currentRow() >= 0 else None)
                layout.addWidget(outgoing)
                if data.rows:
                    table.setCurrentCell(0, 0)
            elif data.kind in ("branches", "tags"):
                displayed_rows = list(data.rows)
                if data.kind == "branches":
                    from .git_discovery import sort_branch_rows
                    sort = QComboBox()
                    sort.setObjectName("sourceBranchSort")
                    for label, order in (("Neueste Commits zuerst", "newest"), ("Älteste Commits zuerst", "oldest"), ("Name A–Z", "name")):
                        sort.addItem(tr(label), order)
                    layout.insertWidget(layout.indexOf(table), sort)
                    note = QLabel("\n".join(tr(line) for line in data.text.splitlines()))
                    note.setWordWrap(True)
                    layout.insertWidget(layout.indexOf(table), note)
                    def reorder(*_):
                        selected = displayed_rows[table.currentRow()][:2] if table.currentRow() >= 0 else None
                        displayed_rows[:] = sort_branch_rows(data.rows, sort.currentData())
                        table.clearSelection()
                        table.setCurrentCell(-1, -1)
                        for i, row in enumerate(displayed_rows):
                            for j, value in enumerate(row):
                                table.setItem(i, j, QTableWidgetItem(str(value)))
                            if row[:2] == selected:
                                table.setCurrentCell(i, 0)
                    sort.currentIndexChanged.connect(reorder)
                table.cellDoubleClicked.connect(lambda index, _: request("tree", head=displayed_rows[index][1]))
                compare = QPushButton(tr("Mit aktuellem Commit vergleichen"))
                compare.clicked.connect(lambda: request("compare", displayed_rows[table.currentRow()][1])
                                        if table.currentRow() >= 0 else None)
                layout.addWidget(compare)
                if standalone and data.kind == "branches":
                    targets = QPushButton(tr("Paketierungsziele für Branch"))
                    targets.setObjectName("branchPackagingTargets")
                    def update_targets(*_):
                        targets.setEnabled(0 <= table.currentRow() < len(displayed_rows))
                    def open_targets():
                        index = table.currentRow()
                        if 0 <= index < len(displayed_rows):
                            self.open_standalone_target_editor(scope, key, data.repository,
                                branch=displayed_rows[index][0], observation=data)
                    table.currentCellChanged.connect(update_targets)
                    targets.clicked.connect(open_targets)
                    update_targets()
                    layout.addWidget(targets)
            elif data.kind == "history":
                table.cellDoubleClicked.connect(lambda index, _: request("commit", data.rows[index][0]))
                snapshot = QPushButton(tr("Ausgewählten Commit durchsuchen"))
                snapshot.clicked.connect(lambda: request("tree", head=data.rows[table.currentRow()][0])
                                         if table.currentRow() >= 0 else None)
                layout.addWidget(snapshot)
                compare = QPushButton(tr("Mit aktuellem Commit vergleichen"))
                compare.clicked.connect(lambda: request("compare", data.rows[table.currentRow()][0])
                                        if table.currentRow() >= 0 else None)
                layout.addWidget(compare)
            else:
                if data.kind in ("compare", "upstream_compare"):
                    summary = QLabel(data.text)
                    summary.setTextFormat(Qt.TextFormat.PlainText)
                    summary.setWordWrap(True)
                    layout.addWidget(summary)
                detail = QPlainTextEdit()
                detail.setReadOnly(True)
                detail.setPlainText(data.text)
                table.currentCellChanged.connect(lambda index, *_: detail.setPlainText(
                    data.rows[index][2] or tr("Kein Textdiff verfügbar.")) if index >= 0 else None)
                layout.addWidget(detail, 1)
                if data.kind != "upstream_compare":
                    button("Diesen Commit durchsuchen", lambda: request("tree", head=data.path))
        if self.view_mode == "github_workspace":
            self.clear_standalone_github()
            dialog.setWindowFlags(Qt.WindowType.Widget)
            self.github_workspace_layout.addWidget(dialog)
            dialog.show()
        else:
            self.home_panel.attach_github_source(dialog, scope, key)

    @staticmethod
    def deb_publication_identity(target):
        if target is None:
            return ()
        return (getattr(target, "source_publication_link", ""),
                getattr(target, "source_publication_name", ""),
                getattr(target, "published_version", ""), target.archive, target.series)

    def open_deb_inspection(self, *, local=False):
        if self.view_mode != "home" or self.write_in_progress():
            return
        row, target, section = self.home_panel.package_navigation_context()
        if row is None or section is None:
            return
        key = self.home_panel.package_row_key(row)
        scope = self.debian_editor_context()
        identity = self.deb_publication_identity(target)
        if not local and identity and all(identity):
            remote, local_file = tr("Veröffentlichtes PPA-Paket"), tr("Lokale DEB-Datei")
            choice, accepted = QInputDialog.getItem(self, tr("DEB-Inspektion"),
                tr("Paketquelle auswählen"), [remote, local_file], 0, False)
            current, current_target, _ = self.home_panel.package_navigation_context()
            if (not accepted or self.view_mode != "home" or self.debian_editor_context() != scope
                    or self.home_panel.package_row_key(current) != key
                    or self.deb_publication_identity(current_target) != identity):
                return
            if choice == remote:
                self.enqueue_detail("deb_publications", target,
                    source_name=("deb_publications", scope, key, identity))
                self.status.setText(tr("Veröffentlichte Binärpakete werden gelesen …"))
                return
        path, _ = QFileDialog.getOpenFileName(self, tr("Lokale DEB-Datei öffnen"), "", "Debian package (*.deb)")
        current, _, _ = self.home_panel.package_navigation_context()
        if (not path or self.view_mode != "home" or self.debian_editor_context() != scope
                or self.home_panel.package_row_key(current) != key):
            return
        self.enqueue_detail("deb_inspection", path, source_name=("deb_inspection", scope, key))
        self.status.setText(tr("Lokale DEB-Datei wird gelesen …"))

    def show_deb_inspection(self, data, scope, key):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("DEB-Inspektion"))
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        layout = QVBoxLayout(dialog)
        title = QLabel(data.filename + " · " + str(data.size) + " Bytes")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        title.setObjectName("packageCardHeading")
        layout.addWidget(title)
        provenance = getattr(data, "provenance", "")
        notice = QLabel(tr("Veröffentlichte Binärdatei – Größe und SHA256 bestätigt. Keine Installation oder Skriptausführung.")
                        if provenance else tr("Lokale Datei – Herkunft aus Launchpad/PPA nicht bestätigt. Keine Installation oder Skriptausführung."))
        notice.setWordWrap(True)
        notice.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(notice)
        if not data.complete:
            partial = QLabel(tr("Dateiliste begrenzt; weitere Archiveinträge wurden nicht gelesen."))
            partial.setWordWrap(True)
            layout.addWidget(partial)
        tabs = QTabWidget()
        def add_text(name, text):
            edit = QPlainTextEdit()
            edit.setReadOnly(True)
            edit.setPlainText(text)
            tabs.addTab(edit, tr(name))
        def listing(entries):
            return "\n".join(f"{m.mode:04o}  {m.kind:9s}  {m.size:>10}  {m.name}"
                             + (" -> " + m.link if m.link else "") for m in entries)
        add_text("Control-Metadaten", data.control)
        add_text("Paketdateien", listing(data.data_members))
        add_text("Steuerdateien / Skripte", listing(data.control_members))
        if provenance:
            add_text("Publikationsnachweis", provenance)
        layout.addWidget(tabs, 1)
        actions = QHBoxLayout()
        reopen = QPushButton(tr("Andere DEB-Datei öffnen"))
        reopen.clicked.connect(lambda: self.open_deb_inspection(local=True))
        choose = QPushButton(tr("PPA-Paket auswählen"))
        row, target, _ = self.home_panel.package_navigation_context()
        identity = self.deb_publication_identity(target)
        choose.setEnabled(bool(identity and all(identity)))
        choose.clicked.connect(lambda: self.open_deb_inspection())
        actions.addWidget(choose)
        actions.addWidget(reopen)
        actions.addStretch(1)
        close = QPushButton(tr("Schließen"))
        close.clicked.connect(dialog.reject)
        actions.addWidget(close)
        layout.addLayout(actions)
        self.home_panel.attach_deb_inspection(dialog, scope, key)

    def debian_editor_context(self):
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        return (self.active_account, actor, self.home_panel.project_identity)

    def open_debian_editor(self, target, *, section="patches"):
        from .packaging_draft import editor_target_supported
        if self.view_mode != "home" or self.write_in_progress() or not editor_target_supported(target):
            return
        previous = getattr(self, "debian_editor", None)
        context = self.debian_editor_context()
        if previous is not None:
            if previous.context == context and previous.snapshot.target.identity == target.identity:
                self.home_panel.project_tabs.setCurrentWidget(previous)
                previous.set_workspace_section(section)
                return
            if not previous.close():
                return
        self.debian_editor = None
        self.debian_editor_section = (context, target.identity, section)
        self.status.setText(tr("Debian-Dateien werden geladen …"))
        self.enqueue_detail("debian_editor_read", target, source_name=context, build_state=context[1])

    def review_debian_editor(self, editor):
        if (editor is not getattr(self, "debian_editor", None) or editor.context != self.debian_editor_context()
                or editor.pending or self.write_in_progress() or not editor.changes()):
            return
        editor.reviewed = None
        editor.invalidate_review_preview()
        editor.busy(True, tr("Dateiänderungen werden gegen den GitHub-Quellstand geprüft …"))
        self.enqueue_detail("debian_editor_review", (editor.snapshot, editor.changes()),
                            source_name=(editor.context, id(editor), editor.revision), build_state=editor.context[1])

    def commit_debian_editor(self, editor):
        if (editor is not getattr(self, "debian_editor", None) or editor.context != self.debian_editor_context()
                or editor.pending or not editor.reviewed or self.write_in_progress()):
            return
        actor = editor.context[1]
        if not actor:
            editor.notice.setText(tr("GitHub verbinden, um die Änderungen zu committen."))
            return
        reviewed = editor.reviewed
        automatic = bool(self.authenticated and editor.automatic.isChecked())
        if not self.confirm_packaging_repair(editor, reviewed, automatic):
            return
        if (editor.context != self.debian_editor_context() or editor.reviewed != reviewed
                or editor.pending or self.write_in_progress()):
            return
        from dataclasses import replace
        editor.busy(True, tr("Geprüfte Änderungen werden committet …"))
        self.enqueue_detail("github_packaging_repair", (actor, replace(reviewed, auto_followup=automatic)),
                            source_name=("debian_editor", id(editor), editor.revision))

    def open_project_package_target(self, github, target, state, recipe_link=""):
        if self.write_in_progress() or not self.active_account:
            return
        if target is None:
            if recipe_link:
                self.open_home_recipe(self.active_account, recipe_link)
            else:
                self.open_home_repository(github)
        elif state == "details" and target.state != "failed" and target.binary_build_state != "failed":
            self.show_project_package_chain(github, target)
        elif state in ("failed", "details"):
            failures = target.failed_builds
            if not failures:
                # Binary failures belong to the exact source publication, not
                # the earlier successful recipe attempt.
                from .package_overview import archive_policy_name
                from .launchpad import SourcePublication
                archive = archive_policy_name(target.archive)
                if (target.binary_build_state == "failed" and target.source_publication_link
                        and target.source_publication_name and target.published_version and archive
                        and archive.split("/", 1)[0].casefold() == self.active_account.casefold()):
                    source = SourcePublication(target.source_publication_name, target.published_version,
                        target.series.rstrip("/").rsplit("/", 1)[-1], "Release", "Published", target.source_publication_link)
                    self.request_detail("source_chain_builds", (archive.split("/", 1)[1], source, 0), 0)
                else:
                    self.request_detail("recipe_builds", target.recipe, 0)
                return
            selected = failures[0]
            if len(failures) > 1:
                labels = [f"{i + 1}. {'Binär-Build' if b.kind == 'binary' else 'Rezept-Build'}"
                          + (f" · {b.architecture}" if b.architecture else "") + f" · {b.state}"
                          for i, b in enumerate(failures)]
                label, ok = QInputDialog.getItem(self, tr("Buildfehler"), target.target, labels, 0, False)
                if not ok:
                    return
                selected = failures[labels.index(label)]
            context = DashboardBuildContext(self.home_panel.project_identity, github, target.recipe,
                                            target.archive, target.series, selected)
            if selected.log_url.startswith("https://"):
                self.enqueue_detail("log", selected.log_url, source_name=context,
                                    build_state=(selected.link, selected.kind, target.recipe))
            else:
                self.repair_build(selected.link, selected.kind, selected.log_url, target.recipe, context)
        elif state == "available" and self.authenticated:
            if QMessageBox.question(self, tr("Paket aktualisieren"), target.target + "\nGitHub-Branch: " + target.branch,
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                    QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                self.enqueue_detail("package_refresh_write", (self.active_account, target))
        else:
            self.open_home_recipe(self.active_account, target.recipe)

    def open_project_observed_build(self, github, target, action):
        if self.view_mode != "home" or self.write_in_progress() or not self.active_account:
            return
        from .build_management import FailedBuild
        failure = next((build for build in target.failed_builds if build.log_url), None) if action == "log" else None
        if failure is None:
            failure = (target.failed_builds[0] if target.failed_builds else None)
        if failure is None and target.observed_recipe_build:
            failure = FailedBuild("recipe", target.observed_recipe_build, "", target.observed_recipe_state)
        if failure is None:
            observed = next(((arch, state, link) for arch, state, link in target.binary_builds if link), None)
            if observed:
                arch, state, link = observed
                failure = FailedBuild("binary", link, "", state, arch)
        if failure is None:
            return
        context = DashboardBuildContext(self.home_panel.project_identity, github, target.recipe,
                                        target.archive, target.series, failure)
        if action == "log" and failure.log_url.startswith("https://"):
            self.enqueue_detail("log", failure.log_url, source_name=context,
                                build_state=(failure.link, failure.kind, target.recipe))
        else:
            self.open_dashboard_build_action(context, "details")

    def current_dashboard_build_context(self):
        context = getattr(self.job, "source_name", None)
        if (isinstance(context, DashboardBuildContext) and self.view_mode == "home"
                and context.identity == self.home_panel.project_identity):
            return context
        return None

    def open_dashboard_build_action(self, context, action):
        if (self.view_mode != "home" or context.identity != self.home_panel.project_identity
                or self.write_in_progress()):
            self.status.setText(tr("Projektkontext hat sich geändert oder Auftrag läuft."))
            return
        if action == "details":
            self.enqueue_detail("build_details", (context.build.link, context.build.kind), source_name=context)
        elif action == "recipe":
            self.enqueue_detail("recipe_details", context.recipe)
        elif action == "github":
            self.open_home_repository(context.github)
        elif action == "ppa":
            from .package_overview import archive_policy_name
            name = archive_policy_name(context.archive)
            if name:
                self.open_profile_resource("ppa", name)

    @Slot()
    def load_full_home_inventory(self):
        if self.view_mode != "home" or not self.active_account or self.write_in_progress():
            return
        scope = self.home_preview_scope()
        self.home_panel.begin(scope)
        self.enqueue_detail("home_preview", scope[1:], source_name="full_inventory")

    @Slot()
    def open_home_recipes(self):
        if self.write_in_progress():
            return
        if self.active_account:
            context = load_owner_workspace(self.settings, self.active_account)
            save_owner_workspace(self.settings, self.active_account, replace(context, team=False))
            self.show_owner_context()
            self.request_detail("team_recipes", self.active_account, 0)
        else:
            self.open_settings()

    def open_home_recipe(self, owner, key):
        if self.write_in_progress() or not self.active_account:
            return
        if owner == self.active_account:
            context = load_owner_workspace(self.settings, self.active_account)
            save_owner_workspace(self.settings, self.active_account, replace(context, team=False))
            self.show_owner_context()
        self.request_detail("team_package_status", (owner, key), 0)

    def open_home_team(self, owner):
        if self.write_in_progress() or not self.active_account:
            return
        context = load_owner_workspace(self.settings, self.active_account)
        value = replace(context, team=True) if context.launchpad == owner else owner_workspace(owner, "", owner, True)
        save_owner_workspace(self.settings, self.active_account, value)
        self.show_owner_context()
        self.request_detail("team_recipes", owner, 0)

    def open_home_repository(self, key):
        if self.write_in_progress() or not self.active_account:
            return
        owner = key.split("/", 1)[0]
        context = load_owner_workspace(self.settings, self.active_account)
        save_owner_workspace(self.settings, self.active_account, replace(context, team=False))
        self.show_owner_context()
        mode = "github_private_repositories" if self.github_connection.state.state == "connected" and self.github_connection.owner() == owner else "github_repositories"
        self.request_detail(mode, owner, 0, "exact:" + key)
        if self.detail_query and self.detail_query[1] == owner:
            self.home_check_pending = True

    @Slot()
    def update_home_packages(self):
        if self.write_in_progress() or not self.active_account:
            return
        self.open_home_recipes()
        if self.detail_query and self.detail_query[:2] == ("team_recipes", self.active_account):
            self.package_filter.setCurrentIndex(self.package_filter.findData("available"))

    @Slot()
    def check_home_packages(self):
        if self.write_in_progress() or not self.active_account:
            return
        if self.job is not None and self.job.mode == "home_preview":
            self.job.cancelled.set()
            self.home_panel.note.setText(tr("Paketprüfung wird abgebrochen …"))
            return
        scope = self.home_preview_scope()
        self.enqueue_detail("home_preview", scope[1:], source_name="check")

    def show_owner_context(self):
        context = load_owner_workspace(self.settings, self.active_account)
        self.owner_context.setText(tr("Arbeitsbereich: ") + (context.name if context.team else tr("Meine Projekte")))

    @Slot()
    def configure_owner_context(self):
        if not self.active_account or self.write_in_progress():
            return
        context = load_owner_workspace(self.settings, self.active_account)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Arbeitsbereich wählen"))
        layout = QVBoxLayout(dialog)
        choice = QComboBox()
        choice.addItem(tr("Meine Projekte"), False)
        choice.addItem(tr("Team / Mitgliedschaft"), True)
        choice.setCurrentIndex(int(context.team))
        layout.addWidget(choice)
        name = QLineEdit(context.name)
        github = QLineEdit(context.github)
        launchpad = QLineEdit(context.launchpad)
        for label, field in (("Arbeitsbereichsname", name), ("GitHub-Organisation", github), ("Launchpad-Team", launchpad)):
            layout.addWidget(QLabel(tr(label)))
            layout.addWidget(field)
        error = QLabel()
        layout.addWidget(error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        def accept():
            try:
                value = owner_workspace(name.text(), github.text(), launchpad.text(), choice.currentData())
            except ValueError as exc:
                error.setText(str(exc))
                return
            save_owner_workspace(self.settings, self.active_account, value)
            dialog.accept()
        buttons.accepted.connect(accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.show_owner_context()
            self.generation += 1
            self.pending = None
            if self.job is not None and not self.account_job_active():
                self.job.cancelled.set()
            self.clear_details()
            self.set_view("dashboard")
            self.detail_title.setText(tr("Arbeitsbereich gewählt"))
            self.open_build_tasks()

    @Slot()
    def open_personal_package_tasks(self):
        if self.write_in_progress():
            return
        if self.active_account:
            context = load_owner_workspace(self.settings, self.active_account)
            save_owner_workspace(self.settings, self.active_account, replace(context, team=False))
            self.show_owner_context()
        self.open_package_tasks()

    @Slot()
    def open_team_package_tasks(self):
        if self.write_in_progress():
            return
        if not self.active_account:
            self.open_settings()
            return
        context = load_owner_workspace(self.settings, self.active_account)
        if not context.launchpad:
            self.configure_owner_context()
            return
        save_owner_workspace(self.settings, self.active_account, replace(context, team=True))
        self.show_owner_context()
        self.open_package_tasks()

    @Slot()
    def open_public_repositories(self):
        actor = self.github_connection.owner()
        if actor:
            self.request_detail("github_repositories", actor, 0)

    @Slot()
    def open_exact_repository(self):
        if self.write_in_progress() or not self.detail_query:
            return
        mode, owner = self.detail_query[:2]
        if mode not in ("github_repositories", "github_private_repositories"):
            return
        name, ok = QInputDialog.getText(self, tr("Repository direkt öffnen"),
                                       tr("Exakter Repository-Name (auch außerhalb dieser Seite)"),
                                       text=self.git_search.text().strip())
        if ok and name.strip():
            self.request_detail(mode, owner, 0, "exact:" + name.strip())

    @Slot()
    def open_shared_repositories(self):
        actor = self.github_connection.owner()
        if actor and self.github_connection.state.state == "connected":
            self.request_detail("github_private_repositories", actor, 0, "shared")

    def open_filtered_package_tasks(self, category):
        if self.write_in_progress():
            return
        self.open_package_tasks()
        if self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories", "team_recipes"):
            self.package_filter.setCurrentIndex(self.package_filter.findData(category))

    @Slot()
    def open_package_tasks(self):
        if self.write_in_progress():
            return
        if not self.active_account:
            self.open_settings()
            self.status.setText(tr("Bitte zuerst ein Launchpad-Konto laden."))
            return
        context = load_owner_workspace(self.settings, self.active_account)
        if context.team:
            if context.launchpad:
                self.request_detail("team_recipes", context.launchpad, 0)
            else:
                self.status.setText(tr("Launchpad-Team im Arbeitsbereich eintragen."))
            return
        actor = self.github_connection.owner()
        if self.github_connection.state.state == "connected" and actor:
            self.request_detail("github_private_repositories", actor, 0)
        else:
            owner = self.github_owner.text().strip() or self.active_account
            self.request_detail("github_repositories", owner, 0)

    @Slot()
    def open_build_tasks(self):
        if self.write_in_progress():
            return
        if not self.active_account:
            self.open_settings()
            return
        context = load_owner_workspace(self.settings, self.active_account)
        if context.team:
            if context.launchpad:
                self.request_detail("team_archives", context.launchpad, 0)
            else:
                self.status.setText(tr("Launchpad-Team im Arbeitsbereich eintragen."))
            return
        self.set_view("dashboard")
        if self.table.currentRow() >= 0:
            self.open_dashboard()
        elif not self.load_deferred_archives():
            self.clear_details()
            self.status.setText(tr("Bitte eine PPA auswählen."))

    @Slot()
    def open_settings(self):
        self.settings_dialog.show()
        self.settings_dialog.raise_()
        self.settings_dialog.activateWindow()

    def open_ai_settings(self):
        self.settings_tabs.setCurrentIndex(self.ai_settings_index)
        self.open_settings()

    @Slot()
    def refresh(self, *, startup_home=False):
        if self.write_in_progress():
            return
        account = self.account.text().strip().removeprefix("~").lower()
        if not account:
            self.status.setText(tr("Bitte einen Launchpad-Benutzernamen eingeben."))
            return
        self.account.setText(account)
        self.settings.setValue("account", account)
        if self.job is not None and self.job.mode == "archives" and account == self.active_account and self.pending is None:
            return  # Coalesce duplicate refreshes, keep the UI responsive.
        self.generation += 1
        if account != self.active_account:
            if self.github_log_dialog is not None:
                self.github_log_dialog.close()
            self.table.setRowCount(0)
            self.fit_ppa_list()
            self.count.setText(tr("Noch keine Daten für dieses Konto geladen"))
        if account != self.active_account:
            self.pending_account = None
            self.data_stamp = None
            self.authenticated = False
            self.auth_label.setText(tr("Launchpad: Anmeldung wird geprüft …"))
            self.auth_mark.set_state("pending")
        if account != self.active_account:
            self.navigation_history.clear()
            self.github_source_history.clear()
            self.github_source_observation = None
            self.stop_job_chain_auto()
            self.setup_jobs_account = None
            self.setup_jobs_known = False
            self.setup_jobs_active = False
            self.home_panel.set_setup_jobs(())
            self.project_profiles.set_account(account)
        self.active_account = account
        self.home_identity_changed()
        self.refresh_job_center()
        self.show_owner_context()
        self.clear_details()
        self.set_view("sources")
        self.cache_warning = None
        project = self.project_profiles.selected
        defer = bool(startup_home)
        self.deferred_archives = account if defer else None
        mode = "resume" if defer else "archives"
        self.status.setText(tr("Launchpad-Anmeldung wird überprüft …" if defer else "Aktualisiere öffentliche PPA-Daten …"))
        self.pending = (self.generation, account, None, 0, mode, "", "")
        if self.job is not None:
            if not self.account_job_active(("login", "logout")):
                self.job.cancelled.set()
        else:
            self.start_pending()

    @Slot()
    def change_theme(self):
        value = theme_preference(self.theme_choice.currentData())
        self.settings.setValue("appearance/theme", value)
        dark = apply_theme(value)
        self.home_panel.apply_appearance(dark)
        self.apply_rail_theme()

    def apply_rail_theme(self):
        palette = QApplication.instance().palette()
        self.navigation.setPalette(palette)
        self.home_button.setIcon(navigation_icon("M3 11L12 3L21 11 M5 10V21H10V15H14V21H19V10", palette))
        self.navigation_rail.setStyleSheet(
            "QWidget#primaryRail { background: palette(alternate-base); border: 1px solid palette(midlight); border-radius: 8px; }"
            "QWidget#primaryRail QLabel#railHeading { font-weight: bold; color: palette(window-text); padding: 6px 5px 2px; }"
            "QWidget#primaryRail QListWidget, QWidget#primaryRail QTreeWidget { background: palette(alternate-base); color: palette(text); border: 0; outline: 0; }"
            "QWidget#primaryRail QListWidget::item, QWidget#primaryRail QTreeWidget::item { padding: 5px 4px; border-radius: 5px; }"
            "QWidget#primaryRail QListWidget::item:selected, QWidget#primaryRail QTreeWidget::item:selected { background: palette(highlight); color: palette(highlighted-text); }"
            "QWidget#primaryRail QListWidget::item:hover:!selected { background: palette(base); }"
            "QWidget#primaryRail QPushButton { text-align: left; padding: 7px 8px; border-radius: 5px; }"
            "QPushButton#packageHomeNavigation { background: palette(base); font-weight: bold; border: 1px solid palette(midlight); }"
            "QPushButton#packageHomeNavigation:checked { background: palette(highlight); color: palette(highlighted-text); }")
        decorate_navigation(self.navigation)

    @Slot()
    def system_theme_changed(self):
        if self.theme_choice.currentData() == "system":
            self.home_panel.apply_appearance(refresh_theme_palette("system"))
            self.apply_rail_theme()

    def clear_details(self):
        self.desktop.tracker.reset()
        self.dashboard_panel.clear()
        self.dashboard_filters["all"].setChecked(True)
        self.dashboard_filter_count.clear()
        self.repo_inline_reviews.clear()
        self.repo_cached_statuses.clear()
        self.package_page_headers = ()
        self.package_page_rows = ()
        self.repo_mapping_candidate = None
        self.repo_mapping_save.setEnabled(False)
        self.detail_ppa = None
        self.detail_query = None
        self.detail_rows = ()
        self.source_rows = ()
        self.copy_rows = ()
        self.detail_offset = 0
        self.detail_has_next = False
        self.result_table.clear()
        self.github_list_message.clear()
        self.github_list_message.hide()
        self.description.clear()
        self.description.hide()
        self._package_status_summary = ""
        self.package_status_details.hide()
        self.set_package_state(tr("PPA auswählen, um veröffentlichte Pakete zu laden."))
        self.detail_title.setText(tr("Veröffentlichte Quellpakete"))
        if self.navigation.currentRow() == 0:
            self.sources.hide()
        self.update_page_buttons()

    def update_page_buttons(self):
        busy = self.job is not None or self.pending is not None or self.pending_account is not None
        paged = self.detail_query is not None and (self.detail_offset > 0 or self.detail_has_next)
        batch = self.job is not None and self.job.mode in ("repository_compare_batch", "team_compare_batch")
        if hasattr(self, "compare_page_button"):
            visible = bool(self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories", "team_recipes"))
            visible = visible and getattr(self, "view_mode", "") == self.detail_query[0]
            self.package_action_bar.setVisible(visible)
            self.compare_page_button.setVisible(visible)
            self.compare_page_button.setText(tr("Vergleich abbrechen") if batch else tr("Paketstände dieser Seite prüfen"))
            self.compare_page_button.setEnabled(visible and (batch or (not busy and bool(self.detail_rows))))
            self.update_packages_button.setVisible(visible)
            self.update_packages_button.setEnabled(visible and not busy and bool(self.authenticated) and
                any(review.actionable for review in self.repo_inline_reviews.values()))
        if hasattr(self, "dashboard_refresh"):
            self.dashboard_refresh.setEnabled(not busy and bool(self.detail_query))
            self.dashboard_scope.setEnabled(not busy and bool(self.detail_query))
        self.update_ppa_workspace_navigation()
        self.previous_button.setVisible(paged)
        self.next_button.setVisible(paged)
        self.previous_button.setEnabled(not busy and paged and self.detail_offset > 0)
        self.next_button.setEnabled(not busy and paged and self.detail_has_next)
        if self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories", "team_recipes"):
            for i in range(self.sources.rowCount()):
                button = self.sources.cellWidget(i, 1)
                if isinstance(button, QPushButton) and button.objectName() == "inlinePackageRefresh":
                    ready = (batch and self.pending is None and i < len(self.detail_rows)
                             and self.package_row_key(self.detail_rows[i]) in getattr(self.job, "completed_names", ()))
                    button.setEnabled(not busy or ready)

    def fit_ppa_list(self):
        # Limit the list to its content, with scrolling for larger accounts.
        # Preserve the table as the single selection owner for all operations.
        rows = min(5, max(1, self.table.rowCount()))
        table_height = (self.table.horizontalHeader().sizeHint().height()
                        + rows * self.table.verticalHeader().defaultSectionSize()
                        + 2 * self.table.frameWidth() + 4)
        self.table.setMaximumHeight(table_height)
        compact = getattr(self, "view_mode", "") in ("dashboard", "dashboard_multi", "builds", "binaries")
        self.ppa_pane.setMaximumHeight(self.ppa_menu.sizeHint().height() + 18 + (0 if compact else table_height))
        self.sync_dashboard_ppa()

    def sync_dashboard_ppa(self):
        previous = self.dashboard_ppa.blockSignals(True)
        self.dashboard_ppa.clear()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is not None:
                self.dashboard_ppa.addItem(item.text(), row)
        self.dashboard_ppa.setCurrentIndex(self.dashboard_ppa.findData(self.table.currentRow()))
        self.dashboard_ppa.blockSignals(previous)
        self.dashboard_ppa.setEnabled(bool(self.dashboard_ppa.count()))

    @Slot(int)
    def select_dashboard_ppa(self, index):
        if self.write_in_progress():
            self.sync_dashboard_ppa()
            return
        row = self.dashboard_ppa.itemData(index)
        if row is not None and 0 <= row < self.table.rowCount():
            self.table.selectRow(row)
            self.open_selected_ppa()

    @Slot()
    def filter_dashboard_rows(self):
        if not self.detail_query or self.detail_query[0] not in ("dashboard", "dashboard_multi", "profile_ppa"):
            return
        from .ui_state import dashboard_build_matches
        category = next((key for key, button in self.dashboard_filters.items() if button.isChecked()), "all")
        visible = 0
        for index, row in enumerate(self.detail_rows):
            match = dashboard_build_matches(row, category)
            self.sources.setRowHidden(index, not match)
            visible += int(match)
        current = self.sources.currentRow()
        if current >= 0 and self.sources.isRowHidden(current):
            self.result_table.clear_selection()
        metrics = self.dashboard_panel.metrics
        current = metrics is not None and metrics.current
        self.dashboard_filter_count.setText(f"{visible}/{len(self.detail_rows)} · " +
                                            tr("aktuelle Ansicht" if current else "diese Seite"))
        self.dashboard_filter_count.setToolTip(tr("Filter gilt für den geladenen aktuellen Buildstand." if current else
                                                  "Filter gilt nur für die geladene Ergebnisseite, nicht für die Gesamtzähler."))

    @Slot(int)
    def change_dashboard_scope(self, index):
        if not self.detail_query or self.detail_query[0] not in ("dashboard", "dashboard_multi", "profile_ppa"):
            return
        mode, target, _, state = self.detail_query
        scope = self.dashboard_scope.itemData(index)
        # Clear the optional history-only server state filter when returning
        # to current builds; the local status buttons cover the whole group.
        self.request_detail(mode, target, 0, "history" if scope == "history" else "",
                            state if scope == "history" else "")

    def set_package_state(self, message):
        self.package_empty.setText(message)
        if getattr(self, "view_mode", "") == "sources":
            self.package_empty.setVisible(bool(message))
            self.sources.setVisible(not message)

    def populate_github_repository_menu(self):
        from .ui_action_menu import fill_menu
        fill_menu(self.github_repository_menu.menu(), tuple(button for button in
                  (self.exact_repo_button, self.public_repo_button, self.shared_repositories_button)
                  if not button.isHidden()))

    def set_github_list_message(self, message):
        self.github_list_message.setText(message)
        if self.view_mode in ("github_repositories", "github_private_repositories"):
            self.github_list_message.setVisible(bool(message))
            self.sources.setVisible(not message)

    @Slot(int, int)
    def ppa_clicked(self, row, column):
        # Programmatic cache/live selection changes do not emit cellClicked.
        if self.write_in_progress():
            return
        item = self.table.item(row, 0)
        if item is None:
            return
        if (self.detail_query and self.detail_query[0] == "sources"
                and self.detail_query[1] == item.text()
                and (self.source_rows or (self.job is not None and self.job.mode == "sources"
                     and not self.job.cancelled.is_set()))):
            return
        self.open_selected_ppa()

    def open_selected_ppa(self):
        mode = self.navigation.currentRow()
        if mode == 0:
            self.open_dashboard()
        elif mode == 3:
            self.open_builds()
        elif mode == 4:
            self.open_binaries()
        else:
            self.open_packages()

    @Slot()
    def open_ppa_settings(self):
        self.open_ppa_configuration("ppa_details")

    def open_ppa_configuration(self, mode):
        if self.write_in_progress():
            return
        item = self.table.item(self.table.currentRow(), 0)
        if self.active_account is None or item is None:
            self.status.setText(tr("Bitte eine PPA auswählen."))
            return
        self.enqueue_detail(mode, item.text())

    @Slot()
    def open_ppa_creation(self):
        if self.write_in_progress():
            return
        if not self.authenticated:
            self.status.setText("Zum Erstellen bitte zuerst anmelden.")
            return
        from .ppa_dialogs import create_ppa_dialog
        request = create_ppa_dialog(self, self.active_account)
        if request is not None:
            if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", request[0]) or not request[1]:
                self.status.setText("Gültigen PPA-Namen und Anzeigenamen eingeben.")
                return
            self.enqueue_detail("ppa_create", request)

    @Slot()
    def open_packages(self):
        row = self.table.currentRow()
        item = self.table.item(row, 0)
        if item is None or self.active_account is None:
            self.status.setText(tr("Bitte eine PPA auswählen."))
            return
        self.request_sources(item.text(), 0)

    def sync_main_area(self, mode):
        github = mode.startswith("github_") or mode == "team_github"
        launchpad = not github and mode not in ("start", "home")
        self.github_area_button.setChecked(github)
        self.launchpad_area_button.setChecked(launchpad)
        self.home_button.setChecked(mode in ("start", "home"))

    def set_view(self, mode):
        if getattr(self, "view_mode", "") == "github_workspace":
            self.clear_standalone_github()
        self.home_button.setChecked(False)
        self.home_pending = False
        self.home_check_pending = False
        self.content_stack.setCurrentIndex(0)
        self.view_mode = mode
        self.sync_main_area(mode)
        self.home_panel.sync_workspace_tree()
        self.package_status_details.hide()
        index = {"dashboard": 0, "dashboard_multi": 0, "profile_ppa": 0, "team_archives": 0, "team_github": 7, "team_repositories": 6, "team_recipes": 2, "team_package_status": 2, "sources": 1, "recipes": 2, "recipe_builds": 2, "project_overview": 2, "builds": 3, "binaries": 4, "copies": 5, "git_repositories": 6, "owned_projects": 6, "personal_repositories": 6, "github_repositories": 7, "github_branches": 7, "github_private_repositories": 7, "github_private_branches": 7}.get(mode, 1)
        action_kind = mode.replace("github_private_", "github_").removeprefix("github_")
        actions = mode.startswith("github_") and action_kind in ("workflows", "runs", "jobs", "artifacts", "comparison")
        linked = mode in ("repository_recipes", "repository_recipe_project", "repository_refresh")
        if actions:
            index = 7
        elif linked:
            # A linked recipe keeps its originating provider selected.
            index = 7 if self.navigation.currentRow() == 7 else 6
        previous = self.navigation.blockSignals(True)
        self.navigation.setCurrentRow(index)
        self.navigation.blockSignals(previous)
        label, hint = NAV_HELP[index]
        provider_list = mode in ("github_repositories", "github_private_repositories", "team_archives", "owned_projects")
        self.provider_owner_button.setVisible(provider_list)
        self.provider_list_switch.setVisible(mode in ("team_archives", "owned_projects"))
        self.provider_refresh_button.setVisible(mode in ("team_archives", "ppa_repository_links"))
        self.ppa_links_button.setVisible(mode == "team_archives" or mode in PPA_WORKSPACE_VIEWS)
        self.ppa_workspace_nav.hide()
        self.ppa_link_recipe_button.setVisible(mode == "ppa_repository_links")
        self.ppa_link_status_button.setVisible(mode == "ppa_repository_links")
        self.ppa_link_github_button.setVisible(mode == "ppa_repository_links")
        if provider_list:
            current_owner = self.detail_query[1] if self.detail_query and self.detail_query[0] == mode else ""
            self.provider_owner_button.setText(tr("Eigentümer: ") + str(current_owner or self.active_account or ""))
        if mode in ("team_archives", "owned_projects"):
            self.provider_list_switch.setText(tr("Projekte" if mode == "team_archives" else "PPAs"))
        self.page_heading.setText(tr("GitHub-Quellen und Ziele") if mode == "ppa_repository_links" else
                                  tr("PPA") if mode in PPA_WORKSPACE_VIEWS else tr(label))
        set_help(self.page_heading, hint)
        new_label = {"sources": "+ PPA", "recipes": "+ Rezept", "owned_projects": "+ Git-Import",
                     "personal_repositories": "+ Git-Import", "git_repositories": "+ Git-Import",
                     "github_repositories": "+ Repository", "github_private_repositories": "+ Repository"}.get(mode)
        self.resource_new.setVisible(new_label is not None)
        if new_label:
            self.resource_new.setText(tr(new_label))
        self.project_assistant_button.setVisible(new_label is not None or mode in ("dashboard", "dashboard_multi", "repository_recipes"))
        compact_ppa = mode in ("dashboard", "dashboard_multi", "builds", "binaries")
        self.table.setVisible(mode in PPA_MODES and not compact_ppa)
        self.dashboard_ppa_label.setVisible(compact_ppa)
        self.dashboard_ppa_label.setText(tr("Einzel-PPA") if mode == "dashboard_multi" else tr("Ziel-PPA"))
        self.dashboard_ppa.setVisible(compact_ppa)
        self.count.setVisible(mode in PPA_MODES)
        self.ppa_menu.setVisible(mode == "sources")
        self.window_layout.set_ppa_visible(mode in PPA_MODES)
        dashboard = mode in ("dashboard", "dashboard_multi", "profile_ppa")
        # Projects remain visible in the global rail, including resource views.
        self.dashboard_panel.setVisible(dashboard)
        self.dashboard_filter_bar.setVisible(dashboard)
        self.package_action_bar.setVisible(mode in ("github_repositories", "github_private_repositories", "team_recipes"))
        self.fit_ppa_list()
        package_message = mode == "sources" and bool(self.package_empty.text())
        self.package_empty.setVisible(package_message)
        github_message = (mode in ("github_repositories", "github_private_repositories") and
                          bool(self.github_list_message.text()) and self.detail_query is not None and self.detail_query[0] == mode)
        self.github_list_message.setVisible(github_message)
        self.sources.setVisible(not package_message and not github_message and (not dashboard or bool(self.detail_rows and self.detail_query and self.detail_query[0] == mode)))
        self.multi_dashboard_button.setVisible(mode in ("dashboard", "dashboard_multi"))
        self.single_dashboard_button.setVisible(mode == "dashboard_multi")
        apply_help(vars(self), dynamic_help(mode))
        for widget in self.recipe_actions:
            widget.setVisible(mode == "recipes")
        for widget in self.package_actions:
            widget.setVisible(mode == "sources")
        self.package_actions[5].setVisible(mode in ("sources", "profile_ppa_sources"))
        for widget in self.build_filters:
            widget.setVisible(mode == "builds")
        chain = mode in ("source_chain_builds", "source_chain_binaries")
        self.chain_switch.setVisible(chain)
        self.chain_switch.setText(tr("Binärpublikationen anzeigen") if mode == "source_chain_builds" else tr("Binär-Builds anzeigen"))
        self.chain_back.setVisible(chain)
        self.chain_refresh.setVisible(chain)
        for widget in self.log_actions:
            widget.setVisible(mode in ("dashboard", "dashboard_multi", "profile_ppa", "builds", "recipe_builds", "source_chain_builds"))
        self.build_details.setVisible(mode in ("dashboard", "dashboard_multi", "profile_ppa", "builds", "recipe_builds", "source_chain_builds", "source_chain_binaries", "binaries", "profile_ppa_binaries"))
        self.build_refresh.setVisible(mode == "recipe_builds")

        self.recipes_button.setVisible(mode in ("recipes", "recipe_builds", "project_overview"))
        self.recipes_button.setText(tr("Rezepte aktualisieren") if mode == "recipes" else tr("Zurück zu Rezepten"))
        self.project_refresh.setVisible(mode == "project_overview")
        git = index in GIT_SCOPES
        if git and not linked:
            scope = {"github_branches": "github_repositories", "github_private_branches": "github_private_repositories"}.get(mode, mode)
            if actions:
                scope = "github_private_repositories" if mode.startswith("github_private_") else "github_repositories"
            previous = self.git_scope.blockSignals(True)
            choices = GIT_SCOPES[index]
            if tuple(self.git_scope.itemData(i) for i in range(self.git_scope.count())) != tuple(
                    value for _, value in choices):
                self.git_scope.clear()
                for label, value in choices:
                    self.git_scope.addItem(tr(label), value)
            self.git_scope.setCurrentIndex(self.git_scope.findData(scope))
            self.git_scope.blockSignals(previous)
        for widget in (self.git_scope, self.git_load, self.git_search, self.git_path, self.git_create):
            widget.setVisible(git)
        package_list = mode in ("github_repositories", "github_private_repositories", "team_recipes")
        self.package_filter.setVisible(package_list)
        self.package_sort.setVisible(package_list)
        self.branch_sort.setVisible(mode in ("github_branches", "github_private_branches"))
        self.package_history_button.setVisible(package_list or mode in ("repository_refresh", "team_package_status"))
        self.git_search.setVisible(git or package_list or mode in ("sources", "recipes", "profile_ppa_sources", "profile_ppa_binaries"))
        search_hint = {"sources": "Quellpakete dieser Seite suchen", "profile_ppa_sources": "Quellpakete dieser Seite suchen", "recipes": "Rezepte dieser Seite suchen"}.get(mode)
        self.git_search.setPlaceholderText(tr(search_hint or ("Paketname suchen" if package_list else "Diese Seite durchsuchen")))
        self.shared_repositories_button.setVisible(mode == "github_private_repositories")
        self.exact_repo_button.setVisible(mode in ("github_repositories", "github_private_repositories"))
        self.public_repo_button.setVisible(mode == "github_private_repositories")
        self.github_repository_menu.setVisible(mode in ("github_repositories", "github_private_repositories"))
        if actions or linked:
            for widget in (self.git_load, self.git_path, self.git_create):
                widget.hide()
        if linked:
            self.git_scope.hide()
        self.repo_recipes.setVisible(mode in ("git_repositories", "personal_repositories",
                                             "github_repositories", "github_private_repositories"))
        self.repo_package_refresh.setVisible(mode in ("github_repositories", "github_private_repositories", "repository_refresh", "team_recipes", "team_package_status"))
        self.repo_package_refresh.setText(tr("Paket aktualisieren") if mode in ("repository_refresh", "team_package_status") else tr("Paketstatus / aktualisieren"))
        self.repo_mapping_edit.setVisible(mode in ("github_repositories", "github_private_repositories", "repository_recipes"))
        self.repo_mapping_save.setVisible(mode == "repository_recipes")
        self.repo_recipe_chain.setVisible(mode == "repository_recipes")
        self.repo_recipe_ppa.setVisible(mode == "repository_recipes")
        self.repo_recipe_status.setVisible(mode == "repository_recipes")
        self.repo_recipe_back.setVisible(linked)
        self.repo_recipe_refresh.setVisible(linked)
        self.git_project.setVisible(mode == "git_repositories")
        github = mode.startswith("github_")
        # The provider owner button now owns public browsing; the saved
        # default remains separate from the currently browsed owner.
        self.github_owner.hide()
        self.git_path.setVisible(mode in ("owned_projects", "personal_repositories", "git_repositories"))
        self.git_create.setVisible(mode in ("owned_projects", "personal_repositories", "git_repositories"))
        self.git_load.setText(tr("Zurück zu Repositories") if mode in ("github_branches", "github_private_branches") else tr("Aktualisieren"))
        self.git_details.setVisible(mode in ("git_repositories", "personal_repositories"))
        self.git_open_project.setVisible(mode == "owned_projects")
        self.open_ppa_workspace_button.setVisible(mode == "team_archives")
        self.lp_bug_action.setVisible(mode in ("owned_projects", "git_repositories", "sources",
                                              "dashboard", "builds", "binaries",
                                              "team_archives", "lp_bugs", "lp_bug_detail", "lp_bug_comments")
                                      or mode in PPA_WORKSPACE_VIEWS)
        self.lp_bug_action.setText(tr("Bug öffnen" if mode == "lp_bugs" else
                                     "Beschreibung" if mode == "lp_bug_detail" else
                                     "Kommentar lesen" if mode == "lp_bug_comments" else "Launchpad Bugs"))
        self.lp_bug_create.setVisible(mode == "lp_bugs")
        self.lp_bug_milestone.setVisible(mode == "lp_bug_detail")
        for control in (self.lp_bug_edit, self.lp_bug_task, self.lp_bug_comment):
            control.setVisible(mode == "lp_bug_detail")
        self.lp_bug_extra.setVisible(mode in ("lp_bugs", "lp_bug_detail"))
        self.lp_bug_extra.setText(tr("Alle / offene Bugs" if mode == "lp_bugs" else "Kommentare"))
        self.github_branches.setVisible(mode in ("github_repositories", "github_private_repositories"))
        self.github_actions.setVisible(mode in ("github_repositories", "github_private_repositories"))
        self.actions_next.setVisible(actions and action_kind in ("workflows", "runs"))
        self.actions_next.setText(tr("Runs anzeigen") if action_kind == "workflows" else tr("Jobs anzeigen"))
        self.actions_command.setVisible(actions and action_kind in ("workflows", "runs"))
        self.actions_command.setText(tr("Workflow starten") if action_kind == "workflows" else tr("Run-Aktion"))
        self.actions_attempt.setVisible(actions and action_kind == "runs")
        self.actions_compare.setVisible(actions and action_kind == "runs")
        self.actions_artifacts.setVisible(actions and action_kind == "runs")
        self.actions_artifact_export.setVisible(actions and action_kind == "artifacts")
        self.actions_back.setVisible(actions)
        self.actions_refresh.setVisible(actions)
        self.actions_steps.setVisible(actions and action_kind in ("jobs", "comparison"))
        self.actions_steps.setText(tr("Vergleichsdetails") if action_kind == "comparison" else tr("Schritte anzeigen"))
        self.actions_log.setVisible(actions and action_kind == "jobs")
        self.actions_job_rerun.setVisible(actions and action_kind == "jobs")
        self.github_edit.setVisible(mode in ("github_repositories", "github_private_repositories"))
        self.github_archive.setVisible(mode in ("github_repositories", "github_private_repositories"))
        self.github_create.setVisible(mode in ("github_repositories", "github_private_repositories"))
        self.repository_delete.setVisible(mode in ("github_repositories", "github_private_repositories", "git_repositories", "personal_repositories"))
        if dashboard and self.detail_query and self.detail_query[0] == mode:
            # Refreshing the same dashboard must not temporarily show rows
            # excluded by the current filter while the request is in flight.
            self.filter_dashboard_rows()
        elif mode in ("sources", "recipes") and self.detail_query and self.detail_query[0] == mode:
            self.filter_git_page()
        elif not git:
            for row in range(self.sources.rowCount()):
                self.sources.setRowHidden(row, False)
        self.source_filter.setVisible(mode in ("builds", "binaries"))
        self.source_filter.setPlaceholderText(tr("Exakter Binärpaketname (optional)") if mode == "binaries" else tr("Exakter Paketname (optional)"))
        self.binary_refresh.setVisible(mode == "binaries")
        self.binary_status.setVisible(mode == "binaries")
        for widget in (self.order_refresh, self.order_details):
            widget.setVisible(mode == "copies")
        primary = {
            "sources": (self.package_actions[5], self.package_actions[1]),
            "profile_ppa_sources": (self.package_actions[5],),
            "recipes": (self.recipe_actions[0], self.recipe_actions[5]),
            "dashboard": (),
            "dashboard_multi": (),
            "profile_ppa": (),
            "builds": (self.build_details, self.log_actions[0]),
            "recipe_builds": (self.build_details, self.log_actions[0]),
            "binaries": (self.build_details,),
            "profile_ppa_binaries": (self.build_details,),
            "copies": (self.order_refresh, self.order_details),
            "project_overview": (self.project_refresh,),
            "source_chain_builds": (self.chain_back, self.chain_switch),
            "source_chain_binaries": (self.chain_back, self.chain_switch, self.build_details),
            "owned_projects": (self.git_open_project,),
            "personal_repositories": (self.git_details, self.repo_recipes),
            "git_repositories": (self.git_details, self.repo_recipes),
            "github_repositories": (self.github_branches, self.github_actions),
            "github_private_repositories": (self.github_branches, self.github_actions),
            "repository_refresh": (self.repo_package_refresh, self.package_history_button),
            "team_recipes": (self.repo_package_refresh, self.package_history_button),
            "team_package_status": (self.repo_package_refresh, self.package_history_button),
            "repository_recipes": (self.repo_recipe_back, self.repo_recipe_chain, self.repo_recipe_ppa, self.repo_recipe_status),
            "repository_recipe_project": (self.repo_recipe_back, self.repo_recipe_refresh),
        }.get(mode, ())
        if actions:
            primary = (self.actions_back,
                       self.actions_log if action_kind == "jobs" else
                       self.actions_steps if action_kind == "comparison" else
                       self.actions_artifact_export if action_kind == "artifacts" else self.actions_next)
        if mode in ("lp_bugs", "lp_bug_detail", "lp_bug_comments"):
            primary = (self.lp_bug_action, self.lp_bug_extra)
        elif mode in ("owned_projects", "git_repositories"):
            primary = (*primary, self.lp_bug_action)
        elif mode == "team_archives":
            primary = (self.open_ppa_workspace_button, self.lp_bug_action)
        elif mode in PPA_WORKSPACE_VIEWS or mode == "dashboard":
            primary = (*primary, self.lp_bug_action)
        self.context_actions.configure(primary)

    @Slot(int)
    def navigate(self, index):
        if not 0 <= index < len(NAV_HELP):
            return
        if self.write_in_progress():
            self.set_view(self.detail_query[0] if self.detail_query else "sources")
            return
        context = load_owner_workspace(self.settings, self.active_account)
        if context.team:
            if index == 7:
                self.open_package_tasks()
                return
            if index == 6 and context.launchpad:
                self.request_detail("team_repositories", context.launchpad, 0)
                return
            if index == 2 and context.launchpad:
                self.request_detail("team_recipes", context.launchpad, 0)
                return
            if index in (0, 3):
                self.open_build_tasks()
                return
        shortcut = single_navigation_resource(self.project_profiles.selected, index)
        if shortcut is not None and self.active_account:
            self.open_profile_resource(*shortcut)
            return
        mode = ("dashboard", "sources", "recipes", "builds", "binaries", "copies",
                "owned_projects", "github_repositories")[index]
        if index == 7 and self.github_connection.state.state == "connected" and self.github_connection.owner():
            mode = "github_private_repositories"
        self.set_view(mode)
        if index in GIT_SCOPES:
            self.open_git_scope()
        elif mode == "copies":
            self.open_orders()
        elif mode == "recipes":
            self.request_detail("recipes", None, 0)
        elif self.table.currentRow() < 0:
            if self.load_deferred_archives():
                return
            self.generation += 1
            self.pending = None
            if self.job is not None and not self.account_job_active():
                self.job.cancelled.set()
            self.clear_details()
            self.status.setText(tr("Bitte eine PPA auswählen."))
        elif mode == "dashboard":
            self.open_dashboard()
        elif mode == "sources":
            self.open_packages()
        elif mode == "binaries":
            self.open_binaries()
        else:
            self.open_builds()

    def load_deferred_archives(self):
        if self.account_job_active(("archives",)) and getattr(self.job, "source_name", "") == "deferred":
            # The current account inventory is already running. A new PPA
            # navigation supersedes a queued detail, not the inventory itself.
            if self.pending is not None or self.detail_query is not None:
                self.pending = None
                self.clear_details()
            self.status.setText(tr("Aktualisiere öffentliche PPA-Daten …"))
            return True
        if not self.active_account or self.deferred_archives != self.active_account:
            return False
        if (self.pending is not None and self.pending[1] == self.active_account
                and self.pending[4:6] == ("archives", "deferred")):
            return True
        # A queued view can be replaced before dispatch. Retain the deferred
        # account marker until the worker actually takes the inventory request.
        self.clear_details()
        self.enqueue_detail("archives", None, source_name="deferred")
        return True

    def request_sources(self, ppa, offset):
        self.request_detail("sources", ppa, offset)

    def request_detail(self, mode, target, offset, source_name="", build_state=""):
        if self.write_in_progress():
            return
        if self.active_account is None:
            self.status.setText(tr("Bitte zuerst ein Launchpad-Konto laden."))
            return
        if mode in ("lp_bugs", "lp_bug_detail", "lp_bug_comments"):
            source_name = "lp_authenticated" if self.authenticated else ""
        query = (mode, target, source_name, build_state)
        if self.view_mode in ("home", "start", "github_workspace", "launchpad_workspace") or query != self.detail_query:
            self.remember_navigation()
        self.set_view(mode)
        if query != self.detail_query:
            self.clear_details()
            self.git_search.clear()
            self.package_filter.setCurrentIndex(0)
            self.detail_query = query
            self.detail_ppa = target if mode == "sources" else None
            self.detail_title.setText(tr("Lade neue Ansicht …"))
        if mode in ("github_repositories", "github_private_repositories", "team_archives", "owned_projects"):
            self.provider_owner_button.setText(tr("Eigentümer: ") + str(target or self.active_account))
        if mode == "git_repositories":
            self.git_project.setText(target)
            self.page_heading.setText(tr("Launchpad-Projekt") + " · " + target)
        if mode in ("dashboard", "dashboard_multi", "profile_ppa"):
            self.dashboard_scope.setCurrentIndex(1 if source_name == "history" else 0)
        if mode == "sources" and not self.source_rows:
            self.set_package_state("Pakete für " + str(target) + " werden geladen …")
        if mode in ("github_repositories", "github_private_repositories") and not self.detail_rows:
            self.detail_title.setText(tr("GitHub-Repositories"))
            self.set_github_list_message(tr("GitHub-Repositories werden geladen …") + "\n" + str(target))
        if mode == "repository_recipes":
            self.repo_mapping_candidate = None
            self.repo_mapping_save.setEnabled(False)
        self.update_ppa_workspace_navigation()
        self.enqueue_detail("load_copies" if mode == "copies" else mode, target, offset, source_name, build_state)

    def enqueue_detail(self, mode, target, offset=0, source_name="", build_state=""):
        if self.write_in_progress():
            return
        self.copy_store_warning = ""
        if mode in ("recipe_details", "recipe_config") and not source_name and self.view_mode == "home" and self.home_panel.project_identity is not None:
            source_name = ("workspace_recipe", self.home_panel.project_identity)
        self.generation += 1
        self.pending = (self.generation, self.active_account, target, offset,
                        mode, source_name, build_state)
        # Account-wide work survives navigation within the same account.
        bootstrapping = self.account_job_active()
        authenticating = self.account_job_active(("resume", "login", "logout")) or self.pending_account is not None
        self.status.setText("Kontozugriff läuft · Ansicht vorgemerkt …" if authenticating else
                            "Kontodaten werden geladen · Ansicht vorgemerkt …" if bootstrapping else
                            "GitHub-Abfrage läuft …" if mode.startswith("github_") else "Launchpad-Abfrage läuft …")
        self.update_page_buttons()
        if self.job is not None:
            if not bootstrapping and self.job.mode != "updates_download" and not (
                    mode == "home_project" and self.job.mode == "github_connection_status"):
                self.job.cancelled.set()
        else:
            self.start_pending()

    def write_in_progress(self):
        writes = ("github_connect", "github_disconnect", "recipe_save", "recipe_text", "copy_package", "copy_batch", "request_build", "remove_source", "change_build", "save_recipe_config", "create_recipe", "request_import", "create_import", "github_description", "github_create", "github_archive", "github_pull_write", "github_issue_write", "lp_bug_write", "lp_bug_create", "github_packaging_repair", "repair_followup_write", "repair_cycle", "job_chain_execute", "job_chain_tick", "repository_delete", "github_dispatch", "github_run_command", "github_job_rerun", "project_assistant_write", "project_assistant_setup_commit_draft", "project_assistant_setup_commit_sync", "project_assistant_setup_sync_version", "project_assistant_setup_sync_import", "project_assistant_setup_sync_build", "project_assistant_setup_sync_continue", "project_assistant_setup_repair_continue", "project_assistant_setup_repair_register", "project_assistant_setup_confirm", "project_assistant_setup_advance", "project_assistant_setup_cancel", "project_assistant_setup_tick", "package_refresh_write", "package_refresh_batch_write", "ppa_save", "ppa_create", "ppa_architectures_save", "ppa_dependency_change")
        busy = ((self.job is not None and self.job.mode in writes)
                or (self.pending is not None and self.pending[4] in writes))
        if busy:
            self.status.setText("Schreibauftrag läuft. Ergebnis wird geprüft …")
        return busy

    @Slot()
    def sign_in(self):
        self.account_command("login")

    def account_job_active(self, modes=("archives", "resume", "login", "logout")):
        return (self.job is not None and self.job.mode in modes
                and self.job.account == self.active_account and not self.job.cancelled.is_set())

    def account_command(self, mode):
        if self.write_in_progress():
            return
        account = self.account.text().strip().removeprefix("~").lower()
        if not account or account != self.active_account:
            self.status.setText("Bitte zuerst das gewünschte Konto aktualisieren.")
            return
        if ((self.pending_account is not None and self.pending_account[4] == mode)
                or (self.pending_account is None and self.account_job_active((mode,)))):
            self.status.setText("Kontozugriff läuft bereits.")
            return
        # The account request has its own queue. A view request cannot replace it.
        # Keep the view generation unchanged so existing read results stay valid.
        if mode == "logout":
            self.navigation_history = [entry for entry in self.navigation_history
                                       if not (entry[1][0] == "resource" and entry[1][1][0].startswith("lp_bug"))]
            if self.detail_query and self.detail_query[0].startswith("lp_bug"):
                self.generation += 1
                self.pending = None
                if self.job is not None:
                    self.job.cancelled.set()
                self.clear_details()
                self.set_view("sources")
            if self.pending and self.pending[4].startswith("lp_bug"):
                self.pending = None
        self.pending_account = (self.generation, account, None, 0, mode, "", "")
        if self.job is not None:
            if self.account_job_active(("login", "logout")):
                self.job.cancelled.set()  # explicit opposite account command
            elif not self.account_job_active(("archives",)):
                self.job.cancelled.set()
                if self.pending is None and self.detail_query:
                    view, target, name, state = self.detail_query
                    self.pending = (self.generation, account, target, self.detail_offset,
                                    "load_copies" if view == "copies" else view, name, state)
        else:
            self.start_pending()
        self.status.setText("Anmeldung läuft. Falls nötig, Zugriff im Browser genehmigen."
                            if mode == "login" else "Lokale Abmeldung läuft …")
        self.update_page_buttons()

    @Slot()
    def cancel_login(self):
        cancelled = False
        if self.pending_account is not None and self.pending_account[4] == "login":
            self.pending_account = None
            cancelled = True
        if self.account_job_active(("login",)):
            self.job.cancelled.set()
            cancelled = True
        if cancelled:
            self.status.setText("Anmeldung abgebrochen.")
        self.update_page_buttons()

    def turn_page(self, direction):
        if self.detail_query is None:
            return
        mode, target, source_name, build_state = self.detail_query
        self.request_detail(mode, target, max(0, self.detail_offset + direction * PAGE_SIZE),
                            source_name, build_state)
        if source_name.startswith("project:"):
            self.home_check_pending = True

    @Slot()
    def open_builds(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None:
            self.status.setText(tr("Bitte eine PPA auswählen."))
            return
        self.request_detail("builds", item.text(), 0,
                            self.source_filter.text().strip(), self.state_filter.currentData())

    def selected_detail(self):
        row = self.sources.currentRow()
        return self.detail_rows[row] if 0 <= row < len(self.detail_rows) else None

    @Slot()
    def open_project_overview(self):
        row = self.selected_detail()
        if row is None or not row.recipe_link:
            self.status.setText("Bitte ein Rezept in der Rezeptliste auswählen.")
            return
        target = row.recipe_link
        if self.view_mode == "ppa_repository_links" and row.github_name:
            from .project_profiles import planned_repository_targets
            planned = planned_repository_targets(self.settings, self.active_account, row.github_name)
            if planned:
                target = (row.recipe_link, planned)
        self.request_detail("project_overview", target, 0)

    @Slot()
    def refresh_project_overview(self):
        if self.detail_query and self.detail_query[0] == "project_overview":
            self.request_detail("project_overview", self.detail_query[1], 0)

    @Slot()
    def open_package_build_history(self):
        from .package_refresh import package_history_targets
        row = self.selected_detail()
        if row is None:
            self.status.setText(tr("Bitte ein Paket auswählen."))
            return
        targets = package_history_targets(row, self.repo_inline_reviews.get(self.package_row_key(row)))
        if not targets:
            self.status.setText(tr("Zuerst Paket prüfen oder ein Rezept auswählen."))
            return
        if len(targets) == 1:
            link = targets[0][0]
        else:
            labels = [f"{i + 1}. {name}" for i, (_, name) in enumerate(targets)]
            label, ok = QInputDialog.getItem(self, tr("Build-Historie"), tr("Rezept auswählen"), labels, 0, False)
            if not ok:
                return
            link = targets[labels.index(label)][0]
        self.request_detail("recipe_builds", link, 0)

    @Slot()
    def open_recipe_builds(self):
        row = self.selected_detail()
        if row is None or not row.recipe_link:
            self.status.setText("Bitte ein Rezept in der Rezeptliste auswählen.")
            return
        self.request_detail("recipe_builds", row.recipe_link, 0)

    @Slot()
    def open_copy(self):
        if not self.authenticated:
            self.status.setText("Zum Kopieren bitte zuerst anmelden.")
            return
        row = self.sources.currentRow()
        if self.detail_ppa is None or not 0 <= row < len(self.source_rows):
            self.status.setText("Bitte ein veröffentlichtes Quellpaket auswählen.")
            return
        self.enqueue_detail("copy_choices", (self.detail_ppa, self.source_rows[row]))

    @Slot()
    def open_copy_batch(self):
        if self.write_in_progress():
            return
        if not self.authenticated:
            self.status.setText("Zum Kopieren bitte zuerst anmelden.")
            return
        if self.detail_ppa is None or not self.source_rows:
            self.status.setText("Bitte zuerst veröffentlichte Quellpakete laden.")
            return
        self.enqueue_detail("copy_batch_choices", (self.detail_ppa, tuple(self.source_rows), self.sources.currentRow()))

    def show_copy_dialog(self, selection, choices, compare_only=False):
        source, publication = selection
        dialog = QDialog(self)
        dialog.setWindowTitle("PPA-Veröffentlichungen vergleichen" if compare_only else tr("Paket kopieren"))
        layout = QVBoxLayout(dialog)
        summary = QLabel(f"{publication.name} · {publication.version}\nQuelle: {source} / {publication.series} / {publication.pocket}")
        summary.setTextFormat(Qt.TextFormat.PlainText)
        summary.setWordWrap(True)
        layout.addWidget(summary)
        target = QComboBox()
        target.addItems([a for a in choices.archives if a != source])
        layout.addWidget(QLabel("Ziel-PPA"))
        layout.addWidget(target)
        series = QComboBox()
        series.addItems(list(dict.fromkeys((publication.series, *choices.series))))
        layout.addWidget(QLabel("Zielserie (Pocket: Release)"))
        layout.addWidget(series)
        binaries = QCheckBox("Bereits gebaute Binärpakete mitkopieren")
        binaries.setChecked(True)
        series.currentTextChanged.connect(lambda value: binaries.setChecked(value == publication.series))
        layout.addWidget(binaries)
        notice = QLabel("Bei anderer Ubuntu-Serie können Binärpakete inkompatibel sein. Die Quelle bleibt unverändert. Veröffentlichung separat prüfen.")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        submit = buttons.addButton("Nur vergleichen" if compare_only else "Kopierauftrag senden", QDialogButtonBox.ButtonRole.AcceptRole)
        submit.setEnabled(target.count() > 0)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            request = CopyRequest(
                source, target.currentText(), publication.name, publication.version,
                publication.series, series.currentText(), publication.pocket, binaries.isChecked())
            if compare_only:
                self.enqueue_detail("compare_copy", request)
                return
            previous = self.copy_results.get(self.active_account, {}).get(request)
            if previous is not None and previous.state in ("accepted", "unconfirmed", "source_published"):
                self.enqueue_detail("check_copy", previous)
            else:
                self.enqueue_detail("copy_package", request)

    @Slot()
    def open_filtered(self):
        if self.navigation.currentRow() == 4:
            self.open_binaries()
        else:
            self.open_builds()

    @Slot()
    def open_binaries(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None:
            self.status.setText(tr("Bitte eine PPA auswählen."))
            return
        self.request_detail("binaries", item.text(), 0, self.source_filter.text().strip(), self.binary_status.currentData())

    @Slot()
    def open_publication_chain(self):
        if self.view_mode == "profile_ppa_sources":
            from .launchpad import SourceDetailRow
            target = self.ppa_workspace_target()
            row = self.selected_detail()
            if not target or not isinstance(row, SourceDetailRow) or not row.source or not row.source.link:
                self.status.setText("Bitte ein Quellpaket mit eindeutiger Publikationsreferenz auswählen.")
                return
            owner, ppa = target
            self.request_detail("source_chain_builds", (ppa, row.source, self.detail_offset, owner), 0)
            return
        row = self.sources.currentRow()
        if self.detail_ppa is None or not 0 <= row < len(self.source_rows):
            self.status.setText("Bitte ein veröffentlichtes Quellpaket auswählen.")
            return
        selected = self.source_rows[row]
        if not selected.link:
            self.status.setText("Keine eindeutige Quellpublikationsreferenz verfügbar. Liste aktualisieren.")
            return
        self.request_detail("source_chain_builds", (self.detail_ppa, selected, self.detail_offset), 0)

    @Slot()
    def switch_publication_chain(self):
        if self.detail_query and self.detail_query[0] in ("source_chain_builds", "source_chain_binaries"):
            mode, target = self.detail_query[:2]
            from .build_management import BuildDetails
            next_mode = "source_chain_binaries" if mode == "source_chain_builds" else "source_chain_builds"
            if isinstance(target, BuildDetails):
                restoring = self.navigation_restoring
                self.navigation_restoring = True
                try:
                    self.request_detail(next_mode, target, 0)
                finally:
                    self.navigation_restoring = restoring
            else:
                self.request_detail(next_mode, target, 0)

    @Slot()
    def back_publication_chain(self):
        if self.detail_query and self.detail_query[0] in ("source_chain_builds", "source_chain_binaries"):
            target = self.detail_query[1]
            from .build_management import BuildDetails
            if isinstance(target, BuildDetails):
                self.navigate_back()
                return
            ppa, _, offset = target[:3]
            if len(target) == 4:
                self.request_detail("profile_ppa_sources", (target[3], ppa), offset)
            else:
                self.request_sources(ppa, offset)

    @Slot()
    def refresh_publication_chain(self):
        if self.detail_query and self.detail_query[0] in ("source_chain_builds", "source_chain_binaries"):
            self.request_detail(*self.detail_query[:2], self.detail_offset)

    @Slot()
    def open_comparison(self):
        row = self.sources.currentRow()
        if self.detail_ppa is None or not 0 <= row < len(self.source_rows):
            self.status.setText("Bitte ein veröffentlichtes Quellpaket auswählen.")
            return
        self.enqueue_detail("compare_choices", (self.detail_ppa, self.source_rows[row]))

    @Slot()
    def open_remove(self):
        if not self.authenticated:
            self.status.setText("Zum Entfernen bitte zuerst anmelden.")
            return
        row = self.sources.currentRow()
        if self.detail_ppa is None or not 0 <= row < len(self.source_rows):
            self.status.setText("Bitte ein veröffentlichtes Quellpaket auswählen.")
            return
        publication = self.source_rows[row]
        archive = self.detail_ppa
        comment, ok = QInputDialog.getText(self, "Quellpaket und Binärpakete entfernen",
            f"{archive} / {publication.series} / {publication.pocket}\n{publication.name} {publication.version}\n"
            "Dies entfernt die ausgewählte Quellveröffentlichung mit ihren Binärpaketen. Begründung:")
        if ok:
            self.enqueue_detail("remove_source", (archive, publication, comment.strip()))

    @Slot()
    def open_copy_status(self):
        self.open_orders()

    def open_orders(self):
        if self.active_account is None or self.write_in_progress():
            return
        self.request_detail("copies", None, 0)

    def render_copies(self):
        if self.detail_query is None or self.detail_query[0] != "copies":
            return
        results = self.copy_results.get(self.active_account, {})
        self.copy_rows = tuple(results.values())
        self.detail_rows = ()
        self.source_rows = ()
        self.detail_has_next = False
        self.detail_offset = 0
        self.description.setText("Lokal gespeicherte Aufträge; Zeitstempel bezeichnet letzte bestätigte Abfrage. Automatik liest nur.")
        self.description.show()
        self.detail_title.setText(f"Kopieraufträge · {len(self.copy_rows)} Einträge")
        headers = ("Paket", "Version", "Quelle", "Ziel", "Status", "Binärpakete", "Letzte Prüfung")
        values = []
        for result in self.copy_rows:
            r = result.request
            expected = len(result.expected_binaries)
            count = f"{expected-len(result.missing_binaries)}/{expected}" if expected else "unbekannt" if r.include_binaries else "nicht angefordert"
            values.append((r.name, r.version, f"{r.source}/{r.from_series}", f"{r.target}/{r.to_series}",
                           self.copy_label(result), count, result.checked_at or "nicht geprüft"))
        self.result_table.render("copies", headers, values,
                                 [r.request for r in self.copy_rows],
                                 [r.state for r in self.copy_rows])

    @staticmethod
    def copy_label(result):
        return {"accepted": "Auftrag angenommen", "unconfirmed": "Auftrag unbestätigt",
                "published": "Publikation bestätigt", "source_published": "Quelle veröffentlicht, Binärstatus offen",
                "not_published": "Nicht veröffentlicht"}.get(result.state, result.state)

    def selected_copy(self):
        row = self.sources.currentRow()
        return self.copy_rows[row] if 0 <= row < len(self.copy_rows) else None

    @Slot()
    def check_selected_copy(self):
        result = self.selected_copy()
        if result is None:
            self.status.setText("Bitte einen Kopierauftrag auswählen.")
            return
        self.enqueue_detail("check_copy", result)

    @Slot()
    def show_selected_copy(self):
        result = self.selected_copy()
        if result is not None:
            self.show_copy_details(result)

    def show_copy_details(self, result):
        dialog = QDialog(self)
        dialog.setWindowTitle("Veröffentlichungen im Vergleich")
        dialog.resize(1000, 480)
        layout = QVBoxLayout(dialog)
        r = result.request
        title = QLabel(f"{r.name} · {r.version}\n{r.source}/{r.from_series} → {r.target}/{r.to_series}\n{self.copy_label(result)}")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        layout.addWidget(title)
        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        expected = set(result.expected_binaries)
        missing = set(result.missing_binaries)
        lines = ["Erwartete Binärpakete (beobachtete Quellpublikation):"]
        if not expected:
            lines.append("Keine erwarteten Binärpakete ermittelt; Vollständigkeit nicht belegt." if r.include_binaries else "Binärpakete wurden nicht zum Vergleich ausgewählt.")
        for row in sorted(expected):
            lines.append(" | ".join(row) + (" | noch nicht als Published bestätigt" if row in missing else " | Published"))
        lines.append("\nBeobachtete Ziel-Binärpublikationen:")
        lines.extend(" | ".join(row) for row in result.observed_binaries)
        if not result.observed_binaries:
            lines.append("Keine beobachteten Ziel-Binärpublikationen.")
        editor.setPlainText("\n".join(lines))
        layout.addWidget(editor)
        close = QPushButton("Schließen")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()

    @Slot()
    def configure_monitor(self):
        seconds = self.monitor_interval.currentData()
        self.settings.setValue("copy_monitor_seconds", seconds)
        self.monitor_backoff = 1
        self.copy_timer.stop()
        if seconds:
            self.copy_timer.start(seconds * 1000)

    @Slot()
    def monitor_copies(self):
        if (self.job is not None or self.pending is not None or self.closing
                or not self.authenticated or QApplication.activeModalWidget() is not None):
            return
        pending = [r for r in self.copy_results.get(self.active_account, {}).values()
                   if r.state in ("accepted", "unconfirmed", "source_published")]
        if not pending:
            return
        result = pending[self.monitor_cursor % len(pending)]
        self.monitor_cursor += 1
        self.enqueue_detail("monitor_copy", result)

    @Slot()
    def open_build_request(self):
        row = self.selected_detail()
        if row is None or not row.recipe_link:
            self.status.setText("Bitte ein Rezept auswählen.")
            return
        if not self.authenticated:
            self.status.setText("Zum Starten eines Builds bitte zuerst anmelden.")
            return
        self.enqueue_detail("build_choices", row)

    def show_build_dialog(self, row, choices):
        dialog = QDialog(self)
        dialog.setWindowTitle("Recipe-Build anfordern")
        layout = QVBoxLayout(dialog)
        title = QLabel(row.cells[0])
        title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(title)
        target = QComboBox()
        target.addItems(choices.archives)
        target.setCurrentIndex(target.findText(row.cells[1]))
        series = QComboBox()
        series.addItems(choices.series)
        series.setCurrentIndex(-1)
        layout.addWidget(QLabel("Ziel-PPA"))
        layout.addWidget(target)
        layout.addWidget(QLabel("Ubuntu-Serie (Pocket: Release)"))
        layout.addWidget(series)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        submit = buttons.addButton("Build anfordern", QDialogButtonBox.ButtonRole.AcceptRole)
        def update():
            submit.setEnabled(target.currentIndex() >= 0 and series.currentIndex() >= 0)
        target.currentIndexChanged.connect(update)
        series.currentIndexChanged.connect(update)
        update()
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.enqueue_detail("request_build", (row.recipe_link, target.currentText(), series.currentText()))

    @Slot()
    def open_recipe_config(self):
        row = self.selected_detail()
        if row is None or not row.recipe_link:
            self.status.setText("Bitte ein Rezept auswählen.")
            return
        self.enqueue_detail("recipe_config", row.recipe_link)

    @Slot()
    def open_recipe_creation(self):
        if not self.authenticated:
            self.status.setText("Zum Erstellen bitte zuerst anmelden.")
            return
        self.enqueue_detail("recipe_options", None)

    @staticmethod
    def series_selector(options, selected):
        widget = QListWidget()
        choices = {item.link: item.name for item in options.series}
        for link in selected:
            choices.setdefault(link, link + " (bereits konfiguriert)")
        for link, label in choices.items():
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, link)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if link in selected else Qt.CheckState.Unchecked)
            widget.addItem(item)
        return widget

    @staticmethod
    def selected_series(widget):
        return tuple(sorted(widget.item(i).data(Qt.ItemDataRole.UserRole)
                            for i in range(widget.count())
                            if widget.item(i).checkState() == Qt.CheckState.Checked))

    def show_recipe_config(self, config, project_identity=None):
        embedded = project_identity is not None
        if embedded:
            previous = self.home_panel.config_page
            if previous is not None:
                if previous.recipe_identity == (project_identity, config.link):
                    self.home_panel.project_tabs.setCurrentWidget(previous)
                    return
                if previous.has_edits() and QMessageBox.question(
                        self, tr("Änderungen verwerfen?"), tr("Nicht gespeicherte Rezeptänderungen verwerfen?"),
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    self.home_panel.project_tabs.setCurrentWidget(previous)
                    return
        account = self.active_account
        def same_context():
            return (self.active_account == account and (not embedded or
                    (self.view_mode == "home" and self.home_panel.project_identity == project_identity)))
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Daily-Einstellungen"))
        dialog.resize(780, 600)
        layout = QVBoxLayout(dialog)
        title = QLabel(config.name)
        title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(title)
        version = QLabel("Versionsmuster: " + config.version_template)
        version.setTextFormat(Qt.TextFormat.PlainText)
        version.setWordWrap(True)
        layout.addWidget(version)
        target = QLabel("Aktuelles Daily-Ziel: " + (config.current_target or "Keines"))
        target.setTextFormat(Qt.TextFormat.PlainText)
        target.setWordWrap(True)
        layout.addWidget(target)
        layout.addWidget(QLabel(tr("Beschreibung")))
        description = QPlainTextEdit(config.settings.description)
        description.setMaximumHeight(110)
        description.setReadOnly(not self.authenticated)
        layout.addWidget(description)
        daily = QCheckBox("Daily-Builds bei Quelländerungen")
        daily.setChecked(config.settings.daily)
        daily.setEnabled(self.authenticated)
        layout.addWidget(daily)
        layout.addWidget(QLabel("Ubuntu-Serien"))
        series = self.series_selector(config.options, config.settings.series)
        series.setEnabled(self.authenticated)
        layout.addWidget(series, 1)
        base = QLabel("Basis-Repository: " + (config.base_repository or "Nicht vorhanden"))
        base.setTextFormat(Qt.TextFormat.PlainText)
        base.setWordWrap(True)
        layout.addWidget(base)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        save = buttons.addButton("Einstellungen speichern", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setEnabled(self.authenticated)
        import_button = buttons.addButton("Basis-Git-Import anzeigen", QDialogButtonBox.ButtonRole.ActionRole)
        import_button.setEnabled(bool(config.base_repository))
        import_button.clicked.connect(lambda: dialog.done(2))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        def desired_settings():
            return RecipeSettings(description.toPlainText(), daily.isChecked(), self.selected_series(series))
        def handle_answer(answer):
            if not same_context() or self.write_in_progress():
                return
            if answer == 2 and config.base_repository:
                self.enqueue_detail("import_details", config.base_repository)
            elif answer == QDialog.DialogCode.Accepted and self.authenticated:
                desired = desired_settings()
                if desired != config.settings:
                    self.enqueue_detail("save_recipe_config", (config, desired))
        if embedded:
            dialog.recipe_identity = (project_identity, config.link)
            dialog.has_edits = lambda: desired_settings() != config.settings
            context_notice = QLabel(tr("Projektkontext geändert. Entwurf erhalten; zum ursprünglichen Projekt zurückkehren oder Editor schließen."))
            context_notice.setWordWrap(True)
            layout.insertWidget(1, context_notice)
            def sync_context():
                valid = same_context()
                writable = valid and self.authenticated
                context_notice.setVisible(not valid)
                description.setReadOnly(not writable)
                daily.setEnabled(writable)
                series.setEnabled(writable)
                save.setEnabled(writable)
                import_button.setEnabled(valid and bool(config.base_repository))
            dialog.sync_context = sync_context
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.home_panel.attach_recipe_config(dialog)
            dialog.finished.connect(handle_answer)
            sync_context()
        else:
            handle_answer(dialog.exec())

    def show_recipe_creation(self, options):
        dialog = QDialog(self)
        dialog.setWindowTitle("Source-Package-Rezept erstellen")
        dialog.resize(800, 720)
        layout = QVBoxLayout(dialog)
        name = QLineEdit()
        description = QLineEdit()
        layout.addWidget(QLabel("Rezeptname"))
        layout.addWidget(name)
        layout.addWidget(QLabel(tr("Beschreibung")))
        layout.addWidget(description)
        daily = QCheckBox("Automatische Daily-Builds")
        layout.addWidget(daily)
        target = QComboBox()
        target.addItem("Kein Daily-Ziel", "")
        for archive in options.archives:
            target.addItem(archive.name, archive.link)
        layout.addWidget(QLabel("Daily-Ziel-PPA"))
        layout.addWidget(target)
        layout.addWidget(QLabel("Ubuntu-Serien"))
        series = self.series_selector(options, ())
        series.setMaximumHeight(145)
        layout.addWidget(series)
        layout.addWidget(QLabel("Vollständiger Launchpad-Rezepttext (einschließlich Versionsmuster und Git-Refs)"))
        editor = QPlainTextEdit()
        layout.addWidget(editor, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        create = buttons.addButton("Rezept erstellen", QDialogButtonBox.ButtonRole.AcceptRole)
        def update():
            create.setEnabled(bool(name.text().strip() and editor.toPlainText().strip()
                                   and (not daily.isChecked() or target.currentData())))
        name.textChanged.connect(update)
        editor.textChanged.connect(update)
        daily.toggled.connect(update)
        target.currentIndexChanged.connect(update)
        update()
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            request = CreateRecipe(name.text().strip(), editor.toPlainText(), target.currentData(),
                                   RecipeSettings(description.text(), daily.isChecked(), self.selected_series(series)))
            self.enqueue_detail("create_recipe", request)

    @Slot()
    def refresh_git_scope(self):
        if self.detail_query and self.detail_query[0] == self.view_mode and self.view_mode in (
                "github_repositories", "github_private_repositories", "team_archives", "owned_projects", "ppa_repository_links"):
            mode, target, source_name, build_state = self.detail_query
            if mode == "ppa_repository_links":
                from .project_profiles import planned_ppa_targets
                owner, ppa, _ = target
                target = (owner, ppa, planned_ppa_targets(self.settings, self.active_account, owner + "/" + ppa))
            self.request_detail(mode, target, self.detail_offset, source_name, build_state)
        else:
            self.open_git_scope()

    @Slot()
    def open_git_scope(self):
        if self.write_in_progress():
            self.set_view(self.detail_query[0] if self.detail_query else "sources")
            return
        mode = self.git_scope.currentData()
        self.set_view(mode)
        context = load_owner_workspace(self.settings, self.active_account)
        if context.team and mode in ("personal_repositories", "team_repositories") and context.launchpad:
            self.request_detail("team_repositories", context.launchpad, 0)
        elif context.team and mode in ("github_repositories", "github_private_repositories", "team_github"):
            self.open_package_tasks()
        elif mode == "git_repositories":
            self.open_git_project()
        elif mode == "github_private_repositories":
            owner = self.github_connection.owner()
            if owner:
                self.request_detail(mode, owner, 0)
            else:
                self.clear_details()
                self.status.setText("Privater Zugriff: GitHub-Zugang oben prüfen oder verbinden.")
        elif mode == "github_repositories":
            owner = self.github_owner.text().strip() or self.github_connection.owner() or self.active_account
            if owner:
                self.github_owner.setText(owner)
                self.settings.setValue("github_owner", owner)
                self.request_detail(mode, owner, 0)
            else:
                self.status.setText("Bitte Eigentümer der öffentlichen Repositories angeben.")
        else:
            self.request_detail(mode, None, 0)

    @Slot()
    def open_selected_project(self):
        row = self.selected_detail()
        if row is None or not row.project_name:
            self.status.setText("Bitte ein Launchpad-Projekt auswählen.")
            return
        self.git_project.setText(row.project_name)
        self.open_git_project()

    @Slot()
    def open_github_branches(self):
        row = self.selected_detail()
        if row is None or not row.github_name:
            self.status.setText("Bitte ein GitHub-Repository auswählen.")
            return
        if self.detail_query and self.detail_query[0] == "github_private_repositories":
            self.request_detail("github_private_branches", (self.detail_query[1], row.github_name), 0)
        else:
            self.request_detail("github_branches", row.github_name, 0)

    @Slot()
    def open_actions(self):
        row = self.selected_detail()
        if row is None or not row.github_name or not self.detail_query:
            self.status.setText("Bitte ein GitHub-Repository auswählen.")
            return
        account = self.detail_query[1] if self.detail_query[0] == "github_private_repositories" else self.github_connection.owner()
        self.request_detail("github_private_workflows" if account else "github_workflows",
                            (account or None, row.github_name), 0)

    @Slot()
    def open_actions_selection(self):
        row = self.selected_detail()
        if row is None or not row.action_id or not self.detail_query:
            self.status.setText("Bitte einen Workflow oder Run auswählen.")
            return
        mode, target = self.detail_query[:2]
        if mode.endswith("_workflows"):
            self.request_detail(mode.removesuffix("_workflows") + "_runs", (*target, row.action_id), 0)
        elif mode.endswith("_runs"):
            self.request_detail(mode.removesuffix("_runs") + "_jobs", (*target, row.action_id, row.action_attempt), 0)

    @Slot()
    def open_actions_command(self):
        if self.write_in_progress() or not self.detail_query:
            return
        row = self.selected_detail()
        if row is None or not row.action_id:
            self.status.setText("Bitte einen Workflow oder Run auswählen.")
            return
        mode, target = self.detail_query[:2]
        if not mode.startswith("github_"):
            return
        repository = target[1]
        owner = target[0] or self.github_connection.owner()
        if not owner:
            self.status.setText("Bitte zuerst GitHub verbinden.")
            return
        if mode.endswith("_workflows"):
            dialog = QDialog(self)
            dialog.setWindowTitle("GitHub-Workflow starten")
            dialog.resize(520, 360)
            layout = QVBoxLayout(dialog)
            label = QLabel(repository + " · " + row.cells[0] + " · Actions: Write erforderlich")
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            layout.addWidget(label)
            layout.addWidget(QLabel("Branch oder Tag"))
            ref = QLineEdit()
            ref.setPlaceholderText("z. B. main")
            layout.addWidget(ref)
            layout.addWidget(QLabel("Optionale Workflow-Inputs als JSON-Objekt ({} für Standardwerte)"))
            inputs = QPlainTextEdit("{}")
            layout.addWidget(inputs, 1)
            error = QLabel()
            error.setWordWrap(True)
            layout.addWidget(error)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
            start = buttons.addButton("Workflow starten", QDialogButtonBox.ButtonRole.AcceptRole)
            def validate():
                try:
                    value = json.loads(inputs.toPlainText())
                    valid = isinstance(value, dict) and all(type(v) in (str, bool, int, float) for v in value.values())
                except ValueError:
                    valid = False
                error.setText("" if valid else "Ein JSON-Objekt mit Text-, Zahlen- oder Wahrheitswerten eingeben.")
                start.setEnabled(bool(ref.text().strip()) and valid)
            ref.textChanged.connect(validate)
            inputs.textChanged.connect(validate)
            validate()
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.enqueue_detail("github_dispatch", (owner, repository, row.action_id,
                                    ref.text().strip(), json.loads(inputs.toPlainText())))
        elif mode.endswith("_runs"):
            status, conclusion = row.cells[4:6]
            label = "Fehlgeschlagene Jobs wiederholen" if status == "completed" else "Run abbrechen"
            command = "rerun-failed-jobs" if status == "completed" else "cancel"
            answer = QMessageBox.question(self, label,
                repository + " · Run " + str(row.action_id) + " · Versuch " + str(row.action_attempt) +
                "\n" + row.cells[0] + "\n" + label + "?")
            if answer == QMessageBox.StandardButton.Yes:
                self.enqueue_detail("github_run_command", (owner, repository, target[2], row.action_id,
                                    row.action_attempt, status, conclusion, command))

    @Slot()
    def open_actions_attempt(self):
        if not self.detail_query or not self.detail_query[0].endswith("_runs"):
            return
        row = self.selected_detail()
        if row is None or row.action_attempt < 1:
            self.status.setText("Bitte einen Run auswählen.")
            return
        attempt, ok = QInputDialog.getInt(self, "Run-Versuch", "Ausführungsversuch",
                                          row.action_attempt, 1, row.action_attempt)
        if ok:
            mode, target = self.detail_query[:2]
            self.request_detail(mode.removesuffix("_runs") + "_jobs", (*target, row.action_id, attempt), 0)

    @Slot()
    def open_actions_comparison(self):
        if not self.detail_query or not self.detail_query[0].endswith("_runs") or self.write_in_progress():
            return
        selected = self.selected_detail()
        if selected is None or not selected.action_id or not selected.action_attempt:
            self.status.setText(tr("Bitte einen Run auswählen."))
            return
        query = self.detail_query
        account = self.active_account
        candidates = tuple(row for row in self.detail_rows if row.action_id and row.action_attempt and len(row.cells) >= 3)
        labels = [f"Run {row.action_id} · {row.cells[0]} · {row.cells[2][:12]}" for row in candidates]
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Runs / Versuche vergleichen"))
        layout = QVBoxLayout(dialog)
        title = QLabel(f"A: Run {selected.action_id} · {selected.cells[0]}")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(QLabel(tr("Versuch A")))
        first = QComboBox()
        for attempt in range(1, selected.action_attempt + 1):
            first.addItem(str(attempt), attempt)
        first.setCurrentIndex(first.count() - 1)
        layout.addWidget(first)
        layout.addWidget(QLabel(tr("Run B (aktuell geladene Seite)")))
        second = QComboBox()
        for label in labels:
            second.addItem(label)
        second.setCurrentIndex(candidates.index(selected))
        layout.addWidget(second)
        layout.addWidget(QLabel(tr("Versuch B")))
        attempts = QComboBox()
        layout.addWidget(attempts)
        def set_attempts(*_):
            attempts.clear()
            for attempt in range(1, candidates[second.currentIndex()].action_attempt + 1):
                attempts.addItem(str(attempt), attempt)
            attempts.setCurrentIndex(max(0, attempts.count() - (2 if second.currentIndex() == candidates.index(selected) else 1)))
        second.currentIndexChanged.connect(set_attempts)
        set_attempts()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton(tr("Vergleichen"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted and self.detail_query == query and self.active_account == account:
            other = candidates[second.currentIndex()]
            mode, target = query[:2]
            self.request_detail(mode.removesuffix("_runs") + "_comparison",
                (*target, selected.action_id, first.currentData(), selected.cells[2],
                 other.action_id, attempts.currentData(), other.cells[2]), 0)

    @Slot()
    def open_actions_artifacts(self):
        if not self.detail_query or not self.detail_query[0].endswith("_runs"):
            return
        row = self.selected_detail()
        if row is None or not row.action_id or len(row.cells) < 3:
            self.status.setText(tr("Bitte einen Run auswählen."))
            return
        mode, target = self.detail_query[:2]
        self.request_detail(mode.removesuffix("_runs") + "_artifacts",
                            (*target, row.action_id, row.cells[2]), 0)

    @Slot()
    def open_actions_artifact_export(self):
        if self.write_in_progress() or not self.detail_query or not self.detail_query[0].endswith("_artifacts"):
            return
        row = self.selected_detail()
        if row is None or not row.action_id or len(row.cells) != 6:
            self.status.setText(tr("Bitte ein Artefakt auswählen."))
            return
        if row.cells[2] == "expired":
            self.status.setText(tr("Das ausgewählte Artefakt ist abgelaufen."))
            return
        import re
        query = self.detail_query
        account = self.active_account
        name = re.sub(r"[^A-Za-z0-9._-]", "_", row.cells[0])[:120].strip(".") or "artifact"
        path, _ = QFileDialog.getSaveFileName(self, tr("Artefakt speichern"), name + ".zip", tr("ZIP (*.zip)"))
        if path and self.detail_query == query and self.active_account == account and not self.write_in_progress():
            artifact = (row.action_id, row.cells[0], int(row.cells[1]), row.cells[5])
            self.enqueue_detail("github_artifact_export", (query[1], artifact, path))

    @Slot()
    def back_actions(self):
        if not self.detail_query:
            return
        mode, target = self.detail_query[:2]
        if mode.endswith("_comparison"):
            self.request_detail(mode.removesuffix("_comparison") + "_runs", target[:3], 0)
        elif mode.endswith(("_jobs", "_artifacts")):
            self.request_detail(mode.rsplit("_", 1)[0] + "_runs", target[:-2], 0)
        elif mode.endswith("_runs"):
            self.request_detail(mode.removesuffix("_runs") + "_workflows", target[:-1], 0)
        elif mode.endswith("_workflows"):
            self.request_detail("github_private_repositories" if target[0] else "github_repositories",
                                target[0] or target[1].split("/", 1)[0], 0)

    @Slot()
    def refresh_actions(self):
        if self.detail_query:
            self.request_detail(*self.detail_query[:2], self.detail_offset)

    @Slot()
    def show_actions_steps(self):
        row = self.selected_detail()
        if row is None or not row.action_id:
            self.status.setText("Bitte einen Job auswählen.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("GitHub Actions · Job-Schritte")
        dialog.resize(780, 450)
        layout = QVBoxLayout(dialog)
        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        editor.setPlainText("\n".join(row.action_steps) or "Keine Schritte in der API-Antwort.")
        layout.addWidget(editor)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()

    @Slot()
    def open_actions_job_rerun(self):
        if self.write_in_progress() or not self.detail_query or not self.detail_query[0].endswith("_jobs"):
            return
        row = self.selected_detail()
        if row is None or not row.action_id or len(row.cells) < 3:
            self.status.setText(tr("Bitte einen Job auswählen."))
            return
        query = self.detail_query
        account = self.active_account
        offset = self.detail_offset
        actor, repository, workflow, run, attempt = query[1]
        actor = actor or self.github_connection.owner()
        if not actor:
            self.status.setText(tr("Bitte zuerst GitHub verbinden."))
            return
        if row.cells[1] != "completed":
            self.status.setText(tr("Der Job ist noch nicht abgeschlossen."))
            return
        text = (f"{repository} · Run {run} · Versuch {attempt} · Job {row.action_id}\\n"
                + row.cells[0] + "\\n" + tr("GitHub startet den ausgewählten Job und gegebenenfalls abhängige Jobs erneut."))
        if QMessageBox.question(self, tr("Job wiederholen"), text) == QMessageBox.StandardButton.Yes:
            if self.detail_query == query and self.active_account == account and not self.write_in_progress():
                self.enqueue_detail("github_job_rerun", (actor, repository, workflow, run, attempt,
                                    row.action_id, offset, *row.cells[:3]))

    @Slot()
    def open_actions_log(self):
        row = self.selected_detail()
        if row is None or not row.action_id or not self.detail_query:
            self.status.setText("Bitte einen Job auswählen.")
            return
        target = self.detail_query[1]
        self.enqueue_detail("github_job_log", (target[0], target[1], row.action_id))

    def ppa_workspace_target(self):
        if (self.detail_query and self.detail_query[0] == self.view_mode
                and self.view_mode in PPA_WORKSPACE_VIEWS):
            owner, archive = self.detail_query[1]
            return owner, archive
        return None

    def update_ppa_workspace_navigation(self):
        target = self.ppa_workspace_target()
        self.ppa_workspace_nav.setVisible(target is not None)
        self.ppa_workspace_identity.setText("/".join(target) if target else "")
        for mode, button in self.ppa_workspace_buttons.items():
            button.setEnabled(target is not None and mode != self.view_mode)

    def open_ppa_workspace_section(self, mode):
        target = self.ppa_workspace_target()
        if not target or mode not in PPA_WORKSPACE_VIEWS or mode == self.view_mode:
            return
        self.request_detail(mode, target, 0)

    @Slot()
    def open_ppa_repository_links(self):
        if not self.detail_query or self.write_in_progress():
            return
        mode, target = self.detail_query[:2]
        if mode == "team_archives":
            row = self.selected_detail()
            if row is None or not row.cells:
                self.status.setText(tr("Bitte eine PPA auswählen."))
                return
            owner, ppa = target, row.cells[0]
        elif mode in PPA_WORKSPACE_VIEWS and self.ppa_workspace_target() == target:
            owner, ppa = target
        else:
            return
        from .project_profiles import planned_ppa_targets
        planned = planned_ppa_targets(self.settings, self.active_account, owner + "/" + ppa)
        self.request_detail("ppa_repository_links", (owner, ppa, planned), 0)

    @Slot()
    def open_ppa_link_package_status(self):
        if self.write_in_progress() or not self.detail_query or self.detail_query[0] != "ppa_repository_links":
            return
        owner, ppa, _ = self.detail_query[1]
        archive = "https://api.launchpad.net/devel/~" + owner + "/+archive/ubuntu/" + ppa
        row = self.selected_detail()
        if not row or not row.recipe_link or row.archive_link != archive:
            self.status.setText(tr("Bitte ein Rezept auswählen."))
            return
        self.request_detail("team_package_status", (owner, row.recipe_link, archive), 0)

    @Slot()
    def open_ppa_link_github(self):
        if not self.detail_query or self.detail_query[0] != "ppa_repository_links":
            return
        row = self.selected_detail()
        if row and row.github_name:
            self.open_standalone_github(row.github_name)
        else:
            self.status.setText(tr("Keine GitHub-Importquelle nachgewiesen"))

    @Slot()
    def open_selected_ppa_workspace(self):
        if not self.detail_query or self.detail_query[0] != "team_archives":
            return
        row = self.selected_detail()
        if row and row.cells:
            self.request_detail("profile_ppa", (self.detail_query[1], row.cells[0]), 0)
        else:
            self.status.setText(tr("Bitte eine PPA auswählen."))

    @Slot()
    def open_launchpad_bugs(self):
        from .launchpad import LaunchpadBugRow
        if not self.detail_query or self.write_in_progress():
            return
        mode, target = self.detail_query[:2]
        row = self.selected_detail()
        if mode == "lp_bugs":
            if isinstance(row, LaunchpadBugRow):
                self.request_detail("lp_bug_detail", row.bug_identity, 0)
            else:
                self.status.setText(tr("Bitte einen Bug auswählen."))
            return
        if mode in ("lp_bug_detail", "lp_bug_comments"):
            if row is None and mode == "lp_bug_detail" and len(self.detail_rows) == 1:
                row = self.detail_rows[0]
            if row is None or not row.action_steps:
                self.status.setText(tr("Bitte einen Eintrag auswählen."))
                return
            dialog = QDialog(self)
            dialog.setWindowTitle(tr("Beschreibung" if mode == "lp_bug_detail" else "Kommentar"))
            dialog.resize(760, 500)
            layout = QVBoxLayout(dialog)
            text = QPlainTextEdit(row.action_steps[0])
            text.setReadOnly(True)
            layout.addWidget(text)
            close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            close.rejected.connect(dialog.reject)
            layout.addWidget(close)
            dialog.exec()
            return
        if mode == "owned_projects" and row and row.project_name:
            scope = ("project", row.project_name, "open")
        elif mode == "git_repositories" and target:
            scope = ("project", target, "open")
        elif mode == "team_archives" and row and row.cells:
            scope = ("ppa", target + "/" + row.cells[0], "open")
        elif mode in PPA_WORKSPACE_VIEWS and self.ppa_workspace_target() == target:
            scope = ("ppa", "/".join(target), "open")
        elif mode in ("sources", "dashboard", "builds", "binaries") and isinstance(target, str) and target:
            scope = ("ppa", self.active_account + "/" + target, "open")
        else:
            self.status.setText(tr("Bitte ein Launchpad-Projekt oder eine PPA auswählen."))
            return
        self.request_detail("lp_bugs", scope, 0)

    def create_launchpad_bug_dialog(self):
        if self.write_in_progress() or not self.authenticated or not self.detail_query or self.detail_query[0] != "lp_bugs":
            self.status.setText(tr("Bitte zuerst bei Launchpad anmelden und ein Projekt öffnen."))
            return
        kind, value, _ = self.detail_query[1]
        if kind != "project":
            self.status.setText(tr("PPA-Bug-Erstellung über die API noch nicht bestätigt."))
            return
        scope = (self.active_account, self.detail_query)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Projekt-Bug erstellen"))
        dialog.resize(640, 430)
        layout = QVBoxLayout(dialog)
        target = QLabel(value)
        target.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(target)
        layout.addWidget(QLabel(tr("Titel")))
        title = QLineEdit()
        layout.addWidget(title)
        layout.addWidget(QLabel(tr("Beschreibung")))
        body = QPlainTextEdit()
        layout.addWidget(body, 1)
        layout.addWidget(QLabel(tr("Tags (Leerzeichen)")))
        tags = QLineEdit()
        layout.addWidget(tags)
        layout.addWidget(QLabel(tr("Sichtbarkeit")))
        visibility = QComboBox()
        visibility.addItem(tr("Öffentlich"), "Public")
        visibility.addItem(tr("Privat"), "Private")
        layout.addWidget(visibility)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        submit = buttons.addButton(tr("Bug erstellen"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        def update():
            submit.setEnabled(bool(title.text().strip() and body.toPlainText().strip()))
        title.textChanged.connect(update)
        body.textChanged.connect(update)
        update()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        if scope != (self.active_account, self.detail_query) or not self.authenticated or self.write_in_progress():
            return
        self.enqueue_detail("lp_bug_create", ((kind, value),
            {"title": title.text(), "body": body.toPlainText(), "tags": tags.text(), "information_type": visibility.currentData()}))

    def launchpad_bug_command(self, action):
        from .launchpad import LaunchpadBugRow, LAUNCHPAD_BUG_STATES, LAUNCHPAD_BUG_IMPORTANCES, project_bug_milestone_supported
        if self.write_in_progress() or not self.detail_query or self.detail_query[0] != "lp_bug_detail":
            return
        if not self.authenticated:
            self.status.setText(tr("Bitte zuerst bei Launchpad anmelden."))
            return
        if len(self.detail_rows) != 1 or not isinstance(self.detail_rows[0], LaunchpadBugRow):
            return
        row = self.detail_rows[0]
        if action == "milestone" and not project_bug_milestone_supported(row):
            self.status.setText(tr("Meilensteinzuordnung nur für Projekt-Bug-Tasks verfügbar."))
            return
        scope = (self.active_account, self.detail_query)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr({"edit": "Bug bearbeiten", "task": "Status / Zuweisung", "comment": "Kommentar verfassen", "milestone": "Meilenstein zuweisen"}[action]))
        dialog.resize(640, 380)
        layout = QVBoxLayout(dialog)
        target = QLabel("#" + row.cells[1] + " · " + row.cells[0] + "\n" + row.cells[2])
        target.setTextFormat(Qt.TextFormat.PlainText)
        target.setWordWrap(True)
        layout.addWidget(target)
        if action == "edit":
            layout.addWidget(QLabel(tr("Titel")))
            title = QLineEdit(row.cells[0])
            layout.addWidget(title)
            layout.addWidget(QLabel(tr("Tags (durch Leerzeichen getrennt)")))
            tags = QLineEdit(" ".join(row.tags))
            layout.addWidget(tags)
        if action in ("edit", "comment"):
            layout.addWidget(QLabel(tr("Beschreibung" if action == "edit" else "Kommentar")))
            body = QPlainTextEdit(row.action_steps[0] if action == "edit" else "")
            layout.addWidget(body, 1)
        if action == "task":
            layout.addWidget(QLabel(tr("Status")))
            state = QComboBox()
            for value in LAUNCHPAD_BUG_STATES:
                state.addItem(value)
            state.setCurrentText(row.cells[3])
            layout.addWidget(state)
            layout.addWidget(QLabel(tr("Wichtigkeit")))
            importance = QComboBox()
            for value in LAUNCHPAD_BUG_IMPORTANCES:
                importance.addItem(value)
            importance.setCurrentText(row.cells[4])
            layout.addWidget(importance)
            layout.addWidget(QLabel(tr("Launchpad-Benutzername (leer: keine Zuweisung)")))
            assignee = QLineEdit(row.cells[5].removeprefix("~"))
            layout.addWidget(assignee)
        if action == "milestone":
            layout.addWidget(QLabel(tr("Exakter Projekt-Meilensteinname (leer: Zuordnung entfernen)")))
            milestone = QLineEdit(row.cells[6])
            layout.addWidget(milestone)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        submit = buttons.addButton(tr("Speichern"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if action == "edit":
            title.textChanged.connect(lambda value: submit.setEnabled(bool(value.strip())))
        elif action == "comment":
            body.textChanged.connect(lambda: submit.setEnabled(bool(body.toPlainText().strip())))
            submit.setEnabled(False)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        if scope != (self.active_account, self.detail_query) or not self.authenticated or self.write_in_progress():
            return
        if action == "edit":
            fields = {"title": title.text(), "body": body.toPlainText(), "tags": tags.text()}
        elif action == "task":
            fields = {"status": state.currentText(), "importance": importance.currentText(),
                      "assignee": assignee.text().strip()}
        elif action == "milestone":
            fields = {"name": milestone.text()}
        else:
            fields = {"body": body.toPlainText()}
        self.enqueue_detail("lp_bug_write", (row, action, fields))

    @Slot()
    def launchpad_bug_extra(self):
        if not self.detail_query or self.write_in_progress():
            return
        mode, target = self.detail_query[:2]
        if mode == "lp_bugs":
            kind, value, state = target
            self.request_detail("lp_bugs", (kind, value, "all" if state == "open" else "open"), 0)
        elif mode == "lp_bug_detail":
            self.request_detail("lp_bug_comments", target, 0)

    @Slot(int, int)
    def open_git_selection(self, row, column):
        if not self.detail_query:
            return
        mode = self.detail_query[0]
        if mode == "profile_ppa_sources":
            self.open_publication_chain()
            return
        if mode in ("lp_bugs", "lp_bug_detail", "lp_bug_comments"):
            self.open_launchpad_bugs()
            return
        if mode == "ppa_repository_links":
            selected = self.selected_detail()
            if selected and selected.github_name:
                self.open_ppa_link_github()
            elif selected and selected.recipe_link:
                self.open_project_overview()
            return
        if mode in ("team_archives", "team_github", "team_repositories", "team_recipes"):
            selected = self.selected_detail()
            if not selected:
                return
            if mode == "team_archives" and selected.cells:
                self.request_detail("profile_ppa", (self.detail_query[1], selected.cells[0]), 0)
            elif mode == "team_github" and selected.github_name:
                actor = self.detail_query[1][0]
                self.request_detail("github_private_branches" if actor else "github_branches", (actor, selected.github_name) if actor else selected.github_name, 0)
            elif mode == "team_repositories" and selected.repository_link:
                self.open_import_details()
            elif mode == "team_recipes" and selected.recipe_link:
                self.request_detail("team_package_status", self.recipe_project_selection(self.detail_query[1], selected), 0)
            return
        if self.navigation.currentRow() not in GIT_SCOPES:
            return
        if mode == "owned_projects":
            self.open_selected_project()
        elif mode in ("github_repositories", "github_private_repositories"):
            self.open_selected_github_workspace()
        elif mode.startswith("github_") and mode.endswith(("_workflows", "_runs")):
            self.open_actions_selection()
        elif mode.startswith("github_") and mode.endswith(("_jobs", "_comparison")):
            self.show_actions_steps()
        elif mode in ("git_repositories", "personal_repositories"):
            self.open_import_details()
        elif mode == "repository_recipes":
            self.open_repository_recipe_chain()

    @Slot()
    def edit_github_description(self):
        if self.write_in_progress():
            return
        row = self.selected_detail()
        if row is None or not row.github_name:
            QMessageBox.information(self, "Beschreibung bearbeiten", "Bitte zuerst ein GitHub-Repository auswählen.")
            return
        previous = row.cells[1]
        owner = self.github_connection.owner()
        if not owner:
            self.status.setText("Bitte zuerst GitHub verbinden.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("GitHub-Beschreibung bearbeiten")
        dialog.resize(640, 250)
        layout = QVBoxLayout(dialog)
        title = QLabel(row.github_name)
        title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(title)
        editor = QPlainTextEdit(previous)
        layout.addWidget(editor)
        remaining = QLabel()
        layout.addWidget(remaining)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        save = buttons.addButton("Beschreibung speichern", QDialogButtonBox.ButtonRole.AcceptRole)
        def update():
            value = editor.toPlainText().strip()
            count = 350 - len(value)
            remaining.setText(f"{count} Zeichen verbleibend" if count >= 0 else f"{-count} Zeichen zu viel")
            save.setEnabled(count >= 0 and value != previous)
        editor.textChanged.connect(update)
        update()
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.enqueue_detail("github_description", (owner, row.github_name, previous, editor.toPlainText().strip()))

    @Slot()
    def open_context_new(self):
        if self.view_mode == "sources":
            self.open_ppa_creation()
        elif self.view_mode == "recipes":
            self.open_recipe_creation()
        elif self.view_mode in ("owned_projects", "personal_repositories", "git_repositories"):
            self.open_import_creation()
        elif self.view_mode in ("github_repositories", "github_private_repositories"):
            self.new_github_repository()

    @Slot()
    def open_project_assistant(self, *, github="", package_setup=False, repository_link="", dashboard=False):
        if self.write_in_progress():
            return
        if not self.active_account:
            self.status.setText(tr("Bitte zuerst ein Launchpad-Konto laden."))
            return
        if self.project_assistant_dialog is not None:
            self.project_assistant_dialog.raise_()
            return
        if ((self.job is not None and self.job.mode.startswith("project_assistant_"))
                or (self.pending is not None and self.pending[4].startswith("project_assistant_"))):
            self.status.setText("Projektassistent: vorherige Abfrage läuft noch.")
            return
        from .project_assistant_dialog import ProjectAssistantDialog
        row = None if dashboard else (next((r for r in self.detail_rows if r.github_name == github), None)
                                     if github else self.selected_detail())
        if dashboard:
            selected = self.project_profiles.selected
            if (self.view_mode != "home" or not selected or github not in selected.repositories
                    or github.endswith("/*") or "/" not in github):
                return
        elif github and row is None:
            return
        owner = self.github_connection.owner() or self.github_owner.text().strip() or self.active_account
        repository = ""
        if dashboard:
            owner, repository = github.split("/", 1)
        elif row and row.github_name:
            owner, repository = row.github_name.split("/", 1)
        project = "" if dashboard else (row.project_name if row and row.project_name else (self.git_project.text().strip() if self.navigation.currentRow() == 6 else ""))
        import_name = recipe_name = ""
        prefix = f"https://api.launchpad.net/devel/~{self.active_account}/"
        repository_link = repository_link or (row.repository_link if row else "")
        if not dashboard and self.detail_query and self.detail_query[0] == "repository_recipes":
            selection, parent = self.detail_query[1]
            if selection[1]:
                owner, repository = selection[1].split("/", 1)
            repository_link = selection[0]
        if repository_link.startswith(prefix):
            path = repository_link[len(prefix):]
            if "/+git/" in path:
                project, import_name = path.split("/+git/", 1)
        if row and row.recipe_link.startswith(prefix + "+recipe/"):
            recipe_name = row.recipe_link.rsplit("/", 1)[-1]
        preferred = None if dashboard else self.table.item(self.table.currentRow(), 0)
        preferred_archive, preferred_series, preferred_branch = "", (), ""
        if dashboard:
            from .project_profiles import load_package_expectations
            from .package_overview import project_assistant_defaults
            recipe_name, preferred_archive, preferred_series, preferred_branch = project_assistant_defaults(
                load_package_expectations(self.settings, self.active_account, selected), github)
        dashboard_identity = self.home_panel.project_identity if dashboard else None
        attempted = False
        def submit(step, plan, payload):
            nonlocal attempted
            if step == "inspect":
                self.enqueue_detail("project_assistant_inspect", plan)
            else:
                attempted = True
                self.enqueue_detail("project_assistant_write", (plan, step, payload))
        dialog = ProjectAssistantDialog(self.active_account, owner, repository, project, submit, self,
                                        import_name=import_name, recipe_name=recipe_name,
                                        preferred_target=preferred.text() if preferred else "", settings=self.settings,
                                        preferred_archive=preferred_archive, preferred_series=preferred_series,
                                        preferred_branch=preferred_branch, package_setup=package_setup,
                                        description=row.cells[1] if package_setup and row and len(row.cells) > 1 else "")
        self.project_assistant_dialog = dialog
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        def assistant_closed():
            if self.project_assistant_dialog is dialog:
                self.project_assistant_dialog = None
            if dashboard and attempted and self.home_panel.project_identity == dashboard_identity:
                from .repository_links import invalidate_recipe_matches
                invalidate_recipe_matches(self.active_account)
                if self.job is None and self.pending is None:
                    self.refresh_project_repository(github)
                else:
                    self.project_correction_readback = (dashboard_identity, (github,), False)
            if package_setup and not dashboard:
                self.repo_inline_reviews.pop(github, None)
                if self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories"):
                    for index, item in enumerate(self.detail_rows):
                        if item.github_name == github:
                            self.render_inline_package_button(index, item)
                            break
        dialog.finished.connect(assistant_closed)
        dialog.open()
        if package_setup or (repository and project and import_name and recipe_name):
            dialog.send("inspect", advance=True)

    def open_dashboard_package_setup(self, github, target="", branch=""):
        if self.write_in_progress() or not self.active_account:
            return
        if self.project_assistant_dialog is not None:
            self.project_assistant_dialog.raise_()
            return
        selected = self.project_profiles.selected
        standalone = self.view_mode == "github_workspace" and self.github_workspace_repository == github
        if not standalone and (self.view_mode != "home" or selected is None or github not in selected.repositories
                               or github.endswith("/*")):
            return
        from .project_assistant_dialog import PackageSetupDialog
        from .project_profiles import load_package_expectations
        from .package_overview import project_assistant_defaults, project_package_rows
        recipe, archive, series, preferred_branch = project_assistant_defaults(
            load_package_expectations(self.settings, self.active_account, selected), github) if not standalone else ("", "", (), "")
        account = self.active_account
        identity = self.home_panel.project_identity
        source_scope = self.github_workspace_scope if standalone else None
        def context_valid():
            return self.active_account == account and (
                self.view_mode == "github_workspace" and self.github_workspace_scope == source_scope
                and self.github_workspace_repository == github if standalone else self.home_panel.project_identity == identity)
        project_name = selected.projects[0] if not standalone and len(selected.projects) == 1 else ""
        import_name = ""
        # Reuse an unambiguous already observed source/recipe association; the
        # shared plan review will revalidate the exact identities and settings.
        observed = [] if standalone else [row[5] for row in project_package_rows((github,), self.home_panel.project_reviews)
                    if row[5] is not None and row[5].recipe_check == "base_target_confirmed"
                    and (not target or row[5].archive == target)
                    and (not recipe or row[5].name == recipe)]
        unique = {(t.recipe, t.repository, t.archive, t.branch) for t in observed}
        prefix = "https://api.launchpad.net/devel/~" + account + "/"
        if len(unique) == 1:
            recipe_link, repository_link, observed_archive, observed_branch = next(iter(unique))
            if recipe_link.startswith(prefix + "+recipe/") and repository_link.startswith(prefix):
                path = repository_link[len(prefix):]
                if "/+git/" in path:
                    actual_project, actual_import = path.split("/+git/", 1)
                    if not project_name or project_name == actual_project:
                        project_name, import_name = actual_project, actual_import
                        recipe = recipe or recipe_link.rsplit("/", 1)[-1]
                        target = target or (observed_archive if not archive else "")
                        preferred_branch = preferred_branch or observed_branch
                        series = series or tuple(sorted({t.series for t in observed}))
        attempted = False
        def submit(action, payload):
            nonlocal attempted
            if not context_valid():
                dialog.show_error(tr("Konto oder Projekt wurde gewechselt."))
                dialog.busy(False)
                return
            if action in ("sync_version", "sync_import", "sync_build", "sync_continue") and not self.authenticated:
                dialog.show_error(tr("Bitte zuerst bei Launchpad anmelden."))
                dialog.busy(False)
                return
            if action in ("confirm", "advance", "commit_draft", "commit_sync", "sync_version", "sync_import", "sync_build", "sync_continue"):
                attempted = True
            if action in ("commit_draft", "commit_sync"):
                actor = self.github_connection.owner()
                if not actor or self.github_connection.state.state != "connected":
                    dialog.show_error("Bitte GitHub verbinden, um die Paketierung zu committen.")
                    dialog.busy(False)
                    return
                payload = (actor, payload)
            if action in ("review", "review_ai"):
                from .packaging_templates import DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES
                config = self.codex.request() if action == "review_ai" and getattr(self, "codex", None) else None
                payload = (*payload, str(self.settings.value("packaging/template_sources", DEFAULT_SOURCES)),
                           str(self.settings.value("packaging/github_template_sources", DEFAULT_GITHUB_SOURCES)), config)
                action = "review"
            self.enqueue_detail("project_assistant_setup_" + action, payload)
        def open_sync_recipe(action, row):
            if not context_valid() or self.write_in_progress():
                return
            # Explicit navigation takes precedence over the dialog-close
            # refresh. The next view re-reads the exact recipe itself.
            nonlocal attempted
            attempted = False
            dialog.reject()
            if action == "edit":
                self.enqueue_detail("recipe_details", row.recipe_link, source_name=("sync_recipe", row))
            elif action == "import":
                self.enqueue_detail("import_details", row.repository)
            elif action == "status":
                self.request_detail("team_package_status", (account, row.recipe_link, row.archive_link), 0)
            elif action == "history":
                self.request_detail("recipe_builds", row.recipe_link, 0)
            elif action == "build_details" and row.details:
                self.enqueue_detail("build_details", (row.details.link, "recipe"), source_name=("sync_build", row.recipe))
            elif action == "diagnose" and row.failed:
                self.repair_build(row.details.link, "recipe", row.details.log_url, row.recipe)
        dialog = PackageSetupDialog(account, github, submit, self, target=target, open_sync_recipe=open_sync_recipe,
                                    branch=branch or preferred_branch,
                                    project=project_name, import_name=import_name,
                                    recipe=recipe, preferred_series=series, preferred_archive=archive,
                                    codex=getattr(self, "codex", None),
                                    german=resolved_language(self.settings.value("appearance/language", "system", type=str),
                                                             QLocale.system().name()) != "en")
        self.project_assistant_dialog = dialog
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        def closed():
            if self.project_assistant_dialog is dialog:
                self.project_assistant_dialog = None
            if attempted and not standalone and context_valid():
                self.project_correction_readback = (identity, (github,), False)
                if self.job is None and self.pending is None:
                    self.project_correction_readback = None
                    self.refresh_project_repository(github)
        dialog.finished.connect(closed)
        dialog.open()
        dialog.load()

    @Slot()
    def new_github_repository(self):
        if self.write_in_progress():
            return
        owner = self.github_connection.owner()
        if not owner:
            self.status.setText("Zum Erstellen zuerst GitHub-Zugang oben prüfen oder verbinden.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("GitHub-Repository erstellen")
        layout = QVBoxLayout(dialog)
        account = QLabel("Eigentümer: " + owner)
        account.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(account)
        name = QLineEdit()
        description = QLineEdit()
        layout.addWidget(QLabel("Repository-Name"))
        layout.addWidget(name)
        layout.addWidget(QLabel(tr("Beschreibung")))
        layout.addWidget(description)
        visibility = QComboBox()
        visibility.addItem("Privat", True)
        visibility.addItem("Öffentlich", False)
        layout.addWidget(QLabel("Sichtbarkeit"))
        layout.addWidget(visibility)
        init = QCheckBox("Mit README initialisieren")
        layout.addWidget(init)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        create = buttons.addButton("Repository erstellen", QDialogButtonBox.ButtonRole.AcceptRole)
        create.setEnabled(False)
        name.textChanged.connect(lambda value: create.setEnabled(bool(value.strip())))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.enqueue_detail("github_create", (owner, name.text().strip(), description.text(),
                                                 visibility.currentData(), init.isChecked()))

    @Slot()
    def open_github_connection(self):
        if self.write_in_progress():
            return
        default = self.github_connection.state.owner or self.github_owner.text().strip() or self.active_account or ""
        owner, ok = QInputDialog.getText(self, "GitHub-Konto", "GitHub-Benutzername:",
                                         QLineEdit.EchoMode.Normal, default)
        owner = owner.strip().casefold()
        if not ok or not owner:
            return
        token, ok = QInputDialog.getText(self, "GitHub-Zugang",
            "Vorhandenen Zugang verwenden: Feld leer lassen und OK wählen.\n"
            "Neuer Token: Fine-grained Personal Access Token mit Zugriff auf gewünschte Repositories. "
            "Für Updates zusätzlich hotzenplotz5/launchpad-desktop und Actions: Read. "
            "Token nur lokal eingeben.", QLineEdit.EchoMode.Password)
        if not ok:
            return
        if not token.strip():
            self.github_connection.request(owner)
            return
        if self.github_log_dialog is not None:
            self.github_log_dialog.close()
        self.enqueue_detail("github_connect", (owner, token.strip()))

    @Slot()
    def disconnect_github(self):
        if self.write_in_progress():
            return
        owner = self.github_connection.state.owner
        if owner:
            if self.github_log_dialog is not None:
                self.github_log_dialog.close()
            if self.detail_query and self.detail_query[0].startswith("github_private_"):
                self.clear_details()
                self.set_view("github_repositories")
            self.enqueue_detail("github_disconnect", owner)

    def sort_branch_page(self, *_):
        if not self.detail_query or self.detail_query[0] not in ("github_branches", "github_private_branches"):
            return
        from .git_discovery import BRANCH_DATE_HEADER, sort_branch_rows
        mode = self.detail_query[0]
        if not self.detail_rows or any(len(row.cells) != 4 for row in self.detail_rows):
            return
        self.detail_rows = sort_branch_rows(self.detail_rows, self.branch_sort.currentData(), cells=lambda row: row.cells)
        self.result_table.render(mode, ("Branch", "HEAD-Commit", "Geschützt", BRANCH_DATE_HEADER),
                                 [row.cells for row in self.detail_rows],
                                 [("branch", row.cells[0], row.cells[1]) for row in self.detail_rows])
        self.filter_git_page()

    def sort_package_page(self, *_):
        if not self.detail_query or self.detail_query[0] not in ("github_repositories", "github_private_repositories", "team_recipes") or not self.package_page_headers:
            return
        mode = self.detail_query[0]
        order = self.package_sort.currentData()
        rows = self.package_page_rows
        if order in ("asc", "desc"):
            rows = tuple(sorted(rows, key=lambda row: row.cells[0].casefold(), reverse=order == "desc"))
        self.detail_rows = rows
        headers = self.package_page_headers
        self.result_table.render(mode, (headers[0], "Launchpad-Paket", *headers[1:], "Geprüfte Ziele / Version", "Letzte Prüfung (UTC)"),
                                 [(row.cells[0], "", *row.cells[1:], "", "") for row in rows],
                                 [detail_identity(mode, row) for row in rows])
        for index, row in enumerate(rows):
            self.render_inline_package_button(index, row)
        self.update_page_buttons()
        self.update_project_package_summary()

    def update_project_package_summary(self):
        if not self.detail_query or not self.detail_query[2].startswith("project:"):
            return
        from .package_refresh import package_status_stale
        counts = dict(package_current=0, available=0, failed=0, building=0, unknown=0, unmapped=0)
        for row in self.detail_rows:
            key = self.package_row_key(row)
            review = self.repo_inline_reviews.get(key)
            cached = self.repo_cached_statuses.get(key)
            state = review.state if review else cached[0] if cached and not cached[2] and not package_status_stale(cached[0], cached[1]) else "unknown"
            counts[state if state in counts else "unknown"] += 1
        name = json.loads(self.detail_query[2].removeprefix("project:"))[0]
        unit = "Rezepte" if self.detail_query[0] == "team_recipes" else "Repositories"
        self.page_heading.setText(f"{name} · {len(self.detail_rows)} {unit} | ✓ {counts['package_current']} aktuell · ↑ {counts['available']} Updates · ✗ {counts['failed']} Fehler · {counts['building']} Builds · {counts['unknown']} unbestätigt · {counts['unmapped']} ohne Zuordnung")

    def filter_git_page(self, *_):
        if self.view_mode in ("sources", "recipes", "profile_ppa_sources", "profile_ppa_binaries"):
            if not self.detail_query or self.detail_query[0] != self.view_mode:
                return
            rows = ([(p.name, p.version, p.series, p.pocket, p.status) for p in self.source_rows]
                    if self.view_mode == "sources" else [row.cells for row in self.detail_rows])
            self.result_table.filter_page(self.git_search.text(), rows)
            return
        if self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories", "team_recipes"):
            for index, row in enumerate(self.detail_rows):
                self.filter_package_row(index, row)
            return
        if self.navigation.currentRow() not in GIT_SCOPES:
            return
        self.result_table.filter_page(self.git_search.text(), [row.cells for row in self.detail_rows])

    def filter_package_row(self, index, row):
        from .package_refresh import package_list_matches
        key = self.package_row_key(row)
        review = self.repo_inline_reviews.get(key)
        cached = self.repo_cached_statuses.get(key)
        state = review.state if review else cached[0] if cached else "unchecked"
        can_setup = bool(review and self.detail_query[0] != "team_recipes" and
                         review.state == "unknown" and not review.page.rows and review.page.repository_link)
        visible = package_list_matches(row.cells[0], state, self.package_filter.currentData(),
                                       self.git_search.text(), can_setup)
        self.sources.setRowHidden(index, not visible)
        if not visible and self.sources.currentRow() == index:
            self.result_table.clear_selection()

    @Slot()
    def open_git_project(self):
        if self.write_in_progress():
            return
        project = self.git_project.text().strip()
        if not project:
            self.generation += 1
            self.pending = None
            if self.job is not None and not self.account_job_active():
                self.job.cancelled.set()
            self.clear_details()
            self.detail_title.setText("Git-Importe")
            self.status.setText("Launchpad-Projektname eingeben oder Repository-Pfad öffnen.")
            return
        self.settings.setValue("git_project", project)
        self.request_detail("git_repositories", project, 0)

    @Slot()
    def open_github_archive(self):
        if self.write_in_progress():
            return
        row = self.selected_detail()
        if row is None or not row.github_name or row.cells[5] not in ("Aktiv", "Archiviert"):
            self.status.setText(tr("Bitte ein GitHub-Repository auswählen."))
            return
        actor = self.github_connection.owner()
        if not actor:
            self.status.setText(tr("Bitte zuerst GitHub verbinden."))
            return
        previous = row.cells[5] == "Archiviert"
        title = tr("Repository reaktivieren") if previous else tr("Repository archivieren")
        explanation = (tr("Das Repository wird wieder bearbeitbar, soweit deine Rechte dies erlauben.") if previous else
                       tr("Das Repository bleibt erhalten, wird aber schreibgeschützt. Die Archivierung kann aufgehoben werden."))
        if QMessageBox.question(self, title, row.github_name + "\n\n" + explanation,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.enqueue_detail("github_archive", (actor, row.github_name, previous, not previous))

    @Slot()
    def open_repository_delete(self):
        if self.write_in_progress():
            return
        row = self.selected_detail()
        if row is None:
            self.status.setText("Bitte ein Repository auswählen.")
            return
        if row.github_name:
            owner = self.github_connection.owner()
            if not owner:
                self.status.setText("Bitte zuerst GitHub verbinden.")
                return
            self.enqueue_detail("repository_delete_preview", ("github", owner, row.github_name))
        elif row.repository_link and self.authenticated:
            self.enqueue_detail("repository_delete_preview", ("launchpad", self.active_account, row.repository_link))
        else:
            self.status.setText("Zum Löschen bitte zuerst Launchpad anmelden und ein Repository auswählen.")

    def confirm_repository_delete(self, before):
        if not before.allowed:
            QMessageBox.information(self, "Repository löschen", "Löschung laut API derzeit nicht möglich. Berechtigungen oder Repository-Zustand prüfen.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Repository löschen")
        layout = QVBoxLayout(dialog)
        warning = QLabel(before.provider + " · " + before.name + "\n" + before.warning)
        warning.setTextFormat(Qt.TextFormat.PlainText)
        warning.setWordWrap(True)
        layout.addWidget(warning)
        check = QCheckBox("Ich habe die Konsequenzen verstanden.")
        layout.addWidget(check)
        layout.addWidget(QLabel("Vollständigen Repository-Namen eingeben:"))
        name = QLineEdit()
        layout.addWidget(name)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        delete = buttons.addButton("Repository löschen", QDialogButtonBox.ButtonRole.DestructiveRole)
        def update():
            delete.setEnabled(check.isChecked() and name.text() == before.name)
        check.toggled.connect(update)
        name.textChanged.connect(update)
        delete.clicked.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        update()
        if dialog.exec() == QDialog.DialogCode.Accepted and QMessageBox.warning(self, "Endgültig löschen?",
                before.provider + " · " + before.name + "\nDieses Repository jetzt tatsächlich löschen?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.enqueue_detail("repository_delete", before)

    @Slot()
    def open_package_batch(self):
        if self.job is not None or self.pending is not None or not self.authenticated or not self.detail_query:
            return
        mode, owner = self.detail_query[:2]
        if mode not in ("github_repositories", "github_private_repositories", "team_recipes"):
            return
        owner = owner if mode == "team_recipes" else self.active_account
        targets = tuple(dict.fromkeys(target.reviewed
            for index, row in enumerate(self.detail_rows) if not self.sources.isRowHidden(index)
            for review in (self.repo_inline_reviews.get(self.package_row_key(row)),) if review
            for target in review.actionable))
        if not targets:
            self.status.setText("Zuerst Paketstände prüfen.")
            return
        self.show_package_batch_dialog(owner, targets)

    def show_package_batch_dialog(self, owner, targets, *, select_all=False):
        dialog = QDialog(self)
        dialog.setWindowTitle("Pakete gesammelt aktualisieren")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Ziele einzeln auswählen (bis zu 50) · Import/Build wird je Ziel erneut geprüft."))
        choices = QListWidget()
        for target in targets:
            item = QListWidgetItem(target.target + "\nGitHub: " + target.github + " · " + target.branch)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if select_all and len(targets) <= PAGE_SIZE else Qt.CheckState.Unchecked)
            choices.addItem(item)
        layout.addWidget(choices)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        send = buttons.addButton("Ausgewählte aktualisieren", QDialogButtonBox.ButtonRole.AcceptRole)
        send.setEnabled(select_all and 0 < len(targets) <= PAGE_SIZE)
        choices.itemChanged.connect(lambda _: send.setEnabled(0 < sum(
            choices.item(i).checkState() == Qt.CheckState.Checked for i in range(choices.count())) <= PAGE_SIZE))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.resize(720, 440)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            selected = tuple(t for i, t in enumerate(targets) if choices.item(i).checkState() == Qt.CheckState.Checked)
            if selected:
                self.enqueue_detail("package_refresh_batch_write", (owner, selected))

    def recipe_project_selection(self, owner, row):
        selection = (owner, row.recipe_link)
        if self.detail_query and self.detail_query[2].startswith("project:") and row.archive_link:
            selection += (row.archive_link,)
        return selection

    def package_row_key(self, row):
        return row.recipe_link if self.detail_query and self.detail_query[0] == "team_recipes" else row.github_name

    @Slot()
    def compare_repository_page(self):
        if self.job is not None and self.job.mode in ("repository_compare_batch", "team_compare_batch"):
            self.job.cancelled.set()
            self.status.setText(tr("Vergleich wird abgebrochen …"))
            return
        if self.job is not None or self.pending is not None or not self.detail_query:
            return
        mode, owner = self.detail_query[:2]
        if mode not in ("github_repositories", "github_private_repositories", "team_recipes"):
            return
        from .package_refresh import package_selection, package_status_stale
        selections = []
        for index, row in enumerate(self.detail_rows):
            key = self.package_row_key(row)
            if not key:
                continue
            review = self.repo_inline_reviews.get(key)
            source = "" if mode == "team_recipes" else (review.page.repository_link if review and review.page.repository_link else
                      read_association(self.settings, (self.active_account, owner, row.github_name)))
            cached = self.repo_cached_statuses.get(key)
            if review and not package_status_stale(review.state, review.checked_at):
                continue
            if not review and cached and not cached[2] and not package_status_stale(cached[0], cached[1]):
                continue
            selections.append(self.recipe_project_selection(owner, row) if mode == "team_recipes" else package_selection(row, source))
        if selections:
            self.enqueue_detail("team_compare_batch" if mode == "team_recipes" else "repository_compare_batch", tuple(selections[:PAGE_SIZE]))
        else:
            self.status.setText("Keine offenen Paketprüfungen. Einzelne Pakete können erneut geprüft werden.")

    def render_inline_package_button(self, index, row):
        from .package_refresh import COMPARISON_LABELS
        key = self.package_row_key(row)
        review = self.repo_inline_reviews.get(key)
        button = QPushButton(tr("Vergleichen"), self.sources)
        button.setObjectName("inlinePackageRefresh")
        cached = self.repo_cached_statuses.get(key)
        if review is None and cached:
            state, checked, stale = cached
            button.setText(tr("Zuletzt") + ": " + tr(COMPARISON_LABELS[state][1]))
            if state == "package_current" and not stale:
                button.setText("✓ " + tr("Aktuell") + " · " + tr("Zuletzt"))
                button.setStyleSheet("QPushButton { background-color: #218648; color: white; }")
            button.setToolTip("Letzte Prüfung (UTC): " + checked + "\nGespeicherter Stand; Klick prüft erneut.")
        if review is not None:
            button.setText(tr(COMPARISON_LABELS[review.state][1]))
            button.setToolTip(review.page.summary)
            if review.state == "available":
                button.setText(tr("Aktualisieren"))
                from .package_refresh import package_source_states
                if any(target["state"] == "failed" for target in package_source_states(review)):
                    button.setText(tr("Aktualisieren") + " · ⚠ " + tr("Buildfehler"))
                button.setStyleSheet("QPushButton { background-color: #1264cf; color: white; }"
                                     "QPushButton:disabled { background-color: #777; }")
            elif review.state == "package_current":
                button.setText("✓ " + tr("Aktuell"))
                button.setStyleSheet("QPushButton { background-color: #218648; color: white; }")
            elif review.state == "import_current":
                button.setStyleSheet("QPushButton { background-color: #666; color: white; }")
            elif review.state == "failed":
                button.setText("✗ " + tr("Build fehlgeschlagen"))
                button.setStyleSheet("QPushButton { background-color: #a82f36; color: white; }")
            elif self.detail_query[0] != "team_recipes" and (review.state == "unmapped" or (review.state == "unknown" and not review.page.rows and review.page.repository_link)):
                button.setText(tr("Paket einrichten"))
                button.setStyleSheet("QPushButton { background-color: #2163b5; color: white; }")
                button.setToolTip(tr("Vorhandene Ressourcen prüfen und fehlende Launchpad-Schritte einzeln einrichten.") + "\n" + review.page.summary)
        if review is not None and review.checked_at:
            button.setToolTip(button.toolTip() + "\nLetzte Prüfung (UTC): " + review.checked_at)
        button.clicked.connect(lambda checked=False, name=key: self.inline_package_action(name))
        self.sources.setCellWidget(index, 1, button)
        from .package_refresh import package_target_summary
        summary = package_target_summary(review)
        checked = review.checked_at if review else cached[1] if cached else ""
        if cached and review is None and cached[2]:
            checked += " · " + tr("erneut prüfen")
        for column, value in ((self.sources.columnCount() - 2, summary),
                              (self.sources.columnCount() - 1, checked)):
            item = QTableWidgetItem(value)
            item.setToolTip(value)
            self.sources.setItem(index, column, item)
        self.filter_package_row(index, row)

    def inline_package_action(self, github):
        ready = (self.job is not None and self.job.mode in ("repository_compare_batch", "team_compare_batch")
                 and github in getattr(self.job, "completed_names", ()))
        if (self.job is not None and not ready) or self.pending is not None or not self.detail_query:
            return
        mode, owner = self.detail_query[:2]
        if mode not in ("github_repositories", "github_private_repositories", "team_recipes"):
            return
        if not any(self.package_row_key(r) == github for r in self.detail_rows):
            return
        review = self.repo_inline_reviews.get(github)
        if mode == "team_recipes":
            selection = self.recipe_project_selection(owner, next(r for r in self.detail_rows if r.recipe_link == github))
            if review and review.single and self.authenticated:
                before = review.single.reviewed
                if QMessageBox.question(self, "Paket aktualisieren", before.target + "\nGitHub-Branch: " + before.branch) == QMessageBox.StandardButton.Yes:
                    self.repo_inline_reviews.pop(github, None)
                    self.repo_cached_statuses.pop(github, None)
                    self.enqueue_detail("package_refresh_write", (owner, before))
            elif review and review.page.rows:
                self.request_detail("team_package_status", selection, 0)
            else:
                self.enqueue_detail("team_compare_inline", selection)
            return
        source = read_association(self.settings, (self.active_account, owner, github))
        if review and review.page.repository_link:
            source = review.page.repository_link
        if review and review.state == "available" and review.single and self.authenticated:
            before = review.single.reviewed
            if QMessageBox.question(self, "Paket aktualisieren", before.target + "\nGitHub-Branch: " + before.branch) == QMessageBox.StandardButton.Yes:
                self.repo_inline_reviews.pop(github, None)
                self.enqueue_detail("package_refresh_write", before)
            return
        if review and (review.state == "choose" or (review.state == "available" and not review.single)):
            self.request_detail("repository_refresh", ((source, github), (mode, owner, self.detail_offset), ""), 0)
            return
        if review and review.state == "available" and not self.authenticated:
            self.status.setText("Bitte zuerst bei Launchpad anmelden.")
            return
        if review and (review.state == "unmapped" or (review.state == "unknown" and not review.page.rows and review.page.repository_link)):
            self.open_project_assistant(github=github, package_setup=True, repository_link=review.page.repository_link)
            return
        self.repo_inline_reviews.pop(github, None)
        from .package_refresh import package_selection
        row = next(r for r in self.detail_rows if r.github_name == github)
        self.enqueue_detail("repository_compare_inline", package_selection(row, source))

    @Slot()
    def update_package_status_action(self):
        if getattr(self, "view_mode", "") not in ("repository_refresh", "team_package_status"):
            return
        from .package_refresh import RefreshRow, package_stage_summary
        row = self.selected_detail()
        target = row.reviewed if isinstance(row, RefreshRow) else None
        self.repo_package_refresh.setText(package_status_action(target)
            if target else tr("Paket aktualisieren"))
        if target:
            german = resolved_language(self.settings.value("appearance/language", "system", type=str),
                                       QLocale.system().name()) != "en"
            self.description.setText(package_stage_summary(target, german))
            self.description.show()
        elif self._package_status_summary:
            self.description.setText(tr("Ziel auswählen und nächste Aktion verwenden. Technische Details sind separat verfügbar."))

    @Slot()
    def show_package_status_technical(self):
        if self.view_mode not in ("repository_refresh", "team_package_status"):
            return
        from .package_refresh import RefreshRow, package_chain_summary
        row = self.selected_detail()
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Technische Paketdetails"))
        dialog.resize(780, 520)
        layout = QVBoxLayout(dialog)
        raw = QPlainTextEdit()
        raw.setReadOnly(True)
        blocks = []
        if isinstance(row, RefreshRow) and row.reviewed:
            target = row.reviewed
            blocks.append(target.target + "\n" + "\n".join(label + ": " + value for label, value in package_chain_summary(target)))
            blocks.append("\n".join(row.cells))
            if target.evidence:
                blocks.append(target.evidence)
        blocks.append(self._package_status_summary)
        raw.setPlainText("\n\n".join(blocks))
        layout.addWidget(raw, 1)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        dialog.exec()

    @Slot()
    def open_package_refresh(self):
        from .package_refresh import RefreshRow, ACTIONABLE
        if self.write_in_progress() or not self.detail_query:
            return
        row = self.selected_detail()
        mode, target = self.detail_query[:2]
        if row is None:
            self.status.setText("Bitte ein Repository oder Rezeptziel auswählen.")
            return
        if mode in ("github_repositories", "github_private_repositories") and row.github_name:
            self.inline_package_action(row.github_name)
        elif mode == "team_recipes" and row.recipe_link:
            self.inline_package_action(row.recipe_link)
        elif mode == "team_package_status":
            if isinstance(row, RefreshRow) and row.reviewed:
                before = row.reviewed
                if not self.authenticated or before.state not in ACTIONABLE:
                    self.status.setText("Kein bestätigter Aktualisierungsbedarf oder Anmeldung fehlt.")
                    return
                if QMessageBox.question(self, "Paket aktualisieren", before.target + "\nGitHub-Branch: " + before.branch) == QMessageBox.StandardButton.Yes:
                    self.enqueue_detail("package_refresh_write", (target[0], before))
        elif mode == "repository_refresh":
            if isinstance(row, RefreshRow) and row.reviewed:
                before = row.reviewed
                if not self.authenticated or before.state not in ACTIONABLE:
                    self.status.setText("Kein bestätigter Aktualisierungsbedarf oder Anmeldung fehlt.")
                    return
                if QMessageBox.question(self, "Paket aktualisieren", before.target + "\nGitHub-Branch: " + before.branch) == QMessageBox.StandardButton.Yes:
                    self.enqueue_detail("package_refresh_write", before)
            elif row.recipe_link:
                selection, parent, _ = target
                repository = selection[0] or row.repository_link
                if not repository:
                    self.status.setText("Bitte zuerst die Launchpad-Zuordnung bestätigen.")
                    return
                self.request_detail("repository_refresh", ((repository, selection[1]), parent, row.recipe_link), 0)

    @Slot()
    def open_repository_recipes(self):
        self._open_repository_recipes(edit=False)

    @Slot()
    def open_repository_mapping(self):
        self._open_repository_recipes(edit=True)

    def _open_repository_recipes(self, edit):
        if self.write_in_progress() or not self.detail_query:
            return
        if edit and self.detail_query[0] == "repository_recipes":
            selection, parent = self.detail_query[1]
            source, github = selection
            if github:
                self.edit_repository_path(github, parent, source)
            return
        row = self.selected_detail()
        if row is None:
            self.status.setText("Bitte ein Git-Repository auswählen.")
            return
        mode, target = self.detail_query[:2]
        if mode not in ("git_repositories", "personal_repositories", "github_repositories", "github_private_repositories"):
            return
        source = row.repository_link
        github = row.github_name
        if github:
            identity = (self.active_account, target, github)
            saved = read_association(self.settings, identity)
            source = saved
            if edit:
                self.edit_repository_path(github, (mode, target, self.detail_offset), source)
                return
        if not source and not github:
            self.status.setText("Keine Launchpad-Repository-Referenz vorhanden.")
            return
        selection = (source.strip(), github)
        parent = (mode, target, self.detail_offset)
        self.request_detail("repository_recipes", (selection, parent), 0)

    def edit_repository_path(self, github, parent, source):
        identity = (self.active_account, parent[1], github)
        source, ok = QInputDialog.getText(self, "Launchpad-Zuordnung prüfen",
            "Launchpad-Repository-Pfad, z. B. ~owner/project/+git/name. "
            "Die Import-URL wird geprüft. Leeres Feld + OK vergisst die lokale Zuordnung.",
            QLineEdit.EchoMode.Normal, source)
        if not ok:
            return
        if not source.strip():
            forget_association(self.settings, identity)
            self.status.setText("Lokale Zuordnung vergessen. Remote-Daten unverändert.")
            return
        self.request_detail("repository_recipes", ((source.strip(), github), parent), 0)

    @Slot()
    def remember_repository_mapping(self):
        if self.write_in_progress() or not self.detail_query or self.detail_query[0] != "repository_recipes":
            return
        if self.repo_mapping_candidate is None:
            self.status.setText("Bitte zuerst die Launchpad-Zuordnung laden.")
            return
        identity, link = self.repo_mapping_candidate
        try:
            save_association(self.settings, identity, link)
        except Exception as exc:
            self.status.setText("Lokale Zuordnung konnte nicht gespeichert werden: " + type(exc).__name__)
            return
        self.status.setText("Lokale Auswahl gespeichert. Import-URL wird bei jedem Aufruf erneut geprüft.")

    @Slot()
    def open_repository_recipe_ppa(self, *, status=False):
        if (self.write_in_progress() or not self.detail_query
                or self.view_mode != "repository_recipes" or self.detail_query[0] != "repository_recipes"):
            return
        from .repository_links import observed_recipe_target
        row = self.selected_detail()
        target = observed_recipe_target(row) if row else None
        if target is None:
            self.status.setText(tr("Kein bestätigtes Rezeptziel ausgewählt."))
            return
        owner, ppa, recipe_owner = target
        if status:
            self.request_detail("team_package_status", (recipe_owner, row.recipe_link, row.archive_link), 0)
        else:
            self.request_detail("profile_ppa", (owner, ppa), 0)

    @Slot()
    def open_repository_recipe_chain(self):
        if not self.detail_query or self.detail_query[0] != "repository_recipes":
            return
        row = self.selected_detail()
        if row is None or not row.recipe_link:
            self.status.setText("Bitte ein assoziiertes Rezept auswählen.")
            return
        from .project_profiles import planned_repository_targets
        parent = self.detail_query[1]
        repository = parent[0][1]
        planned = planned_repository_targets(self.settings, self.active_account, repository) if repository else ()
        self.request_detail("repository_recipe_project", (row.recipe_link, parent, self.detail_offset, planned), 0)

    @Slot()
    def back_repository_recipes(self):
        if not self.detail_query:
            return
        mode, target = self.detail_query[:2]
        if mode == "repository_recipe_project":
            self.request_detail("repository_recipes", target[1], target[2])
        elif mode in ("repository_recipes", "repository_refresh"):
            repository = target[0][1]
            if self.navigation_history and self.navigation_history[-1] == (
                    self.home_preview_scope(), ("github_workspace", repository, 0)):
                self.navigate_back()
            else:
                self.request_detail(*target[1])

    @Slot()
    def refresh_repository_recipes(self):
        if self.detail_query and self.detail_query[0] in ("repository_recipes", "repository_recipe_project", "repository_refresh"):
            self.request_detail(*self.detail_query[:2], self.detail_offset)

    @Slot()
    def open_import_details(self):
        row = self.selected_detail()
        if row is None or not row.repository_link:
            self.status.setText("Bitte ein Git-Repository auswählen.")
            return
        self.enqueue_detail("import_details", row.repository_link)

    @Slot()
    def open_import_path(self):
        if self.active_account is None:
            self.status.setText(tr("Bitte zuerst ein Launchpad-Konto laden."))
            return
        path, ok = QInputDialog.getText(self, "Launchpad-Git-Repository",
                                       "Repository-Pfad, z. B. ~owner/project/+git/name")
        if ok and path.strip():
            self.enqueue_detail("import_path", path.strip())

    @Slot()
    def open_import_creation(self):
        if not self.authenticated:
            self.status.setText("Zum Erstellen bitte zuerst anmelden.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Git-Import erstellen"))
        dialog.resize(640, 280)
        layout = QVBoxLayout(dialog)
        selected = self.selected_detail()
        if selected and selected.github_name and not selected.github_clone_url:
            self.status.setText("Private GitHub-Repositories können nicht als öffentlicher Git-Import verwendet werden.")
            return
        project_name = (self.detail_query[1] if self.detail_query and self.view_mode == "git_repositories"
                        and self.detail_query[0] == "git_repositories" else
                        selected.project_name if selected and selected.project_name else self.git_project.text().strip())
        project = QLineEdit(project_name)
        name = QLineEdit(selected.github_name.rsplit("/", 1)[-1] if selected and selected.github_name else "")
        url = QLineEdit(selected.github_clone_url if selected and selected.github_name else "")
        url.setPlaceholderText("https://github.com/owner/repository.git")
        for label, field in (("Launchpad-Projekt", project), ("Neuer Repository-Name", name),
                             ("Öffentliche Git-Quell-URL ohne Zugangsdaten", url)):
            layout.addWidget(QLabel(label))
            layout.addWidget(field)
        owner = QLabel("Eigentümer: " + self.active_account)
        owner.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(owner)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        create = buttons.addButton("Import erstellen", QDialogButtonBox.ButtonRole.AcceptRole)
        def update():
            create.setEnabled(all(field.text().strip() for field in (project, name, url)))
        for field in (project, name, url):
            field.textChanged.connect(update)
        update()
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.enqueue_detail("create_import", CreateImport(project.text().strip(), name.text().strip(), url.text().strip()))

    def show_import_details(self, details, outcome=""):
        dialog = QDialog(self)
        dialog.setWindowTitle("Git-Importdetails")
        dialog.resize(780, 420)
        layout = QVBoxLayout(dialog)
        fields = QPlainTextEdit()
        fields.setReadOnly(True)
        fields.setPlainText("\n".join((
            "Repository: " + details.name,
            "Quelle: " + (details.source_url or "Kein Import verknüpft"),
            "Standardbranch: " + details.branch,
            "Review-Status: " + (details.review_status or "Nicht anwendbar"),
            "Letzter erfolgreicher Import: " + (details.last_success or "Nicht bekannt"),
            "Repository-Link: " + details.web_link,
        )))
        layout.addWidget(fields, 1)
        notices = {
            "accepted": "Anfrage angenommen oder bereits vorgemerkt. Ein erfolgreicher neuer Import ist noch nicht bestätigt.",
            "running": "HTTP 400: Import läuft bereits (CodeImportAlreadyRunning).",
            "not_reviewed": "HTTP 400: Import nicht im Review-Status Reviewed (CodeImportNotInReviewedState).",
            "created": "Import-Ressource von Launchpad bestätigt; Review und erfolgreicher Import sind davon getrennt.",
        }
        notice = QLabel(notices.get(outcome, "Der Review-Status ist kein Nachweis für einen gerade laufenden Import."))
        notice.setWordWrap(True)
        layout.addWidget(notice)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        request = buttons.addButton("Import anfordern", QDialogButtonBox.ButtonRole.ActionRole)
        request.setEnabled(self.authenticated and bool(details.link) and details.review_status == "Reviewed" and outcome not in ("accepted", "running", "not_reviewed"))
        refresh = buttons.addButton("Status neu laden", QDialogButtonBox.ButtonRole.ActionRole)
        request.clicked.connect(lambda: dialog.done(2))
        refresh.clicked.connect(lambda: dialog.done(3))
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        choice = dialog.exec()
        if choice == 2:
            self.enqueue_detail("request_import", details)
        elif choice == 3:
            self.enqueue_detail("import_details", details.repository)

    @Slot()
    def open_recipe_editor(self):
        row = self.selected_detail()
        if row is None or not row.recipe_link:
            self.status.setText("Bitte ein Rezept in der Rezeptliste auswählen.")
            return
        self.enqueue_detail("recipe_details", row.recipe_link)

    def show_recipe_editor(self, details, project_identity=None, sync_row=None):
        embedded = project_identity is not None
        if embedded:
            previous = self.home_panel.recipe_page
            if previous is not None:
                if previous.recipe_identity == (project_identity, details.link):
                    self.home_panel.project_tabs.setCurrentWidget(previous)
                    return
                if previous.has_edits() and QMessageBox.question(
                        self, tr("Änderungen verwerfen?"), tr("Nicht gespeicherte Rezeptänderungen verwerfen?"),
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    self.home_panel.project_tabs.setCurrentWidget(previous)
                    return
        account = self.active_account
        def same_context():
            return (self.active_account == account and (not embedded or
                    (self.view_mode == "home" and self.home_panel.project_identity == project_identity)))
        dialog = QDialog(self)
        dialog.setWindowTitle("Rezeptdetails / Daily-Ziel-PPA")
        dialog.resize(780, 560)
        layout = QVBoxLayout(dialog)
        title = QLabel(details.name)
        title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(title)
        old = QLabel("Bisheriges Daily-Ziel: " + (details.current_target or "Keines"))
        old.setTextFormat(Qt.TextFormat.PlainText)
        old.setWordWrap(True)
        layout.addWidget(old)
        layout.addWidget(QLabel("Daily-Build aktiv: " + ("Ja" if details.daily else "Nein")))
        combo = QComboBox()
        combo.addItem("Ziel unverändert lassen", details.current_target)
        for target in details.targets:
            if target.link != details.current_target:
                combo.addItem(target.name, target.link)
        layout.addWidget(QLabel("Neues Daily-Ziel-PPA:"))
        layout.addWidget(combo)
        editor = QPlainTextEdit(details.text)
        editor.setReadOnly(not self.authenticated)
        layout.addWidget(QLabel("Rezepttext"))
        if sync_row is not None:
            from .packaging_draft import applicable_sync_version
            proposed = applicable_sync_version(sync_row, details)
            if proposed:
                suggestion = QPushButton(tr("Versionsvorschlag übernehmen: ") + proposed.splitlines()[0])
                suggestion.setEnabled(self.authenticated)
                suggestion.clicked.connect(lambda: editor.setPlainText(proposed))
                layout.addWidget(suggestion)
            else:
                hint = QLabel(tr("Kein unveränderter Versionsvorschlag verfügbar. Rezept manuell prüfen."))
                hint.setWordWrap(True)
                layout.addWidget(hint)
        layout.addWidget(editor, 1)
        if getattr(details, "component_notes", ()):
            layout.addWidget(QLabel(tr("Rezeptprüfung · geladener Stand, keine Build-Garantie")))
            findings = QPlainTextEdit("\n".join(details.component_notes))
            findings.setReadOnly(True)
            findings.setMaximumHeight(125)
            layout.addWidget(findings)
        notice = QLabel("Ziel und Rezepttext werden separat gespeichert. Bereits veröffentlichte Pakete bleiben unverändert.")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        if not self.authenticated:
            layout.addWidget(QLabel("Zum Speichern zuerst über Anmelden verbinden."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        save = buttons.addButton("Ziel-PPA speichern", QDialogButtonBox.ButtonRole.AcceptRole)
        def update_save():
            save.setEnabled(same_context() and self.authenticated and combo.currentData() != details.current_target)
        save_text = buttons.addButton("Rezepttext speichern", QDialogButtonBox.ButtonRole.ActionRole)
        def update_text():
            save_text.setEnabled(same_context() and self.authenticated and editor.toPlainText() != details.text)
        combo.currentIndexChanged.connect(update_save)
        editor.textChanged.connect(update_text)
        save_text.clicked.connect(lambda: dialog.done(2))
        config_button = buttons.addButton(tr("Daily / Ubuntu-Serien"), QDialogButtonBox.ButtonRole.ActionRole)
        def open_config():
            if embedded:
                if same_context() and not self.write_in_progress():
                    self.enqueue_detail("recipe_config", details.link)
            else:
                dialog.done(3)
        config_button.clicked.connect(open_config)
        update_save()
        update_text()
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        def handle_result(result):
            if not same_context() or self.write_in_progress():
                return
            if result == 2 and self.authenticated:
                self.enqueue_detail("recipe_text", (details.link, details.text, editor.toPlainText()))
            elif result == 3:
                self.enqueue_detail("recipe_config", details.link)
            elif result == QDialog.DialogCode.Accepted:
                target = combo.currentData()
                if self.authenticated and target and target != details.current_target:
                    self.enqueue_detail("recipe_save", (details.link, details.current_target, target))
        if embedded:
            dialog.recipe_identity = (project_identity, details.link)
            dialog.has_edits = lambda: (editor.toPlainText() != details.text or combo.currentData() != details.current_target)
            context_notice = QLabel(tr("Projektkontext geändert. Entwurf erhalten; zum ursprünglichen Projekt zurückkehren oder Editor schließen."))
            context_notice.setWordWrap(True)
            layout.insertWidget(1, context_notice)
            def sync_context():
                valid = same_context()
                context_notice.setVisible(not valid)
                editor.setReadOnly(not valid or not self.authenticated)
                combo.setEnabled(valid and self.authenticated)
                config_button.setEnabled(valid)
                update_save()
                update_text()
            dialog.sync_context = sync_context
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.home_panel.attach_recipe_editor(dialog)
            dialog.finished.connect(handle_result)
            sync_context()
        else:
            handle_result(dialog.exec())

    def sync_project_context(self, selected):
        previous = self.project_context.blockSignals(True)
        self.project_context.clear()
        self.project_context.addItem(tr("Alle Projekte"), "")
        for value in self.project_profiles.profiles:
            self.project_context.addItem(value.name, value.id)
        self.project_context.setCurrentIndex(max(0, self.project_context.findData(selected.id if selected else "")))
        self.project_context.setVisible(bool(self.project_profiles.profiles))
        self.project_context.blockSignals(previous)
        self.project_github_button.setVisible(bool(selected and selected.repositories and
                                                   not any(ref.endswith("/*") for ref in selected.repositories)))
        self.project_recipe_button.setVisible(bool(selected and selected.recipes))
        menu = self.project_resource_menu.menu()
        menu.clear()
        for label, kind, value in resource_entries(selected):
            if kind == "github":
                submenu = menu.addMenu(label)
                for text, action_kind, actions in ((tr("Branches"), "github", False),
                                                    ("GitHub Actions", "github", True),
                                                    (tr("Projektverwaltung"), "github_project", False)):
                    action = submenu.addAction(text)
                    action.triggered.connect(lambda checked=False, k=action_kind, v=value, a=actions:
                                             self.open_profile_resource(k, v, a))
            else:
                action = menu.addAction(label)
                action.triggered.connect(lambda checked=False, k=kind, v=value:
                                         self.open_profile_resource(k, v))
        if selected:
            if selected.repositories and not any(ref.endswith("/*") for ref in selected.repositories):
                menu.addAction(tr("GitHub-Übersicht"), lambda: self.open_project_github(selected))
            if selected.recipes:
                menu.addAction(tr("Launchpad-Projektrezepte"), lambda: self.open_project_recipes(selected))
            menu.addAction(tr("Projekt bearbeiten"), lambda: self.project_profiles.edit_profile(selected))
        self.project_resource_menu.setVisible(bool(selected))
        self.project_resource_menu.setEnabled(bool(menu.actions()))

    @Slot(int)
    def change_project_context(self, index):
        if self.write_in_progress():
            self.sync_project_context(self.project_profiles.selected)
            return
        identity = self.project_context.itemData(index)
        selected = next((p for p in self.project_profiles.profiles if p.id == identity), None)
        self.project_profiles.select(selected)
        self.generation += 1
        self.pending = None
        if self.job is not None and not self.account_job_active():
            self.job.cancelled.set()
        self.clear_details()
        self.set_view("dashboard")
        self.detail_title.setText(tr("Projektressourcen") if selected else tr("Dashboard"))
        if selected:
            self.open_project_packages(selected)
        else:
            self.open_home()

    def project_repository_identity(self):
        actor = self.github_connection.owner()
        connected = bool(actor and self.github_connection.state.state == "connected")
        return (actor if connected else self.github_owner.text().strip() or self.active_account, connected)

    def project_repository_choices(self):
        identity = self.project_repository_identity()
        if self.project_inventory and self.project_inventory[0] == identity:
            return self.project_inventory[1]
        group = self.home_panel.groups.get("github", {})
        return group.get("choices", ()) if (group.get("owner"), bool(group.get("authenticated"))) == identity else ()

    def load_project_repository_choices(self):
        identity = self.project_repository_identity()
        if not identity[0] or not self.active_account or self.write_in_progress():
            self.project_profiles.inventory_changed.emit(self.project_repository_choices(), True, tr("GitHub-Konto verbinden."))
            return
        self.enqueue_detail("project_repository_inventory", identity)

    def load_project_launchpad_choices(self):
        if self.active_account and not self.write_in_progress():
            self.enqueue_detail("project_launchpad_inventory", self.active_account)
        else:
            self.project_profiles.launchpad_inventory_changed.emit([], [], True, tr("Launchpad-Konto verbinden."))

    def open_project_recipes(self, selected):
        if selected and selected.recipes and self.active_account and not self.write_in_progress():
            scope = "project:" + json.dumps([selected.name, selected.recipes, selected.ppas], ensure_ascii=False)
            self.request_detail("team_recipes", self.active_account, 0, scope)
            self.home_check_pending = True

    def open_project_packages(self, selected):
        if not selected or not self.active_account or self.write_in_progress():
            return
        if self.view_mode == "home":
            self.show_home_project(selected)
            return
        if selected.recipes:
            self.open_project_recipes(selected)
            return
        if selected.repositories:
            self.open_project_github(selected)
        elif len(selected.ppas) == 1:
            self.open_profile_resource("ppa", selected.ppas[0])
        else:
            self.set_view("dashboard")
            self.detail_title.setText(selected.name)

    def open_project_github(self, selected):
        if not selected or not selected.repositories or not self.active_account or self.write_in_progress():
            return
        if any(ref.endswith("/*") for ref in selected.repositories):
            if len(selected.repositories) == 1:
                self.open_profile_resource("github_owner", selected.repositories[0][:-2])
            else:
                self.set_view("dashboard")
                self.detail_title.setText(selected.name)
                self.status.setText(tr("Projektressourcen auswählen oder einzelne Repositories für die Paketübersicht hinzufügen."))
                self.project_resource_menu.showMenu()
            return
        actor = self.github_connection.owner()
        connected = bool(actor and self.github_connection.state.state == "connected")
        owner = actor if connected else self.github_owner.text().strip() or self.active_account
        mode = "github_private_repositories" if connected else "github_repositories"
        scope = "project:" + json.dumps([selected.name, selected.repositories], ensure_ascii=False)
        self.request_detail(mode, owner, 0, scope)
        self.home_check_pending = True

    def open_profile_resource(self, kind, value, actions=False):
        if self.write_in_progress() or not self.active_account:
            return
        if kind == "github_owner":
            self.github_owner.setText(value)
            self.request_detail("github_repositories", value, 0)
        elif kind == "github_project":
            account = self.github_connection.owner()
            owner = value.split("/", 1)[0]
            parent = ("github_private_repositories", account, 0) if account else ("github_repositories", owner, 0)
            source = read_association(self.settings, (self.active_account, parent[1], value))
            self.set_view(parent[0])
            self.request_detail("repository_recipes", ((source, value), parent), 0)
        elif kind == "github":
            account = self.github_connection.owner()
            if actions:
                self.request_detail("github_private_workflows" if account else "github_workflows", (account or None, value), 0)
            elif account:
                self.request_detail("github_private_branches", (account, value), 0)
            else:
                self.request_detail("github_branches", value, 0)
        elif kind == "project":
            self.git_project.setText(value)
            self.open_git_project()
        elif kind == "ppa":
            self.request_detail("profile_ppa", tuple(value.split("/", 1)), 0)

    @Slot()
    def open_dashboard(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None:
            self.status.setText(tr("Bitte eine PPA auswählen."))
            return
        self.request_detail("dashboard", item.text(), 0)

    @Slot()
    def open_multi_dashboard(self):
        if self.write_in_progress() or not self.active_account:
            return
        names = [self.table.item(i, 0).text() for i in range(self.table.rowCount())
                 if self.table.item(i, 0) is not None]
        if not names:
            if not self.load_deferred_archives():
                self.status.setText("Bitte zuerst die PPA-Liste laden.")
            return
        previous = self.detail_query if self.detail_query and self.detail_query[0] == "dashboard_multi" else None
        selected = set(previous[1] if previous else names)
        dialog = QDialog(self)
        dialog.setWindowTitle("PPA-übergreifendes Build-Dashboard")
        dialog.resize(640, 500)
        layout = QVBoxLayout(dialog)
        title = QLabel("Öffentliche PPAs auswählen. Pro Seite fünf PPAs. Standard: aktuelle Builds je PPA; die Buildhistorie bleibt separat abrufbar.")
        title.setWordWrap(True)
        layout.addWidget(title)
        listing = QListWidget()
        for name in names:
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in selected else Qt.CheckState.Unchecked)
            listing.addItem(item)
        layout.addWidget(listing, 1)
        filter_choice = QComboBox()
        for i in range(self.state_filter.count()):
            filter_choice.addItem(self.state_filter.itemText(i), self.state_filter.itemData(i))
        filter_choice.setCurrentIndex(max(0, filter_choice.findData(previous[3] if previous else "")))
        set_help(filter_choice, "Statusfilter nach Auswahl der aktuellen Paketversion; in der Historie serverseitig. Gesamtzähler bleiben unabhängig.")
        layout.addWidget(filter_choice)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton("Übersicht laden", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            chosen = tuple(listing.item(i).data(Qt.ItemDataRole.UserRole) for i in range(listing.count())
                           if listing.item(i).checkState() == Qt.CheckState.Checked)
            if chosen:
                state = filter_choice.currentData()
                scope = "history" if previous and previous[2] == "history" else ""
                self.request_detail("dashboard_multi", chosen, 0, scope, state)
            else:
                self.status.setText("Mindestens eine PPA für die Übersicht auswählen.")

    @Slot()
    def refresh_build_view(self):
        if self.detail_query and self.detail_query[0] in ("dashboard", "dashboard_multi", "profile_ppa"):
            mode, target, scope, state = self.detail_query
            self.request_detail(mode, target, self.detail_offset, scope, state)
        elif self.navigation.currentRow() == 0:
            self.open_dashboard()
        elif self.detail_query and self.detail_query[0] == "recipe_builds":
            self.request_detail(*self.detail_query[:2], self.detail_offset)
        else:
            self.open_builds()

    @Slot()
    def configure_build_monitor(self):
        seconds = self.build_interval.currentData()
        self.settings.setValue("build_monitor_seconds", seconds)
        self.build_backoff = 1
        self.build_timer.stop()
        if seconds:
            self.build_timer.start(seconds * 1000)

    @Slot()
    def monitor_builds(self):
        if (self.job is not None or self.pending is not None or self.closing
                or QApplication.activeModalWidget() is not None or not self.detail_query):
            return
        mode, target, name, state = self.detail_query
        if mode not in ("dashboard", "builds", "recipe_builds"):
            return
        # Refresh only the visible page, without switching views.
        self.enqueue_detail(mode, target, self.detail_offset, name, state)

    @Slot()
    def configure_setup_timer(self):
        seconds = self.home_panel.setup_interval.currentData()
        self.settings.setValue("package_setup_seconds", seconds)
        self.setup_timer.start(seconds * 1000)

    @Slot()
    def poll_setup_jobs(self, force=False):
        if (self.closing or not self.active_account or self.cache is None or self.job is not None
                or self.pending is not None or self.pending_account is not None):
            return
        dialog = self.project_assistant_dialog
        if dialog is not None and (not getattr(dialog, "job_id", "") or dialog.running):
            return
        if not force and self.setup_jobs_known and not self.setup_jobs_active:
            return
        if not force and self.setup_jobs_known and not self.authenticated:
            return
        # The existing serialized worker is the only execution owner.
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" and not self.repair_cycle_active else ""
        self.enqueue_detail("project_assistant_setup_tick",
                            (bool(self.authenticated), self.home_panel.setup_interval.currentData()), build_state=actor)

    def load_setup_targets(self):
        if self.active_account and not self.write_in_progress():
            self.enqueue_detail("project_assistant_setup_targets", None)

    def setup_job_repair(self, job):
        from .repair_tracking import load_tracking, sync_job_repair
        context = self.repair_tracking_context()
        if context is None or self.setup_jobs_account != self.active_account:
            return None
        return sync_job_repair(job, load_tracking(self.settings, context[0]), self.active_account)

    def setup_job_action(self, action, job_id):
        if not self.active_account or self.write_in_progress():
            return
        if action in ("history", "build", "repair"):
            if self.setup_jobs_account != self.active_account:
                return
            job = next((j for j in self.home_panel.setup_jobs if j.progress.job_id == job_id), None)
            if job and job.repair_receipt and action == "history":
                context = self.repair_tracking_context()
                if context:
                    self.open_tracked_repair(context, job.repair_receipt)
                return
            if job and job.sync_recipe:
                if action == "history":
                    self.request_detail("recipe_builds", job.sync_recipe, 0)
                elif action == "repair":
                    matched = self.setup_job_repair(job)
                    if matched:
                        self.open_tracked_repair(self.repair_tracking_context(), matched[0])
                elif job.sync_build:
                    self.enqueue_detail("build_details", (job.sync_build, job.archive, job.sync_series),
                                        source_name=("sync_build", job.sync_recipe))
            return
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" and not self.repair_cycle_active else ""
        self.enqueue_detail("project_assistant_setup_" + action, job_id, build_state=actor)

    @Slot()
    def configure_project_monitor(self):
        seconds = self.home_panel.project_monitor.currentData()
        self.settings.setValue("project_monitor_seconds", seconds)
        self.project_monitor_backoff = 1
        self.project_monitor_cursor = 0
        self.project_pr_cursor = 0
        self.project_monitor_scope = None
        self.project_monitor_timer.stop()
        if seconds:
            self.project_monitor_timer.start(seconds * 1000)

    @Slot()
    def monitor_project_packages(self):
        if (self.view_mode != "home" or not self.isVisible() or self.isMinimized() or self.closing
                or self.job is not None or self.pending is not None or self.pending_account is not None
                or self.project_assistant_dialog is not None or QApplication.activeModalWidget() is not None
                or self.home_panel.picker.isVisible() or not self.home_panel.project_monitor.currentData()):
            return
        project = self.project_profiles.selected
        if not project or self.home_panel.project is None or self.home_panel.project.id != project.id:
            return
        if self.project_monitor_scope != self.home_panel.project_identity:
            self.project_monitor_scope = self.home_panel.project_identity
            self.project_monitor_cursor = 0
            self.project_pr_cursor = 0
            self.project_monitor_backoff = 1
            self.project_monitor_timer.setInterval(self.home_panel.project_monitor.currentData() * 1000)
        from .package_overview import project_monitor_sources
        refs = project_monitor_sources(project.repositories, self.home_panel.project_reviews)
        # Share the existing timer/worker, even for GitHub-only projects.
        if not refs or self.project_monitor_cursor % 2 == 0:
            self.project_monitor_cursor += 1
            self.monitor_project_prs()
            return
        github = refs[(self.project_monitor_cursor // 2) % len(refs)]
        self.project_monitor_cursor += 1
        self.project_monitor_failed = False
        self.refresh_project_sources((github,), known=True, monitor=True)

    def monitor_project_prs(self, checked=False, *, repository="", acknowledge=()):
        project = self.project_profiles.selected
        if (not project or self.view_mode != "home" or self.job is not None
                or self.pending is not None or self.pending_account is not None):
            return
        refs = tuple(r for r in project.repositories if not r.endswith("/*"))
        if not refs:
            return
        if repository and repository not in refs:
            return
        name = repository or refs[self.project_pr_cursor % len(refs)]
        self.project_pr_cursor += 1
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        request = (project.id, name, actor)
        if acknowledge and actor:
            request += (tuple(acknowledge),)
        self.enqueue_detail("project_pr_watch", request)

    def acknowledge_project_prs(self):
        row = self.home_panel.selected_package_row()
        if not row:
            return
        watch = self.home_panel.project_pr_watches.get(row[0].casefold())
        if watch and watch.unread:
            self.monitor_project_prs(repository=row[0], acknowledge=watch.unread)

    @Slot()
    def open_build_details(self):
        row = self.selected_detail()
        if row is None or not row.build_link:
            self.status.setText("Bitte einen Build auswählen.")
            return
        self.enqueue_detail("build_details", (row.build_link, row.build_kind))

    def show_build_details(self, details, project_context=None, recipe_hint=""):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Build-Details"))
        dialog.resize(780, 480)
        layout = QVBoxLayout(dialog)
        title = QLabel(details.title)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        layout.addWidget(title)
        fields = QPlainTextEdit()
        fields.setReadOnly(True)
        fields.setPlainText("\n".join((
            "Typ: " + ("Binär-Build" if details.kind == "binary" else "Rezept-Build"),
            "Ziel-PPA: " + details.archive,
            "Serie / Architektur: " + details.series + " / " + details.architecture,
            "Status: " + details.state, "Erstellt: " + details.created,
            "Gestartet: " + details.started, "Beendet: " + details.finished,
            "Dauer: " + details.duration, "Build-Link: " + details.web_link,
        )))
        layout.addWidget(fields, 1)
        if project_context is not None:
            hint = QLabel(project_context.github + "\n" + project_context.recipe)
            hint.setTextFormat(Qt.TextFormat.PlainText)
            hint.setWordWrap(True)
            layout.addWidget(hint)
            actions = QHBoxLayout()
            for label, code in (("Rezept bearbeiten", 5), ("GitHub-Repository", 6), ("PPA öffnen", 7)):
                button = QPushButton(tr(label))
                button.clicked.connect(lambda _, value=code: dialog.done(value))
                actions.addWidget(button)
            layout.addLayout(actions)
        notice = QLabel("Launchpad entscheidet über die Berechtigung. Retry kann bisherige Build-Logs und Historie ersetzen.")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        retry = buttons.addButton("Build wiederholen", QDialogButtonBox.ButtonRole.ActionRole)
        cancel = buttons.addButton("Build abbrechen", QDialogButtonBox.ButtonRole.ActionRole)
        copy = buttons.addButton("Build-Link kopieren", QDialogButtonBox.ButtonRole.ActionRole)
        log = buttons.addButton(tr("Log öffnen"), QDialogButtonBox.ButtonRole.ActionRole)
        if recipe_hint and details.kind == "recipe" and details.state in FAILED_BUILD_STATES:
            diagnose = buttons.addButton(tr("Fehler analysieren und beheben"), QDialogButtonBox.ButtonRole.ActionRole)
            diagnose.clicked.connect(lambda: dialog.done(9))
        if getattr(details, "can_lookup_source_publication", False):
            source = buttons.addButton(tr("Quellpublikation öffnen"), QDialogButtonBox.ButtonRole.ActionRole)
            if not details.has_source_publication:
                source.setToolTip(tr("Auch historische Quellpublikationen suchen"))
            source.clicked.connect(lambda: dialog.done(8))
        log.setEnabled(bool(details.log_url))
        if not details.log_url:
            log.setToolTip(tr("Launchpad stellt derzeit keinen Buildlog bereit."))
            missing_log = QLabel(tr("Launchpad stellt derzeit keinen Buildlog bereit."))
            missing_log.setWordWrap(True)
            layout.addWidget(missing_log)
        # In a project workspace the build details are a real parent page.
        # Keep that page attached while the child log loads.
        log.clicked.connect(lambda: handle_choice(4) if project_context is not None else dialog.done(4))
        retry.setEnabled(self.authenticated and details.can_retry)
        cancel.setEnabled(self.authenticated and details.can_cancel)
        copy.clicked.connect(lambda: QApplication.clipboard().setText(details.web_link))
        retry.clicked.connect(lambda: dialog.done(2))
        cancel.clicked.connect(lambda: dialog.done(3))
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        account = self.active_account
        def handle_choice(choice):
            if self.active_account != account or self.write_in_progress():
                return
            if project_context is not None and (self.view_mode != "home" or
                    project_context.identity != self.home_panel.project_identity):
                return
            if choice in (2, 3) and self.authenticated:
                action = "retry" if choice == 2 else "cancel"
                self.enqueue_detail("change_build", (details, action), source_name=project_context or "")
            elif choice == 4 and details.log_url:
                recipe = project_context.recipe if project_context else (recipe_hint or (
                    self.detail_query[1] if details.kind == "recipe" and self.detail_query
                    and self.detail_query[0] == "recipe_builds" else ""))
                origin = project_context or ("build_log_parent", account, self.view_mode,
                                             self.detail_query, details.link, details.kind)
                self.enqueue_detail("log", details.log_url, source_name=origin,
                                    build_state=(details.link, details.kind, recipe))
            elif choice == 9 and recipe_hint and details.kind == "recipe" and details.state in FAILED_BUILD_STATES:
                self.repair_build(details.link, details.kind, details.log_url, recipe_hint)
            elif choice == 8 and getattr(details, "can_lookup_source_publication", False):
                self.request_detail("source_chain_builds", details, 0)
            elif choice in (5, 6, 7) and project_context is not None:
                self.open_dashboard_build_action(project_context, {5: "recipe", 6: "github", 7: "ppa"}[choice])
        if project_context is not None:
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.home_panel.attach_build_details(dialog, project_context)
            dialog.finished.connect(handle_choice)
        else:
            handle_choice(dialog.exec())

    def repair_build(self, link, kind, log_url="", recipe="", context=None, *, attempt=1, ai_config=None):
        if not link or kind not in ("binary", "recipe") or self.write_in_progress():
            return
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        target = (link, kind, log_url, None, recipe)
        if attempt > 1:
            target += (ai_config, attempt)
        elif ai_config:
            target += (ai_config,)
        self.enqueue_detail("packaging_analysis", target, source_name=context or "", build_state=actor)

    @staticmethod
    def repairable_build_row(row):
        state_index = 4 if row.build_kind == "binary" else 3
        return (bool(row.build_link) and row.build_kind in ("binary", "recipe")
                and len(row.cells) > state_index and row.cells[state_index] in FAILED_BUILD_STATES)

    def render_build_log_button(self, index, row):
        column = self.sources.columnCount() - 1
        if column < 0:
            return
        self.sources.removeCellWidget(index, column)
        if not (row.log_url or row.build_link):
            self.sources.setItem(index, column, QTableWidgetItem(tr("Nicht verfügbar")))
            return
        failed = self.repairable_build_row(row)
        german = resolved_language(self.settings.value("appearance/language", "system", type=str),
                                   QLocale.system().name()) != "en"
        label = ("Reparieren" if german else "Repair") if failed else (
            tr("Buildlog öffnen") if row.log_url else tr("Log prüfen"))
        button = QPushButton(label, self.sources)
        button.setObjectName("inlineBuildLog")
        button.setToolTip(label if failed else (tr("Buildlog dieses Builds öffnen") if row.log_url else
                          tr("Kein Log in der Liste verfügbar. Builddetails erneut abrufen.")))
        scope = (self.active_account, self.detail_query)
        button.clicked.connect(lambda checked=False, i=index, observed=row, s=scope:
                               self.open_inline_build_log(i, observed, s))
        self.sources.setItem(index, column, QTableWidgetItem(label))
        self.sources.setCellWidget(index, column, button)

    def open_inline_build_log(self, index, observed, scope):
        if (scope != (self.active_account, self.detail_query) or not self.detail_query
                or self.detail_query[0] not in BUILD_LOG_VIEWS or self.view_mode != self.detail_query[0]
                or not 0 <= index < len(self.detail_rows) or self.detail_rows[index] != observed):
            return
        if self.write_in_progress():
            return
        recipe = self.detail_query[1] if observed.build_kind == "recipe" and self.detail_query[0] == "recipe_builds" else ""
        if self.repairable_build_row(observed):
            self.repair_build(observed.build_link, observed.build_kind, observed.log_url, recipe)
        elif observed.log_url:
            self.enqueue_detail("log", observed.log_url, build_state=(observed.build_link, observed.build_kind, recipe))
        elif observed.build_link:
            self.enqueue_detail("build_details", (observed.build_link, observed.build_kind))

    @Slot()
    def open_log(self):
        row = self.selected_detail()
        if row is None or not row.log_url:
            self.status.setText("Für die ausgewählte Zeile ist kein Log verfügbar.")
            return
        recipe = self.detail_query[1] if row.build_kind == "recipe" and self.detail_query and self.detail_query[0] == "recipe_builds" else ""
        self.enqueue_detail("log", row.log_url, build_state=(row.build_link, row.build_kind, recipe))

    @Slot()
    def copy_log_link(self):
        row = self.selected_detail()
        if row is None or not row.log_url:
            self.status.setText("Für die ausgewählte Zeile ist kein Log verfügbar.")
            return
        QApplication.clipboard().setText(row.log_url)
        self.status.setText("Log-Link kopiert.")

    def show_log(self, url, preview, github_target=None, project_context=None, analysis_target=None,
                 return_build=None):
        dialog = QDialog(self)
        if github_target is not None:
            if self.github_log_dialog is not None:
                self.github_log_dialog.close()
            self.github_log_dialog = dialog
            dialog.finished.connect(lambda: setattr(self, "github_log_dialog", None)
                                    if self.github_log_dialog is dialog else None)
        dialog.setWindowTitle("GitHub Actions · Job-Log" if github_target is not None else "Launchpad Build-Log")
        dialog.resize(1000, 700)
        layout = QVBoxLayout(dialog)
        log_information = QLabel("Vorschau begrenzt auf 2 MiB" if preview.truncated else "Vollständiger geladener Log")
        layout.addWidget(log_information)
        german = resolved_language(self.settings.value("appearance/language", "system", type=str),
                                   QLocale.system().name()) != "en"
        collision = upload_collision_summary(preview.findings, german) if github_target is None else ""
        problem = build_log_problem_summary(preview, german) if github_target is None else ""
        technical_widgets = [log_information]
        if problem:
            dialog.setWindowTitle("Paketbau fehlgeschlagen" if german else "Package build failed")
            dialog.resize(780, 400)
            summary = QLabel(problem)
            summary.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            summary.setObjectName("uploadProblemSummary")
            summary.setTextFormat(Qt.TextFormat.PlainText)
            summary.setWordWrap(True)
            summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.insertWidget(0, summary)
        if github_target is None:
            missing = preview.missing_install_files
            if missing:
                heading = QLabel(tr("Packaging-Fehler: fehlende Quelldateien") + f" ({len(missing)})")
                heading.setWordWrap(True)
                layout.addWidget(heading)
                paths = QLabel("\n".join(missing[:12]) + ("\n…" if len(missing) > 12 else ""))
                paths.setTextFormat(Qt.TextFormat.PlainText)
                paths.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                paths.setWordWrap(True)
                layout.addWidget(paths)
                technical_widgets.extend((heading, paths))
            if preview.findings:
                heading = QLabel(tr("Weitere erkannte Fehlermeldungen"))
                layout.addWidget(heading)
                evidence = QLabel(format_build_log_findings(preview.findings, german))
                evidence.setObjectName("buildLogFindings")
                evidence.setTextFormat(Qt.TextFormat.PlainText)
                evidence.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                evidence.setWordWrap(True)
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setMaximumHeight(220)
                scroll.setWidget(evidence)
                layout.addWidget(scroll)
                technical_widgets.extend((heading, scroll))
            hints = format_build_log_repair_hints(preview, german)
            if hints:
                hint_button = QPushButton(tr("Reparaturhinweise anzeigen"))
                hint_button.setObjectName("buildLogRepairToggle")
                hint_button.setCheckable(True)
                layout.addWidget(hint_button)
                hint_label = QLabel(hints)
                hint_label.setObjectName("buildLogRepairHints")
                hint_label.setTextFormat(Qt.TextFormat.PlainText)
                hint_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                hint_label.setWordWrap(True)
                hint_scroll = QScrollArea()
                hint_scroll.setWidgetResizable(True)
                hint_scroll.setMaximumHeight(240)
                hint_scroll.setWidget(hint_label)
                layout.addWidget(hint_scroll)
                hint_scroll.hide()
                technical_widgets.append(hint_button)
                def toggle_hints(checked):
                    hint_scroll.setVisible(checked)
                    hint_button.setText(tr("Reparaturhinweise ausblenden") if checked
                                        else tr("Reparaturhinweise anzeigen"))
                hint_button.toggled.connect(toggle_hints)
            if project_context is not None:
                analysis_target = (project_context.build.link, project_context.build.kind, project_context.recipe)
            analysis = QPushButton("Korrektur vorbereiten …" if german else "Prepare repair …")
            analysis.setMinimumHeight(36)
            analysis.setStyleSheet("QPushButton:enabled { background-color: #2163b5; color: white; font-weight: bold; }")
            analysis.setObjectName("buildLogPackagingAnalysis")
            has_target = bool(analysis_target and analysis_target[0] and analysis_target[1] in ("binary", "recipe"))
            analysis.setEnabled(has_target)
            if not has_target:
                analysis.setToolTip("Buildlog über den zugehörigen Build öffnen." if german else
                                    "Open the log from its associated build.")
            observed_account = self.active_account
            def analyze(config=None):
                if not has_target or self.write_in_progress() or self.active_account != observed_account:
                    return
                if project_context is not None and (self.view_mode != "home" or
                        project_context.identity != self.home_panel.project_identity):
                    return
                link, kind, recipe = analysis_target
                actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
                target = (link, kind, url, preview, recipe)
                if project_context is None:
                    self.enqueue_detail("packaging_analysis", target + (config,) if config else target,
                                        build_state=actor)
                else:
                    self.enqueue_detail("packaging_analysis", target + (config,) if config else target,
                                        source_name=project_context, build_state=actor)
                self.status.setText("Korrektur wird vorbereitet …" if german else "Preparing repair …")
                dialog.close()
            analysis.clicked.connect(lambda: analyze())
            layout.insertWidget(1, analysis)
            if problem and has_target:
                guidance = QLabel("Die App prüft den gebauten Quellstand und sucht eine passende Korrektur. "
                                  "Du entscheidest anschließend, ob sie übernommen und ein neuer Paketbau gestartet wird."
                                  if german else "The app checks the built source and looks for a suitable fix. "
                                  "You then decide whether to apply it and request a new build.")
                guidance.setWordWrap(True)
                guidance.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
                layout.insertWidget(2, guidance)
            if getattr(self, "codex", None):
                ai_action = self.codex.action_button("Mit KI analysieren …" if german else "Analyze with AI …",
                                                     analyze, german=german, parent=dialog)
                ai_action.setObjectName("buildLogAIAnalysis")
                ai_action.setEnabled(has_target)
                layout.insertWidget(2 if not (problem and has_target) else 3, ai_action)
            if url:
                original = QPushButton(tr("Original-Buildlog öffnen"))
                original.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(url)))
                layout.addWidget(original)
                technical_widgets.append(original)
        if project_context is not None:
            build = project_context.build
            archive = project_context.archive.rstrip("/").rsplit("/", 1)[-1]
            context_label = QLabel(" · ".join(filter(None, (project_context.github, archive,
                "Ubuntu " + project_context.series.rstrip("/").rsplit("/", 1)[-1], build.architecture))))
            context_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            context_label.setTextFormat(Qt.TextFormat.PlainText)
            context_label.setWordWrap(True)
            layout.addWidget(context_label)
            actions = QHBoxLayout()
            for label, action in (("Build-Details / Retry", "details"), ("Rezeptversion prüfen" if collision else "Rezept bearbeiten", "recipe"),
                                  ("GitHub-Repository", "github"), ("PPA öffnen", "ppa")):
                button = QPushButton(tr(label))
                button.clicked.connect(lambda _, value=action: self.open_dashboard_build_action(project_context, value))
                actions.addWidget(button)
            action_panel = QWidget()
            action_panel.setLayout(actions)
            layout.addWidget(action_panel)
            technical_widgets.append(action_panel)
        search = QLineEdit()
        search.setPlaceholderText("Im angezeigten Log suchen")
        search_row = QHBoxLayout()
        search_row.addWidget(search, 1)
        next_match = QPushButton("Weiter suchen")
        search_row.addWidget(next_match)
        next_error = QPushButton(tr("Fehlerstelle suchen"))
        search_row.addWidget(next_error)
        search_panel = QWidget()
        search_panel.setLayout(search_row)
        layout.addWidget(search_panel)
        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        editor.setPlainText(preview.text)
        highlighter = LogHighlighter(editor.document())
        editor.log_highlighter = highlighter
        layout.addWidget(editor)
        def find():
            query = search.text()
            if query and not editor.find(query):
                editor.moveCursor(QTextCursor.MoveOperation.Start)
                if not editor.find(query):
                    next_match.setText("Kein Treffer – erneut suchen")
                    search.setToolTip("Kein Treffer im angezeigten Log")
                    return
            next_match.setText("Weiter suchen")
            search.setToolTip("")
        def find_error():
            pattern = QRegularExpression(LOG_ERROR_PATTERN)
            cursor = editor.document().find(pattern, editor.textCursor())
            if cursor.isNull():
                cursor = editor.document().find(pattern)
            if cursor.isNull():
                next_error.setToolTip(tr("Keine typischen Fehlerbegriffe in der geladenen Vorschau gefunden."))
                next_error.setText(tr("Keine Fehlerstelle gefunden"))
                return
            editor.setTextCursor(cursor)
            editor.ensureCursorVisible()
            next_error.setText(tr("Nächste Fehlerstelle"))
        search.returnPressed.connect(find)
        next_match.clicked.connect(find)
        next_error.clicked.connect(find_error)
        needle = build_log_search_needle(preview) if github_target is None else ""
        if needle:
            jump = QPushButton(tr("Zur erkannten Belegstelle"))
            jump.setObjectName("buildLogJumpToEvidence")
            def jump_to_evidence():
                search.setText(needle)
                editor.moveCursor(QTextCursor.MoveOperation.Start)
                find()
                editor.ensureCursorVisible()
            jump.clicked.connect(jump_to_evidence)
            search_row.addWidget(jump)
        copy_button = QPushButton("Angezeigten Log kopieren")
        copy_button.clicked.connect(lambda: QApplication.clipboard().setText(editor.toPlainText()))
        layout.addWidget(copy_button)
        export = QPushButton("Vollständigen Log exportieren …")
        def export_log():
            filename = f"github-job-{github_target[2]}.log" if github_target is not None else "build.log"
            path, _ = QFileDialog.getSaveFileName(dialog, "Vollständigen Log speichern", filename, "Log (*.log);;Alle Dateien (*)")
            if path:
                if github_target is not None:
                    self.enqueue_detail("github_job_log_export", (github_target, path))
                else:
                    self.enqueue_detail("export_log", (url, path))
        export.clicked.connect(export_log)
        layout.addWidget(export)
        if problem:
            technical_widgets.extend((search_panel, editor, copy_button, export))
            toggle = QPushButton(tr("Technische Details / Originalprotokoll"))
            toggle.setObjectName("uploadLogDetailsToggle")
            toggle.setCheckable(True)
            layout.addWidget(toggle)
            layout.addStretch(1)
            for widget in technical_widgets:
                widget.hide()
            def toggle_technical(checked):
                for widget in technical_widgets:
                    widget.setVisible(checked)
                layout.setStretch(layout.count() - 1, 0 if checked else 1)
                if checked:
                    dialog.resize(1000, 700)
                if not checked and hints:
                    hint_button.setChecked(False)
                toggle.setText(tr("Technische Details ausblenden") if checked else tr("Technische Details / Originalprotokoll"))
            toggle.toggled.connect(toggle_technical)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if project_context is not None and self.view_mode == "home" and project_context.identity == self.home_panel.project_identity:
            close_log = QPushButton(tr("Log schließen"))
            close_log.clicked.connect(dialog.close)
            layout.insertWidget(0, close_log, alignment=Qt.AlignmentFlag.AlignRight)
            self.home_panel.attach_build_log(dialog, project_context)
        else:
            if return_build is not None:
                back = QPushButton(tr("← Zurück zu Build-Details"))
                back.setObjectName("buildLogBack")
                def back_to_build():
                    _, account, mode, query, link, kind = return_build
                    if (self.active_account != account or self.view_mode != mode
                            or self.detail_query != query or self.write_in_progress()):
                        self.status.setText(tr("Build-Kontext hat sich geändert."))
                        return
                    dialog.close()
                    self.enqueue_detail("build_details", (link, kind))
                back.clicked.connect(back_to_build)
                layout.insertWidget(0, back)
            dialog.show()

    def take_pending(self):
        if self.closing:
            return None
        if self.pending_account is not None:
            request, self.pending_account = self.pending_account, None
            return request
        request, self.pending = self.pending, None
        if (request is not None and request[4:6] == ("archives", "deferred")
                and request[1] == self.deferred_archives):
            self.deferred_archives = None
        return request

    def start_pending(self):
        request = self.take_pending()
        if request is None:
            return
        generation, account, ppa, offset, mode, source_name, build_state = request
        if mode == "home_project":
            build_state = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        job = RefreshJob(generation, account, self.cache, ppa, offset, mode, source_name, build_state)
        job.signals.result.connect(self.on_result, Qt.ConnectionType.QueuedConnection)
        job.signals.finished.connect(self.on_finished, Qt.ConnectionType.QueuedConnection)
        self.job = job
        self.pool.start(job)
        if mode == "recipes":
            self.status.setText("Rezepte werden geladen …")
        self.update_page_buttons()

    def confirm_packaging_repair(self, parent, repair, automatic, *, existing_source=False,
                                 evidence="", missing_files=""):
        """Review the concrete effects before entering the existing repair owner."""
        from .package_overview import archive_policy_name
        dialog = QDialog(parent)
        dialog.setObjectName("confirmPackagingRepair")
        german = resolved_language(self.settings.value("appearance/language", "system", type=str),
                                   QLocale.system().name()) != "en"
        def wording(de, en):
            return de if german else en

        recipe_update = getattr(repair, "recipe_update", None)
        existing_source = existing_source or recipe_update is not None
        dialog.setWindowTitle(wording("Reparatur bestätigen", "Confirm repair"))
        layout = QVBoxLayout(dialog)

        def label(name, value, *, heading=False):
            widget = QLabel(value)
            widget.setObjectName(name)
            widget.setTextFormat(Qt.TextFormat.PlainText)
            widget.setWordWrap(True)
            if heading:
                font = widget.font()
                font.setBold(True)
                font.setPointSize(font.pointSize() + 2)
                widget.setFont(font)
            layout.addWidget(widget)
            return widget

        label("repairConfirmationHeading",
              wording("Vorhandene Korrektur verwenden", "Use existing fix") if existing_source else
              wording("Vorbereitete Korrektur übernehmen", "Apply prepared fix"), heading=True)
        if missing_files:
            label("repairConfirmationProblem",
                  wording("Beim Paketbau fehlen Dateien: ", "Files missing during package build: ") +
                  ", ".join(missing_files.splitlines()[:3]))

        target_lines = [wording("GitHub-Repository: ", "GitHub repository: ") + repair.repository]
        if recipe_update:
            target_lines.append(wording("Rezeptzweig: ", "Recipe branch: ") +
                                recipe_update.previous_branch + " → " + repair.branch)
        else:
            target_lines.append(wording("Zweig: ", "Branch: ") + repair.branch)
        if automatic:
            target_lines.extend((
                "PPA: " + (archive_policy_name(repair.archive) or repair.archive),
                wording("Ubuntu-Ziel: ", "Ubuntu target: ") + repair.series.rstrip("/").rsplit("/", 1)[-1],
                wording("Rezept: ", "Recipe: ") + repair.recipe_owner.rstrip("/").rsplit("/", 1)[-1] +
                "/" + repair.recipe.rstrip("/").rsplit("/", 1)[-1],
            ))
        label("repairConfirmationTarget", "\n".join(target_lines))
        if recipe_update:
            affected = ", ".join(series.rstrip("/").rsplit("/", 1)[-1] for series in recipe_update.series)
            effects = wording(
                "Die App stellt das Launchpad-Rezept auf den Zweig mit der vorhandenen Korrektur um.\n"
                "Betroffene Rezeptserien: ", 
                "The app switches the Launchpad recipe to the branch containing the existing fix.\n"
                "Affected recipe series: ") + affected + "\n" + wording(
                "Ein neuer Paketbau wird bei Bedarf nur für das ausgewählte Ubuntu-Ziel angefordert. "
                "Automatische Builds können weiterhin alle konfigurierten Serien betreffen.\n"
                "Kein zusätzlicher GitHub-Commit erforderlich.",
                "A new build is requested if needed only for the selected Ubuntu target. "
                "Automatic builds may still affect all configured series.\n"
                "No additional GitHub commit is required.")
        elif existing_source:
            effects = wording(
                "Die Korrektur ist bereits im verwendeten Zweig vorhanden. Die App prüft den Quellstand, "
                "importiert ihn und fordert bei Bedarf einen neuen Paketbau an.\n"
                "Kein GitHub-Commit und keine Änderung des Rezeptzweigs.",
                "The fix already exists on the current branch. The app checks and imports that source "
                "and requests a build if needed.\nNo GitHub commit or recipe branch change.")
        else:
            effects = wording(
                "Die App übernimmt die geprüften Dateiänderungen als neuen GitHub-Commit.",
                "The app applies the reviewed file changes as a new GitHub commit.")
            effects += "\n" + (wording(
                "Danach prüft sie den Import und fordert bei Bedarf einen Paketbau für das angezeigte Ziel an.",
                "It then checks the import and requests a build for the displayed target if needed.") if automatic else
                wording("Import und Paketbau werden mit dieser Bestätigung nicht beauftragt.",
                        "This confirmation does not request an import or package build."))
        if automatic and not recipe_update:
            effects += "\n" + wording("Der bestätigte Import-/Build-Auftrag läuft auch nach Neustart mit denselben Konten weiter; in den Paketierungsaufträgen anhaltbar.",
                "The confirmed import/build job continues after restart with the same accounts; pause it in setup jobs.")
        label("repairConfirmationEffects", effects)
        label("repairConfirmationNotice", wording(
            "Der erfolgreiche Paketbau und die Veröffentlichung müssen erst bestätigt werden.",
            "Build success and publication still need to be verified."))

        toggle = QPushButton(wording("Technische Details / Änderungsvorschlag",
                                     "Technical details / proposed changes"))
        toggle.setObjectName("repairConfirmationDetails")
        toggle.setCheckable(True)
        layout.addWidget(toggle)
        technical = label("repairConfirmationTechnicalContext", "\n".join(filter(None, (
            repair.repository, repair.branch, "HEAD: " + repair.head,
            repair.archive if automatic else "", repair.series if automatic else "",
            repair.recipe if automatic else "",
        ))))
        report = QPlainTextEdit()
        report.setObjectName("repairConfirmationDiff")
        report.setReadOnly(True)
        report.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        report.setPlainText(repair.diff or evidence)
        layout.addWidget(report, 1)
        technical.hide()
        report.hide()

        action_text = wording("Reparatur durchführen", "Apply repair") if automatic or existing_source else (
            wording("Änderungen committen", "Commit changes") if repair.draft is not None else
            wording("Nur debian/control committen", "Commit debian/control only"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.setObjectName("repairConfirmationButtons")
        submit = buttons.addButton(action_text, QDialogButtonBox.ButtonRole.AcceptRole)
        submit.setObjectName("acceptPackagingRepair")
        submit.setAutoDefault(False)
        cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setDefault(True)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        available = parent.screen().availableGeometry()
        def resize_review(expanded):
            width, height = (960, 700) if expanded else (700, 460)
            dialog.resize(min(width, max(320, available.width() - 80)),
                          min(height, max(280, available.height() - 80)))
        def disclose(checked):
            technical.setVisible(checked)
            report.setVisible(checked)
            resize_review(checked)
        toggle.toggled.connect(disclose)
        resize_review(False)
        cancel.setFocus()
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.setObjectName("")
        dialog.deleteLater()
        return accepted

    def repair_progress_widgets(self, layout, receipt):
        """One compact presentation for automatic and manual repair status."""
        from .package_refresh import repair_progress
        german = resolved_language(self.settings.value("appearance/language", "system", type=str),
                                   QLocale.system().name()) != "en"
        target = QLabel(" · ".join(filter(None, (receipt.repair.repository,
                    receipt.repair.archive.rstrip("/").rsplit("/", 1)[-1],
                    "Ubuntu " + receipt.repair.series.rstrip("/").rsplit("/", 1)[-1]))))
        target.setTextFormat(Qt.TextFormat.PlainText)
        target.setWordWrap(True)
        layout.addWidget(target)
        message = QLabel()
        message.setObjectName("repairProgressMessage")
        message.setWordWrap(True)
        message.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        font = message.font()
        font.setBold(True)
        font.setPointSize(font.pointSize() + 2)
        message.setFont(font)
        layout.addWidget(message)
        steps = QLabel()
        steps.setObjectName("repairProgressSteps")
        steps.setTextFormat(Qt.TextFormat.PlainText)
        steps.setWordWrap(True)
        layout.addWidget(steps)
        def update(page=None, cycle=None):
            rows, summary = repair_progress(receipt, page, cycle, german=german)
            markers = {"done": "✓", "active": "◉", "pending": "○", "unknown": "?", "failed": "✗"}
            steps.setText("\n\n".join(markers[state] + "  " + label for state, label in rows))
            message.setText(summary)
        update()
        return update, message

    @staticmethod
    def repair_details_widget(layout, dialog, text):
        toggle = QPushButton(tr("Technische Details / Originalbelege"))
        toggle.setObjectName("repairProgressDetails")
        toggle.setCheckable(True)
        layout.addWidget(toggle)
        report = QPlainTextEdit()
        report.setObjectName("repairProgressTechnicalReport")
        report.setReadOnly(True)
        report.setPlainText(text)
        layout.addWidget(report, 1)
        report.hide()
        def disclose(checked):
            report.setVisible(checked)
            if checked:
                dialog.resize(850, 620)
        toggle.toggled.connect(disclose)
        return report

    def queue_repair_project_readback(self, receipt):
        project = self.project_profiles.selected
        if self.view_mode == "home" and project and receipt.repair.repository in project.repositories:
            self.project_correction_readback = (self.home_panel.project_identity,
                                                (receipt.repair.repository,), False)

    def repair_tracking_context(self):
        from .repair_tracking import tracking_scope
        if (not self.active_account or not self.authenticated
                or self.github_connection.state.state != "connected"):
            return None
        actor = self.github_connection.owner()
        if not actor:
            return None
        return tracking_scope(self.active_account, actor), actor

    def open_job_center(self):
        from .ui_job_center import JobCenter
        if self.project_profiles.selected is not None and not self.write_in_progress():
            if self.view_mode != "home":
                self.open_home()
            if self.home_panel.project is not None:
                self.home_panel.close_project_picker()
                self.home_panel.ensure_job_views()
                self.home_panel.project_tabs.setCurrentWidget(self.home_panel.jobs_tab)
                self.refresh_job_center()
                return
        if self.job_center is None:
            self.job_center = JobCenter(self)
        self.job_center.reload()
        self.job_center.show()
        self.job_center.raise_()
        self.job_center.activateWindow()
        if not self.setup_jobs_known:
            self.load_job_center()

    def refresh_job_center(self):
        center = getattr(self, "job_center", None)
        if center is not None and center.isVisible():
            center.reload()
        panel = getattr(self, "home_panel", None)
        if panel is not None and self.view_mode == "home":
            for tab, embedded in ((panel.chain_tab, panel.chain_center), (panel.jobs_tab, panel.activity_center)):
                if embedded is not None and panel.project_tabs.currentWidget() is tab:
                    embedded.reload()

    def load_job_center(self):
        self.refresh_job_center()
        if (self.active_account and self.cache is not None and not self.closing
                and self.job is None and self.pending is None and self.pending_account is None):
            self.enqueue_detail("project_assistant_setup_list", None)

    def save_job_chain(self, raw, account):
        from .ui_job_center import chain_key
        if account and account == self.active_account:
            self.stop_job_chain_auto()
            self.settings.setValue(chain_key(account), raw)
            self.settings.sync()
            self.job_chain_observation = None
            if self.view_mode == "home" and self.home_panel.project is not None:
                self.home_panel.ensure_job_views()
                self.home_panel.project_tabs.setCurrentWidget(self.home_panel.chain_tab)
                self.refresh_job_center()
            else:
                self.open_job_center()

    def chain_repairs(self):
        from .repair_tracking import load_tracking
        context = self.repair_tracking_context()
        return tuple(load_tracking(self.settings, context[0])) if context else ()

    def check_job_chain(self, raw):
        from .ui_job_center import chain_key
        if (not self.active_account or self.write_in_progress()
                or raw != self.settings.value(chain_key(self.active_account), "", type=str)):
            return
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        self.job_chain_observation = None
        self.enqueue_detail("job_chain_check", (raw, self.chain_repairs()), build_state=actor)

    def toggle_job_chain(self, raw):
        from .ui_job_center import chain_key
        from .chain_execution import load_execution, save_execution
        account = self.active_account
        if (not account or self.write_in_progress()
                or raw != self.settings.value(chain_key(account), "", type=str)):
            return
        value = load_execution(self.settings, account, raw)
        value["phase"] = "paused" if value["phase"] == "active" else "active"
        if value["phase"] == "paused":
            self.stop_job_chain_auto()
        save_execution(self.settings, account, value)
        self.refresh_job_center()

    def job_chain_session_context(self, raw):
        from .ui_job_center import chain_key
        account = self.active_account
        if (not account or not self.authenticated or self.cache is None
                or raw != self.settings.value(chain_key(account), "", type=str)):
            return None
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        return (account, actor, raw)

    def stop_job_chain_auto(self):
        self.job_chain_auto = None
        self.job_chain_attempted = ()
        self.job_chain_next = 0.0
        self.job_chain_backoff = 60

    def job_chain_auto_active(self, raw):
        session = self.job_chain_session_context(raw)
        return bool(session and self.job_chain_auto == session)

    def start_job_chain_auto(self, raw):
        from .chain_execution import load_execution, save_execution
        from .preflight import _chain_steps
        if self.job_chain_auto_active(raw):
            self.stop_job_chain_auto()
            value = load_execution(self.settings, self.active_account, raw)
            value["phase"] = "paused"
            save_execution(self.settings, self.active_account, value)
            self.refresh_job_center()
            return
        context = self.job_chain_session_context(raw)
        if not context or self.write_in_progress():
            return
        try:
            plan, steps = _chain_steps(raw)
        except (ValueError, TypeError, KeyError):
            return
        order = sorted(steps, key=lambda step: step["layer"] or 99)
        details = tr("Diese konkrete Paketkette automatisch abarbeiten? Pro Durchlauf höchstens ein Import oder Build; abhängige Pakete erst nach bestätigter Veröffentlichung. Offene Abhängigkeiten sind keine APT-Garantie. Nach Neustart ist eine neue Bestätigung erforderlich.") + "\n\n"
        details += "\n\n".join(
            str(s["layer"] or "—") + " · " + s["github"] + " · " + s["branch"] +
            "\n" + s["sha"] + "\n" + s["recipe"] + "\n" + s["archive"] + " · " + s["series"] +
            " · " + tr("Offene Abhängigkeiten: ") + str(s["unresolved"])
            for s in order)
        if plan.get("skipped"):
            details += "\n\n" + tr("Nicht geprüfte Ziele: ") + str(plan["skipped"])
        if QMessageBox.question(self.job_center or self, tr("Paketkette automatisch starten"), details,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if context != self.job_chain_session_context(raw) or self.write_in_progress():
            return
        value = load_execution(self.settings, context[0], raw)
        value["phase"] = "active"
        save_execution(self.settings, context[0], value)
        self.stop_job_chain_auto()
        self.job_chain_auto = context
        self.job_chain_observation = None
        self.refresh_job_center()
        self.monitor_job_chain()

    def monitor_job_chain(self):
        from time import monotonic
        from .chain_execution import load_execution
        session = self.job_chain_auto
        if session is None:
            return False
        account, actor, raw = session
        if (session != self.job_chain_session_context(raw)
                or load_execution(self.settings, account, raw)["phase"] != "active"):
            self.stop_job_chain_auto()
            self.refresh_job_center()
            return False
        if (self.closing or self.job is not None or self.pending is not None
                or self.pending_account is not None or self.repair_cycle_active
                or QApplication.activeModalWidget() is not None or monotonic() < self.job_chain_next):
            return False
        self.job_chain_next = monotonic() + self.job_chain_backoff
        self.enqueue_detail("job_chain_tick", (raw, self.job_chain_attempted, self.chain_repairs()),
                            build_state=actor)
        return True

    def monitor_background_jobs(self):
        # Share the existing bounded monitor cadence; alternate when both
        # queues have work. An idle repair queue does not delay a chain.
        if self.background_chain_turn and self.monitor_job_chain():
            self.background_chain_turn = False
            return
        self.monitor_repair_tracking()
        if self.job is not None or self.pending is not None:
            self.background_chain_turn = True
            return
        self.monitor_job_chain()
        self.background_chain_turn = True

    def request_chain_repair(self, raw, index, *, adopt=False):
        from .ui_job_center import chain_key
        from .chain_execution import load_execution, save_execution
        account = self.active_account
        if (not account or self.write_in_progress() or index < 0
                or raw != self.settings.value(chain_key(account), "", type=str)):
            return
        self.stop_job_chain_auto()
        value = load_execution(self.settings, account, raw)
        value["phase"] = "paused"
        save_execution(self.settings, account, value)
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        self.enqueue_detail("job_chain_repair_plan" if adopt else "job_chain_failure",
                            (raw, index, self.chain_repairs()), build_state=actor)
        self.refresh_job_center()

    def accept_chain_repair_plan(self, proposal):
        from .ui_job_center import chain_key
        from .preflight import _chain_steps
        from .chain_execution import load_execution, save_execution
        account = self.active_account
        if (not account or self.write_in_progress()
                or proposal.raw != self.settings.value(chain_key(account), "", type=str)):
            return
        _, old_steps = _chain_steps(proposal.raw)
        _, new_steps = _chain_steps(proposal.replacement)
        lines = [tr("Die bestätigte Reparatur in den Paketkettenplan übernehmen? "
                    "Die Abhängigkeiten wurden erneut geprüft. Die Automatik bleibt pausiert.")]
        for index, old_branch, old_sha, branch, sha in proposal.changes:
            lines.append(old_steps[index]["name"] + "\n" + old_branch + " · " + old_sha +
                         "\n→ " + branch + " · " + sha + "\n" +
                         old_steps[index]["archive"] + " · " + old_steps[index]["series"])
        lines.append(tr("Aktualisierte Reihenfolge:"))
        for step in sorted(new_steps, key=lambda x: x["layer"] or 99):
            lines.append(str(step["layer"] or "—") + " · " + step["name"] + " · " +
                         tr("Offene Abhängigkeiten: ") + str(step["unresolved"]))
        if QMessageBox.question(self.job_center or self, tr("Reparatur in Paketkette übernehmen"),
                                "\n\n".join(lines), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if (self.active_account != account or self.write_in_progress()
                or proposal.raw != self.settings.value(chain_key(account), "", type=str)):
            return
        self.stop_job_chain_auto()
        self.settings.setValue(chain_key(account), proposal.replacement)
        value = load_execution(self.settings, account, proposal.replacement)
        value["phase"] = "paused"
        value["message"] = tr("Reparaturstand übernommen. Paketkette prüfen oder automatisch fortsetzen.")
        save_execution(self.settings, account, value)
        self.job_chain_observation = None
        self.status.setText(value["message"])
        self.refresh_job_center()
        self.check_job_chain(proposal.replacement)

    def execute_job_chain_step(self, raw, index):
        from .ui_job_center import chain_key
        from .chain_execution import load_execution, remember_dispatch
        from .preflight import _chain_steps
        account = self.active_account
        if (not account or not self.authenticated or self.write_in_progress()
                or self.job is not None or self.pending is not None or self.pending_account is not None
                or raw != self.settings.value(chain_key(account), "", type=str)
                or load_execution(self.settings, account, raw)["phase"] != "active"):
            return
        if self.job_chain_auto_active(raw):
            return
        checked = self.job_chain_observation
        if not checked or checked[:2] != (account, raw):
            return
        step = next((s for s in checked[2].steps if s.index == index and s.state == "ready"), None)
        if step is None:
            return
        _, steps = _chain_steps(raw)
        target = steps[index]
        action = tr("Git-Import anfordern") if step.action == "import_available" else tr("Paketbau anfordern")
        details = action + "\n\n" + target["github"] + " · " + target["branch"] + "\n" + target["sha"] + "\n" + target["archive"] + " · " + target["series"]
        if QMessageBox.question(self.job_center or self, tr("Einzelschritt bestätigen"), details,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if (account != self.active_account or not self.authenticated or self.write_in_progress()
                or self.job is not None or self.pending is not None or self.pending_account is not None
                or raw != self.settings.value(chain_key(account), "", type=str)
                or load_execution(self.settings, account, raw)["phase"] != "active"):
            return
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        remember_dispatch(self.settings, account, raw, index, "Einzelschritt bestätigt; Remote-Status noch prüfen.")
        self.job_chain_observation = None
        self.enqueue_detail("job_chain_execute", (raw, index, step.action, self.chain_repairs()), build_state=actor)
        self.refresh_job_center()

    def open_tracked_repair(self, context, receipt):
        from .repair_tracking import tracking_key
        if self.repair_tracking_context() != context:
            return
        dialog = getattr(self, "repair_cycle_dialog", None)
        if (dialog is not None and self.repair_cycle_active
                and getattr(self, "repair_cycle_scope", None) == context[0]
                and getattr(self, "repair_cycle_key", None) == tracking_key(receipt)):
            dialog.show()
            dialog.raise_()
            dialog.activateWindow()
        elif not self.write_in_progress():
            self.enqueue_detail("repair_followup", receipt, build_state=context[1])

    def toggle_tracked_repair(self, context, receipt, phase):
        from .repair_tracking import load_tracking, record_tracking, tracking_key
        if self.repair_tracking_context() != context or phase not in ("waiting", "paused", "stopped"):
            return
        scope, _ = context
        current = next((r for r in load_tracking(self.settings, scope)
                        if tracking_key(r[0]) == tracking_key(receipt)), None)
        if current is None or current[1] != phase:
            return
        if (phase == "waiting" and getattr(self, "repair_cycle_scope", None) == scope
                and getattr(self, "repair_cycle_key", None) == tracking_key(receipt)
                and self.repair_cycle_active):
            self.repair_cycle_pause()
        else:
            record_tracking(self.settings, scope, receipt, "paused" if phase == "waiting" else "waiting")
        self.refresh_job_center()

    def open_repair_tracking(self):
        from .repair_tracking import load_tracking
        context = self.repair_tracking_context()
        if not context:
            self.status.setText(tr("Für die Reparaturverfolgung Launchpad und GitHub verbinden."))
            return
        scope, actor = context
        menu = QMenu(self.repair_tracking_button)
        dialog = getattr(self, "repair_cycle_dialog", None)
        if (dialog is not None and self.repair_cycle_active
                and getattr(self, "repair_cycle_scope", None) == scope):
            def reopen():
                dialog.show()
                dialog.raise_()
                dialog.activateWindow()
            menu.addAction("Aktueller Reparaturfortschritt", reopen)
            menu.addSeparator()
        labels = {"waiting": "Wird verfolgt", "paused": "Pausiert", "published": "Veröffentlicht",
                  "failed": "Fehlgeschlagen", "stopped": "Ziel erneut prüfen"}
        for receipt, phase, _ in reversed(load_tracking(self.settings, scope)):
            p = receipt.repair
            title = p.repository + " · " + p.series.rstrip("/").rsplit("/", 1)[-1] + " · " + labels[phase]
            item = menu.addMenu(title)
            def check(checked=False, receipt=receipt):
                self.open_tracked_repair(context, receipt)
            def toggle(checked=False, receipt=receipt, phase=phase):
                self.toggle_tracked_repair(context, receipt, phase)
            item.addAction("Status prüfen / Details öffnen", check)
            if phase in ("waiting", "paused", "stopped"):
                item.addAction("Verfolgung pausieren" if phase == "waiting" else
                               "Statusverfolgung fortsetzen", toggle)
        if not menu.actions():
            menu.addAction("Keine gespeicherten Reparaturen").setEnabled(False)
        menu.exec(self.repair_tracking_button.mapToGlobal(
            self.repair_tracking_button.rect().bottomLeft()))
        menu.deleteLater()

    def monitor_repair_tracking(self):
        """One idle, account-scoped, read-only observation; no discovery or POST."""
        from .repair_tracking import load_tracking
        if (self.closing or self.job is not None or self.pending is not None
                or self.pending_account is not None or self.repair_cycle_active
                or QApplication.activeModalWidget() is not None):
            return
        context = self.repair_tracking_context()
        if not context:
            return
        scope, actor = context
        records = [r for r, phase, _ in load_tracking(self.settings, scope) if phase == "waiting"]
        if not records:
            return
        receipt = records[self.repair_tracking_cursor % len(records)]
        self.repair_tracking_cursor += 1
        self.enqueue_detail("repair_followup", receipt, source_name="repair_tracking", build_state=actor)

    def observe_tracked_repair(self, receipt, page, cycle=None, *, scope=None):
        from .repair_tracking import record_tracking, observation_signature, load_tracking, tracking_key
        context = self.repair_tracking_context()
        if not context or (scope is not None and scope != context[0]):
            return
        scope = context[0]
        if page is None:
            return
        phase = page.phase
        # A manual read is not an implicit resume of a deliberately paused job.
        if phase == "waiting" and any(tracking_key(old) == tracking_key(receipt) and old_phase == "paused"
                                      for old, old_phase, _ in load_tracking(self.settings, scope)):
            phase = "paused"
        changed, old_phase = record_tracking(self.settings, scope, receipt, phase,
                                             observation_signature(receipt, page, cycle))
        if changed:
            self.queue_repair_project_readback(receipt)
            if phase in ("published", "failed") and old_phase != phase:
                self.desktop.notify_repair(receipt.repair.repository, phase)
        self.repair_tracking_timer.setInterval(60000)
        if changed:
            self.refresh_job_center()

    def start_repair_cycle(self, receipt):
        """One existing repair-status dialog, with cancellable bounded observation."""
        from .package_refresh import RepairCycle, MAX_REPAIR_ATTEMPTS
        from .repair_tracking import record_tracking, tracking_key
        from time import monotonic
        previous = getattr(self, "repair_cycle_dispose", None)
        if previous is not None:
            previous()
        context = self.repair_tracking_context()
        if context is None:
            self.show_repair_followup(receipt)
            return
        scope, _ = context
        record_tracking(self.settings, scope, receipt, "waiting", "", create=True)
        self.refresh_job_center()
        self.repair_cycle_scope = scope
        self.repair_cycle_key = tracking_key(receipt)
        self.repair_cycle_active = True
        dialog = QDialog(self)
        self.repair_cycle_dialog = dialog
        dialog.setWindowTitle(tr("Reparatur · Paketstatus"))
        dialog.resize(650, 420)
        layout = QVBoxLayout(dialog)
        update_progress, progress_message = self.repair_progress_widgets(layout, receipt)
        report = self.repair_details_widget(layout, dialog, receipt.link)
        info = QLabel("Reparaturversuch " + str(receipt.repair.attempt) + "/" + str(MAX_REPAIR_ATTEMPTS))
        info.setWordWrap(True)
        layout.addWidget(info)
        stop = QPushButton("Automatische Fortsetzung anhalten")
        stop.setObjectName("stopRepairCycle")
        layout.addWidget(stop)
        choices = QComboBox()
        choices.hide()
        layout.addWidget(choices)
        retry = QPushButton("Erneut reparieren")
        retry.setObjectName("retryRepairCycle")
        retry.hide()
        layout.addWidget(retry)
        check = QPushButton(tr("Reparaturstatus prüfen"))
        check.hide()
        layout.addWidget(check)
        timer = QTimer(self)
        timer.setSingleShot(True)
        retry_timer = QTimer(self)
        retry_timer.setSingleShot(True)
        actor = self.github_connection.owner()
        lp_account = self.active_account
        deadline = monotonic() + 20 * 60
        state = {"cycle": RepairCycle(receipt), "active": True, "page": None, "retry_pending": False}
        def context_matches():
            return (self.active_account == lp_account and self.authenticated
                    and self.github_connection.state.state == "connected"
                    and self.github_connection.owner() == actor and not self.closing)
        def finish(message=""):
            state["active"] = False
            self.repair_cycle_active = False
            timer.stop()
            stop.setEnabled(False)
            check.show()
            if message:
                info.setText(message)
        def tick():
            if not state["active"]:
                return
            if monotonic() >= deadline:
                finish("Automatische Fortsetzung beendet. Die Statusverfolgung läuft weiter.")
                return
            if not context_matches():
                finish("Konto oder Verbindung geändert. Keine weiteren automatischen Aufträge.")
                dialog.hide()
                return
            if self.job is not None or self.pending is not None or self.pending_account is not None:
                timer.start(2000)
                return
            self.enqueue_detail("repair_cycle", state["cycle"], build_state=actor)
        def receive(result=None, error=""):
            if not state["active"]:
                return
            if error:
                report.appendPlainText(error)
                progress_message.setText(tr("Reparaturstatus konnte nicht geprüft werden. Technische Details ansehen und Status erneut prüfen."))
                finish(tr("Automatische Fortsetzung angehalten."))
                return
            if result.cycle.receipt != receipt:
                return
            if not context_matches():
                finish("Konto oder Verbindung geändert. Keine weiteren automatischen Aufträge.")
                dialog.hide()
                return
            state["cycle"] = result.cycle
            if result.page is not None:
                state["page"] = result.page
                report.setPlainText(receipt.link + "\n\n" + result.message + "\n\n" +
                    "\n\n".join("\n".join(cell for cell in row.cells if cell) for row in result.page.rows))
            update_progress(state["page"], result.cycle)
            self.observe_tracked_repair(receipt, result.page, result.cycle, scope=scope)
            if result.phase == "stopped":
                progress_message.setText(tr("Automatische Fortsetzung beendet. Prüfe den aktuellen Paketstatus."))
            info.setText(tr("Die App prüft den Fortschritt automatisch.") if result.phase == "waiting" else "")
            if result.phase == "waiting":
                timer.start(min(60, 10 * (1 + result.cycle.checks // 3)) * 1000)
                return
            finish()
            if result.phase == "published":
                info.setText(tr("Keine weitere Aktion erforderlich."))
            if result.phase == "failed" and result.page and receipt.repair.attempt < MAX_REPAIR_ATTEMPTS:
                for failed in result.page.new_failures:
                    choices.addItem(failed.state + " · " + failed.architecture, failed)
                choices.show()
                retry.setEnabled(bool(choices.count()))
                retry.show()
                if choices.count() == 1:
                    state["retry_pending"] = True
                    self.repair_cycle_active = True
                    stop.setEnabled(True)
                    info.setText(tr("Neue Fehleranalyse wird gestartet."))
                    retry_timer.start(1000)
            elif result.phase == "failed":
                info.setText(tr("Reparaturlimit erreicht. Status und Fehlerprotokoll prüfen."))
        def retry_failure():
            failed = choices.currentData()
            if failed and context_matches() and not self.write_in_progress():
                state["retry_pending"] = False
                self.repair_cycle_active = False
                retry_timer.stop()
                self.repair_build(failed.link, failed.kind, failed.log_url, receipt.repair.recipe,
                                  attempt=receipt.repair.attempt + 1)
                dialog.close()
        def auto_retry():
            if not state["retry_pending"]:
                return
            if not context_matches() or monotonic() >= deadline:
                halt("Automatische Fehleranalyse angehalten.")
                return
            if self.job is not None or self.pending is not None or self.pending_account is not None:
                retry_timer.start(1000)
                return
            retry_failure()
        def manual():
            if context_matches() and not self.write_in_progress():
                halt()
                self.enqueue_detail("repair_followup", receipt, build_state=actor)
                dialog.hide()
        def halt(message=""):
            state["retry_pending"] = False
            retry_timer.stop()
            if (self.job is not None and self.job.mode == "repair_cycle"
                    and getattr(self.job.ppa, "receipt", None) == receipt):
                self.job.cancelled.set()
            finish(message)
        def pause():
            halt("Verfolgung pausiert. Bereits gesendete Aufträge bleiben bestehen.")
            record_tracking(self.settings, scope, receipt, "paused")
            self.refresh_job_center()
        def dispose():
            halt()
            timer.deleteLater()
            retry_timer.deleteLater()
            if getattr(self, "repair_cycle_receiver", None) is receive:
                self.repair_cycle_receiver = None
            if getattr(self, "repair_cycle_dialog", None) is dialog:
                self.repair_cycle_dialog = None
            self.repair_cycle_dispose = None
            dialog.deleteLater()
        timer.timeout.connect(tick)
        retry_timer.timeout.connect(auto_retry)
        stop.clicked.connect(pause)
        retry.clicked.connect(retry_failure)
        check.clicked.connect(manual)
        # Closing the progress window only hides the view; the main window owns
        # scheduling and retains the exact receipt independently of visibility.
        self.repair_cycle_receiver = receive
        self.repair_cycle_dispose = dispose
        self.repair_cycle_pause = pause
        dialog.show()
        timer.start(0)

    @Slot(int, str, object)
    def show_repair_followup(self, receipt, page=None, message=""):
        from .package_refresh import RepairFollowupRow
        project = self.home_panel.project
        project_identity = (self.home_panel.project_identity if self.view_mode == "home" and project
                            and receipt.repair.repository in project.repositories else None)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Reparatur · Paketstatus"))
        dialog.resize(650, 420)
        layout = QVBoxLayout(dialog)
        update_progress, progress_message = self.repair_progress_widgets(layout, receipt)
        update_progress(page)
        report = self.repair_details_widget(layout, dialog, receipt.link + "\n\n" + (message or (
            page.summary + "\n\n" + "\n\n".join("\n".join(cell for cell in row.cells if cell)
                                                for row in page.rows) if page else "")))
        if getattr(page, "phase", "") == "published":
            self.queue_repair_project_readback(receipt)
        actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
        lp_account = self.active_account
        def same_context():
            current = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
            return (self.active_account == lp_account and current == actor and not self.write_in_progress()
                    and (project_identity is None or (self.view_mode == "home" and
                         self.home_panel.project_identity == project_identity)))
        check = QPushButton(tr("Reparaturstatus prüfen"))
        check.setObjectName("checkRepairStatus")
        def refresh():
            if same_context():
                self.enqueue_detail("repair_followup", receipt, build_state=actor)
                dialog.close()
        check.clicked.connect(refresh)
        layout.addWidget(check)
        reviewed = next((row for row in page.rows if isinstance(row, RepairFollowupRow)), None) if page else None
        if reviewed:
            action = QPushButton(tr("Import / Paketbau anfordern …"))
            action.setObjectName("advanceRepairBuild")
            action.setEnabled(bool(lp_account and self.authenticated))
            def confirm():
                if not same_context() or not self.authenticated:
                    return
                question = (reviewed.cells[1] + "\n\n" +
                            tr("Diesen Import / Paketbau für das angezeigte Ziel anfordern?"))
                if QMessageBox.question(dialog, tr("Reparaturbuild bestätigen"), question,
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                    if same_context() and self.authenticated:
                        self.enqueue_detail("repair_followup_write", reviewed, build_state=actor)
                        dialog.close()
            action.clicked.connect(confirm)
            layout.addWidget(action)
        from .package_refresh import MAX_REPAIR_ATTEMPTS
        if (getattr(page, "phase", "") == "waiting" and getattr(page, "observed_target", None) is not None
                and not receipt.repair.recipe_update and not self.repair_cycle_active
                and receipt.repair.attempt <= MAX_REPAIR_ATTEMPTS):
            resume = QPushButton(tr("Dauerhafte Reparaturfortsetzung starten …"))
            resume.setEnabled(bool(lp_account and actor and self.authenticated))
            def resume_confirmed():
                if not same_context() or not self.authenticated or self.repair_cycle_active:
                    return
                question = receipt.link + "\n" + receipt.repair.archive + " · " + receipt.repair.series + "\n\n" + tr("Import und Build für diesen Commit auch nach Neustart fortsetzen. In den Paketierungsaufträgen anhaltbar.")
                if QMessageBox.question(dialog, tr("Reparaturfortsetzung bestätigen"), question,
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                    if same_context() and self.authenticated and not self.repair_cycle_active:
                        dialog.close()
                        self.enqueue_detail("project_assistant_setup_repair_continue", receipt, build_state=actor)
            resume.clicked.connect(resume_confirmed)
            layout.addWidget(resume)
        new_failures = getattr(page, "new_failures", ())
        if receipt.repair.auto_followup or new_failures:
            links = {f.link for f in new_failures}
            failures = [row for row in page.rows if row.build_link in links] if page and receipt.repair.attempt < MAX_REPAIR_ATTEMPTS else []
        else:
            failures = [row for row in page.rows if row.build_link and row.build_kind] if page else []
        if failures:
            failure_choices = QComboBox()
            for row in failures:
                failure_choices.addItem(row.cells[1].split("\n", 1)[0], row)
            layout.addWidget(failure_choices)
            inspect = QPushButton(tr("Erneut reparieren"))
            def inspect_failure():
                if not same_context():
                    return
                row = failure_choices.currentData()
                self.repair_build(row.build_link, row.build_kind, row.log_url, receipt.repair.recipe,
                                  attempt=receipt.repair.attempt + 1 if receipt.repair.auto_followup or new_failures else 1)
                dialog.close()
            inspect.clicked.connect(inspect_failure)
            layout.addWidget(inspect)
        link = QPushButton(tr("Beleg öffnen"))
        link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(receipt.link)))
        layout.addWidget(link)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if project_identity is not None:
            close_status = QPushButton(tr("Status schließen"))
            close_status.clicked.connect(dialog.close)
            layout.insertWidget(0, close_status, alignment=Qt.AlignmentFlag.AlignRight)
            self.home_panel.attach_repair_status(dialog)
        else:
            dialog.show()

    def on_result(self, generation, kind, data):
        if self.closing:
            return
        if kind == "github_connection_status":
            if (self.job is not None and self.job.mode == "github_connection_status"
                    and self.job.generation == generation and not self.job.cancelled.is_set()):
                self.github_connection.receive(data)
                self.home_identity_changed(probe=True)
                self.updates.connection_changed()
            return
        if kind == "update_notes":
            if (self.job is not None and self.job.mode == "updates_notes"
                    and self.job.generation == generation and not self.job.cancelled.is_set()):
                self.updates.receive_notes(data)
            return
        if kind == "update_download":
            if (self.job is not None and self.job.mode == "updates_download"
                    and self.job.generation == generation and not self.job.cancelled.is_set()):
                self.updates.receive_download(data)
            elif data[0] is not None:
                self.updates.discard_download(data[0])
            return
        if kind == "update_check":
            if (self.job is not None and self.job.mode == "updates_check"
                    and self.job.generation == generation and not self.job.cancelled.is_set()):
                self.updates.receive(self.job.ppa, data)
            return
        # Navigation may supersede a detail generation, but account-wide
        # bootstrap results remain valid for the same, still active account.
        background_archive = (generation != self.generation and self.job is not None
                              and self.job.generation == generation and self.job.mode == "archives"
                              and self.job.account == self.active_account
                              and not self.job.cancelled.is_set()
                              and kind in ("copies_loaded", "cache", "live", "warning", "error", "auth_status", "auth_error"))
        # Auth results belong to the account, not to the current detail page.
        auth_result = kind in ("auth_status", "auth_error")
        if auth_result:
            if (not self.account_job_active()
                    or self.job.generation != generation):
                return
        elif generation != self.generation and not background_archive:
            return
        if self.job is not None and self.job.mode.startswith("project_assistant_setup_"):
            dialog = self.project_assistant_dialog
            if self.job.account != self.active_account:
                return
            if kind == "package_setup_targets":
                self.home_panel.set_setup_archives(self.active_account, data)
                self.status.setText(tr("Ziel-PPAs geladen."))
            elif kind == "package_setup_options" and dialog is not None:
                dialog.show_choices(data)
            elif kind == "package_setup_review" and dialog is not None:
                dialog.show_review(data)
            elif kind == "package_setup_templates" and dialog is not None:
                dialog.show_templates(*data)
            elif kind == "package_setup_compare_adoption" and dialog is not None:
                dialog.show_adoption_comparison(data)
            elif kind == "package_setup_prepare_sync" and dialog is not None:
                dialog.show_sync_draft(data)
            elif kind == "package_setup_sync_recipes" and dialog is not None:
                dialog.show_sync_recipes(data)
            elif kind == "package_setup_sync_continue":
                self.status.setText(data.message)
                if dialog is not None:
                    dialog.show_progress(data)
            elif kind in ("package_setup_sync_version", "package_setup_sync_import", "package_setup_sync_build"):
                self.status.setText(str(data))
                if dialog is not None:
                    dialog.show_sync_action(str(data))
            elif kind == "package_setup_commit_sync":
                if dialog is not None:
                    dialog.show_sync_commit(data)
                self.status.setText("GitHub-Synchronisierung bestätigt: " + data[:12])
            elif kind == "package_setup_commit_draft":
                if dialog is not None:
                    dialog.show_draft_commit(*data)
                self.status.setText("GitHub-Paketierung committet: " + data[0][:12])
            elif kind in ("package_setup_confirm", "package_setup_advance", "package_setup_cancel", "package_setup_repair_continue", "package_setup_repair_register"):
                self.status.setText(data.message)
                if dialog is not None:
                    dialog.show_progress(data)
            elif kind == "package_setup_tick":
                prior = {job.progress.job_id: job.progress.state for job in self.home_panel.setup_jobs}
                self.setup_jobs_account = self.active_account
                self.setup_jobs_known = True
                self.setup_jobs_active = any(job.progress.state not in ("complete", "cancelled", "conflict") for job in data)
                self.home_panel.set_setup_jobs(data)
                context = self.repair_tracking_context()
                if context:
                    from .repair_tracking import record_tracking
                    for item in data:
                        if item.repair_receipt and item.repair_actor == context[1].casefold():
                            changed, old_phase = record_tracking(self.settings, context[0], item.repair_receipt,
                                item.repair_phase, item.repair_signature or None, create=True)
                            if changed and item.repair_phase in ("published", "failed") and old_phase != item.repair_phase:
                                self.desktop.notify_repair(item.github, item.repair_phase)
                if dialog is not None:
                    current = next((job.progress for job in data
                                    if job.progress.job_id == getattr(dialog, "job_id", "")), None)
                    if current is not None:
                        dialog.show_progress(current)
                if self.job.mode.endswith("_tick"):
                    completed = tuple(dict.fromkeys(job.github for job in data
                        if job.progress.state == "complete" and prior.get(job.progress.job_id) not in (None, "complete")))
                    selected = self.project_profiles.selected
                    if self.view_mode == "home" and selected:
                        sources = tuple(github for github in completed if github in selected.repositories)
                        if sources:
                            self.project_correction_readback = (self.home_panel.project_identity, sources, False)
                    self.status.setText(tr("Paketierungsaufträge aktualisiert."))
            elif kind == "source_error":
                self.status.setText(str(data))
                if dialog is not None and hasattr(dialog, "show_error"):
                    dialog.show_error(str(data))
            return
        if self.job is not None and self.job.mode.startswith("project_assistant_"):
            dialog = self.project_assistant_dialog
            if kind == "project_assistant_status":
                self.status.setText("Projektstatus geladen.")
                if dialog is not None:
                    dialog.show_status(data)
                return
            if kind in ("project_assistant_written", "source_error"):
                self.status.setText(str(data))
                if dialog is not None:
                    dialog.show_message(str(data), kind == "project_assistant_written")
                return
        if kind == "ppa_architectures":
            from .ppa_dialogs import architectures_dialog
            self.status.setText("Build-Architekturen geladen.")
            desired = architectures_dialog(self, self.active_account, data, self.authenticated)
            if desired is not None and desired != data.enabled:
                self.enqueue_detail("ppa_architectures_save", (data, desired))
            return
        if kind == "ppa_dependencies":
            from .ppa_dialogs import dependencies_dialog
            self.status.setText("PPA-Abhängigkeiten geladen.")
            request = dependencies_dialog(self, self.active_account, data, self.authenticated)
            if request is not None:
                self.enqueue_detail("ppa_dependency_change", request)
            return
        if kind == "ppa_config_written":
            self.status.setText("Build-Konfiguration von Launchpad bestätigt: " + data + " · Ansicht erneut öffnen.")
            return
        if kind == "ppa_details":
            from .ppa_dialogs import ppa_details_dialog
            self.status.setText("PPA-Einstellungen geladen.")
            desired = ppa_details_dialog(self, self.active_account, data, self.authenticated)
            if desired is not None and desired != data.settings:
                self.enqueue_detail("ppa_save", (data, desired))
            return
        if kind == "ppa_written":
            self.status.setText("PPA von Launchpad bestätigt: " + data + " · Kontodaten aktualisieren.")
            return
        if kind == "copies_loaded":
            self.copy_results[self.active_account] = {r.request: r for r in data}
            self.render_copies()
            if not background_archive and self.detail_query and self.detail_query[0] == "copies":
                self.status.setText("Lokal gespeicherte Aufträge geladen.")
            return
        if kind == "compare_choices":
            self.show_copy_dialog(*data, compare_only=True)
            return
        if kind == "comparison":
            self.show_copy_details(data)
            self.status.setText("Vergleich abgeschlossen; keine Kopie ausgelöst.")
            return
        if kind == "source_removed":
            link, state = data
            for index, row in enumerate(self.source_rows):
                if row.link == link:
                    self.sources.setItem(index, 4, status_item("sources", "Status",
                                         "Deleted" if state == "Deleted" else "Entfernung vorgemerkt"))
            self.status.setText("Entfernung bestätigt." if state == "Deleted" else "Entfernung vorgemerkt; Veröffentlichung erneut prüfen.")
            return
        if kind == "copy_batch_choices":
            from .copy_batch_dialogs import choose_batch
            source, publications, selected = data[0]
            requests = choose_batch(self, source, publications, selected, data[1])
            if requests:
                self.enqueue_detail("copy_batch", requests)
            return
        if kind == "copy_batch_finished":
            from .copy_batch_dialogs import show_batch_report
            self.status.setText(f"{len(data)} Kopieraufträge ausgewertet · Einzelstatus beachten.")
            show_batch_report(self, data)
            return
        if kind == "copy_choices":
            self.show_copy_dialog(*data)
            return
        if kind == "build_choices":
            self.show_build_dialog(*data)
            return
        if kind == "copy_result":
            self.copy_results.setdefault(self.active_account, {})[data.request] = data
            self.render_copies()
            if self.job is not None and self.job.mode == "monitor_copy":
                self.monitor_backoff = 1
                seconds = self.monitor_interval.currentData()
                if seconds:
                    self.copy_timer.setInterval(seconds * 1000)
            messages = {
                "accepted": "Kopierauftrag angenommen. Veröffentlichung noch nicht bestätigt.",
                "unconfirmed": "Kopierauftrag unbestätigt. Status prüfen, nicht erneut senden.",
                "published": "Ausgewählte Veröffentlichung im Ziel bestätigt.",
                "source_published": "Quellpaket veröffentlicht; Binärpakete noch nicht vollständig bestätigt.",
            }
            text = messages.get(data.state, "Veröffentlichung noch nicht bestätigt.")
            if data.expected_binaries:
                text += f" · Binärpakete: {len(data.expected_binaries) - len(data.missing_binaries)}/{len(data.expected_binaries)}"
            self.status.setText(text + (" · " + self.copy_store_warning if self.copy_store_warning else ""))
            return
        if kind == "build_requested":
            self.status.setText("Build angefordert: " + data[1] + " · " + data[0])
            return
        if kind == "text_saved":
            self.status.setText("Rezepttext von Launchpad bestätigt. Rezeptliste bei Bedarf neu laden.")
            return
        if kind == "auth_status":
            self.authenticated = bool(data)
            if not self.authenticated:
                self.stop_job_chain_auto()
            if hasattr(self, "setup_timer"):
                self.setup_jobs_known = False
                QTimer.singleShot(0, self.poll_setup_jobs)
            self.auth_label.setText("Launchpad: " + self.active_account + " · angemeldet" if data else tr("Launchpad: nicht angemeldet"))
            self.auth_mark.set_state("connected" if data else "missing")
            if self.job is not None and self.job.mode in ("login", "logout"):
                self.status.setText("Anmeldung bestätigt." if data else "Lokal abgemeldet. Serverberechtigung bleibt bestehen.")
            return
        if kind == "auth_error":
            self.authenticated = False
            self.stop_job_chain_auto()
            self.auth_label.setText("Launchpad: Anmeldung nicht bestätigt")
            self.auth_mark.set_state("invalid")
            if self.job is not None and self.job.mode in ("login", "logout"):
                self.status.setText(str(data))
            else:
                self.auth_label.setToolTip(str(data))
            return
        if kind == "repository_delete_preview":
            self.confirm_repository_delete(data)
            return
        if kind == "repository_deleted":
            self.status.setText("Löschung bestätigt: " + data.name + " · Liste aktualisieren.")
            QMessageBox.information(self, "Repository gelöscht", self.status.text())
            # Keep local project bookmarks explicit; do not delete other resources.
            if self.detail_query:
                self.pending = (self.generation, self.active_account, self.detail_query[1],
                                self.detail_offset, self.detail_query[0], *self.detail_query[2:])
                if self.job is None:
                    self.start_pending()
            return
        if kind == "github_repository_archived":
            full_name, archived = data
            rows = list(self.detail_rows)
            for index, row in enumerate(rows):
                if row.github_name.casefold() == full_name.casefold() and row.github_name:
                    cells = list(row.cells)
                    cells[5] = "Archiviert" if archived else "Aktiv"
                    rows[index] = replace(row, cells=tuple(cells))
                    self.sources.setItem(index, 5, QTableWidgetItem(tr(cells[5])))
            self.detail_rows = tuple(rows)
            self.filter_git_page()
            self.status.setText((tr("Archivierung bestätigt: ") if archived else tr("Reaktivierung bestätigt: ")) + full_name)
            return
        if kind == "github_description_saved":
            full_name, description = data
            rows = list(self.detail_rows)
            for index, row in enumerate(rows):
                if row.github_name == full_name:
                    cells = list(row.cells)
                    cells[1] = description
                    rows[index] = replace(row, cells=tuple(cells))
                    self.sources.setItem(index, 1, QTableWidgetItem(description))
            self.detail_rows = tuple(rows)
            self.filter_git_page()
            self.status.setText("GitHub-Beschreibung bestätigt: " + full_name)
            QMessageBox.information(self, "Beschreibung gespeichert", "GitHub hat die Beschreibung bestätigt:\n" + full_name)
            return
        if kind == "github_repository_created":
            full_name, private = data
            self.status.setText("GitHub-Repository erstellt: " + full_name +
                                (" (privat). " if private else " (öffentlich). ") +
                                "Repository-Liste aktualisieren.")
            QMessageBox.information(self, "Repository erstellt", self.status.text())
            return
        if kind in ("github_connected", "github_disconnected"):
            self.stop_job_chain_auto()
            if kind == "github_connected":
                self.github_connection.connected(data)
                self.status.setText("GitHub verbunden: " + data)
            else:
                self.github_connection.disconnected()
                self.status.setText("GitHub lokal abgemeldet.")
            self.home_identity_changed()
            self.updates.connection_changed()
            return
        if kind == "recipe_options":
            self.status.setText("Rezeptoptionen geladen.")
            self.show_recipe_creation(data)
            return
        if kind == "recipe_config":
            marker = getattr(self.job, "source_name", None)
            if isinstance(marker, tuple) and len(marker) == 2 and marker[0] == "workspace_recipe":
                if self.view_mode != "home" or marker[1] != self.home_panel.project_identity:
                    return
                self.show_recipe_config(data, project_identity=marker[1])
            else:
                self.show_recipe_config(data)
            self.status.setText("Daily-Einstellungen geladen.")
            return
        if kind == "recipe_config_saved":
            link, config = data
            if self.view_mode == "home":
                self.status.setText("Daily-Einstellungen von Launchpad bestätigt.")
                return
            rows = list(self.detail_rows)
            for index, row in enumerate(rows):
                if row.recipe_link == link:
                    cells = list(row.cells)
                    cells[2] = "Ja" if config.daily else "Nein"
                    cells[4] = "Neu laden"
                    rows[index] = replace(row, cells=tuple(cells))
                    self.sources.setItem(index, 2, QTableWidgetItem(cells[2]))
                    self.sources.setItem(index, 4, QTableWidgetItem(cells[4]))
            self.detail_rows = tuple(rows)
            self.status.setText("Daily-Einstellungen von Launchpad bestätigt.")
            return
        if kind == "recipe_created":
            self.status.setText("Neues Rezept von Launchpad bestätigt: " + data + " · Rezeptliste neu laden.")
            return
        if kind in ("import_details", "import_created", "import_requested"):
            if kind == "import_requested":
                self.status.setText({"accepted": "Importanfrage angenommen; Abschluss noch offen.",
                                     "running": "Import läuft bereits.", "not_reviewed": "Import noch nicht freigegeben."}[data.outcome])
                self.show_import_details(data.details, data.outcome)
            else:
                self.status.setText("Import erstellt; erfolgreicher Import noch offen." if kind == "import_created" else "Importdetails geladen.")
                self.show_import_details(data, "created" if kind == "import_created" else "")
            return
        if kind == "recipe_details":
            marker = getattr(self.job, "source_name", None)
            if isinstance(marker, tuple) and len(marker) == 2 and marker[0] == "workspace_recipe":
                if self.view_mode != "home" or marker[1] != self.home_panel.project_identity:
                    return
                self.show_recipe_editor(data, project_identity=marker[1])
            elif isinstance(marker, tuple) and len(marker) == 2 and marker[0] == "sync_recipe":
                self.show_recipe_editor(data, sync_row=marker[1])
            else:
                self.show_recipe_editor(data)
            self.status.setText("Rezeptdetails geladen.")
            return
        if kind == "recipe_saved":
            link, target = data
            target_name = target.rstrip("/").rsplit("/", 1)[-1]
            if self.view_mode == "home":
                self.status.setText("Daily-Ziel von Launchpad bestätigt: " + target_name)
                return
            rows = list(self.detail_rows)
            for index, row in enumerate(rows):
                if row.recipe_link == link:
                    cells = (row.cells[0], target_name, *row.cells[2:4], "Neu laden")
                    rows[index] = replace(row, cells=cells)
                    self.sources.setItem(index, 1, QTableWidgetItem(target_name))
                    self.sources.setItem(index, 4, QTableWidgetItem("Neu laden"))
            self.detail_rows = tuple(rows)
            self.status.setText("Daily-Ziel von Launchpad bestätigt: " + target_name)
            return
        if kind == "project_launchpad_inventory":
            if self.job is not None and self.job.account == self.active_account:
                choices, ppas, partial = data
                self.project_profiles.launchpad_inventory_changed.emit(choices, ppas, partial, "")
            return
        if kind == "project_repository_inventory":
            if self.job is not None and self.job.ppa == self.project_repository_identity():
                choices = tuple(row.github_name for row in data.rows if row.github_name)
                self.project_inventory = (self.job.ppa, choices, data.has_next)
                self.project_profiles.inventory_changed.emit(choices, data.has_next, "")
            return
        if kind == "source_error":
            editor = getattr(self, "debian_editor", None)
            if (editor is not None and self.job is not None
                    and getattr(self.job, "source_name", None) in ((editor.context, id(editor), editor.revision),
                                                 ("debian_editor", id(editor), editor.revision))):
                editor.reviewed = None
                editor.invalidate_review_preview()
                editor.busy(False, str(data))
            if (self.job is not None and self.job.mode == "project_preflight"
                    and self.job.source_name == ("chain", self.home_panel.project_identity)):
                self.home_panel.update_chain_scope()
                self.home_panel.chain_hint.setText(str(data))
                self.status.setText(str(data))
                return
            if self.job is not None and self.job.mode == "job_chain_tick":
                from .chain_execution import load_execution, save_execution
                raw = self.job.ppa[0]
                if self.job.account == self.active_account:
                    value = load_execution(self.settings, self.active_account, raw)
                    value["phase"] = "paused"
                    value["message"] = str(data)
                    save_execution(self.settings, self.active_account, value)
                self.stop_job_chain_auto()
                self.job_chain_observation = None
                self.status.setText(str(data))
                self.refresh_job_center()
                return
            if self.job is not None and self.job.mode in ("job_chain_check", "job_chain_execute",
                                                          "job_chain_failure", "job_chain_repair_plan"):
                from .chain_execution import remember_dispatch
                self.job_chain_observation = None
                if self.job.mode == "job_chain_execute" and self.job.account == self.active_account:
                    remember_dispatch(self.settings, self.active_account, self.job.ppa[0], self.job.ppa[1], str(data))
                self.status.setText(str(data))
                self.refresh_job_center()
                return
            if self.job is not None and self.job.mode == "repair_cycle":
                receiver = getattr(self, "repair_cycle_receiver", None)
                if receiver:
                    receiver(error=str(data))
                self.status.setText(str(data))
                return
            if (self.job is not None and self.job.mode == "repair_followup"
                    and self.job.source_name == "repair_tracking"):
                self.repair_tracking_timer.setInterval(min(480000, self.repair_tracking_timer.interval() * 2))
                self.status.setText(tr("Reparaturstatus derzeit nicht abrufbar. Erneute Prüfung folgt."))
                return
            if self.job is not None and self.job.mode in ("repair_followup", "repair_followup_write"):
                receipt = self.job.ppa if self.job.mode == "repair_followup" else self.job.ppa.receipt
                self.show_repair_followup(receipt, message=str(data))
                self.status.setText(str(data))
                return
            if getattr(self.job, "source_name", "") == "project_monitor":
                self.project_monitor_failed = True
            context = self.current_dashboard_build_context()
            if context is not None and self.job.mode == "log":
                self.home_panel.project_note.setText(tr("Log nicht abrufbar: ") + str(data) + " · " + tr("Build-Details werden geladen."))
                self.enqueue_detail("build_details", (context.build.link, context.build.kind), source_name=context)
                return
            if context is not None and self.job.mode == "change_build":
                self.home_panel.project_note.setText(str(data))
                self.status.setText(str(data))
                return
            if self.view_mode == "home" and self.job is not None and self.job.mode in ("home_project", "package_refresh_write", "package_refresh_batch_write"):
                self.home_panel.project_note.setText(str(data))
                self.status.setText(str(data))
                return
            if self.job is not None and self.job.mode == "project_launchpad_inventory":
                self.project_profiles.launchpad_inventory_changed.emit([], [], True, str(data))
            if self.job is not None and self.job.mode == "project_repository_inventory":
                self.project_profiles.inventory_changed.emit(self.project_repository_choices(), True, str(data))
            if self.job is not None and self.job.mode in ("package_refresh_write", "repository_compare_inline") and self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories"):
                name = self.job.ppa.github if self.job.mode == "package_refresh_write" else self.job.ppa[1]
                for index, row in enumerate(self.detail_rows):
                    if row.github_name == name:
                        self.render_inline_package_button(index, row)
            if (self.job is not None and self.job.mode in ("github_repositories", "github_private_repositories")
                    and self.detail_query and self.detail_query[0] == self.job.mode):
                if not self.detail_rows:
                    self.detail_title.setText(tr("GitHub-Abfrage fehlgeschlagen"))
                    self.set_github_list_message(str(data) + "\n\n" + tr("Mit „Aktualisieren“ erneut versuchen."))
                else:
                    self.detail_title.setText(tr("Letzter Repository-Stand · Aktualisierung fehlgeschlagen"))
            if self.job is not None and self.job.mode == "sources":
                if not self.source_rows:
                    self.detail_title.setText("Paketabfrage fehlgeschlagen")
                    self.set_package_state(str(data) + "\n\nMit „Pakete aktualisieren“ erneut versuchen.")
                else:
                    self.detail_title.setText("Letzter Paketstand · Aktualisierung fehlgeschlagen")
            if self.job is not None and self.job.mode in ("dashboard", "dashboard_multi", "profile_ppa"):
                self.dashboard_panel.mark_stale()
                if not self.detail_rows:
                    self.detail_title.setText("Build-Übersicht konnte nicht geladen werden")
                    self.sources.hide()
            if self.job is not None and self.job.mode in ("dashboard", "builds", "recipe_builds"):
                self.build_backoff = min(8, self.build_backoff * 2)
                seconds = self.build_interval.currentData()
                if seconds:
                    self.build_timer.setInterval(seconds * self.build_backoff * 1000)
            if self.job is not None and self.job.mode == "monitor_copy":
                self.monitor_backoff = min(8, self.monitor_backoff * 2)
                seconds = self.monitor_interval.currentData()
                if seconds:
                    self.copy_timer.setInterval(seconds * self.monitor_backoff * 1000)
            self.status.setText(str(data))
            if self.job is not None and self.job.mode == "recipes" and not self.detail_rows:
                self.detail_title.setText("Rezepte konnten nicht geladen werden · Rezepte aktualisieren")
            if self.job is not None and self.job.mode in ("github_description", "github_create", "github_connect", "github_dispatch", "github_run_command", "github_job_rerun", "github_job_log_export", "github_artifact_export", "github_pull_write", "github_issue_write"):
                QMessageBox.warning(self, "GitHub-Vorgang fehlgeschlagen", str(data))
            return
        if kind == "build_details":
            self.status.setText("Build-Details geladen.")
            context = self.current_dashboard_build_context()
            if isinstance(getattr(self.job, "source_name", None), DashboardBuildContext) and context is None:
                return
            marker = getattr(self.job, "source_name", None)
            if context is not None:
                self.show_build_details(data, project_context=context)
            elif isinstance(marker, tuple) and len(marker) == 2 and marker[0] == "sync_build":
                self.show_build_details(data, recipe_hint=marker[1])
            else:
                self.show_build_details(data)
            return
        if kind == "build_changed":
            if self.current_dashboard_build_context() is not None:
                message = "Build-Zustand von Launchpad bestätigt: " + data.state
                self.home_panel.project_note.setText(message)
                self.status.setText(message)
                return
            if self.detail_query and self.detail_query[0] in ("binaries", "profile_ppa_binaries", "source_chain_binaries"):
                # Build state is not publication state (nor the source name or pocket).
                self.status.setText("Build-Zustand von Launchpad bestätigt: " + data.state)
                return
            rows = list(self.detail_rows)
            for index, row in enumerate(rows):
                if row.build_link == data.link:
                    cells = list(row.cells)
                    column = 4 if row.build_kind == "binary" else 3
                    cells[column] = data.state
                    if row.build_kind == "recipe":
                        cells[5] = data.finished
                        self.sources.setItem(index, 5, QTableWidgetItem(data.finished))
                    rows[index] = replace(row, cells=tuple(cells), log_url=data.log_url)
                    mode = self.detail_query[0] if self.detail_query else ""
                    self.sources.setItem(index, column, status_item(mode, "Build-Status", data.state))
            self.detail_rows = tuple(rows)
            if self.detail_query and self.detail_query[0] in BUILD_LOG_VIEWS:
                for index, row in enumerate(rows):
                    if row.build_link == data.link:
                        self.render_build_log_button(index, row)
            if self.detail_query and self.detail_query[0] in ("dashboard", "dashboard_multi", "profile_ppa"):
                self.filter_dashboard_rows()
            self.status.setText("Build-Zustand von Launchpad bestätigt: " + data.state)
            return
        if kind == "github_artifact_exported":
            path, size, digest, verified = data
            result = tr("SHA-256 bestätigt") if verified else tr("Kein GitHub-Digest verfügbar; SHA-256 nur lokal berechnet")
            message = f"{path} · {size} Bytes\\n{result}\\nSHA-256: {digest}"
            self.status.setText(result)
            QMessageBox.information(self, tr("Artefakt gespeichert"), message)
            return
        if kind == "github_job_log_exported":
            self.status.setText(f"Vollständiger GitHub-Job-Log gespeichert: {data[0]} · {data[1]} Bytes")
            QMessageBox.information(self, "GitHub-Log gespeichert", self.status.text())
            return
        if kind == "log_exported":
            self.status.setText(f"Vollständiger Log gespeichert: {data[0]} · {data[1]} Bytes")
            return
        if kind == "repository_compared_inline":
            if self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories", "team_recipes"):
                if self.job is not None and self.job.cancelled.is_set():
                    return
                self.repo_inline_reviews[data.github] = data
                if self.detail_query[0] != "team_recipes" and any(r.github_name == data.github and r.github_clone_url for r in self.detail_rows):
                    from .repository_preferences import remember_review_association
                    remember_review_association(self.settings, (self.active_account, self.detail_query[1], data.github), data)
                self.repo_cached_statuses.pop(data.github, None)
                for index, row in enumerate(self.detail_rows):
                    if self.package_row_key(row) == data.github:
                        self.render_inline_package_button(index, row)
                self.update_project_package_summary()
            if self.job is not None and self.job.mode in ("repository_compare_batch", "team_compare_batch"):
                self.job.completed_names = getattr(self.job, "completed_names", set()) | {data.github}
                self.status.setText(f"{len(self.job.completed_names)}/{len(self.job.ppa)} · {data.github} · {data.page.summary}")
                self.update_page_buttons()
            else:
                self.status.setText(data.page.summary)
            return
        if kind == "package_refresh_batch_written" and self.view_mode == "home":
            message = f"{len(data)} Einzelaufträge bearbeitet · Status erneut prüfen."
            self.home_panel.project_note.setText(message)
            self.status.setText(message)
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Sammelaktualisierung")
            dialog.setText(message)
            dialog.setDetailedText("\n\n".join(target.target + "\n" + result for target, result in data))
            dialog.exec()
            return
        if kind == "package_refresh_batch_written":
            team = self.detail_query and self.detail_query[0] == "team_recipes"
            keys = {target.recipe if team else target.github for target, _ in data}
            for key in keys:
                self.repo_cached_statuses.pop(key, None)
                self.repo_inline_reviews.pop(key, None)
            for index, row in enumerate(self.detail_rows):
                if self.package_row_key(row) in keys:
                    self.render_inline_package_button(index, row)
            self.status.setText(f"{len(data)} Einzelaufträge bearbeitet · Status erneut prüfen.")
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Sammelaktualisierung")
            dialog.setText(self.status.text())
            dialog.setDetailedText("\n\n".join(target.target + "\n" + message for target, message in data))
            dialog.exec()
            self.update_page_buttons()
            return
        if kind == "package_refresh_written":
            if self.view_mode == "home":
                self.home_panel.project_note.setText(data)
                self.status.setText(data)
                QMessageBox.information(self, "Paket aktualisieren", data)
                return
            if self.detail_query and self.detail_query[0] == "team_recipes":
                key = self.job.ppa[1].recipe
                self.repo_cached_statuses.pop(key, None)
                self.repo_inline_reviews.pop(key, None)
                for index, row in enumerate(self.detail_rows):
                    if row.recipe_link == key:
                        self.render_inline_package_button(index, row)
            if self.detail_query and self.detail_query[0] in ("github_repositories", "github_private_repositories"):
                for index, row in enumerate(self.detail_rows):
                    if row.github_name == self.job.ppa.github:
                        self.render_inline_package_button(index, row)
            self.status.setText(data)
            QMessageBox.information(self, "Paket aktualisieren", data)
            return
        if kind == "github_action_accepted":
            self.status.setText(data)
            QMessageBox.information(self, "GitHub Actions", data)
            return
        if kind == "github_job_log":
            target, preview = data
            self.show_log("", preview, github_target=target)
            self.status.setText("GitHub-Job-Log geladen.")
            return
        if kind in ("github_source_page", "github_pull_written", "github_issue_written"):
            context = getattr(self.job, "source_name", None)
            if (self.job is not None and not self.job.cancelled.is_set()
                    and isinstance(context, tuple) and len(context) == 3 and context[0] == "github_source_page"
                    and self.github_source_context() == (context[1], context[2], data.repository)):
                self.show_github_source(data, context[1], context[2])
                self.status.setText(tr("Issue-Aktion bestätigt.") if kind == "github_issue_written" else
                                    tr("Pull-Request-Aktion bestätigt.") if kind == "github_pull_written" else tr("GitHub-Quellstand geladen."))
            return
        if kind == "deb_publications":
            context = getattr(self.job, "source_name", None)
            row, target, _ = self.home_panel.package_navigation_context()
            key = self.home_panel.package_row_key(row)
            identity = self.deb_publication_identity(target)
            expected = ("deb_publications", self.debian_editor_context(), key, identity)
            if (self.view_mode != "home" or self.job is None or self.job.cancelled.is_set()
                    or context != expected):
                return
            choices, partial = data
            if not choices:
                self.status.setText(tr("Keine veröffentlichten Binärpakete gefunden."))
                return
            labels = [f"{i+1}. {choice.name} · {choice.version} · {choice.architecture} ({choice.publication_arch})"
                      for i, choice in enumerate(choices)]
            heading = tr("Binärpaket auswählen")
            if partial:
                heading += "\n" + tr("Liste auf 200 Publikationen begrenzt.")
            label, accepted = QInputDialog.getItem(self, tr("DEB-Inspektion"), heading, labels, 0, False)
            row, target, _ = self.home_panel.package_navigation_context()
            if (accepted and label in labels and self.view_mode == "home"
                    and self.debian_editor_context() == expected[1]
                    and self.home_panel.package_row_key(row) == key
                    and self.deb_publication_identity(target) == identity
                    and not self.write_in_progress()):
                self.enqueue_detail("deb_published_inspection", (target, choices[labels.index(label)]),
                    source_name=("deb_inspection", expected[1], key, identity))
                self.status.setText(tr("Veröffentlichte DEB-Datei wird geprüft …"))
            return
        if kind == "deb_inspection":
            context = getattr(self.job, "source_name", None)
            if (self.view_mode == "home" and self.job is not None and not self.job.cancelled.is_set()
                    and isinstance(context, tuple) and len(context) in (3, 4)
                    and context[:2] == ("deb_inspection", self.debian_editor_context())):
                row, target, _ = self.home_panel.package_navigation_context()
                if (self.home_panel.package_row_key(row) == context[2]
                        and (len(context) == 3 or self.deb_publication_identity(target) == context[3])):
                    self.show_deb_inspection(data, context[1], context[2])
                    self.status.setText(tr("Veröffentlichte DEB-Datei geprüft.") if getattr(data, "provenance", "")
                                        else tr("Lokale DEB-Datei gelesen."))
            return
        if kind == "debian_editor_read":
            if self.view_mode == "home" and self.job is not None and self.job.source_name == self.debian_editor_context():
                from .ui_debian_editor import DebianEditor
                editor = DebianEditor(self, data, self.job.source_name)
                self.debian_editor = editor
                requested = getattr(self, "debian_editor_section", None)
                if requested and requested[:2] == (editor.context, data.target.identity):
                    editor.set_workspace_section(requested[2])
                self.debian_editor_section = None
                self.home_panel.attach_editor(editor)
                self.status.setText(tr("Debian-Dateien geladen."))
            return
        if kind == "debian_editor_review":
            editor = getattr(self, "debian_editor", None)
            if (editor is not None and self.job is not None and editor.context == self.debian_editor_context()
                    and self.job.source_name == (editor.context, id(editor), editor.revision)):
                editor.receive_review(data)
            return
        if kind in ("packaging_repair_committed", "packaging_repair_registered"):
            durable = kind == "packaging_repair_registered"
            registration_error = ""
            if durable:
                data, registration_error = data
            editor = getattr(self, "debian_editor", None)
            if (editor is not None and self.job is not None
                    and self.job.source_name == ("debian_editor", id(editor), editor.revision)):
                editor.finished_write = True
                editor.busy(False)
                editor.close()
                self.debian_editor = None
                if not data.repair.auto_followup:
                    self.queue_repair_project_readback(data)
            self.status.setText(tr("GitHub-Commit bestätigt: ") + data.link)
            if durable:
                self.setup_jobs_known = False
                self.setup_jobs_active = True
                context = self.repair_tracking_context()
                if context:
                    from .repair_tracking import record_tracking
                    record_tracking(self.settings, context[0], data, "waiting", create=True)
                self.show_repair_followup(data, message=(tr("GitHub-Commit bestätigt; Reparaturauftrag nicht gespeichert: ") + registration_error
                    if registration_error else tr("GitHub-Commit bestätigt. Dauerhafter Import-/Build-Auftrag gespeichert; in den Paketierungsaufträgen anhaltbar.")))
            elif getattr(data.repair, "auto_followup", False):
                self.start_repair_cycle(data)
            else:
                self.show_repair_followup(data, message=tr("GitHub-Commit bestätigt: ") + data.link)
            return
        if kind == "repair_cycle":
            receiver = getattr(self, "repair_cycle_receiver", None)
            if receiver:
                receiver(data)
            self.status.setText(data.message)
            return
        if kind == "repair_followup":
            receipt, page = data
            self.observe_tracked_repair(receipt, page)
            if getattr(self.job, "source_name", "") != "repair_tracking":
                self.show_repair_followup(receipt, page)
            else:
                self.status.setText(tr("Reparaturstatus aktualisiert: ") + receipt.repair.repository)
            return
        if kind == "repair_followup_written":
            receipt, message = data
            self.status.setText(message)
            self.show_repair_followup(receipt, message=message)
            return
        if kind == "codex_account":
            self.codex.receive(data)
            self.status.setText(data[3])
            return
        if kind in ("job_chain_failure", "job_chain_repair_plan"):
            from .ui_job_center import chain_key
            if (self.job is None or self.job.account != self.active_account
                    or self.job.ppa[0] != self.settings.value(chain_key(self.active_account), "", type=str)):
                return
            if kind == "job_chain_repair_plan":
                self.accept_chain_repair_plan(data)
            elif data:
                choices = tuple(data)
                choice = choices[0]
                if len(choices) > 1:
                    labels = [str(i + 1) + ". " + row[1] + " · " + row[4] + " · " + row[0]
                              for i, row in enumerate(choices)]
                    label, ok = QInputDialog.getItem(self.job_center or self, tr("Buildfehler"),
                                                    tr("Fehlgeschlagenen Build auswählen"), labels, 0, False)
                    if not ok:
                        return
                    choice = choices[labels.index(label)]
                if (self.job is not None and self.job.account == self.active_account
                        and self.job.ppa[0] == self.settings.value(chain_key(self.active_account), "", type=str)):
                    self.repair_build(*choice[:4])
            return
        if kind == "job_chain_tick":
            from time import monotonic
            from .chain_execution import remember_readback, load_execution, save_execution
            if self.job is not None and self.job.mode == "job_chain_tick" and self.job.account == self.active_account:
                raw = self.job.ppa[0]
                from .ui_job_center import chain_key
                if raw == self.settings.value(chain_key(self.active_account), "", type=str):
                    active = self.job_chain_auto_active(raw)
                    remember_readback(self.settings, self.active_account, raw, data.readback)
                    value = load_execution(self.settings, self.active_account, raw)
                    value["message"] = data.message
                    if not active:
                        # A user may pause while a previously confirmed step
                        # is in flight. Record its result without restarting.
                        value["phase"] = "paused"
                    elif data.phase in ("paused", "complete"):
                        value["phase"] = data.phase
                        self.stop_job_chain_auto()
                    else:
                        self.job_chain_attempted = data.attempted
                        self.job_chain_backoff = min(480, self.job_chain_backoff * 2) if data.phase == "waiting" else 60
                        self.job_chain_next = monotonic() + self.job_chain_backoff
                    save_execution(self.settings, self.active_account, value)
                    self.job_chain_observation = None
                    self.status.setText(data.message)
                    self.refresh_job_center()
            return
        if kind in ("job_chain_check", "job_chain_executed"):
            from .ui_job_center import chain_key
            from .chain_execution import remember_readback, remember_dispatch
            if (self.job is not None and self.job.account == self.active_account
                    and self.job.ppa[0] == self.settings.value(chain_key(self.active_account), "", type=str)):
                raw = self.job.ppa[0]
                if kind == "job_chain_check":
                    self.job_chain_observation = (self.active_account, raw, data)
                    remember_readback(self.settings, self.active_account, raw, data)
                    self.status.setText(tr("Paketkettenplan geprüft."))
                else:
                    remember_dispatch(self.settings, self.active_account, raw, self.job.ppa[1], str(data))
                    self.job_chain_observation = None
                    self.status.setText(str(data))
                self.refresh_job_center()
            return
        if kind == "project_preflight":
            if self.view_mode == "home" and self.job is not None and self.job.account == self.active_account:
                if self.job.source_name == ("chain", self.home_panel.project_identity):
                    self.home_panel.show_inline_chain_preview(data)
                elif self.job.source_name == self.home_panel.project_identity:
                    self.home_panel.show_project_preflight(data)
            return
        if kind == "project_advice":
            if (self.view_mode == "home" and self.job is not None
                    and self.job.source_name == self.home_panel.project_identity):
                advice_kind, original, explanation = data
                if advice_kind == "preflight":
                    self.home_panel.show_project_preflight(original, explanation)
                elif advice_kind == "failure_groups":
                    self.home_panel.show_project_failure_groups(original, explanation)
            return
        if kind == "project_failure_groups":
            if (self.view_mode == "home" and self.job is not None
                    and self.job.source_name == self.home_panel.project_identity):
                self.home_panel.show_project_failure_groups(data)
            return
        if kind == "packaging_analysis":
            from .package_refresh import PackagingRepairRow, RepairExistingSourceRow, RepairReceipt, RepairSupersededRow
            project_context = self.current_dashboard_build_context()
            original_context = getattr(self.job, "source_name", None)
            if isinstance(original_context, DashboardBuildContext) and project_context is None:
                return
            def same_project():
                return (project_context is None or (self.view_mode == "home" and
                        self.home_panel.project_identity == project_context.identity))
            dialog = QDialog(self)
            german = resolved_language(self.settings.value("appearance/language", "system", type=str),
                                       QLocale.system().name()) != "en"
            dialog.setWindowTitle("Korrektur vorbereiten" if german else "Prepare repair")
            dialog.resize(800, 440)
            layout = QVBoxLayout(dialog)
            report = QPlainTextEdit()
            report.setReadOnly(True)
            report.setPlainText(data.summary + "\n\n" + "\n\n".join(
                "\n".join(cell for cell in row.cells if cell) for row in data.rows))
            report.setObjectName("packagingAnalysisTechnicalReport")
            layout.addWidget(report)
            technical_widgets = [report]
            diffs = [row.cells[1] for row in data.rows if row.cells[0] == "Candidate diff (not applied)"]
            if diffs:
                copy_diff = QPushButton(tr("Änderungsvorschlag kopieren"))
                copy_diff.setObjectName("copyPackagingDiff")
                copy_diff.clicked.connect(lambda: QApplication.clipboard().setText("\n".join(diffs)))
                layout.addWidget(copy_diff)
                technical_widgets.append(copy_diff)
            ai_diffs = [row.cells[1] for row in data.rows if row.cells[0] == "AI candidate diff (not applied)"]
            if ai_diffs:
                copy_ai = QPushButton("KI-Patch kopieren (ungeprüft)" if german else "Copy AI patch (unverified)")
                copy_ai.setObjectName("copyCodexDiff")
                copy_ai.clicked.connect(lambda: QApplication.clipboard().setText("\n".join(ai_diffs)))
                layout.addWidget(copy_ai)
                technical_widgets.append(copy_ai)
            reviewed = next((row.reviewed for row in data.rows if isinstance(row, PackagingRepairRow) and row.reviewed), None)
            existing_row = next((row for row in data.rows
                                 if isinstance(row, RepairExistingSourceRow) and row.reviewed), None)
            existing = existing_row.reviewed if existing_row else None
            superseded = next((row for row in data.rows if isinstance(row, RepairSupersededRow)), None)
            if superseded:
                message = ("Ein neuerer Paketbau war erfolgreich. Du musst diesen alten Fehler nicht erneut reparieren. "
                           "Die Veröffentlichung ist noch nicht geprüft." if german else
                           "A newer build succeeded. You do not need to repair this old failure again. Publication is not yet verified.")
            elif existing:
                message = ("Eine passende Korrektur ist bereits im Quellcode vorhanden. "
                           "Die App kann den bestätigten Quellstand übernehmen und einen neuen Paketbau anfordern."
                           if german else "A suitable fix already exists in the source. The app can use the verified source and request a new build.")
            elif reviewed:
                message = ("Eine konkrete Korrektur ist vorbereitet. Prüfe die Änderungen und übernimm sie. "
                           "Ein erfolgreicher Paketbau ist erst nach dem Neubau nachgewiesen."
                           if german else "A concrete repair is ready. Review and apply the changes. Build success must still be verified.")
            else:
                message = ("Noch keine eindeutig übernehmbare Korrektur gefunden. "
                           "Du kannst die KI-Analyse verwenden oder die ermittelten Belege prüfen. Es wurde nichts geändert."
                           if german else "No unambiguous repair is ready yet. Use AI analysis or inspect the evidence. Nothing has been changed.")
            # Historical knowledge can only annotate a candidate that the
            # current read-only analysis has independently verified.
            from .repair_tracking import known_repair_matches
            historical = known_repair_matches(data.rows, self.chain_repairs())
            selected_candidate = existing if existing is not None else reviewed
            known = next((receipt for row, receipt in historical if row.reviewed == selected_candidate), None)
            if known is not None:
                message = ("Bekannte Korrektur: Für denselben Fehler und dasselbe Paketziel wurde bereits eine "
                           "erfolgreiche Veröffentlichung bestätigt. Die aktuelle Korrektur wurde erneut geprüft. "
                           "Der neue Build bleibt bis zur Veröffentlichung unbestätigt." if german else
                           "Known fix: publication was previously confirmed for the same failure and target. "
                           "The current candidate has been rechecked. The new build remains unconfirmed until publication.")
            notice = QLabel(message)
            notice.setObjectName("packagingRepairUnavailable" if not reviewed and not existing and not superseded else "packagingRepairOutcome")
            notice.setWordWrap(True)
            notice.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            layout.insertWidget(0, notice)
            if known is not None:
                history = QLabel(("Früher veröffentlicht: " if german else "Previously published: ") + known.commit[:12])
                history.setObjectName("knownRepairEvidence")
                history.setTextFormat(Qt.TextFormat.PlainText)
                history.setToolTip(known.link)
                layout.insertWidget(1, history)
            missing = next((row.cells[1] for row in data.rows if row.cells[0] == "Missing install files"), "")
            if missing:
                reason = QLabel(("Fehlende Dateien im Paket: " if german else "Files missing from package: ") +
                                ", ".join(missing.splitlines()[:3]))
                reason.setTextFormat(Qt.TextFormat.PlainText)
                reason.setWordWrap(True)
                reason.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
                layout.insertWidget(1, reason)
            unavailable = next((row for row in data.rows if row.cells[0] == "Build log unavailable"
                                and row.build_link and row.build_kind), None)
            if unavailable is not None:
                retry_details = QPushButton("Builddetails / erneut bauen …" if german else "Build details / retry …")
                retry_details.setObjectName("repairMissingLogDetails")
                observed_account = self.active_account
                def open_retry_details():
                    if not same_project() or self.active_account != observed_account or self.write_in_progress():
                        return
                    dialog.close()
                    if project_context is None:
                        self.enqueue_detail("build_details", (unavailable.build_link, unavailable.build_kind))
                    else:
                        self.enqueue_detail("build_details", (unavailable.build_link, unavailable.build_kind), source_name=project_context)
                retry_details.clicked.connect(open_retry_details)
                layout.addWidget(retry_details)
            if reviewed:
                repair_attempt = (self.job.ppa[6] if self.job is not None
                                  and self.job.mode == "packaging_analysis"
                                  and len(self.job.ppa) > 6 else 1)
                apply = QPushButton(("Alternative: bisherigen Zweig reparieren …" if german else
                                     "Alternative: repair previous branch …")
                                    if existing is not None else
                                    ("Korrektur prüfen und übernehmen …" if german else "Review and apply repair …"))
                apply.setMinimumHeight(36)
                if existing is None:
                    apply.setStyleSheet("QPushButton:enabled { background-color: #2163b5; color: white; font-weight: bold; }")
                apply.setObjectName("commitPackagingRepair")
                actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
                lp_account = self.active_account
                apply.setEnabled(bool(actor))
                if not actor:
                    apply.setToolTip(tr("GitHub verbinden, um den Vorschlag zu committen."))
                def confirm_repair():
                    if (not same_project() or self.write_in_progress() or self.github_connection.owner() != actor
                            or self.github_connection.state.state != "connected" or self.active_account != lp_account):
                        return
                    automatic = bool(self.active_account and self.authenticated and
                                     all((reviewed.lp_repository, reviewed.recipe, reviewed.recipe_owner,
                                          reviewed.recipe_text, reviewed.import_link, reviewed.archive, reviewed.series)))
                    attempt = repair_attempt
                    if self.confirm_packaging_repair(dialog, reviewed, automatic, missing_files=missing):
                        if (not same_project() or self.write_in_progress() or self.github_connection.owner() != actor
                                or self.github_connection.state.state != "connected"
                                or self.active_account != lp_account
                                or (automatic and not self.authenticated)):
                            return
                        apply.setEnabled(False)
                        self.enqueue_detail("github_packaging_repair", (actor, replace(reviewed,
                            auto_followup=automatic, attempt=attempt)))
                        dialog.close()
                apply.clicked.connect(confirm_repair)
                layout.insertWidget(2 if missing else 1, apply)
            if existing is not None:
                update = existing.recipe_update
                use_existing = QPushButton(("Empfohlen: Rezept aktualisieren und neu bauen …" if german else
                                            "Recommended: update recipe and rebuild …")
                                           if update else ("Empfohlen: vorhandene Korrektur verwenden …" if german else
                                                           "Recommended: use existing fix …"))
                use_existing.setObjectName("buildExistingRepairSource")
                use_existing.setMinimumHeight(36)
                use_existing.setStyleSheet("QPushButton:enabled { background-color: #2163b5; color: white; font-weight: bold; }")
                actor = self.github_connection.owner()
                lp_account = self.active_account
                use_existing.setEnabled(bool(actor and lp_account and self.authenticated))
                attempt = (self.job.ppa[6] if self.job is not None
                           and self.job.mode == "packaging_analysis" and len(self.job.ppa) > 6 else 1)
                def confirm_existing():
                    if (not same_project() or not self.authenticated or self.active_account != lp_account
                            or self.github_connection.state.state != "connected"
                            or self.github_connection.owner() != actor or self.write_in_progress()):
                        return
                    accepted = self.confirm_packaging_repair(
                        dialog, existing, True, existing_source=True,
                        evidence=existing_row.cells[1], missing_files=missing)
                    if (accepted and same_project() and self.authenticated and self.active_account == lp_account
                            and self.github_connection.state.state == "connected"
                            and self.github_connection.owner() == actor and not self.write_in_progress()):
                        receipt = RepairReceipt(replace(existing, auto_followup=True, attempt=attempt), existing.head)
                        dialog.close()
                        if receipt.repair.recipe_update:
                            self.start_repair_cycle(receipt)
                        else:
                            self.enqueue_detail("project_assistant_setup_repair_register", receipt, build_state=actor)
                use_existing.clicked.connect(confirm_existing)
                layout.insertWidget(2 if missing else 1, use_existing)
                if update:
                    notice = QLabel(("Vorhandene Fehlerkorrektur gefunden\n" if german else "Existing fix found\n")
                                    + update.previous_branch + " → " + existing.branch
                                    + ("\nKein zusätzlicher GitHub-Commit erforderlich." if german else "\nNo additional GitHub commit required."))
                    notice.setTextFormat(Qt.TextFormat.PlainText)
                    notice.setWordWrap(True)
                    layout.insertWidget(2 if missing else 1, notice)
            job = self.job
            if (getattr(self, "codex", None) and job is not None
                    and job.mode == "packaging_analysis" and len(getattr(job, "ppa", ())) >= 5):
                target = tuple(job.ppa)
                observed_account = self.active_account
                def further_ai(config):
                    if not same_project() or self.active_account != observed_account or self.write_in_progress():
                        return
                    actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
                    next_target = target[:5] + (config,) + target[6:]
                    if project_context is None:
                        self.enqueue_detail("packaging_analysis", next_target, build_state=actor)
                    else:
                        self.enqueue_detail("packaging_analysis", next_target, source_name=project_context, build_state=actor)
                    dialog.close()
                ai_label = ("KI-Korrektur vorbereiten …" if german else "Prepare AI repair …") if not reviewed and not existing and not superseded else ("Zusätzlich mit KI analysieren …" if german else "Additional AI analysis …")
                ai_action = self.codex.action_button(ai_label, further_ai, german=german, parent=dialog)
                ai_action.setObjectName("repairAIAnalysis")
                if not reviewed and not existing and not superseded:
                    ai_action.setMinimumHeight(36)
                    ai_action.setStyleSheet("QPushButton:enabled { background-color: #2163b5; color: white; font-weight: bold; }")
                    layout.insertWidget(2 if missing else 1, ai_action)
                else:
                    layout.addWidget(ai_action)
            links = [(row.cells[0] + " · " + row.cells[1].split("\n", 1)[0][:80], row.cells[2])
                     for row in data.rows if row.cells[2].startswith(("https://github.com/", "https://launchpad.net/"))]
            if links:
                choices = QComboBox()
                for label, link in links:
                    choices.addItem(label, link)
                layout.addWidget(choices)
                open_link = QPushButton(tr("Beleg öffnen"))
                open_link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(choices.currentData())))
                layout.addWidget(open_link)
                technical_widgets.extend((choices, open_link))
            technical = QPushButton("Technische Details / Änderungsvorschlag" if german else "Technical details / proposed changes")
            technical.setObjectName("packagingAnalysisDetails")
            technical.setCheckable(True)
            layout.addWidget(technical)
            layout.addStretch(1)
            for widget in technical_widgets:
                widget.hide()
            def toggle_analysis_details(checked):
                for widget in technical_widgets:
                    widget.setVisible(checked)
                layout.setStretch(layout.count() - 1, 0 if checked else 1)
                if checked:
                    dialog.resize(900, 600)
            technical.toggled.connect(toggle_analysis_details)
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            if project_context is not None:
                close_analysis = QPushButton(tr("Analyse schließen"))
                close_analysis.clicked.connect(dialog.close)
                layout.insertWidget(0, close_analysis, alignment=Qt.AlignmentFlag.AlignRight)
                self.home_panel.attach_repair_analysis(dialog, project_context)
            else:
                dialog.show()
            self.status.setText(tr("Paketierungsanalyse geladen."))
            return
        if kind == "log":
            context = self.current_dashboard_build_context()
            if isinstance(getattr(self.job, "source_name", None), DashboardBuildContext) and context is None:
                return
            target = getattr(self.job, "build_state", None)
            origin = getattr(self.job, "source_name", None)
            return_build = (origin if isinstance(origin, tuple) and len(origin) == 6
                            and origin[0] == "build_log_parent" else None)
            self.show_log(*data, project_context=context,
                          analysis_target=target if isinstance(target, tuple) and len(target) == 3 else None,
                          return_build=return_build)
            self.status.setText("Build-Log geladen.")
            return
        if kind in ("home_project_start", "home_project_active"):
            identity = data[0]
            if (self.view_mode == "home" and self.job is not None and not self.job.cancelled.is_set()
                    and self.project_profiles.selected and self.project_profiles.selected.id == identity):
                if kind == "home_project_start":
                    # Preserve the measured queue wait from the UI request.
                    if self.home_panel.project_check_refs != tuple(ref.casefold() for ref in data[1]):
                        self.home_panel.begin_project_check(data[1])
                    self.home_panel.set_project_phase(tr("Prüfauftrag gestartet"))
                    self.status.setText(tr("Projektprüfung läuft …"))
                else:
                    self.home_panel.set_project_check_active(data[1])
            return
        if kind == "home_project_phase":
            identity, message = data[:2]
            timestamp = data[2] if len(data) > 2 else None
            if (self.view_mode == "home" and self.job is not None and not self.job.cancelled.is_set()
                    and self.project_profiles.selected and self.project_profiles.selected.id == identity):
                self.home_panel.set_project_phase(message, timestamp)
            return
        if kind == "project_pr_watch":
            identity, actor, result, error = data
            current_actor = self.github_connection.owner() if self.github_connection.state.state == "connected" else ""
            if (self.job is not None and not self.job.cancelled.is_set() and self.view_mode == "home"
                    and self.project_profiles.selected and self.project_profiles.selected.id == identity
                    and actor == current_actor):
                if error:
                    self.home_panel.receive_pr_watch_error(result, error)
                else:
                    self.home_panel.receive_pr_watch(result)
                    if result.changes:
                        self.desktop.notify_pr(result.repository, result.changes)
            return
        if kind == "home_project_review":
            if self.view_mode == "home" and self.job is not None and not self.job.cancelled.is_set():
                identity, name, reviews, done, total = data
                if self.project_profiles.selected and self.project_profiles.selected.id == identity:
                    if getattr(self.job, "source_name", "") == "project_monitor":
                        from .package_refresh import RefreshRow
                        self.project_monitor_failed = any(
                            r.state in ("unknown", "recipe_error") or any(
                                isinstance(row, RefreshRow) and row.reviewed and
                                (row.reviewed.recipe_check != "base_target_confirmed" or
                                 row.reviewed.binary_publication_state == "unknown") for row in r.page.rows)
                            for r in reviews)
                    self.home_panel.receive_project_review(name, reviews, done, total)
            return
        if kind == "home_check_progress":
            if self.view_mode == "home" and self.job is not None and not self.job.cancelled.is_set():
                done, total = data
                self.home_panel.note.setText(f"{done}/{total} · " + tr("Paketstände geprüft"))
                self.home_panel.check_button.setText(tr("Prüfung abbrechen") if done < total else tr("Pakete prüfen"))
            return
        if kind == "home_preview":
            if (self.view_mode == "home" and self.job is not None
                    and self.home_preview_scope() == (self.job.account, *self.job.ppa)):
                self.home_panel.render(data)
                self.status.setText(tr("Übersicht geladen"))
            return
        if kind in ("lp_bug_written", "lp_bug_created"):
            if not self.authenticated or not self.detail_query or not data.rows:
                return
            identity = data.rows[0].bug_identity
            if kind == "lp_bug_created":
                if self.detail_query[0] != "lp_bugs" or self.detail_query[1][0] != "project":
                    return
                self.remember_navigation()
                self.set_view("lp_bug_detail")
            elif self.detail_query[0] != "lp_bug_detail" or identity != self.detail_query[1]:
                return
            self.detail_query = ("lp_bug_detail", identity, "lp_authenticated", "")
            self.detail_offset = 0
            self.detail_has_next = False
            self.detail_title.setText(data.title)
            self.description.clear()
            self.description.hide()
            self.detail_rows = data.rows
            self.result_table.render("lp_bug_detail", data.headers, [r.cells for r in data.rows],
                                     [detail_identity("lp_bug_detail", r) for r in data.rows])
            self.status.setText(tr("Bug-Änderung von Launchpad bestätigt."))
            return
        if kind == "detail":
            self.source_rows = ()
            self.detail_offset = data.offset
            self.detail_has_next = data.has_next
            self.detail_rows = data.rows
            if data.dashboard_metrics is not None and self.job is not None and self.job.mode in ("dashboard", "dashboard_multi", "profile_ppa"):
                self.dashboard_panel.show_metrics(data.dashboard_metrics)
                self.description.setText(data.summary if data.dashboard_metrics.current or
                                         self.job.mode in ("dashboard_multi", "profile_ppa") else "")
            else:
                self.description.setText(data.summary)
            self.description.setVisible(bool(self.description.text()))
            if self.job is not None and self.job.mode in ("dashboard", "builds", "recipe_builds"):
                self.build_backoff = 1
                seconds = self.build_interval.currentData()
                if seconds:
                    self.build_timer.setInterval(seconds * 1000)
            mode = self.job.mode if self.job is not None else ""
            if mode in ("dashboard", "dashboard_multi", "builds", "recipe_builds", "source_chain_builds"):
                self.desktop.observe((self.active_account, self.detail_query, data.offset), data.rows)
            else:
                self.desktop.tracker.reset()
            if mode in ("github_repositories", "github_private_repositories", "team_recipes"):
                self.repo_inline_reviews.clear()
                self.repo_cached_statuses = {name: (state, checked, stale) for name, state, checked, stale in data.package_statuses}
                self.package_page_headers = data.headers
                self.package_page_rows = data.rows
                self.sort_package_page()
            elif mode in ("github_branches", "github_private_branches") and data.rows and all(len(row.cells) == 4 for row in data.rows):
                self.sort_branch_page()
            elif mode in BUILD_LOG_VIEWS:
                self.result_table.render(mode, (*data.headers, "Aktion"),
                                         [(*r.cells, tr("Buildlog öffnen") if r.log_url else
                                           tr("Log prüfen") if r.build_link else tr("Nicht verfügbar")) for r in data.rows],
                                         [detail_identity(mode, r) for r in data.rows])
                for index, row in enumerate(data.rows):
                    self.render_build_log_button(index, row)
            else:
                from .package_refresh import RefreshRow
                compact = (mode in ("repository_refresh", "team_package_status") and bool(data.rows)
                           and all(isinstance(row, RefreshRow) and row.reviewed for row in data.rows))
                self._package_status_summary = data.summary if compact else ""
                self.package_status_details.setVisible(compact)
                if compact:
                    self.description.setText(tr("Ziel auswählen und nächste Aktion verwenden. Technische Details sind separat verfügbar."))
                    self.description.show()
                    self.result_table.render(mode, ("Rezept", "Ziel-PPA", "Ubuntu-Serie", "PPA-Quellversion", "Status"),
                        [compact_package_status(row.reviewed) for row in data.rows],
                        [detail_identity(mode, row) for row in data.rows])
                    self.update_package_status_action()
                else:
                    self.result_table.render(mode, data.headers, [r.cells for r in data.rows],
                                             [detail_identity(mode, r) for r in data.rows])
            self.sources.setVisible(mode not in ("dashboard", "dashboard_multi", "profile_ppa") or bool(data.rows))
            if mode in ("dashboard", "dashboard_multi", "profile_ppa"):
                self.filter_dashboard_rows()
            if mode in ("github_repositories", "github_private_repositories"):
                self.set_github_list_message("" if data.rows else tr("Keine Repositories auf dieser Ergebnisseite.") + "\n" + data.summary)
            self.detail_title.setText(f"{data.title} · Seite {data.offset // PAGE_SIZE + 1} · {len(data.rows)} Einträge")
            if mode in ("recipes", "profile_ppa_sources", "profile_ppa_binaries") or self.navigation.currentRow() in GIT_SCOPES:
                self.filter_git_page()
            provider = ("GitHub · angemeldeter Zugriff" if mode.startswith("github_private_") else
                        "Öffentliche GitHub-Daten" if mode.startswith("github_") else "Öffentliche Launchpad-Daten")
            if mode == "repository_refresh" and self.detail_query and self.detail_query[0] == mode and data.repository_link:
                selection, parent, recipe = self.detail_query[1]
                self.detail_query = (mode, ((data.repository_link, selection[1]), parent, recipe), *self.detail_query[2:])
            if mode == "repository_recipes" and self.detail_query and self.detail_query[0] == mode:
                selection, parent = self.detail_query[1]
                github = selection[1]
                if github and data.repository_link:
                    self.repo_mapping_candidate = ((self.active_account, parent[1], github), data.repository_link)
                    self.repo_mapping_save.setEnabled(True)
                    if not selection[0]:
                        # Further recipe pages use the resolved repository, not a fresh search.
                        self.detail_query = (mode, ((data.repository_link, github), parent),
                                             *self.detail_query[2:])
                if github and not data.repository_link:
                    self.repo_mapping_edit.setEnabled(True)
            if mode in ("project_overview", "repository_recipe_project"):
                self.status.setText("Projektkette geladen · Nachweise und offene Zuordnungen beachten.")
            elif mode == "dashboard_multi":
                self.status.setText("PPA-Gruppenübersicht · Abfragehinweise und unbekannte Werte beachten · manuelle Aktualisierung")
            else:
                self.status.setText("Live · " + provider)
            return
        if kind == "sources":
            self.detail_rows = ()
            self.source_rows = data.rows
            self.detail_offset = data.offset
            self.detail_has_next = data.has_next
            self.description.setText(data.description)
            self.description.setVisible(bool(data.description))
            self.result_table.render("sources", ("Quellpaket", "Version", "Ubuntu-Serie", "Pocket", "Status"),
                                     [(p.name, p.version, p.series, p.pocket, p.status) for p in data.rows],
                                     [p.link or None for p in data.rows])
            self.detail_title.setText(f"{self.detail_ppa} · Seite {data.offset // PAGE_SIZE + 1} · {len(data.rows)} Einträge")
            self.set_package_state("" if data.rows else tr("Keine veröffentlichten Pakete auf dieser Ergebnisseite."))
            self.filter_git_page()
            self.status.setText("Live · Veröffentlichte Quellpakete")
            return
        if kind == "warning":
            if str(data).startswith("Kopierstatus lokal"):
                self.copy_store_warning = str(data)
            self.cache_warning = str(data)
            if not background_archive:
                self.status.setText(self.cache_warning)
            return
        if kind == "error":
            suffix = f" · Letzter Datenstand {self.data_stamp}" if self.data_stamp else ""
            if background_archive:
                self.count.setText(str(data) + suffix)
            else:
                self.status.setText(str(data) + suffix)
                if self.job is not None and self.job.mode == "home_project" and self.view_mode == "home":
                    self.home_panel.set_project_phase("Prüfauftrag: " + str(data))
            return
        self.data_stamp = data.fetched_at
        self.home_panel.set_setup_archives(self.active_account, data.archives)
        previous_ppa = self.table.item(self.table.currentRow(), 0)
        previous_name = previous_ppa.text() if previous_ppa is not None else None
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(data.archives))
        for row, archive in enumerate(data.archives):
            self.table.setItem(row, 0, QTableWidgetItem(archive.name))
            self.table.setItem(row, 1, QTableWidgetItem(archive.display_name))
        selected_ppa = unique_index([a.name for a in data.archives], previous_name)
        if selected_ppa is not None:
            self.table.selectRow(selected_ppa)
        elif previous_name is None and self.table.rowCount():
            self.table.selectRow(0)
        else:
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
        self.fit_ppa_list()
        self.count.setText(f"{len(data.archives)} öffentliche PPAs · {self.active_account}" +
                           (" · Cache" if kind == "cache" else ""))
        if background_archive:
            return
        if kind == "cache":
            self.status.setText(f"Cache · Stand {data.fetched_at} · Aktualisierung läuft")
        else:
            suffix = f" · {self.cache_warning}" if self.cache_warning else ""
            self.status.setText(f"Live · Stand {data.fetched_at}" + suffix)

    @Slot(int)
    def on_finished(self, generation):
        editor = getattr(self, "debian_editor", None)
        if (editor is not None and editor.pending and self.job is not None
                and self.job.source_name in ((editor.context, id(editor), editor.revision),
                                             ("debian_editor", id(editor), editor.revision))):
            editor.reviewed = None
            editor.invalidate_review_preview()
            editor.busy(False, tr("Auftrag nicht bestätigt. Änderungen bleiben im Editor erhalten."))
        if (self.job is not None and self.job.mode == "project_preflight"
                and self.job.source_name == ("chain", self.home_panel.project_identity)):
            if self.job.cancelled.is_set():
                self.home_panel.chain_hint.setText(tr("Planung abgebrochen."))
            self.home_panel.chain_plan_button.setEnabled(bool(self.home_panel.selected_chain_targets()))
        if self.job is not None and self.view_mode == "home" and not self.job.cancelled.is_set():
            mode = self.job.mode
            githubs = ()
            if mode == "package_refresh_write" and isinstance(self.job.ppa, tuple):
                githubs = (self.job.ppa[1].github,)
            elif mode == "package_refresh_batch_write":
                githubs = tuple(dict.fromkeys(t.github for t in self.job.ppa[1]))
            elif mode == "change_build":
                context = self.current_dashboard_build_context()
                if context is not None:
                    githubs = (context.github,)
            elif mode in ("recipe_save", "recipe_text", "save_recipe_config"):
                link = self.job.ppa[0].link if mode == "save_recipe_config" else self.job.ppa[0]
                from .repository_links import invalidate_recipe_matches
                invalidate_recipe_matches(self.active_account)
                from .package_overview import project_package_rows
                project = self.project_profiles.selected
                if project:
                    githubs = tuple(dict.fromkeys(row[0] for row in project_package_rows(
                        project.repositories, self.home_panel.project_reviews) if row[7] == link))
            if githubs:
                self.project_correction_readback = (self.home_panel.project_identity, githubs, True)
        assistant = (self.project_assistant_dialog if self.job is not None
                     and self.job.mode.startswith("project_assistant_") else None)
        if self.job is not None and self.job.mode == "updates_download":
            self.updates.download_finished(self.job.cancelled.is_set())
        if self.job is not None and self.job.mode == "github_connection_status":
            self.github_connection.finished(self.job.ppa, self.job.cancelled.is_set())
        # Start one package read after the archive bootstrap (cache + live).
        # Never replace an explicitly queued view or resurrect an old account.
        load_selected = (self.account_job_active(("archives",))
                         and self.pending is None and self.detail_query is None
                         and (self.view_mode == "sources" or
                              (getattr(self.job, "source_name", "") == "deferred" and
                               self.view_mode in ("dashboard", "builds", "binaries")))
                         and self.table.item(self.table.currentRow(), 0) is not None)
        if self.job is not None and self.job.mode in ("repository_compare_batch", "team_compare_batch") and self.job.cancelled.is_set() and self.pending is None:
            self.status.setText(tr("Vergleich abgebrochen. Bereits geprüfte Ergebnisse bleiben sichtbar."))
        if self.job is not None and self.job.mode == "home_project":
            if (getattr(self.job, "source_name", "") == "project_monitor"
                    and not self.job.cancelled.is_set()):
                seconds = self.home_panel.project_monitor.currentData()
                if seconds:
                    self.project_monitor_backoff = min(8, self.project_monitor_backoff * 2) if self.project_monitor_failed else 1
                    self.project_monitor_timer.setInterval(seconds * self.project_monitor_backoff * 1000)
            if self.pending is None or self.pending[4] != "home_project":
                self.home_panel.project_refresh.setText(tr("Paketstände prüfen"))
                self.home_panel.finish_project_check(self.job.cancelled.is_set())
                if self.view_mode == "home" and not self.job.cancelled.is_set():
                    self.status.setText(tr("Projektprüfung beendet"))
                if self.job.cancelled.is_set() and self.view_mode == "home" and self.project_profiles.selected and self.project_profiles.selected.id == self.job.ppa[0]:
                    self.home_panel.project_note.setText(tr("Prüfung abgebrochen. Bereits geprüfte Ergebnisse bleiben sichtbar."))
        if self.job is not None and self.job.mode == "home_preview":
            if not self.job.cancelled.is_set() and self.view_mode == "home":
                self.home_auto_checked.add((self.job.account, *self.job.ppa))
            self.home_panel.check_button.setText(tr("Pakete prüfen"))
        self.job = None
        if self.closing:
            QTimer.singleShot(0, self.close)
        else:
            if assistant is not None:
                assistant.busy(False)
                if self.pending is None and self.pending_account is None:
                    assistant.after_request()
            if self.job is None:
                if load_selected:
                    if self.view_mode == "sources":
                        self.open_packages()
                    else:
                        self.open_selected_ppa()
                else:
                    self.start_pending()
            self.update_page_buttons()
            if self.job is None and self.pending is None:
                if getattr(self, "project_correction_readback", None) is not None:
                    identity, githubs, known = self.project_correction_readback
                    self.project_correction_readback = None
                    if self.view_mode == "home" and self.home_panel.project_identity == identity:
                        self.refresh_project_sources(githubs, known=known)
                if self.job is None and self.home_pending and self.view_mode == "home":
                    # Resolve the startup identity first instead of running a
                    # long anonymous project scan before the queued probe.
                    self.github_connection.tick()
                    if self.job is None:
                        self.load_home_preview()
                    elif self.home_panel.project_check_refs:
                        self.home_panel.set_project_phase(self.project_worker_wait_text())
                elif self.job is None and self.home_check_pending:
                    self.home_check_pending = False
                    self.compare_repository_page()
            self.updates.advance_update()
            self.refresh_job_center()

    def closeEvent(self, event):
        if self.write_in_progress():
            event.ignore()
            return
        if not self.closing:
            self.window_layout.save()
            if self.desktop.should_hide():
                self.hide()
                event.ignore()
                return
        if self.job is not None:
            self.closing = True
            self.pending = None
            self.pending_account = None
            self.job.cancelled.set()
            self.hide()
            event.ignore()
        else:
            editor = getattr(self, "debian_editor", None)
            if editor is not None and not editor.close():
                event.ignore()
                return
            self.desktop.close()
            self.updates.close()
            self.github_connection.close()
            self.settings_dialog.close()
            event.accept()
            if self.desktop.exit_requested:
                QTimer.singleShot(0, QApplication.instance().quit)


def main():
    reset_window = "--reset-window" in sys.argv[1:]
    app = QApplication([arg for arg in sys.argv if arg != "--reset-window"])
    app.setOrganizationName("LaunchpadDesktop")
    # Preserve QSettings and QStandardPaths identity across upgrades.
    app.setApplicationName("Launchpad Desktop")
    app.setApplicationDisplayName("Launchpad App")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(app_icon())
    settings = QSettings()
    translator = install_language(app, settings)
    if reset_window:
        from .ui_layout import reset_window_settings
        reset_window_settings(settings)
    directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    configure_public_cache(directory / "anonymous-http")
    window = MainWindow(Cache(directory / "cache.sqlite3"), settings, startup_home=True)
    window.show()
    QTimer.singleShot(0, window.window_layout.ensure_visible)
    window.github_connection.request()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
