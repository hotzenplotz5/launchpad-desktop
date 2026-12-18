"""Read-only mobile navigation; existing core adapters own all remote calls."""
from dataclasses import dataclass, replace
import re
import json
from functools import partial
from threading import Event
from time import monotonic
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import (QFile, QIODevice, QObject, Property, QThread,
                            QStandardPaths, QUrl, Signal, Slot, QTimer)
from PySide6.QtGui import QGuiApplication, QDesktopServices

from launchpad_desktop.git_discovery import (github_branches, github_repositories, owned_projects, personal_repositories,
                                             update_github_description, create_github_repository, change_github_archived,
                                             launchpad_teams, github_organizations)
from launchpad_desktop.repository_delete import DeletePreview, preview_repository, delete_repository
from launchpad_desktop.github_actions import actions_page, read_job_log, export_job_log, export_artifact
from launchpad_desktop.launchpad import (Cancelled, DetailPage, DetailRow, LogPreview, PAGE_SIZE,
                                         list_public_sources, list_public_builds, read_public_log, export_public_log,
                                         list_public_archives, list_public_recipes, list_public_recipe_builds,
                                         read_recipe_details, SourcePublication)
from launchpad_desktop.recipe_admin import list_project_repositories, read_import
from launchpad_desktop.dashboard_metrics import COUNTERS
from launchpad_desktop.ui_state import BUILD_STATES, PUBLICATION_STATES
from launchpad_desktop.multi_dashboard import multi_dashboard
from launchpad_desktop.build_management import BuildDetails, FAILED_BUILD_STATES, dashboard, read_build, change_build
from launchpad_desktop.actions_commands import dispatch_workflow, change_run, rerun_job
from launchpad_desktop.launchpad import (WriteUnconfirmed, format_build_log_findings,
                                         format_build_log_repair_hints, build_log_search_needle, upload_collision_summary,
                                         build_log_problem_summary)
from launchpad_desktop.operations import CopyResult, list_binary_publications
from launchpad_desktop.publication_chain import publication_chain, build_publication_chain
from launchpad_desktop.repository_links import repository_recipes, package_read_progress
from launchpad_desktop.repository_preferences import (read_association, remember_review_association,
                                                        save_association, forget_association)
# Import at startup so an omitted APK module cannot silently blank the dashboard.
from launchpad_desktop.package_overview import (overview_entries, overview_page_counts, merge_recipe_preview,
                                                read_recipe_inventory, package_task_categories)
from launchpad_desktop.project_overview import project_overview
from launchpad_desktop.package_refresh import (RefreshRow, ACTIONABLE, refresh_page, advance_refresh,
                                               compare_repository, iter_repository_comparisons,
                                               package_selection, with_cached_package_statuses, package_status_stale, team_recipe_status, compare_team_recipe, with_cached_team_statuses,
                                               refresh_package_batch, package_list_category, package_review_has_upload_rejection, package_target_summary, package_history_targets,
                                               recipe_review_observations, recipe_review_upload_rejections, recipe_review_upload_cleared,
                                               review_upload_rejection, merge_package_observations,
                                               package_read_error, package_source_states, package_problem_builds, package_single_problem, PackagingRepairRow,
                                               RepairReceipt, RepairFollowupRow, RepairExistingSourceRow,
                                               repair_receipt, repair_followup_page,
                                               advance_repair_followup, package_github_reads, package_status_card)
from launchpad_desktop.preflight import (run_preflight, project_dependency_graph, preflight_findings,
                                        package_chain_draft, package_chain_page)
from launchpad_desktop.package_overview import (project_package_rows, project_failure_candidates, group_project_failures,
                                                activity_failure_candidates, failure_signature_summary)
from admin_forms import (AdminRow, TemplateSearchPage, admin_page, admin_options, execute_admin, form_fields, assistant_plan,
                         assistant_template, automatic_setup_inputs, setup_jobs_page, setup_job_data,
                         validated_fields, committed_adoption_page, sync_comparison_page, edit_sync_context, prepare_sync_inputs,
                         adoption_edit_inputs)
from launchpad_desktop.project_assistant import ProjectPlan, PackageSetupValidation, poll_package_setups
from launchpad_desktop.packaging_templates import DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES
from launchpad_desktop.packaging_draft import DebianEditorSource, editor_target_supported, editor_metadata_facts, editor_local_diff
from launchpad_desktop.quilt_series import series_rows, change_series, append_patch, valid_patch_name
from launchpad_desktop.preflight import _chain_steps
from launchpad_desktop.chain_execution import (inspect_chain, execute_chain_step, automatic_chain_tick,
    chain_failure_choices, propose_chain_repair, load_execution, save_execution, remember_readback, remember_dispatch)
from launchpad_desktop.repair_tracking import (tracking_scope, tracking_key, load_tracking, record_tracking,
                                               observation_signature, known_repair_matches)
from mobile_text import exact_text, title_text, summary_text, row_text, command_text, choice_text, error_text, account_error_text


@dataclass(frozen=True)
class Request:
    kind: str
    value: str
    view: str
    offset: int = 0
    ids: tuple[int, ...] = ()
    log_url: str = ""
    github_account: str = ""
    lp_account: str = ""
    build_kind: str = ""
    source: SourcePublication | None = None
    plan: ProjectPlan | None = None
    package_name: str = ""
    filter_state: str | None = None
    sources: tuple[SourcePublication, ...] = ()
    copy_result: CopyResult | None = None
    archives: tuple[str, ...] = ()
    refresh_repository: str = ""
    refresh_recipe: str = ""
    package_setup: bool = False
    repository_scope: str = "shared"
    repository_refs: tuple[str, ...] = ()
    repository_profile_name: str = ""
    package_batch: tuple[tuple[str, ...], ...] = ()
    package_push: str | None = None
    package_owner: str = ""
    project_recipe_refs: tuple[str, ...] = ()
    project_ppas: tuple[str, ...] = ()
    planned_ppa_targets: tuple = ()
    planned_repository_targets: tuple = ()
    expected_archive: str = ""
    sync_build_series: str = ""
    setup_inputs: tuple = ()
    adoption_input: tuple = ()
    adoption_receipt: tuple = ()
    sync_review: tuple = ()
    adoption_revision: tuple = ()
    setup_preferred: tuple = ()
    resume_setup: bool = False
    analysis_build: str = ""
    analysis_recipe: str = ""
    repair_attempt: int = 1
    analysis_preview: LogPreview | None = None
    repair_receipt: RepairReceipt | None = None
    preflight_targets: tuple = ()
    failure_targets: tuple = ()
    package_target_scope: tuple[str, ...] = ()
    home_inventory: bool = False
    chain_plan: str = ""
    chain_german: bool = True
    github_head: str = ""
    source_path: str = ""
    repository_entry: DetailRow | None = None
    issue_state: str = "open"
    bug_identity: tuple[str, ...] = ()
    bug_actor: str = ""
    comparison_candidates: tuple = ()
    comparison_heads: tuple = ()
    build_source: BuildDetails | None = None
    template_sources: str = DEFAULT_SOURCES
    github_template_sources: str = DEFAULT_GITHUB_SOURCES
    editor_target: object = None
    editor_snapshot: DebianEditorSource | None = None
    editor_edits: tuple[tuple[str, str], ...] = ()


# Presentation-only: canonical provider values remain untouched in requests and DTOs.
_LABEL_PAIRS = (
    ("Package", "Paket"),
    ("Package / Build", "Paket / Build"),
    ("Binary package", "Binärpaket"),
    ("Version", "Version"),
    ("Series", "Serie"),
    ("Ubuntu series", "Ubuntu-Serie"),
    ("Architecture", "Architektur"),
    ("Build status", "Build-Status"),
    ("Created", "Erstellt"),
    ("Started", "Gestartet"),
    ("Finished", "Beendet"),
    ("Duration", "Dauer"),
    ("Target PPA", "Ziel-PPA"),
    ("Build archive", "Build-Archiv"),
    ("Publication status", "Publikationsstatus"),
    ("Source package", "Quellpaket"),
    ("Source version", "Quellversion"),
    ("Producing build (API)", "Erzeugender Build (API)"),
    ("Publication (API)", "Publikation (API)"),
    ("Project", "Projekt"),
    ("Title", "Titel"),
    ("Description", "Beschreibung"),
    ("Type", "Typ"),
    ("Default branch", "Standardbranch"),
    ("Changed", "Geändert"),
    ("Visibility", "Sichtbarkeit"),
    ("Last push", "Letzter Push"),
    ("Protected", "Geschützt"),
    ("Recipe", "Rezept"),
    ("Daily target PPA", "Daily-Ziel-PPA"),
    ("Daily target PPA (API)", "Daily-Ziel-PPA (API)"),
    ("Version pattern", "Versionsmuster"),
    ("Owner (API)", "Eigentümer (API)"),
    ("Relationship", "Beziehung"),
    ("Stage", "Stufe"),
    ("Value / status", "Wert / Status"),
    ("Evidence / note", "Nachweis / Hinweis"),
    ("File", "Datei"),
    ("Event", "Ereignis"),
    ("Conclusion", "Ergebnis"),
    ("Attempt", "Versuch"),
    ("Field", "Feld"),
    ("Value", "Wert"),
    ("Warning", "Warnung"),
    ("Archive", "Archiv"),
    ("State", "Zustand"),
    ("Group", "Gruppe"),
    ("Package / version / architecture / status", "Paket / Version / Architektur / Status"),
    ("Project chain", "Projektkette"),
    ("Launchpad project", "Launchpad-Projekt"),
    ("Git import", "Git-Import"),
    ("Options", "Optionen"),
    ("Published sources", "Veröffentlichte Quellen"),
    ("Public PPA", "Öffentliches PPA"),
    ("New recipe", "Neues Rezept"),
    ("Public Git import", "Öffentlicher Git-Import"),
    ("Enabled architectures", "Aktive Architekturen"),
    ("Settings", "Einstellungen"),
    ("Publish", "Veröffentlichen"),
    ("Build debug symbols", "Debug-Symbole bauen"),
    ("Publish debug symbols", "Debug-Symbole veröffentlichen"),
    ("Processors", "Prozessoren"),
    ("Dependencies", "Abhängigkeiten"),
    ("Daily target", "Daily-Ziel"),
    ("Daily / series", "Daily / Serien"),
    ("Manual build", "Manueller Build"),
    ("Source", "Quelle"),
    ("Review", "Prüfung"),
    ("Last success", "Letzter Erfolg"),
    ("Build", "Build"), ("Log", "Log"), ("Web", "Web"),
    ("Branch", "Branch"), ("Daily", "Daily"), ("Runner", "Runner"),
    ("Build recipe", "Build-Rezept"), ("Daily builds", "Daily-Builds"),
    ("Ubuntu series", "Ubuntu-Serien"), ("Launchpad base repository", "Launchpad-Basisrepository"),
    ("Launchpad target (project / package / person)", "Launchpad-Ziel (Projekt / Paket / Person)"),
    ("Repository type", "Repository-Typ"), ("Launchpad default branch", "Launchpad-Standardbranch"),
    ("Launchpad ref commit", "Launchpad-Ref-Commit"), ("Import review status", "Import-Review-Status"),
    ("Last successful import", "Letzter erfolgreicher Import"), ("GitHub import source", "GitHub-Importquelle"),
    ("GitHub default branch", "GitHub-Standardbranch"), ("Last recipe build (reference)", "Letzter Recipe-Build (Referenz)"),
    ("Built Git commit", "Gebauter Git-Commit"), ("Binary builds / package versions", "Binär-Builds / Paketversionen"),
    ("Repository", "Repository"), ("Name", "Name"), ("Pocket", "Pocket"),
)
_STATE_PAIRS = (
    ("Successfully built", "Erfolgreich gebaut"),
    ("Failed to build", "Build fehlgeschlagen"),
    ("Failed to upload", "Upload fehlgeschlagen"),
    ("Chroot problem", "Chroot-Problem"),
    ("Dependency wait", "Wartet auf Abhängigkeiten"),
    ("Needs building", "Wartet auf Build"),
    ("Currently building", "Wird gebaut"),
    ("Gathering build output", "Build-Ausgabe wird gesammelt"),
    ("Uploading build", "Build wird hochgeladen"),
    ("Cancelling build", "Build wird abgebrochen"),
    ("Cancelled build", "Build abgebrochen"),
    ("Build for superseded Source", "Build einer überholten Quelle"),
    ("Published", "Veröffentlicht"),
    ("Pending", "Ausstehend"),
    ("Superseded", "Überholt"),
    ("Deleted", "Gelöscht"),
    ("Obsolete", "Veraltet"),
    ("Removal pending", "Entfernung vorgemerkt"),
    ("queued", "Warteschlange"),
    ("requested", "Angefordert"),
    ("waiting", "Wartend"),
    ("pending", "Ausstehend"),
    ("in_progress", "Läuft"),
    ("completed", "Abgeschlossen"),
    ("success", "Erfolgreich"),
    ("failure", "Fehlgeschlagen"),
    ("timed_out", "Zeitüberschreitung"),
    ("startup_failure", "Start fehlgeschlagen"),
    ("action_required", "Aktion erforderlich"),
    ("stale", "Veraltet"),
    ("cancelled", "Abgebrochen"),
    ("skipped", "Übersprungen"),
    ("neutral", "Neutral"),
    ("Private", "Privat"),
    ("Public", "Öffentlich"),
    ("Archived", "Archiviert"),
    ("Active", "Aktiv"),
    ("Standalone", "Eigenständig"),
    ("Yes", "Ja"),
    ("No", "Nein"),
)
_STATUS_HEADERS = frozenset(("Status", "Build-Status", "Build status", "State", "Zustand",
                             "Ergebnis", "Conclusion", "Publikationsstatus", "Publication status",
                             "Sichtbarkeit", "Visibility", "Geschützt", "Protected", "Daily", "Typ", "Type"))


def localized(value, german, pairs):
    for en, de in pairs:
        if value == en or value == de:
            return de if german else en
    return value


def display_label(value, german):
    return exact_text(localized(value, german, _LABEL_PAIRS), german)


def display_state(header, value, german):
    return localized(value, german, _STATE_PAIRS) if header in _STATUS_HEADERS else value


def filter_states(view):
    if view in ("builds", "multi_dashboard", "current_activity"):
        return ["", *BUILD_STATES]
    if view == "binaries":
        return [s for s in PUBLICATION_STATES if s != "Entfernung vorgemerkt"] + [""]
    return []


def filtered_request(request, name, state):
    multi = request.kind == "account" and request.view in ("multi_dashboard", "current_activity")
    if (not multi and request.kind != "ppa") or state not in filter_states(request.view):
        raise ValueError("Unsupported filter")
    return replace(request, offset=0, package_name="" if multi else name.strip(), filter_state=state)


@dataclass(frozen=True)
class SourceRow(DetailRow):
    source: SourcePublication | None = None


@dataclass(frozen=True)
class BuildRow(DetailRow):
    reviewed: BuildDetails | None = None


@dataclass(frozen=True)
class BuildSourceRow(DetailRow):
    observed: BuildDetails | None = None


@dataclass(frozen=True)
class DeleteRow(DetailRow):
    reviewed: DeletePreview | None = None


@dataclass(frozen=True)
class CreateRow(DetailRow):
    pass


@dataclass(frozen=True)
class IssueCreateRow(DetailRow):
    pass


@dataclass(frozen=True)
class PullCreateRow(DetailRow):
    relation: str = ""
    destination: str = ""
    base_branch: str = ""


@dataclass(frozen=True)
class DebianEditorRow(DetailRow):
    snapshot: DebianEditorSource | None = None
    path: str = ""


@dataclass(frozen=True)
class DebianEditorPage(DetailPage):
    snapshot: DebianEditorSource | None = None


QUILT_PREFIX = "debian/patches/"
DEBIAN_LOCAL_COMMANDS = ("debian_edit_file", "debian_review", "debian_quilt_change",
                         "debian_quilt_add", "debian_quilt_new")


def editor_series_path(path):
    return path.startswith(QUILT_PREFIX) and (path == QUILT_PREFIX + "series" or path.endswith(".series"))


def editor_contents(snapshot, edits):
    return {**{f.path: f.before for f in snapshot.files}, **dict(edits)}


def editor_available_patches(contents, path):
    listed = {row[1] for row in series_rows(contents[path])}
    return tuple(sorted(p[len(QUILT_PREFIX):] for p in contents
                        if p.startswith(QUILT_PREFIX) and valid_patch_name(p[len(QUILT_PREFIX):])
                        and p[len(QUILT_PREFIX):] not in listed))


def debian_editor_page(snapshot, edits=()):
    target = snapshot.target
    changes = dict(edits)
    original = {f.path: f.before for f in snapshot.files}
    contents = editor_contents(snapshot, edits)
    rows = [DebianEditorRow(("Local draft / Lokaler Entwurf", str(len(changes))), snapshot=snapshot)]
    for path, text in contents.items():
        state = "New / Neu" if path not in original else "Modified / Geändert" if path in changes else "Git"
        if editor_series_path(path):
            entries = series_rows(text)
            state += " · Quilt: " + str(sum(enabled for _, _, enabled in entries)) + "/" + str(len(entries))
        rows.append(DebianEditorRow((path, state), action_steps=(text,), snapshot=snapshot, path=path))
    metadata = editor_metadata_facts(contents)
    summary = target.branch + " @ " + target.github_sha + "\n" + target.archive + " · " + target.series
    summary += "\nPublished / Veröffentlicht: " + (target.publication_version_label or "—")
    summary += "\n" + ("Local draft – not published / Lokaler Entwurf – nicht veröffentlicht"
                         if any(path in changes for path in ("debian/control", "debian/changelog"))
                         else "Loaded Git source / Geladener Git-Quellstand")
    if metadata:
        facts, dependencies = metadata
        summary += "\n" + "\n".join(key + ": " + value for key, value in facts)
        summary += "\nDeclared dependencies / Deklarierte Abhängigkeiten"
        for name, fields in dependencies:
            summary += "\n" + name + "\n" + "\n".join(key + ": " + value for key, value in fields)
        if not dependencies:
            summary += "\n—"
    else:
        summary += "\nControl missing or ambiguous / Control fehlt oder ist nicht eindeutig"
    if snapshot.omitted:
        summary += "\nOmitted / Nicht geladen: " + ", ".join(snapshot.omitted)
    return DebianEditorPage(target.github + " · Debian", ("File", "State"), tuple(rows), 0, False,
                            summary, snapshot=snapshot)


@dataclass(frozen=True)
class PullActionRow(DetailRow):
    identity: str = ""
    head: str = ""
    filename: str = ""
    offset: int = 0


PULL_DETAIL_COMMANDS = ("pull_comment", "pull_review", "pull_merge")
PULL_WRITE_COMMANDS = ("pull_create", "pull_create_upstream", *PULL_DETAIL_COMMANDS, "pull_inline_comment")


def pull_action_matches(request, row):
    return (isinstance(row, PullActionRow)
            and re.fullmatch(r"[1-9][0-9]{0,11}@[0-9a-f]{40}:[0-9a-f]{40}", row.identity)
            and request.source_path in (row.identity, row.identity.split("@")[0])
            and (not request.github_head or request.github_head == row.head))


@dataclass(frozen=True)
class IssueMetadataRow(DetailRow):
    reviewed: tuple = ()


@dataclass(frozen=True)
class IssueCatalogRow(DetailRow):
    reviewed: tuple = ()


@dataclass(frozen=True)
class LaunchpadBugCreateRow(DetailRow):
    pass


def command_actor(command, row, lp_actor, github_actor):
    if command.startswith("lp_bug_"):
        return lp_actor
    if command in ("package_refresh", "advance_repair_followup", "use_existing_repair"):
        return lp_actor
    if command in ("assistant_repository", "assistant_commit_adoption", "assistant_commit_sync"):
        return github_actor
    if command == "compare_copy":
        return row.reviewed.owner
    if isinstance(row, AdminRow) or command in ("retry_build", "cancel_build") or (command == "delete_repo" and row.reviewed.provider == "launchpad"):
        return lp_actor
    return github_actor


def command_options(request, row, lp_actor="", github_actor=""):
    from launchpad_desktop.launchpad import LaunchpadBugRow, project_bug_milestone_supported
    if isinstance(row, LaunchpadBugCreateRow):
        return ["lp_bug_create"] if request.kind == "project" and request.view == "lp_bugs" and lp_actor and lp_actor == request.lp_account == request.bug_actor else []
    if isinstance(row, LaunchpadBugRow):
        if request.view == "lp_bug_detail" and row.bug_identity == request.bug_identity and lp_actor and lp_actor == request.lp_account == request.bug_actor:
            return ["lp_bug_edit", "lp_bug_task", "lp_bug_comment"] + (["lp_bug_milestone"] if project_bug_milestone_supported(row) else [])
        return []
    if isinstance(row, RepairFollowupRow):
        return ["advance_repair_followup"] if (request.view == "repair_followup" and row.receipt == request.repair_receipt
                and row.reviewed and lp_actor and lp_actor == request.lp_account) else []
    if isinstance(row, RepairExistingSourceRow):
        return ["use_existing_repair"] if (request.view == "packaging_analysis" and row.reviewed
                and github_actor and github_actor == request.github_account
                and lp_actor and lp_actor == request.lp_account) else []
    if isinstance(row, DebianEditorRow):
        if (request.view != "debian_editor" or request.editor_snapshot != row.snapshot or not row.snapshot
                or github_actor != request.github_account):
            return []
        if not row.path:
            return ["debian_review"] if request.editor_edits else []
        contents = editor_contents(row.snapshot, request.editor_edits)
        if row.path not in contents:
            return []
        actions = ["debian_edit_file"]
        if editor_series_path(row.path):
            if series_rows(contents[row.path]):
                actions.append("debian_quilt_change")
            if editor_available_patches(contents, row.path):
                actions.append("debian_quilt_add")
            actions.append("debian_quilt_new")
        return actions
    if isinstance(row, PackagingRepairRow):
        return ["commit_packaging_repair"] if request.view in ("packaging_analysis", "debian_editor_review") and row.reviewed and github_actor and github_actor == request.github_account else []
    if isinstance(row, RefreshRow):
        return ["package_refresh"] if row.reviewed and row.reviewed.state in ACTIONABLE and lp_actor and lp_actor == request.lp_account else []
    if isinstance(row, AdminRow):
        return admin_options(request, row, lp_actor, github_actor)
    if isinstance(row, DeleteRow) and row.reviewed and row.reviewed.allowed:
        before = row.reviewed
        actor = github_actor if before.provider == "github" else lp_actor
        return ["delete_repo"] if actor and actor == before.account else []
    if request.kind == "github_owner" and github_actor and github_actor == request.github_account == request.value:
        if isinstance(row, CreateRow):
            return ["create_repo"]
        if row.github_name and len(row.cells) >= 6:
            return ["edit_description", "restore_repo" if row.cells[5] == "Archiviert" else "archive_repo"]
    """Derive commands from reviewed immutable DTOs and verified identities."""
    if isinstance(row, BuildRow) and row.reviewed and lp_actor and lp_actor == request.lp_account:
        return (["retry_build"] if row.reviewed.can_retry else []) + (["cancel_build"] if row.reviewed.can_cancel else [])
    if request.kind == "github" and github_actor and github_actor == request.github_account:
        if request.view in ("repo_labels", "repo_milestones") and isinstance(row, IssueCatalogRow):
            return ["catalog_edit" if row.reviewed else "catalog_create"]
        if request.view == "issues" and isinstance(row, IssueCreateRow):
            return ["issue_create"]
        if isinstance(row, PullCreateRow):
            if request.view == "pulls" and not row.relation:
                return ["pull_create"]
            if request.view == "upstreams" and row.relation in ("parent", "source") and row.destination:
                return ["pull_create_upstream"]
        if pull_action_matches(request, row):
            if request.view == "pull_detail" and not row.filename:
                return list(PULL_DETAIL_COMMANDS)
            if request.view == "pull_files" and row.filename and row.offset == request.offset and row.action_steps:
                from launchpad_desktop.git_discovery import pull_diff_lines
                return ["pull_inline_comment"] if pull_diff_lines(row.action_steps[0]) else []
        if (request.view in ("issue_labels", "issue_assignees", "issue_milestones")
                and isinstance(row, IssueMetadataRow) and len(row.reviewed) == 6):
            if request.view == "issue_milestones":
                return ["issue_metadata_set"] if row.reviewed[1] == "no" else []
            return ["issue_metadata_remove" if row.reviewed[1] == "yes" else "issue_metadata_add"]
        if (request.view == "issue_detail" and request.ids == (row.action_id,)
                and row.action_id > 0 and len(row.cells) == 10 and len(row.action_steps) == 1):
            commands = ["issue_edit", "issue_comment"]
            if row.cells[2] == "open":
                commands.append("issue_close")
            elif row.cells[2] == "closed":
                commands.append("issue_reopen")
            return commands
        if request.view == "workflows" and row.action_id > 0:
            return ["dispatch"]
        if request.view == "runs" and row.action_id > 0 and row.action_attempt > 0 and len(row.cells) >= 6:
            if row.cells[4] != "completed":
                return ["cancel_run"]
            if row.cells[5] == "failure":
                return ["rerun_failed"]
        if request.view == "jobs" and row.action_id > 0 and len(row.cells) >= 3 and row.cells[1] == "completed":
            return ["rerun_job"]
    return []


def execute_command(request, row, command, actor, ref, inputs, cancelled, cache=None):
    if command == "assistant_commit_sync":
        if command not in command_options(request, row, request.lp_account, actor):
            raise ValueError("Invalid reviewed synchronization")
        from launchpad_desktop.packaging_draft import commit_sync_draft
        return commit_sync_draft(actor, row.reviewed, cancelled, account=request.lp_account, cache=cache)
    if command == "assistant_commit_adoption":
        if command not in command_options(request, row, request.lp_account, actor):
            raise ValueError("Invalid reviewed adoption")
        from launchpad_desktop.packaging_draft import commit_setup_draft
        return commit_setup_draft(actor, request.lp_account, row.reviewed, cancelled)
    gh_actor = request.github_account if command == "use_existing_repair" else actor
    if command not in command_options(request, row, actor, gh_actor):
        raise ValueError("Invalid reviewed command")
    if command == "lp_bug_create":
        from launchpad_desktop.launchpad import create_launchpad_bug
        return create_launchpad_bug(actor, (request.kind, request.value), json.loads(inputs), cancelled)
    if command in ("lp_bug_edit", "lp_bug_task", "lp_bug_comment", "lp_bug_milestone"):
        from launchpad_desktop.launchpad import write_launchpad_bug
        return write_launchpad_bug(actor, row, command.removeprefix("lp_bug_"), json.loads(inputs), cancelled)
    if command in ("pull_create", "pull_create_upstream"):
        from launchpad_desktop.git_discovery import write_github_pull
        payload = json.loads(inputs)
        fields = {"head", "base", "title", "body", "draft"}
        if command == "pull_create":
            fields.add("source")
        if (not isinstance(payload, dict) or set(payload) != fields
                or type(payload["draft"]) is not bool
                or any(not isinstance(payload[k], str) for k in fields - {"draft"})):
            raise ValueError("Invalid pull request input")
        values = (payload["head"].strip(), payload["base"].strip(), payload["title"].strip(),
                  payload["body"], payload["draft"])
        if not all(values[:3]):
            raise ValueError("Head, base and title required")
        if command == "pull_create_upstream":
            values = (row.relation, row.destination, *values)
            action = "create_upstream"
        else:
            values = (payload["source"].strip(), *values)
            action = "create"
        return write_github_pull(request.value, request.github_head, "", actor, action, values, cancelled)
    if command in (*PULL_DETAIL_COMMANDS, "pull_inline_comment"):
        from launchpad_desktop.git_discovery import write_github_pull, pull_diff_lines
        payload = json.loads(inputs)
        fields = {"pull_comment": ("body",), "pull_review": ("event", "body"),
                  "pull_merge": ("method",), "pull_inline_comment": ("anchor", "body")}[command]
        if (not isinstance(payload, dict) or set(payload) != set(fields)
                or any(not isinstance(payload[k], str) for k in fields)):
            raise ValueError("Invalid pull request input")
        action = command.removeprefix("pull_")
        values = tuple(payload[k] for k in fields)
        if command == "pull_inline_comment":
            anchors = pull_diff_lines(row.action_steps[0])
            selected = payload["anchor"]
            if not selected.isdecimal() or len(selected) > 8 or not 0 <= int(selected) < len(anchors):
                raise ValueError("Select an observed diff line")
            action = "inline"
            values = (row.filename, row.offset, *anchors[int(selected)], payload["body"])
        return write_github_pull(request.value, row.head, row.identity, actor, action, values, cancelled)
    if command in ("catalog_create", "catalog_edit"):
        from launchpad_desktop.git_discovery import write_github_issue
        return write_github_issue(request.value, "", "", actor, "catalog",
                                  (request.view, request.offset, row.reviewed, json.loads(inputs)), cancelled)
    if command in ("issue_create", "issue_edit", "issue_comment", "issue_close", "issue_reopen",
                                "issue_metadata_add", "issue_metadata_remove", "issue_metadata_set"):
        from launchpad_desktop.git_discovery import write_github_issue
        if command.startswith("issue_metadata_"):
            return write_github_issue(request.value, "", str(request.ids[0]), actor, "metadata",
                                      (request.view, request.offset, row.reviewed), cancelled)
        number = "" if command == "issue_create" else str(row.action_id)
        if command in ("issue_create", "issue_edit", "issue_comment"):
            payload = json.loads(inputs)
            fields = {"body"} if command == "issue_comment" else {"title", "body"}
            if not isinstance(payload, dict) or set(payload) != fields or any(
                    not isinstance(value, str) for value in payload.values()):
                raise ValueError("Invalid issue input")
            if command == "issue_create":
                action, values = "create", (payload["title"].strip(), payload["body"])
            elif command == "issue_edit":
                action, values = "edit", (row.cells[0], row.action_steps[0],
                                          payload["title"].strip(), payload["body"])
            else:
                action, values = "comment", (payload["body"],)
        else:
            action, values = "state", (row.cells[2], "closed" if command == "issue_close" else "open")
        return write_github_issue(request.value, "", number, actor, action, values, cancelled)
    if command == "commit_packaging_repair":
        from launchpad_desktop.git_discovery import commit_packaging_repair
        return repair_receipt(row.reviewed, commit_packaging_repair(actor, row.reviewed, cancelled))
    if command == "use_existing_repair":
        receipt = RepairReceipt(replace(row.reviewed, auto_followup=True), row.reviewed.head)
        from launchpad_desktop.repair_tracking import register_durable_repair
        register_durable_repair(actor, request.github_account, receipt, cache, cancelled)
        return receipt
    if command == "advance_repair_followup":
        with package_github_reads(request.github_account):
            return advance_repair_followup(actor, row, cancelled, cache=cache)
    if isinstance(row, RefreshRow):
        if request.package_owner and request.package_owner != actor:
            return advance_refresh(actor, row.reviewed, cancelled, cache=cache, owner=request.package_owner)
        return advance_refresh(actor, row.reviewed, cancelled, cache=cache)
    if isinstance(row, AdminRow):
        return execute_admin(request, row, command, actor, inputs, cancelled, cache)
    if command in ("retry_build", "cancel_build"):
        result = change_build(actor, (row.reviewed, "retry" if command == "retry_build" else "cancel"), cancelled)
        return "Build: " + result.state
    if command == "delete_repo":
        before = row.reviewed
        if ref != before.name or inputs != "confirmed":
            raise ValueError("Deletion confirmation mismatch")
        result = delete_repository(actor, before, cancelled)
        return "Repository deleted: " + result.name
    if command == "edit_description":
        name, description = update_github_description(actor, row.github_name, row.cells[1], ref, cancelled)
        return "Description updated: " + name
    if command in ("archive_repo", "restore_repo"):
        previous = row.cells[5] == "Archiviert"
        name, archived = change_github_archived(actor, row.github_name, previous, not previous, cancelled)
        return name + (" · archived" if archived else " · active")
    if command == "create_repo":
        options = json.loads(inputs)
        name = ref.strip()
        if not name or "/" in name or type(options.get("private")) is not bool or type(options.get("auto_init")) is not bool or not isinstance(options.get("description"), str):
            raise ValueError("Invalid repository creation options")
        full_name, private = create_github_repository(actor, name, options["description"], options["private"], options["auto_init"], cancelled)
        return "Repository created: " + full_name
    if command == "dispatch":
        payload = json.loads(inputs) if inputs.strip() else {}
        return dispatch_workflow((actor, request.value, row.action_id, ref, payload), cancelled)
    if command == "rerun_job":
        return rerun_job((actor, request.value, *request.ids, row.action_id,
                          request.offset, *row.cells[:3]), cancelled)
    return change_run((actor, request.value, request.ids[0], row.action_id, row.action_attempt,
                       row.cells[4], row.cells[5], "cancel" if command == "cancel_run" else "rerun-failed-jobs"), cancelled)


def details(title, fields, summary=""):
    return DetailPage(title, ("Field", "Value"), tuple(DetailRow((key, str(value))) for key, value in fields), 0, False, summary)


def _target_scope(target):
    # Stable selected destination, not a stale revision. Refresh can show a
    # new HEAD for the same recipe/source/branch/archive/series.
    return (target.github, target.repository, target.recipe, target.import_link,
            target.branch, target.archive, target.series)


def _scoped_package_page(page, scope):
    if not scope:
        return page
    rows = tuple(row for row in page.rows if isinstance(row, RefreshRow) and row.reviewed
                 and _target_scope(row.reviewed) == scope)
    if len(rows) != 1:
        return replace(page, rows=(), has_next=False,
                       summary=page.summary + "\nSelected target no longer uniquely confirmed. Return to the package list and review again.")
    return replace(page, rows=rows, has_next=False)


def issue_page(request, page):
    """Project a verified repository issue DTO without another remote read."""
    value, view, path = request.value, request.view, page.path
    if page.repository != value or page.kind != view or (
            view not in ("issues", "repo_labels", "repo_milestones") and request.ids != (int(path),)):
        raise ValueError("Unexpected issue page")
    if view in ("repo_labels", "repo_milestones"):
        label = view == "repo_labels"
        headers = ("Name", "Beschreibung", "Farbe") if label else ("Titel", "Beschreibung", "Status", "Fällig am")
        rows = tuple(IssueCatalogRow(row[:len(headers)], reviewed=row) for row in page.rows)
        return DetailPage(value + (" · Labels" if label else " · Milestones"), headers, rows, page.offset, page.has_next, "")
    if view in ("issue_labels", "issue_assignees", "issue_milestones"):
        headers = ("Name", "Zugeordnet", "Information")
        rows = tuple(IssueMetadataRow(row[:3], reviewed=row) for row in page.rows)
        return DetailPage(value + " · Issue #" + path, headers, rows, page.offset, page.has_next, "")
    if view == "issue_comments":
        headers = ("Autor", "Erstellt", "Geändert")
        rows = tuple(DetailRow(row[:3], action_steps=(row[3],)) for row in page.rows)
    else:
        headers = ("Titel", "Nr.", "Status", "Autor", "Labels", "Zuweisungen", "Meilenstein",
                   "Geändert", "Kommentare", "Statusgrund")
        rows = tuple(DetailRow((row[1], row[0], *row[2:10]), action_id=int(row[0]),
                               action_steps=(row[10],) if view == "issue_detail" else ())
                     for row in page.rows)
    return DetailPage(value + " · " + ("Issues" if view == "issues" else
                      "Issue #" + path if view == "issue_detail" else "Issue #" + path + " · Comments"),
                      headers, rows, page.offset, page.has_next,
                      "State: " + request.issue_state if view == "issues" else "")


def read_page(request, cancelled, cache=None):
    """One explicit, bounded public read; no local account implies authentication."""
    kind, value, view, offset = request.kind, request.value, request.view, request.offset
    if cancelled.is_set():
        raise Cancelled()
    if view in ("debian_editor", "debian_editor_review"):
        from launchpad_desktop.packaging_draft import read_debian_editor, prepare_debian_editor
        with package_github_reads(request.github_account):
            snapshot = request.editor_snapshot or read_debian_editor(request.editor_target, cancelled)
            if snapshot.target.identity != request.editor_target.identity:
                raise ValueError("Editor source changed")
            if view == "debian_editor":
                return debian_editor_page(snapshot, request.editor_edits)
            repair = prepare_debian_editor(snapshot, request.editor_edits, cancelled)
        detail = repair.repository + " · " + repair.branch + " @ " + repair.head + "\n" + repair.archive + " · " + repair.series
        evidence = "\n".join((*repair.draft.quilt_evidence, repair.diff))
        return DetailPage("Review Debian changes / Debian-Änderungen prüfen", ("Field", "Value"),
                          (PackagingRepairRow(("Reviewed changes / Geprüfte Änderungen", detail),
                                              action_steps=(evidence,), reviewed=repair),), 0, False,
                          "No changes committed / Noch keine Änderungen committet")
    if view == "package_chain":
        with package_github_reads(request.github_account):
            return package_chain_page(request.chain_plan, cancelled, german=request.chain_german)
    if view == "package_failure_groups":
        return group_project_failures(request.failure_targets, cancelled)
    if view == "package_preflight":
        reports, skipped = run_preflight(request.preflight_targets, cancelled, request.github_account)
        return reports, project_dependency_graph(reports), skipped
    admin = admin_page(request, cancelled, cache)
    if admin is not None:
        return admin
    if kind == "github" and view == "repository_recipes":
        return repository_recipes((request.refresh_repository, value), offset, cancelled, account=request.lp_account)
    if kind == "github" and view == "repository_workspace":
        row = request.repository_entry
        if row is None or row.github_name != value:
            raise ValueError("Repository selection changed")
        return DetailPage(value, ("Repository", "Description"), (replace(row, cells=row.cells[:2]),), 0, False, "")
    if kind == "github" and view == "fork_pulls":
        from launchpad_desktop.git_discovery import fork_pull_watch
        watch = fork_pull_watch(value, request.github_account or "", cancelled, cache)
        rows = tuple(RepositorySourceRow((r[0] + " #" + r[1], r[2], r[3], r[4], r[5], r[6]),
                     github_name=r[0], path=r[1]) for r in watch.rows)
        summary = watch.label + (" · partial / begrenzt" if watch.partial else "")
        if watch.unread:
            summary += "\n" + "\n".join(v[2] for v in watch.unread)
        return DetailPage(value + " · Fork PRs", ("PR", "Direction", "State", "Review", "Title", "Updated"),
                          rows, 0, False, summary or "No confirmed fork / Kein bestätigter Fork")
    if kind == "github" and view == "upstreams":
        from launchpad_desktop.git_discovery import github_source_page
        page = github_source_page(value, request.github_head, "upstreams", "", 0,
                                  request.github_account or None, cancelled)
        rows = tuple(PullCreateRow((r[1], r[0], r[2]), relation=r[0],
                                  destination=r[1], base_branch=r[2]) for r in page.rows)
        return DetailPage(value + " · Upstream", ("Repository", "Relation", "Default branch"),
                          rows, 0, False, page.text)
    if kind == "github" and view in ("source_tree", "source_blob", "pulls", "pull_detail", "pull_files", "pull_reviews", "pull_comments", "pull_inline"):
        from launchpad_desktop.git_discovery import github_source_page
        source_kind = {"source_tree": "tree", "source_blob": "blob"}.get(view, view)
        page = github_source_page(value, request.github_head, source_kind, request.source_path, offset,
                                  request.github_account or None, cancelled)
        if page.repository != value or page.kind != source_kind:
            raise ValueError("Repository response changed")
        if source_kind == "tree":
            rows = tuple(RepositorySourceRow((str(r[0]), str(r[1]), str(r[3] if r[3] is not None else "")),
                         head=page.head, path="/".join(filter(None, (page.path, r[0]))), entry_kind=r[1]) for r in page.rows)
            if page.path:
                rows = (RepositorySourceRow(("..", "tree", ""), head=page.head,
                        path=page.path.rpartition("/")[0], entry_kind="tree"), *rows)
            return DetailPage(value + " · " + (page.path or "/"), ("Name", "Type", "Size"), rows, 0, False, "")
        if source_kind == "blob":
            return DetailPage(value + " · " + page.path, ("File",),
                              (DetailRow((page.path,), action_steps=(page.text,)),), 0, False, "")
        if source_kind == "pulls":
            rows = tuple(RepositorySourceRow((r[1], r[0], *r[2:]), path=r[0]) for r in page.rows)
            return DetailPage(value + " · Pull Requests", ("Title", "Nr.", "State", "Author", "Updated", "Draft"),
                              rows, page.offset, page.has_next, "")
        return pull_result_page(page)
    if kind == "github_owner" and view == "organizations":
        return github_organizations(value, offset, cancelled)
    if kind == "github_owner" and view == "repositories":
        if request.repository_scope.startswith("project:") and request.repository_refs and not any(ref.endswith("/*") for ref in request.repository_refs):
            from launchpad_desktop.git_discovery import project_repositories
            page = project_repositories(value, request.repository_refs, offset, cancelled,
                                        authenticated=bool(request.github_account), name=request.repository_profile_name)
            return with_cached_package_statuses(cache, request.lp_account, page)
        if request.repository_scope == "exact":
            page = github_repositories(value, 0, cancelled, authenticated=bool(request.github_account),
                                       exact_name=request.repository_refs[0])
            return with_cached_package_statuses(cache, request.lp_account, page)
        if request.repository_scope == "inventory_own":
            from launchpad_desktop.git_discovery import repository_inventory
            if not request.github_account or request.github_account.casefold() != value.casefold():
                raise ValueError("Repository inventory requires matching GitHub identity")
            return with_cached_package_statuses(cache, request.lp_account, repository_inventory(value, cancelled, authenticated=True))
        if request.repository_scope in ("recent_public", "recent_own"):
            verified = request.repository_scope == "recent_own" and bool(request.github_account) and request.github_account.casefold() == value.casefold()
            if request.repository_scope == "recent_own" and not verified:
                raise ValueError("Personal repository preview requires matching GitHub identity")
            return with_cached_package_statuses(cache, request.lp_account, github_repositories(value, offset, cancelled, recent=True, authenticated=verified))
        if request.repository_scope == "public":
            return with_cached_package_statuses(cache, request.lp_account, github_repositories(value, offset, cancelled))
        if request.repository_scope == "organization":
            return github_repositories(value, offset, cancelled, organization_actor=request.github_account)
        if request.repository_scope == "team_public":
            return github_repositories(value, offset, cancelled)
        if request.github_account and value.casefold() == request.github_account.casefold():
            page = github_repositories(value, offset, cancelled, authenticated=True,
                                       include_shared=request.repository_scope != "own")
            if request.repository_scope.startswith("project:"):
                refs = {ref.casefold() for ref in request.repository_refs}
                rows = tuple(row for row in page.rows if row.github_name and
                             (row.github_name.casefold() in refs or
                              row.github_name.split("/", 1)[0].casefold() + "/*" in refs))
                page = replace(page, rows=rows, title=request.repository_profile_name + " · GitHub",
                               summary="Projektfilter auf freigegebenen Repositories dieser Seite. Weitere Treffer können auf weiteren Seiten liegen." if page.has_next or offset else "")
        else:
            page = github_repositories(value, offset, cancelled)
        return with_cached_package_statuses(cache, request.lp_account, page)
    if kind == "github" and view == "package_compare_inline":
        selection = (request.refresh_repository, value)
        if request.package_push is not None:
            selection += (request.package_push,)
        return compare_repository(request.lp_account, selection, cancelled, cache=cache)
    if kind == "github" and view == "package_refresh":
        page = refresh_page(request.lp_account, (request.refresh_repository, value), cancelled, request.refresh_recipe, cache=cache)
        return _scoped_package_page(page, request.package_target_scope)
    if kind == "github" and view == "branches":
        return (github_branches(value, offset, cancelled, account=request.github_account)
                if request.github_account else github_branches(value, offset, cancelled))
    if kind == "github" and view == "attempt_choices":
        workflow, run, latest = request.ids
        rows = tuple(DetailRow((str(attempt), str(run), request.github_head),
                               action_id=run, action_attempt=attempt)
                     for attempt in range(latest, 0, -1))
        return DetailPage(value + " · Attempts", ("Attempt", "Run", "Commit"), rows, 0, False,
                          "Attempt numbers inferred from observed latest attempt; availability checked on selection.")
    if kind == "github" and view == "comparison_choices":
        rows = tuple(DetailRow((title, str(run), str(attempt), head),
                               action_id=run, action_attempt=attempt)
                     for run, latest, head, title in request.comparison_candidates
                     for attempt in range(latest, 0, -1))
        return DetailPage(value + " · Compare with", ("Run", "ID", "Attempt", "Commit"), rows, 0, False,
                          "Candidates from the previously observed run page; attempt availability checked on selection.")
    if kind == "github" and view == "comparison":
        workflow, run_a, attempt_a, run_b, attempt_b = request.ids
        head_a, head_b = request.comparison_heads
        return actions_page(view, (request.github_account or None, value, workflow,
                            run_a, attempt_a, head_a, run_b, attempt_b, head_b), offset, cancelled)
    if kind == "github" and view in ("workflows", "runs", "jobs", "artifacts"):
        ids = (*request.ids, request.github_head) if view == "artifacts" else request.ids
        return actions_page(view, (request.github_account or None, value, *ids), offset, cancelled)
    if view == "lp_bugs" and kind in ("project", "ppa"):
        from launchpad_desktop.launchpad import launchpad_bug_page
        args = (kind, value, request.filter_state or "open", offset, cancelled)
        return launchpad_bug_page(*args, account=request.bug_actor) if request.bug_actor else launchpad_bug_page(*args)
    if view in ("lp_bug_detail", "lp_bug_comments") and kind in ("project", "ppa"):
        from launchpad_desktop.launchpad import launchpad_bug_detail
        args = (request.bug_identity, view, offset, cancelled)
        return launchpad_bug_detail(*args, account=request.bug_actor) if request.bug_actor else launchpad_bug_detail(*args)
    if kind == "github" and view in ("repo_labels", "repo_milestones"):
        from launchpad_desktop.git_discovery import github_source_page
        return issue_page(request, github_source_page(value, "", view, "", offset, request.github_account or None, cancelled))
    if kind == "github" and view in ("issues", "issue_detail", "issue_comments", "issue_labels", "issue_assignees", "issue_milestones"):
        from launchpad_desktop.git_discovery import github_source_page
        path = request.issue_state if view == "issues" else str(request.ids[0])
        page = github_source_page(value, "", view, path, offset, request.github_account or None, cancelled)
        return issue_page(request, page)
    if kind == "github" and view in ("checks", "annotations"):
        from launchpad_desktop.git_discovery import github_source_page
        path = str(request.ids[0]) if view == "annotations" else ""
        page = github_source_page(value, request.github_head, view, path, offset,
                                  request.github_account or None, cancelled)
        if view == "checks":
            headers = ("Check", "ID", "Status", "Ergebnis", "Annotationen", "Beendet")
            rows = tuple(DetailRow((row[1], row[0], *row[2:6]), action_id=int(row[0]),
                                   action_steps=tuple(part for part in row[6:9] if part))
                         for row in page.rows)
        else:
            headers = ("Datei", "Stufe", "Von Zeile", "Bis Zeile", "Titel", "Von Spalte", "Bis Spalte")
            rows = tuple(DetailRow((row[1], row[0], *row[2:5], *row[7:9]),
                                   action_steps=tuple(part for part in row[5:7] if part))
                         for row in page.rows)
        return DetailPage(value + " · " + ("Checks" if view == "checks" else "Annotations"),
                          headers, rows, page.offset, page.has_next, "HEAD: " + page.head)
    if kind == "github" and view == "job_log":
        return read_job_log((request.github_account or None, value, *request.ids), cancelled)
    if view == "repair_followup" and kind == "build" and request.repair_receipt:
        with package_github_reads(request.github_account):
            return repair_followup_page(request.repair_receipt, cancelled, cache=cache)
    if view == "packaging_analysis" and kind == "build":
        from launchpad_desktop.package_refresh import analyze_failed_packaging
        with package_github_reads(request.github_account):
            page = analyze_failed_packaging(request.analysis_build, request.build_kind, request.log_url,
                                            request.analysis_preview, request.analysis_recipe, cancelled)
            if request.repair_attempt == 1:
                return page
            from launchpad_desktop.package_refresh import RepairSourceRow
            return replace(page, rows=tuple(
                replace(row, reviewed=replace(row.reviewed, attempt=request.repair_attempt))
                if isinstance(row, (PackagingRepairRow, RepairExistingSourceRow)) and row.reviewed else
                replace(row, target=replace(row.target, attempt=request.repair_attempt))
                if isinstance(row, RepairSourceRow) and row.target else row for row in page.rows))
    if view == "build_log" and kind in ("ppa", "build", "recipe", "account"):
        return read_public_log(request.log_url, cancelled)
    if view == "delete_preview" and kind in ("github", "repository"):
        provider = "github" if kind == "github" else "launchpad"
        actor = request.github_account if provider == "github" else request.lp_account
        if not actor:
            raise ValueError("Sign in first")
        before = preview_repository(actor, (provider, actor, value), cancelled)
        return DetailPage(before.name, ("Repository", "Warning"),
                          (DeleteRow((before.name, before.warning), reviewed=before),), 0, False,
                          "" if before.allowed else "Deletion unavailable / Löschen nicht möglich")
    if kind == "account":
        if view == "team_packages":
            if request.home_inventory:
                if value != request.lp_account or value != request.package_owner or offset:
                    raise ValueError("Invalid personal task inventory scope")
                page = read_recipe_inventory(value, cache, cancelled)
                return replace(page, title=value + " · Meine Pakete")
            if request.project_recipe_refs:
                from launchpad_desktop.package_overview import project_recipe_page
                return project_recipe_page(value, request.repository_profile_name, request.project_recipe_refs, offset, cancelled, cache=cache, ppas=request.project_ppas)
            page = list_public_recipes(value, offset, cancelled)
            label = "Meine Pakete" if value.casefold() == request.lp_account.casefold() else "Teampakete"
            return with_cached_team_statuses(cache, value, replace(page, title=value + " · " + label))
        if view in ("personal_preview", "team_preview"):
            return with_cached_team_statuses(cache, value, list_public_recipes(value, offset, cancelled))
        if view == "personal_inventory":
            return read_recipe_inventory(value, cache, cancelled)
        if view == "memberships":
            return launchpad_teams(value, offset, cancelled, authenticated=True)
        if view == "multi_dashboard":
            return multi_dashboard(value, request.archives, offset, cancelled, request.filter_state or "")
        if view == "current_activity":
            return multi_dashboard(value, request.archives, offset, cancelled, request.filter_state or "",
                                   current=True, qualified=True)
        if view == "archives":
            archives = list_public_archives(value, cancelled)
            return DetailPage(value + " · PPAs", ("PPA", "Name"),
                              tuple(DetailRow((a.name, a.display_name)) for a in archives[offset:offset+PAGE_SIZE]),
                              offset, len(archives) > offset+PAGE_SIZE)
        readers = {"teams": launchpad_teams, "recipes": list_public_recipes, "owned_projects": owned_projects,
                   "personal_repositories": personal_repositories}
        if view in readers:
            return readers[view](value, offset, cancelled)
    if kind == "recipe":
        if view == "team_compare_inline":
            return compare_team_recipe(request.package_owner, value, cancelled, cache=cache,
                                       **({"expected_archive": request.expected_archive} if request.expected_archive else {}))
        if view == "team_package_status":
            page = team_recipe_status(request.package_owner, value, cancelled, cache=cache,
                                      **({"expected_archive": request.expected_archive} if request.expected_archive else {}))
            return _scoped_package_page(page, request.package_target_scope)
        if view == "recipe_builds":
            return list_public_recipe_builds(value, offset, cancelled)
        if view == "project_overview":
            return project_overview(value, cancelled, planned=request.planned_repository_targets) if request.planned_repository_targets else project_overview(value, cancelled)
    if kind == "repository":
        if view == "repository_recipes":
            return repository_recipes((value, ""), offset, cancelled, account=request.lp_account)
    if kind == "build" and view == "build_details":
        if request.sync_build_series:
            from launchpad_desktop.build_management import read_scoped_recipe_build
            b = read_scoped_recipe_build(value, request.expected_archive, request.sync_build_series, cancelled)
        else:
            b = read_build(value, request.build_kind, cancelled)
        fields = (("Archive", b.archive), ("Series", b.series), ("Architecture", b.architecture),
                  ("State", b.state), ("Created", b.created), ("Started", b.started),
                  ("Finished", b.finished), ("Duration", b.duration))
        rows = tuple(DetailRow((k, str(v))) for k,v in fields)
        rows += (BuildRow(("Log", b.web_link), log_url=b.log_url, reviewed=b),)
        if b.can_lookup_source_publication:
            rows += (BuildSourceRow(("Source publication", b.source_name + " · " + b.source_version), observed=b),)
        return DetailPage(b.title, ("Field", "Value"), rows, 0, False)
    if kind == "build" and view in ("source_builds", "source_binaries") and request.build_source:
        if request.build_source.link != value:
            raise ValueError("Build selection changed")
        return build_publication_chain(request.build_source,
                                       "Binär-Builds" if view == "source_builds" else "Binärpublikationen",
                                       offset, cancelled)
    if kind == "project" and view == "repositories":
        return list_project_repositories(value, offset, cancelled)
    if kind == "ppa":
        owner, ppa = value.split("/", 1)
        if view == "builds":
            return list_public_builds(owner, ppa, offset, cancelled,
                                      request.package_name, request.filter_state or "")
        if view == "dashboard":
            return dashboard(owner, ppa, offset, cancelled)
        if view == "ppa_repository_links":
            from launchpad_desktop.repository_links import ppa_repository_links
            return ppa_repository_links(owner, ppa, offset, cancelled, request.planned_ppa_targets)
        if view == "binaries":
            return list_binary_publications(owner, ppa, offset, cancelled,
                                            request.package_name,
                                            "Published" if request.filter_state is None else request.filter_state)
        if view in ("source_builds", "source_binaries") and request.source:
            return publication_chain(owner, (ppa, request.source, None),
                                     "Binär-Builds" if view == "source_builds" else "Binärpublikationen",
                                     offset, cancelled)
        if view == "packages":
            page = list_public_sources(owner, ppa, offset, cancelled)
            return DetailPage(value, ("Package", "Version", "Series", "Pocket", "Status"),
                              tuple(SourceRow((r.name, r.version, r.series, r.pocket, r.status), source=r)
                                    for r in page.rows), offset, page.has_next, page.description)
    raise ValueError("Unsupported public resource view")

def batch_sources(page):
    """Offer only reviewed published source identities on the loaded page."""
    if not isinstance(page, DetailPage):
        return ()
    return tuple(dict.fromkeys(row.source for row in page.rows
                               if isinstance(row, SourceRow) and row.source
                               and row.source.link and row.source.status == "Published"))[:PAGE_SIZE]


@dataclass(frozen=True)
class RepositorySourceRow(DetailRow):
    head: str = ""
    path: str = ""
    entry_kind: str = ""


def pull_result_page(page):
    if page.kind in ("pull_detail", "upstream_created"):
        repository = page.rows[0][0] if page.kind == "upstream_created" else page.repository
        row = PullActionRow(("#" + page.path.split("@")[0],), identity=page.path,
                            head=page.head if page.kind == "pull_detail" else "", action_steps=(page.text,))
        return DetailPage(repository + " · Pull Request", ("Pull Request",), (row,), 0, False, "")
    if page.kind == "pull_files":
        rows = tuple(PullActionRow((r[0], r[1]), identity=page.path, head=page.head,
                                   filename=r[0], offset=page.offset, action_steps=(r[2],)) for r in page.rows)
        headers = ("File", "State")
    else:
        rows = tuple(DetailRow((r[0], r[1], r[2]), action_steps=(r[3],)) for r in page.rows)
        headers = ("Author", "State", "Updated")
    return DetailPage(page.repository + " · Pull Request", headers, rows, page.offset, page.has_next, "")


def child_requests(request, row):
    """Only drill down using the current adapter DTO, never arbitrary UI IDs."""
    kind, view, value = request.kind, request.view, request.value
    if kind == "account" and view == "setup_jobs" and isinstance(row, AdminRow):
        from launchpad_desktop.project_assistant import PackageSetupJob
        job = row.reviewed
        if isinstance(job, PackageSetupJob) and job.sync_commit:
            draft, sha = job.sync_commit
            return {"sync_recipes": Request("assistant", value, "setup_sync_recipes", adoption_receipt=(sha, draft))}
        if isinstance(job, PackageSetupJob) and job.repair_receipt:
            return {"sync_repair_status": Request("build", job.repair_receipt.repair.recipe, "repair_followup",
                                                   repair_receipt=job.repair_receipt)}
        if isinstance(job, PackageSetupJob) and job.sync_recipe:
            actions = {"recipe_builds": Request("recipe", job.sync_recipe, "recipe_builds")}
            if job.sync_build:
                actions["build_details"] = Request("build", job.sync_build, "build_details", build_kind="recipe",
                    analysis_recipe=job.sync_recipe, expected_archive=job.archive, sync_build_series=job.sync_series)
            return actions
        return {}
    if kind == "assistant" and view == "setup_sync_committed" and isinstance(row, AdminRow):
        if len(request.adoption_receipt) == 2 and row.reviewed == request.adoption_receipt:
            return {"sync_recipes": replace(request, view="setup_sync_recipes")}
        return {}
    if kind == "assistant" and view == "setup_sync_recipes" and row.build_kind == "recipe" and row.build_link:
        actions = {"build_details": Request("build", row.build_link, "build_details", build_kind="recipe",
                                            analysis_recipe=row.recipe_link)}
        if row.log_url:
            actions["log"] = Request("build", row.build_link, "build_log", build_kind="recipe",
                                     analysis_build=row.build_link, analysis_recipe=row.recipe_link, log_url=row.log_url)
        if len(row.cells) > 2 and row.cells[2] in FAILED_BUILD_STATES:
            actions["sync_diagnose_build"] = Request("build", row.build_link, "packaging_analysis", build_kind="recipe",
                                                     analysis_build=row.build_link, analysis_recipe=row.recipe_link,
                                                     log_url=row.log_url)
        return actions
    if kind == "assistant" and view == "setup_sync_recipes" and row.recipe_link:
        reviewed = row.reviewed if isinstance(row, AdminRow) else row
        actions = {"recipe_details": Request("recipe", row.recipe_link, "recipe_details", adoption_receipt=(reviewed,)),
                   "team_package_status": Request("recipe", row.recipe_link, "team_package_status",
                                                  package_owner=value, expected_archive=row.archive_link),
                   "recipe_builds": Request("recipe", row.recipe_link, "recipe_builds")}
        imports = getattr(reviewed, "imports", ())
        if imports:
            actions["sync_source_import"] = Request("repository", imports[0].repository, "import_details")
        if len(imports) > 1:
            actions["sync_packaging_import"] = Request("repository", imports[1].repository, "import_details")
        return actions
    if kind == "build" and view == "build_details" and isinstance(row, BuildSourceRow):
        if row.observed and row.observed.can_lookup_source_publication and row.observed.link == value:
            return {v: Request("build", value, v, build_source=row.observed)
                    for v in ("source_builds", "source_binaries")}
        return {}
    if kind == "account" and view == "copy_history" and isinstance(row, AdminRow) and isinstance(row.reviewed, CopyResult):
        return {"copy_details": Request("account", value, "copy_details", copy_result=row.reviewed)}
    if kind == "github_owner" and view == "organizations" and row.project_name:
        return {"organization_repositories": Request("github_owner", row.project_name, "repositories",
                                                      repository_scope="organization")}
    if kind == "account" and view == "teams" and row.project_name:
        return {"team_repositories": Request("account", row.project_name, "personal_repositories"),
                "team_archives": Request("account", row.project_name, "archives"),
                "team_recipes": Request("account", row.project_name, "recipes")}
    if kind == "github" and view == "repository_workspace" and row.github_name == value:
        return {"source_tree": Request(kind, value, "source_tree"),
                "branches": Request(kind, value, "branches", repository_entry=row),
                "pulls": Request(kind, value, "pulls", source_path="open"),
                "fork_pulls": Request(kind, value, "fork_pulls"),
                "upstreams": Request(kind, value, "upstreams"),
                "pulls_closed": Request(kind, value, "pulls", source_path="closed"),
                "issues": Request(kind, value, "issues"),
                "issues_closed": Request(kind, value, "issues", issue_state="closed"),
                "workflows": Request(kind, value, "workflows"),
                "repo_labels": Request(kind, value, "repo_labels"),
                "repo_milestones": Request(kind, value, "repo_milestones"),
                **({"package_refresh": Request(kind, value, "package_refresh"),
                    "repository_recipes": Request(kind, value, "repository_recipes")} if request.lp_account else {})}
    if kind == "github" and view == "source_tree" and isinstance(row, RepositorySourceRow):
        if row.entry_kind not in ("tree", "blob"):
            return {}
        target_view = "source_tree" if row.entry_kind == "tree" else "source_blob"
        return {target_view: Request(kind, value, target_view, github_head=row.head, source_path=row.path)}
    if kind == "github" and view == "fork_pulls" and isinstance(row, RepositorySourceRow) and row.github_name:
        return {"pull_detail": Request(kind, row.github_name, "pull_detail", source_path=row.path)}
    if kind == "github" and view == "pulls" and isinstance(row, RepositorySourceRow):
        return {"pull_detail": Request(kind, value, "pull_detail", source_path=row.path)}
    if kind == "github" and view == "pull_detail" and isinstance(row, PullActionRow):
        return {v: Request(kind, value, v, source_path=row.identity, github_head=row.head)
                for v in ("pull_files", "pull_reviews", "pull_comments", "pull_inline")}
    if kind == "github_owner" and view == "repositories" and row.github_name:
        return {"repository_workspace": Request("github", row.github_name, "repository_workspace", repository_entry=row), **({"package_refresh": Request("github", row.github_name, "package_refresh")} if request.lp_account and request.repository_scope not in ("organization", "team_public") else {}),
                "branches": Request("github", row.github_name, "branches", repository_entry=row,
                                    repository_scope=request.repository_scope),
                "workflows": Request("github", row.github_name, "workflows"),
                "issues": Request("github", row.github_name, "issues"),
                "issues_closed": Request("github", row.github_name, "issues", issue_state="closed"),
                "repo_labels": Request("github", row.github_name, "repo_labels"),
                "repo_milestones": Request("github", row.github_name, "repo_milestones"),
                **({"delete_preview": Request("github", row.github_name, "delete_preview")} if request.github_account and request.github_account.casefold() == request.value.casefold() else {})}
    if kind == "github" and view == "package_refresh":
        if isinstance(row, RefreshRow):
            return {"recipe_builds": Request("recipe", row.recipe_link, "recipe_builds")}
        if row.recipe_link and row.repository_link:
            return {"package_refresh": Request("github", value, "package_refresh", refresh_repository=row.repository_link, refresh_recipe=row.recipe_link)}
        return {}
    if kind == "github" and view == "workflows" and row.action_id > 0:
        return {"runs": Request(kind, value, "runs", ids=(row.action_id,))}
    if kind == "github" and view == "branches" and len(row.cells) >= 2 and re.fullmatch(r"[a-f0-9]{40}", row.cells[1]):
        return {"checks": Request(kind, value, "checks", github_head=row.cells[1])}
    if kind == "github" and view == "runs" and row.action_id > 0 and row.action_attempt > 0:
        actions = {"jobs": Request(kind, value, "jobs",
                                   ids=(*request.ids, row.action_id, row.action_attempt))}
        if len(row.cells) >= 3 and re.fullmatch(r"[a-f0-9]{40}", row.cells[2]):
            actions["checks"] = Request(kind, value, "checks", github_head=row.cells[2])
            actions["artifacts"] = Request(kind, value, "artifacts",
                                           ids=(*request.ids, row.action_id), github_head=row.cells[2])
        return actions
    if kind == "github" and view == "attempt_choices" and row.action_id > 0 and row.action_attempt > 0:
        workflow, run, _ = request.ids
        return {"jobs": Request(kind, value, "jobs", ids=(workflow, run, row.action_attempt)),
                "comparison_choices": Request(kind, value, "comparison_choices",
                    ids=(workflow, run, row.action_attempt), github_head=request.github_head,
                    comparison_candidates=request.comparison_candidates)}
    if kind == "github" and view == "comparison_choices" and row.action_id > 0 and row.action_attempt > 0:
        if len(row.cells) == 4 and re.fullmatch(r"[a-f0-9]{40}", row.cells[3]):
            return {"comparison": Request(kind, value, "comparison",
                        ids=(*request.ids, row.action_id, row.action_attempt),
                        comparison_heads=(request.github_head, row.cells[3]))}
    if kind == "github" and view == "issues" and row.action_id > 0:
        return {"issue_detail": Request(kind, value, "issue_detail", ids=(row.action_id,))}
    if kind == "github" and view == "issue_detail" and row.action_id > 0:
        return {target: Request(kind, value, target, ids=(row.action_id,))
                for target in ("issue_comments", "issue_labels", "issue_assignees", "issue_milestones")}
    if kind == "github" and view == "checks" and row.action_id > 0:
        return {"annotations": Request(kind, value, "annotations", ids=(row.action_id,),
                                       github_head=request.github_head)}
    if kind == "github" and view == "jobs" and row.action_id > 0:
        return {"log": Request(kind, value, "job_log", ids=(row.action_id,))}
    from launchpad_desktop.launchpad import LaunchpadBugRow
    if isinstance(row, LaunchpadBugRow) and kind in ("project", "ppa"):
        if view == "lp_bugs":
            return {"lp_bug_detail": Request(kind, value, "lp_bug_detail", bug_identity=row.bug_identity)}
        if view == "lp_bug_detail":
            return {"lp_bug_comments": Request(kind, value, "lp_bug_comments", bug_identity=row.bug_identity)}
    if kind == "account" and view == "archives" and row.cells:
        target = value + "/" + row.cells[0]
        return {**{v: Request("ppa", target, v) for v in ("dashboard", "builds", "packages", "binaries", "details", "architectures", "lp_bugs", "ppa_repository_links")},
                "lp_bugs_all": Request("ppa", target, "lp_bugs", filter_state="all")}
    if kind == "ppa" and view == "ppa_repository_links":
        actions = {}
        if row.github_name:
            actions["repository_workspace"] = Request("github", row.github_name, "repository_workspace", repository_entry=row)
        if row.recipe_link:
            actions["project_overview"] = Request("recipe", row.recipe_link, "project_overview")
            owner, ppa = value.split("/", 1)
            archive = "https://api.launchpad.net/devel/~" + owner + "/+archive/ubuntu/" + ppa
            if row.archive_link == archive:
                actions["team_package_status"] = Request("recipe", row.recipe_link, "team_package_status",
                                                         package_owner=owner, expected_archive=archive)
        return actions
    if kind == "ppa" and view == "packages" and isinstance(row, SourceRow) and row.source and row.source.link:
        return {v: Request("ppa", value, v, source=row.source) for v in (("source_builds", "source_binaries", "copy_review", "remove_source") if row.source.status == "Published" else ("source_builds", "source_binaries"))}
    if row.recipe_link:
        actions = {v: Request("recipe", row.recipe_link, v) for v in ("recipe_details", "recipe_builds", "project_overview")}
        if view == "repository_recipes":
            from launchpad_desktop.repository_links import observed_recipe_target
            target = observed_recipe_target(row)
            if target:
                owner, ppa, recipe_owner = target
                actions["recipe_target_ppa"] = Request("ppa", owner + "/" + ppa, "dashboard")
                actions["team_package_status"] = Request("recipe", row.recipe_link, "team_package_status",
                                                         package_owner=recipe_owner, expected_archive=row.archive_link)
        if kind == "account" and view in ("recipes", "team_packages") and request.lp_account and value != request.lp_account:
            actions = {"team_package_status": Request("recipe", row.recipe_link, "team_package_status", package_owner=value), **actions}
        return actions
    if row.project_name:
        return {"repositories": Request("project", row.project_name, "repositories"),
                "import_create": Request("project", row.project_name, "import_create"),
                "lp_bugs": Request("project", row.project_name, "lp_bugs"),
                "lp_bugs_all": Request("project", row.project_name, "lp_bugs", filter_state="all")}
    if row.repository_link:
        return {v: Request("repository", row.repository_link, v) for v in ("import_details", "repository_recipes", "delete_preview")}
    if view in ("builds", "dashboard", "multi_dashboard", "current_activity", "recipe_builds", "source_builds", "source_binaries", "binaries", "build_details", "repair_followup"):
        actions = {}
        if (view == "build_details" and request.sync_build_series and isinstance(row, BuildRow)
                and isinstance(row.reviewed, BuildDetails) and row.reviewed.state in FAILED_BUILD_STATES):
            details = row.reviewed
            actions["sync_diagnose_build"] = Request("build", details.link, "packaging_analysis",
                build_kind="recipe", analysis_build=details.link, analysis_recipe=request.analysis_recipe, log_url=details.log_url)
        if row.log_url:
            details = row.reviewed if isinstance(row, BuildRow) and isinstance(row.reviewed, BuildDetails) else None
            link = details.link if details else row.build_link
            build_kind = details.kind if details else row.build_kind
            recipe = value if kind == "recipe" and view == "recipe_builds" else request.analysis_recipe
            if view == "repair_followup" and request.repair_receipt:
                recipe = request.repair_receipt.repair.recipe
            actions["log"] = Request(kind, value, "build_log", log_url=row.log_url,
                                     analysis_build=link, build_kind=build_kind, analysis_recipe=recipe)
        if row.build_link and row.build_kind:
            recipe = request.repair_receipt.repair.recipe if view == "repair_followup" and request.repair_receipt else request.analysis_recipe
            actions["build_details"] = Request("build", row.build_link, "build_details", build_kind=row.build_kind, analysis_recipe=recipe)
        return actions
    return {}


class DocumentWriteError(OSError):
    """The selected document may be incomplete; never report export success."""


def _copy_document(source, destination):
    output = QFile(destination)
    if not output.open(QIODevice.OpenModeFlag.WriteOnly | QIODevice.OpenModeFlag.Truncate):
        raise DocumentWriteError()
    try:
        with source.open("rb") as stream:
            while chunk := stream.read(64 * 1024):
                if output.write(chunk) != len(chunk):
                    raise DocumentWriteError()
        if not output.flush():
            raise DocumentWriteError()
    except OSError as exc:
        raise DocumentWriteError() from exc
    finally:
        output.close()


def export_log(request, destination, cancelled):
    """Reuse the core's complete streaming export; only adapt the selected URI."""
    if cancelled.is_set():
        raise Cancelled()
    if request.kind == "github" and request.view == "job_log":
        exporter = partial(export_job_log, (request.github_account or None, request.value, *request.ids))
    elif request.view == "build_log" and request.log_url:
        exporter = partial(export_public_log, request.log_url)
    else:
        raise ValueError("Unsupported log request")
    if destination.isLocalFile() and destination.toLocalFile():
        return exporter(destination.toLocalFile(), cancelled)[1]
    if destination.scheme() != "content":
        raise ValueError("Unsupported document URI")
    # The core exports atomically to a local path. Do not truncate the selected
    # document until the complete download has succeeded. Android providers
    # do not guarantee an atomic replacement; surface any write failure.
    cache = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
    if not cache:
        raise OSError("Private cache unavailable")
    Path(cache).mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="lpd-log-", dir=cache) as directory:
        staged = Path(directory) / "log.txt"
        _, size = exporter(staged, cancelled)
        if cancelled.is_set():
            raise Cancelled()
        # The user explicitly selected this destination. Once copying starts,
        # finish it rather than deliberately leaving a half-written document.
        _copy_document(staged, destination.toString())
        return size


def export_artifact_document(request, artifact, destination, cancelled):
    target = (request.github_account or None, request.value, *request.ids, request.github_head)
    if cancelled.is_set():
        raise Cancelled()
    if destination.isLocalFile() and destination.toLocalFile():
        return export_artifact(target, artifact, destination.toLocalFile(), cancelled)
    if destination.scheme() != "content":
        raise ValueError("Unsupported document URI")
    cache = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
    if not cache:
        raise OSError("Private cache unavailable")
    Path(cache).mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="lpd-artifact-", dir=cache) as directory:
        staged = Path(directory) / "artifact.zip"
        _, size, digest, verified = export_artifact(target, artifact, staged, cancelled)
        if cancelled.is_set():
            raise Cancelled()
        _copy_document(staged, destination.toString())
        return destination.toString(), size, digest, verified


class ExportJob(QThread):
    completed = Signal(object, str, str)

    def __init__(self, request, destination, revision, parent, artifact=None):
        super().__init__(parent)
        self.request, self.destination, self.revision = request, destination, revision
        self.artifact = artifact
        self.cancelled = Event()

    def run(self):
        try:
            if self.artifact is not None:
                _, size, digest, verified = export_artifact_document(self.request, self.artifact,
                                                                     self.destination, self.cancelled)
                self.completed.emit(self, "artifact-verified" if verified else "artifact-local",
                                    str(size) + " B · SHA-256: " + digest)
            else:
                size = export_log(self.request, self.destination, self.cancelled)
                self.completed.emit(self, "success", str(size))
        except Cancelled:
            self.completed.emit(self, "cancelled", "")
        except DocumentWriteError:
            self.completed.emit(self, "document-error", "")
        except Exception as exc:
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            self.completed.emit(self, "failed", "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)


class ReadJob(QThread):
    completed = Signal(object, object, str)
    progress = Signal(object, str, str)

    def __init__(self, request, reader, parent):
        super().__init__(parent)
        self.request = request
        self.reader = reader
        self.cancelled = Event()
        self.batch_done = 0
        self.phase_key = ""
        self.phase = ""

    def _read_package(self, request):
        def report(message):
            if not self.cancelled.is_set():
                self.progress.emit(self, request.value, message)
        report("Paketprüfung gestartet")
        with package_read_progress(report):
            return self.reader(request, self.cancelled)

    def run(self):
        try:
            if self.request.package_batch:
                def compare(selection):
                    source, github = selection[:2]
                    view = "team_compare_inline" if self.request.package_owner else "package_compare_inline"
                    return self._read_package(replace(self.request, view=view, value=github,
                                               refresh_repository=source, package_batch=(),
                                               package_push=selection[2] if len(selection) == 3 and not self.request.package_owner else None,
                                               expected_archive=selection[2] if len(selection) == 3 and self.request.package_owner else ""))
                for result in iter_repository_comparisons(self.request.package_batch, self.cancelled, compare):
                    self.completed.emit(self, result, "")
                return
            page = (self._read_package(self.request) if self.request.view in ("package_compare_inline", "team_compare_inline")
                    else self.reader(self.request, self.cancelled))
            if not self.cancelled.is_set():
                self.completed.emit(self, page, "")
        except Cancelled:
            pass
        except Exception as exc:
            if not self.cancelled.is_set():
                self.completed.emit(self, None, str(exc) if isinstance(exc, PackageSetupValidation) else package_read_error(exc))


class CommandJob(QThread):
    completed = Signal(object, str, bool)

    def __init__(self, request, row, command, actor, ref, inputs, parent, cache=None):
        super().__init__(parent)
        self.request, self.row, self.command, self.actor = request, row, command, actor
        self.ref, self.inputs, self.cache = ref, inputs, cache
        self.cancelled = Event()

    def run(self):
        try:
            result = execute_command(self.request, self.row, self.command, self.actor,
                                     self.ref, self.inputs, self.cancelled, self.cache)
            if self.command in ("lp_bug_edit", "lp_bug_task", "lp_bug_comment", "lp_bug_create", "lp_bug_milestone"):
                self.bug_result = result
                result = "Launchpad bug confirmed / Launchpad-Bug bestätigt"
            if self.command in PULL_WRITE_COMMANDS:
                self.pull_result = result
                result = "Pull request #" + result.path.split("@")[0] + " · confirmed / bestätigt"
            if self.command in ("catalog_create", "catalog_edit"):
                self.catalog_result = result
                result = "Repository metadata confirmed / Repository-Metadaten bestätigt"
            if self.command in ("issue_create", "issue_edit", "issue_comment", "issue_close", "issue_reopen",
                                "issue_metadata_add", "issue_metadata_remove", "issue_metadata_set"):
                self.issue_result = result
                result = "Issue #" + result.path + " · confirmed / bestätigt"
            if self.command == "assistant_commit_sync":
                self.sync_receipt = result
                result = "GitHub commit confirmed: " + result
            if self.command == "assistant_commit_adoption":
                self.adoption_receipt = result
                result = "GitHub commit confirmed: " + result[0]
            if isinstance(result, RepairReceipt):
                self.repair_receipt = result
                result = ("Existing source confirmed: " if self.command == "use_existing_repair" else
                          "GitHub commit confirmed: ") + result.link
            if not self.cancelled.is_set():
                self.completed.emit(self, result, True)
        except Cancelled:
            pass
        except WriteUnconfirmed:
            self.completed.emit(self, "WriteUnconfirmed — refresh / Aktualisieren; do not resend automatically.", False)
        except Exception as exc:
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            self.completed.emit(self, "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__, False)


class PackageBatchJob(QThread):
    completed = Signal(object, object)

    def __init__(self, request, actor, owner, targets, cache, parent):
        super().__init__(parent)
        self.request, self.actor, self.owner = request, actor, owner
        self.targets, self.cache = targets, cache

    def run(self):
        try:
            result = refresh_package_batch(self.actor, self.owner, self.targets, Event(), cache=self.cache)
        except Exception as exc:
            result = tuple((target, "Auftrag nicht bestätigt · " + type(exc).__name__) for target in self.targets)
        self.completed.emit(self, result)


class RemoteViews(QObject):
    changed = Signal()
    membershipChanged = Signal()

    def __init__(self, workspace, reader=read_page, auth=None, cache=None, notifier=None):
        super().__init__()
        self.workspace = workspace
        self.cache = cache
        self._fork_notifier = notifier
        self._fork_notifications = workspace.settings.value("mobile/pr_notifications", False, type=bool)
        self._fork_notification_state = "off"
        self.reader = partial(reader, cache=cache) if reader is read_page else reader
        self.auth = auth
        if auth is not None:
            auth.identityChanged.connect(self.clear)
        self._request = None
        self._pending = None
        self._job = None
        self._page = None
        self._error = ""
        self._history = []
        self._batch_return_page = None
        self._revision = 0
        self._view_epoch = 0
        self._command = None
        self._command_message = ""
        self._package_reviews = {}
        self._preflight = None
        self._preflight_context = None
        self._preflight_error = ""
        self._preflight_selection = None
        self._failure_groups = self._failure_context = None
        self._failure_error = ""
        self._package_errors = {}
        self._package_command_results = {}
        self._package_readback = None
        self._initial_package_checks = {}
        self._export = None
        self._export_status = self._export_detail = ""
        workspace.changed.connect(self.clear)
        self._membership_accounts = {"github": "", "launchpad": "", "github_preview": "", "launchpad_preview": ""}
        self._membership_pages = {}
        self._membership_errors = {}
        self._membership_jobs = {}
        self._membership_running = set()
        self._team_previews = {}
        self._team_preview_errors = {}
        if auth is not None:
            auth.identityChanged.connect(self._sync_memberships)
        workspace.changed.connect(self._sync_memberships)
        self._sync_memberships()
        self._chain_auto = None
        self._chain_attempted = ()
        self._chain_next = 0.0
        self._chain_backoff = 60
        self._chain_readback = None
        self._chain_proposal = None
        self._chain_failures = None
        self._repair_cursor = 0
        self._repair_next = 0.0
        self._chain_monitor_turn = 0
        self._fork_watch_scope = ()
        self._fork_watch_cursor = 0
        self._fork_watch_next = 0.0
        self._fork_watch_results = {}
        self._fork_watch_error = ""
        self._setup_jobs_known = False
        self._setup_poll_error = ""
        self._setup_jobs_active = False
        self._setup_account = ""
        self._setup_timer = QTimer(self)
        self._setup_timer.setInterval(30000)
        self._setup_timer.timeout.connect(self.pollWorkflowJobs)
        if cache is not None and auth is not None:
            self._setup_timer.start()

    @Slot()
    def pollWorkflowJobs(self):
        if self._job or self._pending or self.commandBusy:
            return
        # Fairly share the existing 30s setup timer. Each chain/repair read has
        # its own bounded due time; no Android background service can write.
        for offset in range(4):
            turn = (self._chain_monitor_turn + offset) % 4
            if turn == 0:
                started = self._poll_chain()
            elif turn == 1:
                started = self._poll_repair()
            elif turn == 2:
                self.pollSetupJobs()
                started = self.commandBusy
            else:
                started = self._poll_fork_watch()
            if started:
                self._chain_monitor_turn = (turn + 1) % 4
                return

    def _current_fork_scope(self):
        project = self.workspace.selectedProject
        return (self._actors()[1], self.workspace.account, project.get("id", ""),
                tuple(r for r in project.get("repositories", "").splitlines() if not r.endswith("/*")))

    def _poll_fork_watch(self, acknowledge=False):
        from time import monotonic
        from launchpad_desktop.git_discovery import fork_pull_watch
        if self.cache is None or self._job or self._pending or self.commandBusy:
            return False
        scope = self._current_fork_scope()
        actor, account, identity, refs = scope
        if scope != self._fork_watch_scope:
            self._fork_watch_scope = scope
            self._fork_watch_cursor = 0
            self._fork_watch_results.clear()
            self._fork_watch_error = ""
            self._fork_watch_next = 0.0
        if not actor or not identity or not refs:
            self.changed.emit()
            return False
        if not acknowledge and monotonic() < self._fork_watch_next:
            return False
        if acknowledge:
            observed = tuple((watch.repository, watch.unread) for watch in self._fork_watch_results.values() if watch.unread)
            if not observed:
                return False
            repository = observed[0][0]
        else:
            observed = ()
            repository = refs[self._fork_watch_cursor % len(refs)]
            self._fork_watch_cursor += 1
        request = Request("github", repository, "fork_pulls", github_account=actor, lp_account=account)
        def reader(req, cancelled):
            for name, tokens in observed:
                if cancelled.is_set():
                    raise Cancelled()
                self.cache.acknowledge_fork_pulls(actor, name, tokens)
            return fork_pull_watch(req.value, actor, cancelled, self.cache)
        job = ReadJob(request, reader, self)
        job.fork_scope = scope
        job.fork_ack = observed
        self._command = job
        job.completed.connect(self._fork_watch_received)
        job.finished.connect(self._command_finished)
        job.start()
        self.changed.emit()
        return True

    @Slot(object, object, str)
    def _fork_watch_received(self, job, watch, error):
        from time import monotonic
        from dataclasses import replace
        if job is not self._command or job.cancelled.is_set() or job.fork_scope != self._current_fork_scope():
            return
        self._fork_watch_next = monotonic() + (300 if error else 60)
        self._fork_watch_error = error
        if not error:
            for name, tokens in job.fork_ack:
                old = self._fork_watch_results.get(name.casefold())
                if old:
                    self._fork_watch_results[name.casefold()] = replace(old, unread=tuple(v for v in old.unread if v not in tokens))
            self._fork_watch_results[watch.repository.casefold()] = watch
            if watch.changes and self._fork_notifications and self._fork_notifier is not None:
                try:
                    self._fork_notification_state = ("allowed" if self._fork_notifier.post_pr(
                        watch.repository, len(watch.changes), self.workspace.language == "de") else "blocked")
                except Exception:
                    self._fork_notification_state = "error"
        self.changed.emit()

    @Property(bool, constant=True)
    def forkNotificationsSupported(self):
        return self._fork_notifier is not None

    @Property(bool, notify=changed)
    def forkNotificationsEnabled(self):
        return self._fork_notifications

    @Property(str, notify=changed)
    def forkNotificationState(self):
        return self._fork_notification_state

    @Slot(bool)
    def setForkNotificationsEnabled(self, enabled):
        if self._fork_notifier is None:
            return
        self._fork_notifications = enabled
        self.workspace.settings.setValue("mobile/pr_notifications", enabled)
        self._fork_notification_state = "off"
        try:
            if enabled:
                allowed = self._fork_notifier.available_pr()
                self._fork_notification_state = "allowed" if allowed else "blocked"
                if not allowed:
                    self._fork_notifier.request()
            else:
                self._fork_notifier.clear_pr()
        except Exception:
            self._fork_notification_state = "error"
        self.changed.emit()

    @Slot()
    def openForkNotificationSettings(self):
        if self._fork_notifier is not None:
            try:
                self._fork_notifier.settings()
            except Exception:
                self._fork_notification_state = "error"
            self.changed.emit()

    @Property("QVariantList", notify=changed)
    def forkWatchNotices(self):
        if self._fork_watch_scope != self._current_fork_scope():
            return []
        return [{"repository": watch.repository, "label": watch.label,
                 "unread": len(watch.unread), "messages": [v[2] for v in watch.unread]}
                for watch in self._fork_watch_results.values() if watch.fork]

    @Slot()
    def acknowledgeForkWatch(self):
        self._poll_fork_watch(acknowledge=True)

    @Slot()
    def pollSetupJobs(self):
        account = self.workspace.account
        if not account or self.cache is None or self._job or self._pending or self.commandBusy:
            return
        authorized = account == self._actors()[0]
        if self._setup_account != account:
            self._setup_account = account
            self._setup_jobs_known = False
            self._setup_poll_error = ""
        if self._setup_jobs_known and (not self._setup_jobs_active or not authorized):
            return
        actor = self._actors()[1]
        request = Request("account", account, "setup_jobs", lp_account=account, github_account=actor)
        def reader(req, cancelled):
            return poll_package_setups(req.lp_account, self.cache, cancelled, authorized=authorized, actor=req.github_account)
        # Reuse the existing worker and command slot: no concurrent setup or
        # manual provider command while the confirmed plan advances.
        job = ReadJob(request, reader, self)
        self._command = job
        job.completed.connect(self._setup_poll_received)
        job.finished.connect(self._command_finished)
        job.start()
        self.changed.emit()

    @Slot(object, object, str)
    def _setup_poll_received(self, job, jobs, error):
        if job is not self._command or job.cancelled.is_set() or job.request.lp_account != self.workspace.account:
            return
        if error:
            self._setup_poll_error = error
        else:
            self._setup_poll_error = ""
            self._setup_jobs_known = True
            self._setup_jobs_active = any(item.progress.state not in ("complete", "cancelled", "conflict") for item in jobs)
            scope = self._repair_scope()
            if scope:
                actor = self._actors()[1].casefold()
                for item in jobs:
                    if item.repair_receipt and item.repair_actor == actor:
                        record_tracking(self.workspace.settings, scope, item.repair_receipt, item.repair_phase,
                                        item.repair_signature or None, create=True)
            if (self._request and self._request.kind == "account" and self._request.view == "setup_jobs"
                    and self._request.value == job.request.lp_account == self._request.lp_account):
                self._page = setup_jobs_page(job.request.lp_account, jobs, self._request.plan)
                self._revision += 1
        self.changed.emit()

    @Slot()
    def _sync_memberships(self):
        lp, gh = self._actors()
        if self._membership_accounts["launchpad"] != lp:
            self._team_previews.clear()
            self._team_preview_errors.clear()
            old = self._membership_jobs.pop("team_preview", None)
            if old:
                old.cancelled.set()
        # Personal public recipe reads do not depend on OAuth restoration.
        # Team membership discovery still requires a verified identity.
        for provider, account in (("github", gh), ("launchpad", lp), ("github_preview", gh),
                                  ("launchpad_preview", self.workspace.account)):
            if self._membership_accounts[provider] == account:
                continue
            self._membership_accounts[provider] = account
            old = self._membership_jobs.pop(provider, None)
            if old:
                old.cancelled.set()
            self._membership_pages.pop(provider, None)
            self._membership_errors.pop(provider, None)
            if account:
                self._start_membership(provider, account)
        self.membershipChanged.emit()
        self.refreshTeamPreview()

    def _start_membership(self, provider, account, full_inventory=False):
        if provider == "github_preview":
            request = Request("github_owner", account, "repositories", repository_scope="inventory_own" if full_inventory else "recent_own", github_account=account, lp_account=self.workspace.account)
        elif provider == "launchpad_preview":
            request = Request("account", account, "personal_inventory" if full_inventory else "personal_preview", lp_account=account)
        elif provider == "team_preview":
            request = Request("account", account, "team_preview", lp_account=self.workspace.account, package_owner=account)
        elif provider == "github":
            request = Request("github_owner", account, "organizations", github_account=account)
        else:
            request = Request("account", account, "memberships", lp_account=account)
        job = ReadJob(request, self.reader, self)
        job.membership_provider = provider
        self._membership_jobs[provider] = job
        self._membership_running.add(job)
        job.completed.connect(self._membership_received)
        job.finished.connect(self._membership_finished)
        job.start()

    @Slot(object, object, str)
    def _membership_received(self, job, page, error):
        provider = job.membership_provider
        if self._membership_jobs.get(provider) is not job or job.cancelled.is_set():
            return
        if provider == "team_preview":
            key = (job.request.lp_account, job.request.value)
            if key[0] == self.workspace.account and key[0] == self._actors()[0]:
                if isinstance(page, DetailPage):
                    self._team_previews[key] = page
                self._team_preview_errors[key] = error
            self.membershipChanged.emit()
            return
        if isinstance(page, DetailPage):
            # A normal preview refresh must not discard a previously loaded
            # wider inventory while its first page is unchanged.
            if provider == "launchpad_preview" and job.request.view == "personal_preview":
                page = merge_recipe_preview(self._membership_pages.get(provider), page)
            self._membership_pages[provider] = page
        self._membership_errors[provider] = error
        if provider == "github_preview" and isinstance(page, DetailPage):
            self._preview_account = job.request.lp_account
        self.membershipChanged.emit()

    @Slot()
    def _membership_finished(self):
        job = self.sender()
        provider = job.membership_provider
        if self._membership_jobs.get(provider) is job:
            self._membership_jobs.pop(provider)
        self._membership_running.discard(job)
        job.deleteLater()
        self.membershipChanged.emit()

    @Slot()
    def refreshMemberships(self):
        for provider, account in self._membership_accounts.items():
            if provider in ("github", "launchpad") and account and provider not in self._membership_jobs:
                self._start_membership(provider, account)
        self.membershipChanged.emit()

    @Property(bool, notify=membershipChanged)
    def membershipBusy(self):
        return any(provider in self._membership_jobs for provider in ("github", "launchpad"))

    @Slot()
    def refreshTeamPreview(self):
        owner = self.workspace.ownerContext["launchpad"]
        actor = self.workspace.account
        if (owner and actor and actor == self._actors()[0] and
                (actor, owner) not in self._team_previews and "team_preview" not in self._membership_jobs):
            self._start_membership("team_preview", owner)
            self.membershipChanged.emit()

    @Property("QVariantList", notify=membershipChanged)
    def teamResources(self):
        actor = self.workspace.account
        if not actor or actor != self._actors()[0]:
            return []
        keys = set(self._team_previews) | set(self._team_preview_errors)
        job = self._membership_jobs.get("team_preview")
        if job is not None:
            keys.add((job.request.lp_account, job.request.value))
        result = []
        for account, owner in sorted(keys):
            if account != actor:
                continue
            page = self._team_previews.get((account, owner))
            error = self._team_preview_errors.get((account, owner), "")
            entries = overview_entries(page, "team")
            if error:
                entries = [dict(entry, stale=True) for entry in entries]
            result.append(dict(owner=owner, entries=entries, loaded=page is not None,
                               busy=bool(job and job.request.value == owner),
                               more=bool(page and (page.has_next or len(page.rows) > 4)), error=error))
        return result

    @Slot(str)
    def loadTeamPreview(self, owner):
        actor = self.workspace.account
        observed = any(c["provider"] == "launchpad" and c["owner"] == owner for c in self.membershipChoices)
        if (actor and actor == self._actors()[0] and owner and
                (observed or owner == self.workspace.ownerContext["launchpad"]) and
                "team_preview" not in self._membership_jobs):
            self._start_membership("team_preview", owner)
            self.membershipChanged.emit()

    @Slot()
    def refreshPersonalResources(self):
        for provider in ("github_preview", "launchpad_preview"):
            account = self._membership_accounts[provider]
            if account and provider not in self._membership_jobs:
                self._start_membership(provider, account)
        self.refreshTeamPreview()
        self.membershipChanged.emit()

    @Property("QVariantList", notify=membershipChanged)
    def personalResources(self):
        result = []
        for provider, kind in (("github_preview", "github"), ("launchpad_preview", "launchpad")):
            account = self._membership_accounts[provider]
            if not account and kind == "github":
                continue
            if kind == "launchpad" and account.casefold() != self.workspace.account.casefold():
                continue
            page = self._membership_pages.get(provider)
            names = []
            if page is not None:
                names = [row.github_name if kind == "github" else row.cells[0]
                         for row in page.rows if (row.github_name if kind == "github" else row.recipe_link and row.cells)]
            if kind == "github" and page is not None and getattr(self, "_preview_account", "") != self.workspace.account:
                page = replace(page, package_statuses=(), package_upload_rejections=())
            entries = overview_entries(page, kind, limit=None if kind == "github" else 4)
            if self._membership_errors.get(provider):
                entries = [dict(entry, stale=True) for entry in entries]
            result.append({"provider": kind, "owner": account, "names": names[:4], "entries": entries, "busy": provider in self._membership_jobs,
                           "loaded": page is not None, "entryCount": len(names), "morePages": bool(page and page.has_next),
                           "more": bool(page and (page.has_next or len(names) > 4)),
                           "error": self._membership_errors.get(provider, "")})
        return result

    @Property("QVariantList", notify=membershipChanged)
    def projectRecipeChoices(self):
        from launchpad_desktop.package_overview import project_launchpad_choices
        return project_launchpad_choices(self._membership_pages.get("launchpad_preview"), self.workspace.account)

    @Slot(str, result=bool)
    def openProjectRecipes(self, identity):
        profile = self.workspace.repository_profile(identity)
        actor = self.workspace.account
        if not actor or not profile or not profile.recipes or self.commandBusy:
            return False
        self._history.clear()
        self._submit(Request("account", actor, "team_packages", lp_account=actor, package_owner=actor,
                             repository_scope="project:" + identity, project_recipe_refs=profile.recipes, project_ppas=profile.ppas,
                             repository_profile_name=profile.name))
        return True

    @Slot()
    def loadGithubInventory(self):
        account = self._membership_accounts["github_preview"]
        if account and "github_preview" not in self._membership_jobs:
            self._start_membership("github_preview", account, full_inventory=True)
            self.membershipChanged.emit()

    @Slot()
    def loadPersonalInventory(self):
        account = self._membership_accounts["launchpad_preview"]
        if account and account == self.workspace.account and "launchpad_preview" not in self._membership_jobs:
            self._start_membership("launchpad_preview", account, full_inventory=True)
            self.membershipChanged.emit()

    @Property("QVariantMap", notify=membershipChanged)
    def personalSummary(self):
        resources = [p for p in self.personalResources if p["provider"] == "launchpad"]
        page = self._membership_pages.get("launchpad_preview") if resources else None
        return dict(overview_page_counts(page, "recipes", stale=any(p["error"] for p in resources)),
                    loaded=page is not None, busy="launchpad_preview" in self._membership_jobs)

    @Slot(str, result=bool)
    def openPersonalRecipe(self, key):
        if self.commandBusy or not self.workspace.account:
            return False
        if not any(p["provider"] == "launchpad" and any(e["key"] == key for e in p["entries"])
                   for p in self.personalResources):
            return False
        context = self.workspace.ownerContext
        if not self.workspace.selectOwnerContext(context["name"], context["github"], context["launchpad"], False):
            return False
        self._history.clear()
        self._submit(Request("recipe", key, "team_package_status", lp_account=self.workspace.account,
                             package_owner=self.workspace.account))
        return True

    @Property("QVariantList", notify=membershipChanged)
    def membershipChoices(self):
        return [{"provider": provider, "owner": row.project_name,
                 "label": ("GitHub" if provider == "github" else "Launchpad") + " · " + row.project_name}
                for provider, page in self._membership_pages.items() if provider in ("github", "launchpad")
                for row in page.rows if row.project_name]

    @Property("QVariantList", notify=membershipChanged)
    def membershipStatus(self):
        return [{"provider": provider, "count": len(self._membership_pages[provider].rows) if provider in self._membership_pages else 0,
                 "loaded": provider in self._membership_pages, "busy": provider in self._membership_jobs,
                 "error": self._membership_errors.get(provider, ""),
                 "note": self._membership_pages[provider].summary if provider in self._membership_pages else "",
                 "more": self._membership_pages[provider].has_next if provider in self._membership_pages else False}
                for provider, account in self._membership_accounts.items() if account and provider in ("github", "launchpad")]

    @Slot(str, str, result=bool)
    def selectMembership(self, provider, owner):
        if not any(item["provider"] == provider and item["owner"] == owner for item in self.membershipChoices):
            return False
        # Do not silently link independent provider memberships by similar names.
        context = self.workspace.ownerContext
        if context.get(provider) == owner:
            return self.workspace.selectOwnerContext(context["name"], context["github"], context["launchpad"], True)
        return self.workspace.selectOwnerContext(owner, owner if provider == "github" else "",
                                                 owner if provider == "launchpad" else "", True)

    @Property(bool, notify=changed)
    def commandBusy(self):
        return self._command is not None

    @Property(str, notify=changed)
    def setupPollError(self):
        return self._setup_poll_error

    @Property(bool, notify=changed)
    def setupPolling(self):
        return isinstance(self._command, ReadJob) and self._command.request.view == "setup_jobs"

    @Property(str, notify=changed)
    def commandMessage(self):
        return self._command_message

    def _actors(self):
        return (self.auth.launchpadAccount, self.auth.githubAccount) if self.auth else ("", "")

    @Property(bool, notify=changed)
    def authenticated(self):
        r = self._request
        return bool(r and r.github_account and r.repository_scope != "public" and (r.kind == "github" or
                    (r.kind == "github_owner" and (r.value.casefold() == r.github_account.casefold() or r.repository_scope == "organization"))))

    @Property(bool, notify=changed)
    def busy(self):
        return self._request is not None and (self._job is not None or self._pending is not None)

    @Property(str, notify=changed)
    def readActivity(self):
        if self._request is None or self._job is None:
            return ""
        job = self._job
        if job.request.package_batch:
            batch = job.request.package_batch
            return batch[job.batch_done][1] if job.batch_done < len(batch) else ""
        if job.request.view in ("package_compare_inline", "team_compare_inline"):
            return job.request.value
        return ""

    @Property(str, notify=changed)
    def readPhase(self):
        job = self._job
        if (job is not None and not job.cancelled.is_set()
                and getattr(job, "inline_context", None) == (self._request, self._revision)
                and job.phase_key == self.readActivity):
            return job.phase
        return ""

    @Slot(object, str, str)
    def _receive_read_progress(self, job, key, message):
        if (job is self._job and not job.cancelled.is_set()
                and getattr(job, "inline_context", None) == (self._request, self._revision)
                and key == self.readActivity):
            if (job.phase_key, job.phase) != (key, message):
                job.phase_key, job.phase = key, message
                self.changed.emit()

    @Property(str, notify=changed)
    def packageProgress(self):
        job = self._job
        if job is not None and job.request.package_batch and getattr(job, "inline_context", None) == (self._request, self._revision):
            return f"{job.batch_done}/{len(job.request.package_batch)}"
        return ""

    @Property(bool, notify=changed)
    def readCancelling(self):
        return bool(self._job is not None and self._job.cancelled.is_set())

    @Slot()
    def cancelRead(self):
        # Cancel only the read, never a confirmed write. Keep the last
        # visible page and discard any pending or late result.
        if self._job is not None:
            self._pending = None
            self._job.cancelled.set()
            self.changed.emit()

    @Property(str, notify=changed)
    def title(self):
        if isinstance(self._page, DetailPage):
            return self._page.title
        return self._request.value if self._request else ""

    @Property(str, notify=changed)
    def summary(self):
        return self._page.summary if isinstance(self._page, DetailPage) else ""

    @Property(str, notify=changed)
    def templateSearchUrl(self):
        if (self._request and self._request.kind == "assistant" and self._request.view == "setup_review"
                and isinstance(self._page, TemplateSearchPage)):
            return self._page.global_url
        return ""

    @Property(bool, notify=changed)
    def isRepositoryRecipeMapping(self):
        r = self._request
        return bool(r and r.kind == "github" and r.view == "repository_recipes" and r.lp_account)

    @Property(str, notify=changed)
    def repositoryMappingPath(self):
        return self._request.refresh_repository if self.isRepositoryRecipeMapping else ""

    @Property(bool, notify=changed)
    def canRememberRepositoryMapping(self):
        return bool(self.isRepositoryRecipeMapping and self._request.github_account
                    and not self._error and isinstance(self._page, DetailPage)
                    and self._page.repository_link)

    @Slot(str, int, result=bool)
    def reviewRepositoryMapping(self, source, revision):
        if (not self.isRepositoryRecipeMapping or self.busy or self.commandBusy
                or revision != self._revision):
            return False
        request = self._request
        source = source.strip()
        if not source and request.github_account:
            forget_association(self.workspace.settings, (request.lp_account, request.github_account, request.value))
        # Replace this view rather than adding a second recipe workflow/history entry.
        self._submit(replace(request, offset=0, refresh_repository=source))
        return True

    @Slot(int, result=bool)
    def rememberRepositoryMapping(self, revision):
        if (not self.canRememberRepositoryMapping or self.busy or self.commandBusy
                or revision != self._revision):
            return False
        request = self._request
        try:
            save_association(self.workspace.settings, (request.lp_account, request.github_account, request.value),
                             self._page.repository_link)
        except (ValueError, OSError):
            return False
        return True

    @Property(str, notify=changed)
    def knownRepairCommit(self):
        request = self._request
        if (not request or request.view != "packaging_analysis" or not isinstance(self._page, DetailPage)
                or (request.lp_account, request.github_account) != self._actors()):
            return ""
        matches = known_repair_matches(self._page.rows, self._chain_repairs())
        return matches[0][1].commit if matches else ""

    @Property("QVariantList", notify=changed)
    def dashboardMetrics(self):
        metrics = self._page.dashboard_metrics if isinstance(self._page, DetailPage) else None
        if metrics is None:
            return []
        return [{"key": key, "value": value}
                for (key, _, _), value in zip(COUNTERS, metrics.display_values())]

    @Property(str, notify=changed)
    def dashboardObservedAt(self):
        metrics = self._page.dashboard_metrics if isinstance(self._page, DetailPage) else None
        return metrics.observed_at if metrics is not None else ""

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Property(bool, notify=changed)
    def loaded(self):
        return self._page is not None

    @Property(bool, notify=changed)
    def canCopyBatch(self):
        r = self._request
        lp_actor, _ = self._actors()
        return bool(r and r.kind == "ppa" and r.view == "packages"
                    and lp_actor and lp_actor == r.lp_account == r.value.split("/", 1)[0]
                    and self.cache is not None and batch_sources(self._page))

    @Slot(result=bool)
    def openBatch(self):
        if self.busy or self.commandBusy or not self.canCopyBatch:
            return False
        r = self._request
        self._history.append(r)
        self._submit(Request("ppa", r.value, "copy_batch_review",
                             lp_account=r.lp_account, github_account=r.github_account,
                             sources=batch_sources(self._page)))
        return True

    @Property(bool, notify=changed)
    def canCreateRepository(self):
        r = self._request
        return bool(r and r.kind == "github_owner" and r.view == "repositories" and
                    r.github_account and r.github_account == r.value == self._actors()[1] and
                    isinstance(self._page, DetailPage))

    @Property(bool, notify=changed)
    def canCreateIssue(self):
        r = self._request
        return bool(r and r.kind == "github" and r.view == "issues" and r.github_account
                    and r.github_account == self._actors()[1] and isinstance(self._page, DetailPage))

    @Property(bool, notify=changed)
    def canCreatePull(self):
        r = self._request
        return bool(r and r.kind == "github" and r.view == "pulls" and r.github_account
                    and r.github_account == self._actors()[1] and isinstance(self._page, DetailPage))

    @Property(bool, notify=changed)
    def canCreateLaunchpadBug(self):
        r = self._request
        return bool(r and r.kind == "project" and r.view == "lp_bugs" and r.bug_actor
                    and r.bug_actor == r.lp_account == self._actors()[0] and isinstance(self._page, DetailPage))

    @Property(bool, notify=changed)
    def canCreateCatalog(self):
        r = self._request
        return bool(r and r.kind == "github" and r.view in ("repo_labels", "repo_milestones")
                    and r.github_account and r.github_account == self._actors()[1] and isinstance(self._page, DetailPage))

    @Property(str, notify=changed)
    def catalogCreateLabel(self):
        return "label" if self._request and self._request.view == "repo_labels" else "milestone"

    def _row_actions(self, row):
        actions = child_requests(self._request, row)
        if self.isPackageStatus and isinstance(row, RefreshRow) and editor_target_supported(row.reviewed):
            actions["debian_editor"] = Request("github", row.reviewed.github, "debian_editor",
                                                editor_target=row.reviewed)
        if (self._request.kind == "account" and self._request.view == "setup_jobs"
                and isinstance(row, AdminRow) and self._request.value == self.workspace.account):
            from launchpad_desktop.project_assistant import PackageSetupJob
            from launchpad_desktop.repair_tracking import sync_job_repair
            if isinstance(row.reviewed, PackageSetupJob) and self._repair_scope():
                linked = sync_job_repair(row.reviewed, self._chain_repairs(), self.workspace.account)
                if linked:
                    receipt = linked[0]
                    actions["sync_repair_status"] = Request("build", receipt.repair.recipe, "repair_followup",
                                                            repair_receipt=receipt)
        if self._request.kind == "github" and self._request.view == "repository_workspace" and "repository_recipes" in actions:
            actions["repository_recipes"] = replace(actions["repository_recipes"],
                                                     refresh_repository=self._saved_repository_association(row))
        if (self._request.kind == "github" and self._request.view == "runs"
                and "artifacts" in actions and isinstance(self._page, DetailPage)):
            candidates = tuple((item.action_id, item.action_attempt, item.cells[2], item.cells[0])
                               for item in self._page.rows
                               if item.action_id > 0 and item.action_attempt > 0 and len(item.cells) >= 3
                               and re.fullmatch(r"[a-f0-9]{40}", item.cells[2]))
            actions["attempt_choices"] = Request("github", self._request.value, "attempt_choices",
                ids=(*self._request.ids, row.action_id, row.action_attempt),
                github_head=row.cells[2], comparison_candidates=candidates)
        if self._is_repository_list() and self._request.repository_scope not in ("organization", "team_public"):
            targets = package_history_targets(row, self._package_reviews.get(self._package_key(row)))
            if len(targets) == 1:
                actions["recipe_builds"] = Request("recipe", targets[0][0], "recipe_builds")
        if self._request.view == "repair_followup" and self._request.repair_receipt and row.build_link:
            from launchpad_desktop.package_refresh import MAX_REPAIR_ATTEMPTS
            receipt = self._request.repair_receipt
            if (receipt.repair.attempt < MAX_REPAIR_ATTEMPTS and any(
                    (f.link, f.kind) == (row.build_link, row.build_kind)
                    for f in getattr(self._page, "new_failures", ()))):
                actions["sync_diagnose_build"] = Request("build", row.build_link, "packaging_analysis",
                    build_kind=row.build_kind, analysis_build=row.build_link, analysis_recipe=receipt.repair.recipe,
                    log_url=row.log_url, repair_attempt=receipt.repair.attempt + 1)
        lp_actor, github_actor = self._actors()
        if not lp_actor or lp_actor != self._request.lp_account or (self._request.kind == "ppa" and self._request.value.split("/", 1)[0] != lp_actor):
            actions.pop("remove_source", None)
        target = actions.get("delete_preview")
        if target and not (github_actor and github_actor == self._request.github_account if target.kind == "github"
                           else lp_actor and lp_actor == self._request.lp_account):
            actions.pop("delete_preview")
        return actions

    def _command_row(self, index, action=""):
        if index == -1 and action == "lp_bug_create" and self.canCreateLaunchpadBug:
            return LaunchpadBugCreateRow(("New project bug",))
        if index == -1 and action == "catalog_create" and self.canCreateCatalog:
            return IssueCatalogRow(("New entry",))
        if index == -1 and action == "issue_create" and self.canCreateIssue:
            return IssueCreateRow(("New issue",))
        if index == -1 and action == "pull_create" and self.canCreatePull:
            return PullCreateRow(("New pull request",))
        if index == -1 and self.canCreateRepository:
            return CreateRow(("New repository",))
        if isinstance(self._page, DetailPage) and 0 <= index < len(self._page.rows):
            row = self._page.rows[index]
            if action == "package_refresh" and self._is_package_list():
                review = self._package_reviews.get(self._package_key(row))
                return review.single if review else None
            return row
        return None

    @Property(int, notify=changed)
    def viewEpoch(self):
        """Navigation identity; unlike revision, stable during same-view readback."""
        return self._view_epoch

    @Property(int, notify=changed)
    def revision(self):
        return self._revision

    @Slot(str, bool, result=str)
    def displayLabel(self, value, german):
        return display_label(value, german)

    @Slot(str, str, bool, result=str)
    def displayState(self, header, value, german):
        return display_state(header, value, german)

    @Slot(str, bool, result=str)
    def displayTitle(self, value, german):
        return title_text(self._request.view if self._request else "", value, german)

    @Slot(str, bool, result=str)
    def displaySummary(self, value, german):
        return summary_text(self._request.view if self._request else "", value, german)

    @Slot(str, bool, result=str)
    def displayMessage(self, value, german):
        return command_text(value, german)

    @Slot(str, bool, result=str)
    def displayChoice(self, value, german):
        return choice_text(value, german)

    @Slot(str, bool, result=str)
    def displayError(self, value, german):
        return error_text(value, german)

    @Slot(str, bool, result=str)
    def displayAccountError(self, value, german):
        return account_error_text(value, german)

    @Slot(str, str, str, bool, result=str)
    def displayRowValue(self, heading, label, value, german):
        view = self._request.view if self._request else ""
        return row_text(view, heading, label, value, german)

    def _is_repository_list(self):
        return bool(self._request and self._request.kind == "github_owner" and
                    self._request.view == "repositories")

    def _is_team_package_list(self):
        return bool(self._request and self._request.kind == "account" and
                    self._request.view == "team_packages" and self._request.package_owner == self._request.value)

    def _is_package_list(self):
        return self._is_repository_list() or self._is_team_package_list()

    def _package_key(self, row):
        return row.recipe_link if self._is_team_package_list() else row.github_name

    def _batch_result_ready(self, index):
        job = self._job
        if (job is None or not job.request.package_batch or job.cancelled.is_set()
                or getattr(job, "inline_context", None) != (self._request, self._revision)):
            return False
        row = self._command_row(index)
        return bool(row and self._package_key(row) in self._package_reviews and
                    any(selection[1] == self._package_key(row) for selection in job.request.package_batch[:job.batch_done]))

    def _package_state(self, row):
        if not self._is_package_list() or not self._package_key(row) or self._request.repository_scope in ("organization", "team_public"):
            return ""
        review = self._package_reviews.get(self._package_key(row))
        job = self._job
        if job is not None and job.request.package_batch and getattr(job, "inline_context", None) == (self._request, self._revision) and not job.cancelled.is_set():
            remaining = job.request.package_batch[job.batch_done:]
            if remaining and remaining[0][1] == self._package_key(row):
                return "checking"
            if any(selection[1] == self._package_key(row) for selection in remaining):
                return "queued"
        if (job is not None and not job.cancelled.is_set()
                and getattr(job, "inline_context", None) == (self._request, self._revision)
                and job.request.view in ("package_compare_inline", "team_compare_inline")
                and job.request.value == self._package_key(row)):
            return "checking"
        cached = self._cached_package(row)
        return review.state if review else cached[0] if cached else "unknown" if self._package_key(row) in self._package_errors else "unchecked"

    def _cached_package(self, row):
        if not self._is_package_list() or not isinstance(self._page, DetailPage):
            return None
        return next(((state, checked, stale) for name, state, checked, stale in self._page.package_statuses
                     if name == self._package_key(row)), None)

    def _package_last_state(self, row):
        review = self._package_reviews.get(self._package_key(row))
        cached = self._cached_package(row)
        return review.state if review else cached[0] if cached else ""

    def _package_diagnostic(self, row):
        review = self._package_reviews.get(self._package_key(row))
        if not review or review.state != "unknown":
            return ""
        if not review.page.rows:
            return review.page.summary
        return "\n".join(dict.fromkeys(item.reviewed.evidence for item in review.page.rows
                     if isinstance(item, RefreshRow) and item.reviewed and item.reviewed.state == "unknown"
                     and item.reviewed.evidence))

    def _package_needs_check(self, row):
        if not self._is_package_list() or not self._package_key(row):
            return False
        if self._package_key(row) in self._package_errors:
            return True
        review = self._package_reviews.get(self._package_key(row))
        if review:
            return package_status_stale(review.state, review.checked_at)
        cached = self._cached_package(row)
        return not cached or cached[2] or package_status_stale(cached[0], cached[1])

    def _package_checked_at(self, row):
        review = self._package_reviews.get(self._package_key(row))
        cached = self._cached_package(row)
        return review.checked_at if review else cached[1] if cached else ""

    def _package_can_update(self, row):
        review = self._package_reviews.get(self._package_key(row))
        return bool(self._is_package_list() and self._request.lp_account
                    and self._actors()[0] == self._request.lp_account and review and review.single)

    def _package_evidence(self, row):
        review = self._package_reviews.get(self._package_key(row))
        if not review:
            return ""
        targets = [r.reviewed for r in review.page.rows if isinstance(r, RefreshRow) and r.reviewed]
        if not targets:
            return review.page.summary
        if len(targets) != 1:
            return ""
        t = targets[0]
        return "GitHub: " + (t.github_sha[:12] or "—") + " · Launchpad: " + (t.imported_sha[:12] or "—") + " · Build: " + (t.built_sha[:12] or "—") + (" · PPA: " + t.published_version if t.published_version else "")

    def _package_has_targets(self, row):
        review = self._package_reviews.get(self._package_key(row))
        return bool(self._is_package_list() and review and review.page.rows)

    def _batch_package_targets(self):
        if (self.busy or self.commandBusy or not self._is_package_list() or
                not self._request.lp_account or self._actors()[0] != self._request.lp_account or
                not isinstance(self._page, DetailPage)):
            return ()
        return tuple(dict.fromkeys(target.reviewed
            for row in self._page.rows
            for review in (self._package_reviews.get(self._package_key(row)),) if review
            for target in review.actionable))

    @Property("QVariantList", notify=changed)
    def packageBatchChoices(self):
        return [{"index": i, "packageKey": t.recipe if self._is_team_package_list() else t.github,
                 "label": t.target + "\nGitHub: " + t.github + " · " + t.branch}
                for i, t in enumerate(self._batch_package_targets())]

    @Slot("QVariantList", int, result=bool)
    def runPackageBatch(self, indices, revision):
        targets = self._batch_package_targets()
        if revision != self._revision or not indices or len(indices) > PAGE_SIZE or any(
                type(i) is not int or not 0 <= i < len(targets) for i in indices):
            return False
        selected = tuple(targets[i] for i in dict.fromkeys(indices))
        actor = self._actors()[0]
        owner = self._request.package_owner if self._is_team_package_list() else actor
        self._command_message = ""
        self._command = PackageBatchJob(self._request, actor, owner, selected, self.cache, self)
        self._command.completed.connect(self._package_batch_received)
        self._command.finished.connect(self._command_finished)
        self._command.start()
        self.changed.emit()
        return True

    def _queue_package_readback(self, results):
        """Keep old observations stale and schedule one read of changed rows."""
        if not isinstance(self._page, DetailPage) or not self._is_package_list():
            return
        team = self._is_team_package_list()
        by_key = {}
        for target, message in results:
            key = target.recipe if team else target.github
            by_key.setdefault(key, []).append((target, message))
        selections = []
        for row in self._page.rows:
            key = self._package_key(row)
            values = by_key.get(key)
            if not values:
                continue
            self._package_reviews.pop(key, None)
            self._package_command_results[key] = "\n".join(message for _, message in values)
            if team:
                selections.append(self._recipe_project_selection(row))
            else:
                repositories = {target.repository for target, _ in values}
                selections.append(package_selection(row, next(iter(repositories)) if len(repositories) == 1 else ""))
        self._page = replace(self._page, package_statuses=tuple(
            (key, state, checked, True if key in by_key else stale)
            for key, state, checked, stale in self._page.package_statuses),
            package_upload_rejections=tuple(key for key in self._page.package_upload_rejections if key not in by_key))
        # Dashboard observations must not continue to count the old result
        # as current after a write, even if the following read fails.
        recipe_keys = {target.recipe for target, _ in results}
        github_keys = {target.github for target, _ in results}
        def mark(page, keys):
            return replace(page, package_statuses=tuple(
                (key, state, checked, True if key in keys else stale)
                for key, state, checked, stale in page.package_statuses),
                package_upload_rejections=tuple(key for key in page.package_upload_rejections if key not in keys))
        actor = self._request.lp_account
        owner = self._request.package_owner if team else actor
        if owner == self._membership_accounts["launchpad_preview"] and "launchpad_preview" in self._membership_pages:
            self._membership_pages["launchpad_preview"] = mark(self._membership_pages["launchpad_preview"], recipe_keys)
        elif (actor, owner) in self._team_previews:
            self._team_previews[(actor, owner)] = mark(self._team_previews[(actor, owner)], recipe_keys)
        if owner == actor and actor == getattr(self, "_preview_account", "") and "github_preview" in self._membership_pages:
            self._membership_pages["github_preview"] = mark(self._membership_pages["github_preview"], github_keys)
        self.membershipChanged.emit()
        if selections:
            request = Request("recipe" if team else "github", "", "package_compare_batch",
                              lp_account=actor, github_account=self._request.github_account,
                              package_owner=self._request.package_owner,
                              package_batch=tuple(selections)[:PAGE_SIZE])
            self._package_readback = (self._request, self._revision, request)

    def _start_package_readback(self):
        if self._package_readback is None or self.busy or self.commandBusy:
            return
        scope, revision, request = self._package_readback
        self._package_readback = None
        if self._request == scope and self._revision == revision and self._actors()[0] == scope.lp_account:
            self._start_inline_read(request, preserve_message=True)

    @Slot(object, object)
    def _package_batch_received(self, job, results):
        if job is not self._command or self._actors()[0] != job.actor or self._request != job.request:
            return
        self._queue_package_readback(results)
        self._command_message = "\n\n".join(target.target + "\n" + message for target, message in results)
        self.changed.emit()

    @Slot(int, result=bool)
    def compareInitialPackages(self, revision):
        """One small read batch on explicit entry; never a background scan."""
        request = self._request
        if (not self.workspace.autoPackageCheck or revision != self._revision
                or self.busy or self.commandBusy or not self._is_package_list()
                or request is None or not request.lp_account or (request.offset != 0 and not request.repository_scope.startswith("project:"))
                or request.repository_scope in ("organization", "team_public")
                or not isinstance(self._page, DetailPage)):
            return False
        scope = (request.lp_account, request.kind, request.value,
                 request.package_owner, request.repository_scope, request.offset, request.repository_refs, request.project_recipe_refs, request.project_ppas)
        now = monotonic()
        # A failed/cancelled batch must not trigger another on every navigation.
        self._initial_package_checks = {key: when for key, when in self._initial_package_checks.items()
                                        if now - when < 900}
        if scope in self._initial_package_checks:
            return False
        indices = []
        for index, row in enumerate(self._page.rows):
            if self._package_key(row) and self._package_needs_check(row):
                indices.append(index)
                if len(indices) == (PAGE_SIZE if request.repository_scope.startswith("project:") else 3):
                    break
        if not indices:
            return False
        self._initial_package_checks[scope] = now
        if self.comparePackages(indices, revision):
            return True
        self._initial_package_checks.pop(scope, None)
        return False

    def _recipe_project_selection(self, row):
        selection = (row.cells[0], row.recipe_link)
        if self._request.project_recipe_refs and row.archive_link:
            selection += (row.archive_link,)
        return selection

    def _saved_repository_association(self, row):
        request = self._request
        if not request or not request.lp_account or not request.github_account or not row.github_clone_url:
            return ""
        return read_association(self.workspace.settings, (request.lp_account, request.github_account, row.github_name))

    @Slot("QVariantList", int, result=bool)
    def comparePackages(self, indices, revision):
        if (self.busy or self.commandBusy or revision != self._revision
                or not self._is_package_list() or not self._request.lp_account):
            return False
        selections = []
        for index in dict.fromkeys(indices):
            if type(index) is not int:
                continue
            row = self._command_row(index)
            if row is None or not self._package_key(row):
                continue
            previous = self._package_reviews.get(self._package_key(row))
            selections.append(self._recipe_project_selection(row) if self._is_team_package_list() else
                              package_selection(row, previous.page.repository_link if previous and previous.page.repository_link else self._saved_repository_association(row)))
        selections = tuple(dict.fromkeys(selections))[:PAGE_SIZE]
        if not selections:
            return False
        request = Request("recipe" if self._is_team_package_list() else "github", "", "package_compare_batch",
                          lp_account=self._request.lp_account, github_account=self._request.github_account,
                          package_owner=self._request.package_owner, package_batch=selections)
        self._start_inline_read(request)
        return True

    def _start_inline_read(self, request, preserve_message=False):
        if not preserve_message:
            self._command_message = ""
        self._error = ""
        if request.package_batch:
            for selection in request.package_batch:
                self._package_errors.pop(selection[1], None)
        else:
            self._package_errors.pop(request.value, None)
        self._job = ReadJob(request, self.reader, self)
        self._job.inline_context = (self._request, self._revision)
        self._job.progress.connect(self._receive_read_progress)
        self._job.completed.connect(self._receive)
        self._job.finished.connect(self._finished)
        self._job.start()
        self.changed.emit()

    @Slot(int, int, str, result=bool)
    def comparePackage(self, index, revision, source=""):
        if (self.busy or self.commandBusy or revision != self._revision
                or not self._is_package_list() or not self._request.lp_account):
            return False
        row = self._command_row(index)
        if row is None or not self._package_key(row):
            return False
        previous = self._package_reviews.get(self._package_key(row))
        if self._is_team_package_list():
            self._start_inline_read(Request("recipe", row.recipe_link, "team_compare_inline",
                                           lp_account=self._request.lp_account, package_owner=self._request.package_owner,
                                           expected_archive=row.archive_link if self._request.project_recipe_refs else ""))
            return True
        self._package_reviews.pop(self._package_key(row), None)
        target = Request("github", self._package_key(row), "package_compare_inline",
                         lp_account=self._request.lp_account, github_account=self._request.github_account,
                         refresh_repository=source.strip() or (previous.page.repository_link if previous else "") or self._saved_repository_association(row),
                         package_push=package_selection(row)[2] if len(package_selection(row)) == 3 else None)
        self._start_inline_read(target)
        return True

    def _package_can_setup(self, row):
        review = self._package_reviews.get(self._package_key(row))
        return bool(self._is_repository_list() and self._request.lp_account and review
                    and (review.state == "unmapped" or
                         (review.state == "unknown" and not review.page.rows)))

    @Slot(int, int, result=bool)
    def openAutomaticSetup(self, index, revision):
        standalone = bool(self._request and self._request.kind == "github" and self._request.view == "repository_workspace")
        branch = self.branchTargetName(index, revision) if self.isBranchList else ""
        if ((self.busy and not self._batch_result_ready(index)) or self.commandBusy or revision != self._revision
                or not (self._is_repository_list() or standalone or branch)):
            return False
        row = self._request.repository_entry if branch else self._command_row(index)
        account = self._request.lp_account
        if row is None or not row.github_name or not row.github_clone_url or not account:
            return False
        if (standalone or branch) and row.github_name != self._request.value:
            return False
        owner, repository = row.github_name.split("/", 1)
        name = re.sub(r"[^a-z0-9.+-]", "-", repository.lower()).strip(".+-")
        if not name:
            return False
        project, recipe, import_name = name, name, name
        preferred = ("", (), "")
        review = self._package_reviews.get(self._package_key(row))
        link = (review.page.repository_link if review else "") or self._saved_repository_association(row)
        prefix = f"https://api.launchpad.net/devel/~{account}/"
        if link.startswith(prefix) and "/+git/" in link[len(prefix):]:
            project, import_name = link[len(prefix):].split("/+git/", 1)
        if self._request.repository_scope.startswith("project:"):
            profile = self.workspace.repository_profile(self._request.repository_scope.removeprefix("project:"))
            if profile:
                if len(profile.projects) == 1 and not link:
                    project = profile.projects[0]
                from launchpad_desktop.project_profiles import load_package_expectations
                from launchpad_desktop.package_overview import project_assistant_defaults
                suggested, archive, series, configured_branch = project_assistant_defaults(
                    load_package_expectations(self.workspace.settings, account, profile), row.github_name)
                recipe = suggested or name
                preferred = (archive, series, configured_branch)
        if branch:
            preferred = (*preferred[:2], branch)
        plan = ProjectPlan(owner, repository, project, import_name, recipe)
        self._history.append(self._request)
        self._submit(Request("assistant", account, "setup_options", lp_account=account,
                             plan=plan, package_setup=True, setup_preferred=preferred,
                             resume_setup=not branch and not self._package_has_targets(row)))
        return True

    @Slot(int, int, result=bool)
    def openPackageSetup(self, index, revision):
        if (self.busy and not self._batch_result_ready(index)) or self.commandBusy or revision != self._revision or not self._is_package_list():
            return False
        row = self._command_row(index)
        if row is None or not self._package_can_setup(row):
            return False
        owner, repository = self._package_key(row).split("/", 1)
        name = re.sub(r"[^a-z0-9.+-]", "-", repository.lower()).strip(".+-")
        if not name:
            return False
        project = import_name = name
        link = self._package_reviews[self._package_key(row)].page.repository_link
        prefix = f"https://api.launchpad.net/devel/~{self._request.lp_account}/"
        if link.startswith(prefix) and "/+git/" in link[len(prefix):]:
            project, import_name = link[len(prefix):].split("/+git/", 1)
        plan = ProjectPlan(owner, repository, project, import_name, name)
        self._history.append(self._request)
        self._submit(Request("assistant", self._request.lp_account, "inspect",
                             lp_account=self._request.lp_account, plan=plan, package_setup=True))
        return True

    def _failure_candidates(self, indices):
        if self.currentActivity:
            return activity_failure_candidates(self._page, indices)
        rows = []
        for index in indices:
            if type(index) is not int:
                continue
            row = self._command_row(index)
            review = self._package_reviews.get(self._package_key(row)) if row else None
            if review and review.checked_at and review.github:
                rows.extend(project_package_rows((review.github,), {review.github.casefold(): (review,)}))
        return project_failure_candidates(rows)

    @Slot("QVariantList", int, result=bool)
    def startFailureGroups(self, indices, revision):
        if self.busy or self.commandBusy or revision != self._revision or not (self._is_package_list() or self.currentActivity):
            return False
        candidates = self._failure_candidates(indices)
        self._failure_context = (self._request, self._revision)
        self._failure_groups = None
        self._failure_error = ""
        if not candidates:
            self._failure_error = "No current verified binary failures in the visible selection."
            self.changed.emit()
            return True
        self._start_inline_read(Request("account", self._request.lp_account, "package_failure_groups",
                                        lp_account=self._request.lp_account, failure_targets=candidates))
        return True

    @Slot()
    def cancelFailureGroups(self):
        if self._job and self._job.request.view == "package_failure_groups":
            self.cancelRead()

    @Property("QVariantMap", notify=changed)
    def failureGroupsResult(self):
        if self._failure_context != (self._request, self._revision):
            return {}
        entries = []
        skipped = 0
        if self._failure_groups is not None:
            groups, unresolved, skipped = self._failure_groups
            def entry(number, count, context, build, evidence, signature=()):
                repo, recipe, archive, series, sha, publication, version = context
                return dict(group=number, count=count, repository=repo, recipe=recipe, archive=archive,
                            series=series, revision=sha, publication=publication, version=version,
                            architecture=build.architecture, link=build.link, evidence=evidence,
                            diagnosisDe=failure_signature_summary(signature, True),
                            diagnosisEn=failure_signature_summary(signature, False))
            for number, (context, signature, builds) in enumerate(groups, 1):
                evidence = "\n".join(code + ": " + line for code, line in signature)
                entries.extend(entry(number, len(builds), context, build, evidence, signature) for build in builds)
            entries.extend(entry(0, 1, context, build, reason) for context, build, reason in unresolved)
        return {"entries": entries, "skipped": skipped, "error": self._failure_error}

    @Slot(str, int, result=bool)
    def openFailureGroupBuild(self, link, revision):
        if (self.busy or self.commandBusy or revision != self._revision or not (self._is_package_list() or self.currentActivity)
                or self._failure_context != (self._request, self._revision) or self._failure_groups is None):
            return False
        groups, unresolved, _ = self._failure_groups
        observed = [(context, build) for context, _, builds in groups for build in builds]
        observed.extend((context, build) for context, build, _ in unresolved)
        matches = [i for i in range(len(self._page.rows))
                   if any(build.link == link and (context, build) in observed
                          for context, build in self._failure_candidates((i,)))]
        if len(matches) != 1:
            return False
        if self.currentActivity:
            return self.follow(matches[0], "log", revision)
        return self.openPackageBuild(matches[0], revision, "binary", link)

    def _preflight_candidates(self, indices):
        # Only exact current, non-stale review DTOs from the visible source rows.
        result = []
        for index in indices:
            if type(index) is not int:
                continue
            row = self._command_row(index)
            review = self._package_reviews.get(self._package_key(row)) if row else None
            if not review or not review.checked_at:
                continue
            for item in review.page.rows:
                if isinstance(item, RefreshRow) and item.reviewed:
                    target = item.reviewed
                    if target.github_sha and target.recipe_check != "stale" and target not in result:
                        result.append(target)
        return tuple(result)

    @Slot("QVariantList", int, result=bool)
    def startPreflight(self, indices, revision):
        if self.busy or self.commandBusy or revision != self._revision or not self._is_package_list():
            return False
        return self._start_preflight(self._preflight_candidates(indices))

    @Slot("QVariantList", int, result="QVariantList")
    def preparePreflightSelection(self, indices, revision):
        self._preflight_selection = None
        if self.busy or self.commandBusy or revision != self._revision or not self._is_package_list():
            return []
        targets = self._preflight_candidates(indices)
        self._preflight_selection = (self._request, revision, targets)
        return [{"index": i, "label": t.name + " · " + t.archive + " · " + t.series,
                 "source": t.github + " · " + t.branch + " @ " + t.github_sha}
                for i, t in enumerate(targets)]

    @Slot("QVariantList", int, result=bool)
    def startSelectedPreflight(self, indices, revision):
        selection = self._preflight_selection
        if (self.busy or self.commandBusy or revision != self._revision or not self._is_package_list()
                or not selection or selection[:2] != (self._request, revision)
                or not indices or len(indices) > 8):
            return False
        targets = selection[2]
        if any(type(i) is not int or not 0 <= i < len(targets) for i in indices):
            return False
        chosen = tuple(targets[i] for i in dict.fromkeys(indices))
        current = self._preflight_candidates(range(len(self._page.rows)))
        if any(t not in current for t in chosen):
            return False
        self._preflight_selection = None
        return self._start_preflight(chosen)

    def _start_preflight(self, targets):
        self._preflight_context = (self._request, self._revision)
        self._preflight = None
        self._preflight_error = ""
        if not targets:
            self._preflight_error = "No reviewed targets. Check the visible packages first."
            self.changed.emit()
            return True
        self._start_inline_read(Request("account", self._request.lp_account, "package_preflight",
                                        lp_account=self._request.lp_account,
                                        github_account=self._actors()[1],
                                        preflight_targets=targets))
        return True

    def _chain_key(self):
        return "package_chain/v1/" + self.workspace.account.casefold()

    def _chain_request(self, raw):
        return Request("account", self.workspace.account, "package_chain",
                       lp_account=self.workspace.account, github_account=self._actors()[1],
                       chain_plan=raw, chain_german=self.workspace.language == "de", repository_scope="")

    @Property(bool, notify=changed)
    def isPackageChain(self):
        return bool(self._request and self._request.view == "package_chain")

    @Slot(int, result=bool)
    def saveChainPlan(self, revision):
        if (self.busy or self.commandBusy or revision != self._revision
                or self._preflight_context != (self._request, self._revision)
                or self._preflight is None or not self.workspace.account
                or self._request.lp_account != self.workspace.account):
            return False
        reports, graph, skipped = self._preflight
        if not reports:
            return False
        raw = package_chain_draft(reports, graph, skipped,
                                  self._request.repository_profile_name or self._request.package_owner or self._request.value)
        self._stop_chain()
        self.workspace.settings.setValue(self._chain_key(), raw)
        self.workspace.settings.sync()
        request = self._chain_request(raw)
        self._history.append(self._request)
        self._submit(request, initial_page=package_chain_page(raw, german=request.chain_german))
        return True

    @Slot(result=bool)
    def openChainPlan(self):
        if not self.workspace.account or self.commandBusy:
            return False
        raw = self.workspace.settings.value(self._chain_key(), "", type=str)
        request = self._chain_request(raw)
        self._history.clear()
        self._submit(request, initial_page=package_chain_page(raw, german=request.chain_german))
        return True

    def _chain_context(self):
        account = self.workspace.account
        raw = self.workspace.settings.value(self._chain_key(), "", type=str) if account else ""
        return (account, self._actors()[1], raw)

    def _repair_scope(self):
        account, actor = self.workspace.account, self._actors()[1]
        return tracking_scope(account, actor) if account and actor and self._actors()[0] == account else None

    def _chain_repairs(self):
        scope = self._repair_scope()
        return tuple(load_tracking(self.workspace.settings, scope)) if scope else ()

    def _stop_chain(self):
        self._chain_auto = None
        self._chain_attempted = ()
        self._chain_next = 0.0
        self._chain_backoff = 60

    def _chain_idle(self):
        return not (self._job or self._pending or self.commandBusy)

    @Property(bool, notify=changed)
    def chainAutomatic(self):
        return self._chain_auto is not None and self._chain_auto == self._chain_context()

    @Property(str, notify=changed)
    def chainPhase(self):
        account, _, raw = self._chain_context()
        return load_execution(self.workspace.settings, account, raw)["phase"] if account and raw else "draft"

    @Property("QVariantList", notify=changed)
    def chainItems(self):
        account, actor, raw = self._chain_context()
        if not self.isPackageChain or self._request.chain_plan != raw:
            return []
        try:
            _, steps = _chain_steps(raw)
        except (ValueError, TypeError, KeyError):
            return []
        execution = load_execution(self.workspace.settings, account, raw)
        saved = {s["index"]: s for s in execution["steps"]}
        current = {}
        if self._chain_readback and self._chain_readback[0] == (account, actor, raw):
            current = {s.index: s for s in self._chain_readback[1].steps}
        result = []
        for i in sorted(range(len(steps)), key=lambda i: (steps[i]["layer"] or 99, i)):
            step = steps[i]
            last = saved.get(i, {})
            fresh = current.get(i)
            state = fresh.state if fresh else last.get("state", "saved")
            result.append(dict(index=i, name=step["name"], github=step["github"], branch=step["branch"],
                sha=step["sha"], recipe=step["recipe"], target=step["archive"] + " · " + step["series"], layer=step["layer"],
                state=state, evidence=fresh.evidence if fresh else str(last.get("evidence", "")),
                stale=fresh is None, checkedAt=execution["checked_at"],
                action=fresh.action if fresh and execution["phase"] == "active" and not self.chainAutomatic else "",
                unresolved=step["unresolved"]))
        return result

    @Property(str, notify=changed)
    def chainMessage(self):
        account, _, raw = self._chain_context()
        return str(load_execution(self.workspace.settings, account, raw).get("message", "")) if account and raw else ""

    @Property(bool, notify=changed)
    def chainAuthorized(self):
        return bool(self.workspace.account and self._actors()[0] == self.workspace.account and self.cache is not None)

    @Property("QVariantList", notify=changed)
    def repairJobs(self):
        return [dict(key=json.dumps(tracking_key(receipt)), name=receipt.repair.repository,
                     target=receipt.repair.archive + " · " + receipt.repair.series,
                     commit=receipt.commit, phase=phase)
                for receipt, phase, _ in reversed(self._chain_repairs())]

    @Slot(str, result=bool)
    def openTrackedRepair(self, key):
        if not self._chain_idle():
            return False
        for receipt, _, _ in self._chain_repairs():
            if json.dumps(tracking_key(receipt)) == key:
                account, actor, _ = self._chain_context()
                self._history.clear()
                self._submit(Request("build", receipt.repair.recipe, "repair_followup",
                                     lp_account=account, github_account=actor, repair_receipt=receipt))
                return True
        return False

    @Slot(str, result=bool)
    def toggleTrackedRepair(self, key):
        scope = self._repair_scope()
        if not scope:
            return False
        for receipt, phase, _ in self._chain_repairs():
            if json.dumps(tracking_key(receipt)) == key and phase in ("waiting", "paused", "stopped"):
                record_tracking(self.workspace.settings, scope, receipt, "paused" if phase == "waiting" else "waiting")
                self.changed.emit()
                return True
        return False

    def _observe_repair(self, receipt, page):
        scope = self._repair_scope()
        if scope is None or not hasattr(page, "phase"):
            return
        phase = page.phase
        if phase == "waiting" and any(tracking_key(old) == tracking_key(receipt) and old_phase == "paused"
                                     for old, old_phase, _ in self._chain_repairs()):
            phase = "paused"
        record_tracking(self.workspace.settings, scope, receipt, phase,
                        observation_signature(receipt, page), create=True)

    def _poll_repair(self):
        if monotonic() < self._repair_next or not self._chain_idle():
            return False
        records = [receipt for receipt, phase, _ in self._chain_repairs()
                   if phase == "waiting"]
        if not records:
            return False
        receipt = records[self._repair_cursor % len(records)]
        self._repair_cursor += 1
        self._repair_next = monotonic() + 60
        context = self._chain_context()
        request = Request("build", receipt.repair.recipe, "repair_followup", lp_account=context[0],
                          github_account=context[1], repair_receipt=receipt)
        self._start_chain_job(request, "repair_read", context,
                             lambda req, stop: read_page(req, stop, cache=self.cache))
        return True

    @Property(bool, notify=changed)
    def isRepairFollowup(self):
        return bool(self._request and self._request.view == "repair_followup" and self._request.repair_receipt)

    @Slot(int, result=str)
    def repairAutomaticText(self, revision):
        if (revision != self._revision or not self.isRepairFollowup or not self._chain_idle()
                or not self.chainAuthorized or not self._repair_scope()
                or self._request.lp_account != self.workspace.account or self._request.github_account != self._actors()[1]
                or getattr(self._page, "phase", "") != "waiting"
                or getattr(self._page, "observed_target", None) is None):
            return ""
        p = self._request.repair_receipt.repair
        text = p.repository + " · " + p.branch + "\n" + self._request.repair_receipt.commit + "\n" + p.recipe + "\n" + p.archive + " · " + p.series
        text += "\n\nImport/build continue after restart with the same accounts; pause in setup jobs. / Import und Build nach Neustart mit denselben Konten fortsetzen; in Paketierungsaufträgen anhalten."
        return text

    @Slot(int, str, result=bool)
    def startRepairAutomatic(self, revision, reviewed):
        if not reviewed or reviewed != self.repairAutomaticText(revision):
            return False
        receipt = self._request.repair_receipt
        from launchpad_desktop.repair_tracking import start_durable_repair
        context = self._chain_context()
        self._start_chain_job(self._request, "repair_persist", context,
            lambda req, stop: start_durable_repair(context[0], context[1], receipt, self.cache, stop))
        return True

    def _start_chain_job(self, request, mode, context, reader, index=-1):
        job = ReadJob(request, reader, self)
        job.workflow_mode = mode
        job.workflow_context = context
        job.workflow_index = index
        self._command = job
        job.completed.connect(self._chain_received)
        job.finished.connect(self._command_finished)
        job.start()
        self.changed.emit()

    def _run_chain_read(self, mode, index=-1, action=""):
        if not self._chain_idle():
            return False
        context = self._chain_context()
        account, actor, raw = context
        if not account or not raw:
            return False
        repairs, attempted = self._chain_repairs(), self._chain_attempted
        request = self._chain_request(raw)
        def reader(req, stop):
            with package_github_reads(actor):
                if mode == "check":
                    return inspect_chain(account, raw, stop, self.cache, repairs)[0]
                if mode == "tick":
                    return automatic_chain_tick(account, raw, attempted, stop, self.cache, repairs)
                if mode == "step":
                    return execute_chain_step(account, raw, index, action, stop, self.cache, repairs)
                if mode == "failure":
                    return chain_failure_choices(account, raw, index, stop, self.cache, repairs)
                if mode == "adopt":
                    return propose_chain_repair(raw, index, stop, repairs)
                raise ValueError("Invalid chain operation")
        self._start_chain_job(request, mode, context, reader, index)
        return True

    @Slot(result=bool)
    def checkChain(self):
        if not self.isPackageChain or not self._chain_idle():
            return False
        if not self._request.chain_plan:
            return False
        self._chain_readback = None
        return self._run_chain_read("check")

    @Slot(result=bool)
    def toggleChain(self):
        if not self.isPackageChain or not self._chain_idle():
            return False
        account, _, raw = self._chain_context()
        if not self.chainItems:
            return False
        value = load_execution(self.workspace.settings, account, raw)
        value["phase"] = "paused" if value["phase"] == "active" else "active"
        self._stop_chain()
        save_execution(self.workspace.settings, account, value)
        self.changed.emit()
        return True

    @Slot(str, int, int, result=str)
    def chainActionText(self, mode, index, revision):
        if revision != self._revision or not self.isPackageChain or not self._chain_idle() or not self.chainAuthorized:
            return ""
        items = self.chainItems
        if mode == "auto" and items and not self.chainAutomatic:
            return "\n\n".join(str(s["layer"] or "—") + " · " + s["github"] + " · " + s["branch"] +
                "\n" + s["sha"] + "\n" + s["recipe"] + "\n" + s["target"] +
                "\nOffene Abhängigkeiten / unresolved dependencies: " + str(s["unresolved"]) for s in items)
        if mode == "step":
            item = next((s for s in items if s["index"] == index and s["action"] in ACTIONABLE), None)
            if item:
                return item["action"] + "\n" + item["github"] + " · " + item["branch"] + "\n" + item["sha"] + "\n" + item["recipe"] + "\n" + item["target"]
        return ""

    @Slot(str, int, int, str, result=bool)
    def runChainAction(self, mode, index, revision, reviewed_text):
        if not reviewed_text or reviewed_text != self.chainActionText(mode, index, revision):
            return False
        context = self._chain_context()
        account, _, raw = context
        value = load_execution(self.workspace.settings, account, raw)
        if mode == "auto":
            self._stop_chain()
            value["phase"] = "active"
            value["message"] = ""
            save_execution(self.workspace.settings, account, value)
            self._chain_auto = context
            self._chain_readback = None
            self._poll_chain()
            self.changed.emit()
            return True
        item = next((s for s in self.chainItems if s["index"] == index and s["action"] in ACTIONABLE), None)
        if item is None:
            return False
        remember_dispatch(self.workspace.settings, account, raw, index, "Einzelschritt bestätigt; Remote-Status noch prüfen.")
        self._chain_readback = None
        return self._run_chain_read("step", index, item["action"])

    @Slot(result=bool)
    def pauseChainAutomatic(self):
        if not self.chainAutomatic:
            return False
        account, _, raw = self._chain_context()
        self._stop_chain()
        value = load_execution(self.workspace.settings, account, raw)
        value["phase"] = "paused"
        save_execution(self.workspace.settings, account, value)
        self.changed.emit()
        return True

    def _poll_chain(self):
        if self._chain_auto is None:
            return False
        if not self.chainAutomatic or not self.chainAuthorized or self.chainPhase != "active":
            self._stop_chain()
            return False
        if monotonic() < self._chain_next or not self._chain_idle():
            return False
        self._chain_next = monotonic() + self._chain_backoff
        return self._run_chain_read("tick")

    @Slot(str, int, int, result=bool)
    def requestChainRepair(self, mode, index, revision):
        if (mode not in ("failure", "adopt") or revision != self._revision or not self.isPackageChain
                or not self._chain_idle() or not any(s["index"] == index for s in self.chainItems)):
            return False
        account, _, raw = self._chain_context()
        self._stop_chain()
        value = load_execution(self.workspace.settings, account, raw)
        value["phase"] = "paused"
        save_execution(self.workspace.settings, account, value)
        self._chain_failures = self._chain_proposal = None
        return self._run_chain_read(mode, index)

    @Property("QVariantList", notify=changed)
    def chainFailures(self):
        if not self.isPackageChain or not self._chain_failures or self._chain_failures[0] != self._chain_context():
            return []
        return [dict(index=i, kind=f[1], state=f[4], link=f[0]) for i, f in enumerate(self._chain_failures[1])]

    @Slot(int, int, result=bool)
    def openChainFailure(self, index, revision):
        if revision != self._revision or not self._chain_idle() or not any(f["index"] == index for f in self.chainFailures):
            return False
        link, kind, log, recipe, _ = self._chain_failures[1][index]
        account, actor, _ = self._chain_context()
        self._history.append(self._request)
        self._chain_failures = None
        self._submit(Request("build", link, "packaging_analysis", log_url=log, build_kind=kind,
                             analysis_build=link, analysis_recipe=recipe, lp_account=account, github_account=actor))
        return True

    @Property(str, notify=changed)
    def chainProposalText(self):
        if not self.isPackageChain or not self._chain_proposal or self._chain_proposal[0] != self._chain_context():
            return ""
        proposal = self._chain_proposal[1]
        _, old = _chain_steps(proposal.raw)
        _, new = _chain_steps(proposal.replacement)
        lines = [old[i]["name"] + "\n" + b + " · " + s + "\n→ " + nb + " · " + ns
                 for i, b, s, nb, ns in proposal.changes]
        lines += ["\n" + str(s["layer"] or "—") + " · " + s["name"] + " · " + str(s["unresolved"])
                  for s in sorted(new, key=lambda x: x["layer"] or 99)]
        return "\n\n".join(lines)

    @Slot(int, str, result=bool)
    def acceptChainRepair(self, revision, reviewed_text):
        if revision != self._revision or not reviewed_text or reviewed_text != self.chainProposalText or not self._chain_idle():
            return False
        account, _, _ = self._chain_context()
        proposal = self._chain_proposal[1]
        self._stop_chain()
        self._chain_proposal = self._chain_readback = None
        self.workspace.settings.setValue(self._chain_key(), proposal.replacement)
        value = load_execution(self.workspace.settings, account, proposal.replacement)
        value["phase"] = "paused"
        save_execution(self.workspace.settings, account, value)
        request = self._chain_request(proposal.replacement)
        self._submit(request, initial_page=package_chain_page(proposal.replacement, german=request.chain_german))
        return True

    @Slot(object, object, str)
    def _chain_received(self, job, data, error):
        if job is not self._command or job.cancelled.is_set() or job.workflow_context != self._chain_context():
            return
        account, _, raw = job.workflow_context
        mode = job.workflow_mode
        if mode == "repair_persist":
            self._setup_jobs_known = False
            self._command_message = error or (data.message if data is not None else "")
            if not error:
                self._history.append(self._request)
                self._submit(Request("account", account, "setup_jobs", lp_account=account,
                                     github_account=job.workflow_context[1]))
            self.changed.emit()
            return
        if mode == "repair_read":
            if error:
                self._repair_next = monotonic() + 480
            elif data is not None:
                self._observe_repair(job.request.repair_receipt, data)
                if self._request == job.request:
                    self._page = data
                    self._revision += 1
            self.changed.emit()
            return
        value = load_execution(self.workspace.settings, account, raw)
        if error:
            self._chain_readback = None
            value["message"] = error
            if mode == "tick":
                self._stop_chain()
                value["phase"] = "paused"
            save_execution(self.workspace.settings, account, value)
        elif mode == "check":
            self._chain_readback = (job.workflow_context, data)
            remember_readback(self.workspace.settings, account, raw, data)
        elif mode == "tick":
            remember_readback(self.workspace.settings, account, raw, data.readback)
            value = load_execution(self.workspace.settings, account, raw)
            value["message"] = data.message
            if not self.chainAutomatic or data.phase in ("paused", "complete"):
                value["phase"] = data.phase if self.chainAutomatic else "paused"
                self._stop_chain()
            else:
                self._chain_attempted = data.attempted
                self._chain_backoff = min(480, self._chain_backoff * 2) if data.phase == "waiting" else 60
                self._chain_next = monotonic() + self._chain_backoff
            self._chain_readback = None
            save_execution(self.workspace.settings, account, value)
        elif mode == "step":
            remember_dispatch(self.workspace.settings, account, raw, job.workflow_index, str(data))
        elif mode == "failure":
            self._chain_failures = (job.workflow_context, data)
        elif mode == "adopt":
            self._chain_proposal = (job.workflow_context, data)
        self._revision += 1
        self.changed.emit()

    @Slot()
    def cancelPreflight(self):
        if self._job and self._job.request.view == "package_preflight":
            self.cancelRead()

    @Property("QVariantMap", notify=changed)
    def preflightResult(self):
        if self._preflight_context != (self._request, self._revision):
            return {}
        if self._preflight is None:
            return {"error": self._preflight_error, "nodes": [], "skipped": 0}
        reports, graph, skipped = self._preflight
        layers = {node: layer + 1 for layer, nodes in enumerate(graph.layers) for node in nodes}
        order = [node for layer in graph.layers for node in layer]
        order += [node for node in range(len(reports)) if node not in layers]
        nodes = []
        for i in order:
            report = reports[i]
            target = report.target
            nodes.append({"index": i, "name": report.source or target.name, "github": target.github,
                          "recipe": target.recipe, "archive": target.archive, "series": target.series,
                          "revision": target.github_sha, "branch": target.branch,
                          "findings": preflight_findings(report, graph, i),
                          "builds": self._preflight_builds(target),
                          "layer": layers.get(i, 0), "cycle": i in graph.cycles,
                          "blocked": i in graph.blocked, "verified": report.control_verified,
                          "incoming": [{"from": reports[p].source or reports[p].target.name,
                                        "fromIndex": p, "term": term}
                                       for p, c, term in graph.edges if c == i],
                          "unresolved": [{"term": term, "reason": reason}
                                         for node, term, reason in graph.unresolved if node == i],
                          "checks": [{"state": state, "subject": subject, "detail": detail}
                                     for state, subject, detail in report.checks]})
        return {"error": self._preflight_error, "nodes": nodes, "skipped": skipped}

    @staticmethod
    def _preflight_builds(target):
        from launchpad_desktop.package_refresh import package_observed_builds
        return package_observed_builds(target)

    def _current_preflight_target(self, index, revision):
        if (self.busy or self.commandBusy or revision != self._revision
                or self._preflight_context != (self._request, self._revision)
                or self._preflight is None or not self._is_package_list()):
            return None
        reports, _, _ = self._preflight
        if not 0 <= index < len(reports):
            return None
        target = reports[index].target
        # The exact immutable target must still belong to a current source row.
        matches = [i for i in range(len(self._page.rows)) if target in self._preflight_candidates((i,))]
        return (matches[0], target) if len(matches) == 1 else None

    @Slot(int, int, str, str, result=bool)
    def openPreflightBuild(self, index, revision, kind, link):
        selected = self._current_preflight_target(index, revision)
        if not selected or not any(b["kind"] == kind and b["link"] == link
                                   for b in self._preflight_builds(selected[1])):
            return False
        return self.openPackageBuild(selected[0], revision, kind, link)

    @Slot(int, int, str, result=bool)
    def openPreflightTarget(self, index, revision, action):
        selected = self._current_preflight_target(index, revision)
        if not selected or action not in ("status", "recipe", "builds"):
            return False
        source_index, target = selected
        if action == "status":
            return self._open_package_targets(source_index, revision, target)
        self._history.append(self._request)
        self._submit(Request("recipe", target.recipe,
                             "recipe_details" if action == "recipe" else "recipe_builds",
                             lp_account=self._request.lp_account, github_account=self._request.github_account))
        return True

    @Slot(int, int, str, str, result=bool)
    def openPackageFailure(self, index, revision, kind, link):
        """Use the observed failed attempt log, without a second build lookup."""
        if ((self.busy and not self._batch_result_ready(index)) or self.commandBusy or revision != self._revision
                or not self._is_package_list() or not link or kind not in ("recipe", "binary")):
            return False
        row = self._command_row(index)
        review = self._package_reviews.get(self._package_key(row)) if row else None
        if not any(build["kind"] == kind and build["link"] == link for build in package_problem_builds(review)):
            return False
        matches = {(item.reviewed.recipe, failure.log_url)
                   for item in review.page.rows if isinstance(item, RefreshRow) and item.reviewed
                   and item.reviewed.recipe_check != "stale"
                   for failure in item.reviewed.failed_builds
                   if failure.kind == kind and failure.link == link and failure.state in FAILED_BUILD_STATES
                   and failure.state != "Cancelled build" and failure.log_url.startswith("https://")}
        if len(matches) != 1:
            return self.openPackageBuild(index, revision, kind, link)
        recipe, log_url = next(iter(matches))
        self._history.append(self._request)
        self._submit(Request("build", link, "build_log", log_url=log_url, analysis_build=link,
                             build_kind=kind, analysis_recipe=recipe,
                             lp_account=self._request.lp_account, github_account=self._request.github_account))
        return True

    @Slot(int, int, str, str, result=bool)
    def openPackageBuild(self, index, revision, kind, link):
        if ((self.busy and not self._batch_result_ready(index)) or self.commandBusy or revision != self._revision
                or not self._is_package_list() or not link or kind not in ("recipe", "binary")):
            return False
        row = self._command_row(index)
        review = self._package_reviews.get(self._package_key(row)) if row else None
        if not any(build["kind"] == kind and build["link"] == link
                   for source in package_source_states(review) for build in source["builds"]):
            return False
        from launchpad_desktop.package_refresh import package_observed_builds
        recipes = {item.reviewed.recipe for item in review.page.rows
                   if isinstance(item, RefreshRow) and item.reviewed
                   and any(b["kind"] == kind and b["link"] == link for b in package_observed_builds(item.reviewed))}
        recipe = next(iter(recipes)) if len(recipes) == 1 else ""
        self._history.append(self._request)
        self._submit(Request("build", link, "build_details", build_kind=kind, analysis_recipe=recipe,
                             lp_account=self._request.lp_account, github_account=self._request.github_account))
        return True

    @Slot(int, int, result=bool)
    def openPackageTargets(self, index, revision):
        return self._open_package_targets(index, revision)

    def _open_package_targets(self, index, revision, selected=None):
        if ((self.busy and not self._batch_result_ready(index)) or self.commandBusy or revision != self._revision
                or not self._is_package_list()):
            return False
        row = self._command_row(index)
        review = self._package_reviews.get(self._package_key(row)) if row else None
        if not review or not review.page.rows:
            return False
        if self.busy:
            self.cancelRead()
        self._history.append(self._request)
        if self._is_team_package_list():
            target = Request("recipe", row.recipe_link, "team_package_status",
                             lp_account=self._request.lp_account, package_owner=self._request.package_owner,
                             expected_archive=row.archive_link if self._request.project_recipe_refs else "")
        else:
            target = Request("github", row.github_name, "package_refresh",
                             lp_account=self._request.lp_account, github_account=self._request.github_account,
                             refresh_repository=review.page.repository_link)
        if selected is not None:
            scope = _target_scope(selected)
            if selected not in self._preflight_candidates((index,)):
                self._history.pop()
                return False
            if target.kind == "recipe":
                target = replace(target, value=selected.recipe, expected_archive=selected.archive,
                                 package_target_scope=scope)
            else:
                target = replace(target, value=selected.github, refresh_repository=selected.repository,
                                 refresh_recipe=selected.recipe, package_target_scope=scope)
        self._remember_batch_return()
        self._revision += 1
        self._view_epoch += 1
        self._request = target
        self._page = _scoped_package_page(review.page, target.package_target_scope)
        self._error = ""
        self.changed.emit()
        return True

    @Property(bool, notify=changed)
    def isPackageStatus(self):
        return bool(self._request and self._request.view in ("package_refresh", "team_package_status")
                    and isinstance(self._page, DetailPage) and self._page.rows
                    and all(isinstance(row, RefreshRow) and row.reviewed for row in self._page.rows))

    @Property(str, notify=changed)
    def providerArea(self):
        if self._request is None:
            return ""
        return "github" if self._request.kind in ("github", "github_owner") else "launchpad"

    @Property(str, notify=changed)
    def ppaWorkspaceName(self):
        request = self._request
        return request.value if request and request.kind == "ppa" and request.view == "dashboard" else ""

    @Slot(str, int, result=bool)
    def openPpaSection(self, section, revision):
        # The displayed dashboard already identifies one exact archive. Reuse
        # the same child routes as its observed archive-list row.
        if (not self.ppaWorkspaceName or revision != self._revision or
                self.busy or self.commandBusy or not isinstance(self._page, DetailPage)):
            return False
        request = self._request
        owner, archive = request.value.split("/", 1)
        target = child_requests(Request("account", owner, "archives"), DetailRow((archive,))).get(section)
        if target is None or section == "dashboard":
            return False
        if target.view == "ppa_repository_links":
            from launchpad_desktop.project_profiles import planned_ppa_targets
            target = replace(target, planned_ppa_targets=planned_ppa_targets(
                self.workspace.settings, request.lp_account, request.value))
        self._history.append(request)
        self._submit(replace(target, github_account=request.github_account, lp_account=request.lp_account))
        return True

    @Property(str, notify=changed)
    def projectWorkspaceName(self):
        request = self._request
        return request.value if request and request.kind == "project" and request.view == "repositories" else ""

    @Slot(str, int, result=bool)
    def openProjectSection(self, section, revision):
        name = self.projectWorkspaceName
        if (not name or revision != self._revision or self.busy or self.commandBusy
                or not isinstance(self._page, DetailPage) or section == "repositories"):
            return False
        request = self._request
        target = child_requests(request, DetailRow((name,), project_name=name)).get(section)
        if target is None:
            return False
        self._history.append(request)
        self._submit(replace(target, github_account=request.github_account, lp_account=request.lp_account))
        return True

    @Property(str, notify=changed)
    def repositoryTargetName(self):
        request = self._request
        return request.value if request and request.kind == "github" and request.view == "repository_workspace" else ""

    @Property(str, notify=changed)
    def repositoryPolicyName(self):
        request = self._request
        return request.value if request and request.kind == "github" and request.view in ("repository_workspace", "branches") else ""

    @Property(bool, notify=changed)
    def canOpenBranchSetup(self):
        request = self._request
        row = request.repository_entry if request else None
        return bool(self.isBranchList and request.lp_account and row and row.github_clone_url
                    and row.github_name == request.value)

    @Slot(int, int, result=str)
    def branchTargetName(self, index, revision):
        if (not self.isBranchList or revision != self._revision or self.busy or self.commandBusy
                or not isinstance(self._page, DetailPage) or not 0 <= index < len(self._page.rows)):
            return ""
        row = self._page.rows[index]
        return row.cells[0] if len(row.cells) >= 2 and re.fullmatch(r"[a-f0-9]{40}", row.cells[1]) else ""

    @Slot(int, result="QVariantList")
    def repositoryTargetProjects(self, revision):
        from launchpad_desktop.project_profiles import repository_policy_projects, load_package_expectations
        name = self.repositoryPolicyName
        if not name or revision != self._revision or not self._request.lp_account or self._request.lp_account != self.workspace.account:
            return []
        return [{"id": p.id, "name": p.name, "ppas": list(p.ppas),
                 "rules": [{"mode": v.mode, "recipe": v.recipe, "ppa": v.ppa, "series": v.series, "branch": v.branch}
                           for v in load_package_expectations(self.workspace.settings, self.workspace.account, p)
                           if v.repository.casefold() == name.casefold()]}
                for p in repository_policy_projects(self.workspace.settings, self.workspace.account, name)]

    @Slot(str, "QVariantList", int, result=str)
    def saveRepositoryTargets(self, project_id, values, revision):
        from launchpad_desktop.project_profiles import PackageExpectation, save_repository_expectations
        name = self.repositoryPolicyName
        if (not name or revision != self._revision or self.busy or self.commandBusy or
                not self._request.lp_account or self._request.lp_account != self.workspace.account):
            return "Projektkontext hat sich geändert."
        try:
            rules = tuple(PackageExpectation(name, *(v[k] for k in ("mode", "recipe", "ppa", "series", "branch"))) for v in values)
            save_repository_expectations(self.workspace.settings, self.workspace.account, project_id, name, rules)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            return str(exc) if isinstance(exc, ValueError) else "Ungültige Paketierungsziele."
        return ""

    @Property(bool, notify=changed)
    def isBranchList(self):
        return bool(self._request and self._request.kind == "github" and self._request.view == "branches")

    @Property(str, notify=changed)
    def providerListKind(self):
        if self._is_repository_list():
            return "repositories"
        request = self._request
        return request.view if request and request.kind == "account" and request.view in ("archives", "owned_projects") else ""

    @Property(str, notify=changed)
    def providerListOwner(self):
        return self._request.value if self.providerListKind else ""

    @Slot(str, str, str, result=bool)
    def browseProviderOwner(self, provider, owner, view):
        from launchpad_desktop.project_profiles import owner_workspace
        if self.commandBusy or not owner.strip():
            return False
        try:
            scope = owner_workspace(github=owner) if provider == "github" else owner_workspace(launchpad=owner)
        except ValueError:
            return False
        if provider == "github" and view == "repositories":
            actor = self.auth.githubAccount if self.auth else ""
            own = bool(actor and actor.casefold() == scope.github)
            organization = bool(actor and any(item["provider"] == "github" and
                                item["owner"].casefold() == scope.github for item in self.membershipChoices))
            request = Request("github_owner", actor if own else scope.github, view,
                              github_account=actor if own or organization else "", lp_account=self.workspace.account,
                              repository_scope="own" if own else "organization" if organization else "public")
        elif provider == "launchpad" and view in ("archives", "owned_projects") and self.workspace.account:
            request = Request("account", scope.launchpad, view, lp_account=self.workspace.account)
        else:
            return False
        if self._request and request != self._request:
            self._history.append(self._request)
        self._submit(request)
        return True

    @Property(bool, notify=changed)
    def isPackageList(self):
        return self._is_package_list()

    @Property(str, notify=changed)
    def setupView(self):
        view = self._request.view if self._request else ""
        return view if view in ("setup_options", "setup_review", "setup_jobs", "setup_adoption", "setup_committed", "setup_sync_compare", "setup_sync_draft", "setup_sync_committed", "setup_sync_recipes") else ""

    def _package_source_name(self, row):
        if not self._is_team_package_list():
            return row.github_name if self._is_repository_list() else ""
        review = self._package_reviews.get(row.recipe_link)
        if review is None:
            return ""
        # Only the observed base of this exact recipe, never a name heuristic.
        names = {item.reviewed.github for item in review.page.rows
                 if isinstance(item, RefreshRow) and item.reviewed
                 and item.reviewed.recipe == row.recipe_link and item.reviewed.github}
        return next(iter(names)) if len(names) == 1 else ""

    def _package_task_categories(self, row):
        state = self._package_state(row)
        if not state:
            return []
        key = self._package_key(row)
        review = self._package_reviews.get(key)
        cached = self._cached_package(row)
        # Read activity is not a new package observation. Keep filters and
        # counts stable until the worker actually delivers a result.
        if state in ("checking", "queued"):
            state = self._package_last_state(row) or "unchecked"
        stale = bool(key in self._package_errors or
                     (review is None and cached and cached[2]))
        rejected = (package_review_has_upload_rejection(review) or
                    key in self._page.package_upload_rejections)
        return list(package_task_categories(
            package_list_category(state, self._package_can_setup(row)), stale, rejected))

    @Property("QVariantList", notify=changed)
    def rows(self):
        if not isinstance(self._page, DetailPage) or self._request is None:
            return []
        return [{"heading": row.cells[0] if row.cells else "",
                 "branchDate": row.cells[3] if self.isBranchList and len(row.cells) >= 4 else "",
                 "buildKind": row.build_kind,
                 "headingIsLabel": bool(self._page.headers and (
                     self._page.headers[0] in ("Stufe", "Group") or
                     (self._page.headers[0] == "Field" and self._request.view not in ("copy_review", "remove_source")
                      and not getattr(row, "dependency", None)))),
                 "fields": [{"label": label, "value": cell}
                            for label, cell in zip(self._page.headers[1:], row.cells[1:])],
                 "steps": list(row.action_steps),
                 "canExportArtifact": self._request.view == "artifacts" and row.action_id > 0
                     and len(row.cells) == 6 and row.cells[2] != "expired",
                 "debianLocalChanged": bool(self._request.view == "debian_editor"
                    and isinstance(row, DebianEditorRow) and row.path in dict(self._request.editor_edits)),
                 "analysisCandidateDiff": bool(self._request.view == "packaging_analysis"
                    and len(row.cells) == 3 and row.cells[0] == "Candidate diff (not applied)"),
                 "analysisEvidenceLink": bool(self._request.view in ("packaging_analysis", "repair_followup")
                    and len(row.cells) == 3 and row.cells[2].startswith(("https://github.com/", "https://launchpad.net/"))),
                 "setupJob": setup_job_data(row) if self._request.view == "setup_jobs" else {},
                 "packageStatusCard": package_status_card(row) if self.isPackageStatus else {},
                 "packageSourceName": self._package_source_name(row),
                 "packageState": self._package_state(row),
                 "packageLastState": self._package_last_state(row),
                 "packageDiagnostic": self._package_diagnostic(row),
                 "packageEvidence": self._package_evidence(row),
                 "packageSourceStates": package_source_states(self._package_reviews.get(self._package_key(row))),
                 "packageSingleProblem": package_single_problem(self._package_reviews.get(self._package_key(row))),
                 "packageError": self._package_errors.get(self._package_key(row), ""),
                 "packageCommandResult": self._package_command_results.get(self._package_key(row), ""),
                 "packageKey": self._package_key(row),
                 "packageCategory": package_list_category(self._package_state(row), self._package_can_setup(row)),
                 "packageTaskCategories": self._package_task_categories(row),
                 "packageUploadRejected": bool(self._is_package_list() and (
                     package_review_has_upload_rejection(self._package_reviews.get(self._package_key(row)))
                     or self._package_key(row) in self._page.package_upload_rejections)),
                 "packageTargets": package_target_summary(self._package_reviews.get(self._package_key(row))),
                 "packageDailyPpa": row.cells[1] if self._is_team_package_list() and len(row.cells) > 1 else "",
                 "packageCached": bool(self._cached_package(row) and self._package_key(row) not in self._package_reviews),
                 "packageCheckedAt": self._package_checked_at(row),
                 "packageNeedsCheck": self._package_needs_check(row),
                 "packageCanUpdate": self._package_can_update(row),
                 "packageUpdating": bool(isinstance(self._command, CommandJob)
                     and self._command.command == "package_refresh"
                     and self._command.request == self._request
                     and self._package_key(self._command.row) == self._package_key(row)
                     and self._package_key(row)),
                 "packageHasTargets": self._package_has_targets(row),
                 "packageCanSetup": self._package_can_setup(row),
                 "packageCanAutoSetup": bool(self._is_repository_list() and row.github_name and row.github_clone_url and self._request.lp_account),
                 "packageCanCompare": bool(self._is_package_list() and self._package_key(row) and self._request.lp_account and self._request.repository_scope not in ("organization", "team_public")),
                 "teamPackage": self._is_team_package_list(),
                 "packageReadyDuringBatch": self._batch_result_ready(index),
                 "actions": [a for a in self._row_actions(row) if not (a in ("package_refresh", "team_package_status") and self._is_package_list())],
                 "writeActions": command_options(self._request, row, *self._actors()),
                 "index": index, "revision": self._revision}
                for index, row in enumerate(self._page.rows)]

    @Property(bool, notify=changed)
    def multiDashboard(self):
        return bool(self._request and self._request.kind == "account" and
                    self._request.view in ("multi_dashboard", "current_activity"))

    @Property(bool, notify=changed)
    def currentActivity(self):
        return bool(self._request and self._request.view == "current_activity")

    @Property(str, notify=changed)
    def dashboardScope(self):
        metrics = self._page.dashboard_metrics if isinstance(self._page, DetailPage) else None
        return metrics.ppa if metrics is not None else ""

    @Slot(result=bool)
    def openProjectBuildActivity(self):
        if not self.workspace.account or self.commandBusy:
            return False
        selected = tuple(dict.fromkeys(r["value"] for r in self.workspace.resources if r["kind"] == "ppa"))
        if not selected:
            return False
        self._history.clear()
        self._submit(Request("account", self.workspace.account, "current_activity",
                             lp_account=self.workspace.account, archives=selected, repository_scope=""))
        return True

    @Slot(int, result=bool)
    def openLoadedBuildActivity(self, revision):
        available = self.archiveChoices
        if self.busy or self.commandBusy or revision != self._revision or not available:
            return False
        r = self._request
        selected = tuple(r.value + "/" + name for name in available)
        self._history.append(r)
        self._submit(Request("account", r.value, "current_activity", lp_account=r.lp_account,
                             archives=selected, repository_scope=""))
        return True

    @Property("QStringList", notify=changed)
    def archiveChoices(self):
        r = self._request
        if not (r and r.kind == "account" and r.view == "archives" and isinstance(self._page, DetailPage)):
            return []
        return list(dict.fromkeys(row.cells[0] for row in self._page.rows if row.cells and row.cells[0]))

    @Slot("QStringList", int, result=bool)
    def openMultiDashboard(self, names, revision):
        available = self.archiveChoices
        selected = tuple(dict.fromkeys(names))
        if (self.busy or self.commandBusy or revision != self._revision
                or not selected or any(name not in available for name in selected)):
            return False
        r = self._request
        self._history.append(r)
        self._submit(Request("account", r.value, "multi_dashboard", lp_account=r.lp_account,
                             archives=selected))
        return True

    @Property("QStringList", notify=changed)
    def filterStates(self):
        r = self._request
        return filter_states(r.view) if r and (r.kind == "ppa" or self.multiDashboard) else []

    @Property(str, notify=changed)
    def filterName(self):
        return self._request.package_name if self._request else ""

    @Property(str, notify=changed)
    def filterState(self):
        r = self._request
        if not r:
            return ""
        if r.filter_state is not None:
            return r.filter_state
        return "Published" if r.view == "binaries" else ""

    @Property(bool, notify=changed)
    def binaryFilter(self):
        return bool(self._request and self._request.kind == "ppa" and self._request.view == "binaries")

    @Slot(str, str, result=bool)
    def applyFilter(self, name, state):
        if not self._request or self.busy or self.commandBusy:
            return False
        try:
            request = filtered_request(self._request, name, state)
        except ValueError:
            return False
        self._submit(request)
        return True

    @Property(bool, notify=changed)
    def hasNext(self):
        return (isinstance(self._page, DetailPage) and self._page.has_next
                and not (self._request and self._request.home_inventory))

    @Property(bool, notify=changed)
    def homeTaskInventory(self):
        return bool(self._request and self._request.home_inventory)

    @Property(bool, notify=changed)
    def homeTaskInventoryPartial(self):
        return bool(self.homeTaskInventory and isinstance(self._page, DetailPage) and self._page.has_next)

    @Property(int, notify=changed)
    def offset(self):
        return self._request.offset if self._request else 0

    @Property(bool, notify=changed)
    def isBuildDetails(self):
        return bool(self._request and self._request.kind == "build" and self._request.view == "build_details")

    @Property("QVariantMap", notify=changed)
    def buildDetails(self):
        if not self.isBuildDetails or not isinstance(self._page, DetailPage):
            return {}
        fields = {row.cells[0].lower(): row.cells[1] for row in self._page.rows
                  if len(row.cells) == 2 and row.cells[0] in
                  ("Archive", "Series", "Architecture", "State", "Duration")}
        archive = fields.get("archive", "")
        # Present only the observed archive identifier, not the recipe name.
        fields["archiveName"] = archive.rstrip("/").rsplit("/", 1)[-1] if archive else ""
        return fields

    @Property(int, notify=changed)
    def buildLogIndex(self):
        if not self.isBuildDetails or not isinstance(self._page, DetailPage):
            return -1
        return next((index for index, row in enumerate(self._page.rows)
                     if "log" in child_requests(self._request, row)), -1)

    @Property(bool, notify=changed)
    def isLog(self):
        return bool(self._request and self._request.view in ("job_log", "build_log"))

    @Property(str, notify=changed)
    def logText(self):
        return self._page.text if isinstance(self._page, LogPreview) else ""

    @Property(int, notify=changed)
    def logMissingInstallCount(self):
        if not (self._request and self._request.view == "build_log" and isinstance(self._page, LogPreview)):
            return 0
        return len(self._page.missing_install_files)

    @Property(str, notify=changed)
    def logMissingInstallFiles(self):
        if not self.logMissingInstallCount:
            return ""
        missing = self._page.missing_install_files
        return "\n".join(missing[:12]) + ("\n…" if len(missing) > 12 else "")

    @Property(int, notify=changed)
    def logFindingCount(self):
        if not (self._request and self._request.view == "build_log" and isinstance(self._page, LogPreview)):
            return 0
        return len(self._page.findings)

    @Slot(bool, result=str)
    def logFindingsText(self, german):
        if not self.logFindingCount:
            return ""
        return format_build_log_findings(self._page.findings, german)

    @Slot(bool, result=str)
    def logUploadCollisionSummary(self, german):
        if not self.logFindingCount:
            return ""
        return upload_collision_summary(self._page.findings, german)

    @Slot(bool, result=str)
    def logProblemSummary(self, german):
        if not (self._request and self._request.view == "build_log" and isinstance(self._page, LogPreview)):
            return ""
        return build_log_problem_summary(self._page, german)

    @Property(bool, notify=changed)
    def logHasRepairHints(self):
        return bool(self.logMissingInstallCount or self.logFindingCount)

    @Slot(bool, result=str)
    def logRepairHintsText(self, german):
        if not self.logHasRepairHints:
            return ""
        return format_build_log_repair_hints(self._page, german)

    @Property(str, notify=changed)
    def logEvidenceNeedle(self):
        if not self.logHasRepairHints:
            return ""
        return build_log_search_needle(self._page)

    @Property(bool, notify=changed)
    def logCanAnalyze(self):
        r = self._request
        return bool(self.logHasRepairHints and r and r.analysis_build and r.build_kind in ("binary", "recipe"))

    @Property(bool, notify=changed)
    def logCanOpenRecipe(self):
        r = self._request
        return bool(r and r.view == "build_log" and r.build_kind == "recipe"
                    and r.analysis_recipe and isinstance(self._page, LogPreview)
                    and upload_collision_summary(self._page.findings, False))

    @Slot(int, result=bool)
    def openLogRecipe(self, revision):
        if self.busy or self.commandBusy or revision != self._revision or not self.logCanOpenRecipe:
            return False
        r = self._request
        self._history.append(r)
        self._submit(Request("recipe", r.analysis_recipe, "recipe_details",
                             lp_account=r.lp_account, github_account=r.github_account))
        return True

    @Slot(int, result=bool)
    def openLogAnalysis(self, revision):
        if self.busy or self.commandBusy or revision != self._revision or not self.logCanAnalyze:
            return False
        r = self._request
        self._history.append(r)
        self._submit(Request("build", r.analysis_build, "packaging_analysis",
                             log_url=r.log_url, build_kind=r.build_kind, analysis_build=r.analysis_build,
                             analysis_recipe=r.analysis_recipe, analysis_preview=self._page,
                             lp_account=r.lp_account, github_account=r.github_account))
        return True

    @Slot(int, int, result=bool)
    def copyAnalysisDiff(self, index, revision):
        if (self.busy or revision != self._revision or not self._request
                or self._request.view != "packaging_analysis" or not isinstance(self._page, DetailPage)
                or not 0 <= index < len(self._page.rows)):
            return False
        cells = self._page.rows[index].cells
        if len(cells) != 3 or cells[0] != "Candidate diff (not applied)":
            return False
        QGuiApplication.clipboard().setText(cells[1])
        return True

    @Slot(int, int, result=bool)
    def openAnalysisEvidence(self, index, revision):
        if (self.busy or revision != self._revision or not self._request
                or self._request.view not in ("packaging_analysis", "repair_followup") or not isinstance(self._page, DetailPage)
                or not 0 <= index < len(self._page.rows)):
            return False
        cells = self._page.rows[index].cells
        if len(cells) != 3 or not cells[2].startswith(("https://github.com/", "https://launchpad.net/")):
            return False
        return QDesktopServices.openUrl(QUrl(cells[2]))

    @Property(bool, notify=changed)
    def logTruncated(self):
        return isinstance(self._page, LogPreview) and self._page.truncated

    @Property(str, notify=changed)
    def publicLogUrl(self):
        r = self._request
        return r.log_url if r and r.view == "build_log" else ""

    @Slot(int, bool, result=bool)
    def copyLog(self, revision, link):
        if self.busy or revision != self._revision or not self.isLog:
            return False
        value = self.publicLogUrl if link else self.logText
        if not value:
            return False
        QGuiApplication.clipboard().setText(value)
        return True

    @Property(bool, notify=changed)
    def exportBusy(self):
        return self._export is not None

    @Property(str, notify=changed)
    def exportStatus(self):
        return self._export_status

    @Property(str, notify=changed)
    def exportDetail(self):
        return self._export_detail

    @Slot(int, QUrl, result=bool)
    def exportLog(self, revision, destination):
        if (self.busy or self.exportBusy or revision != self._revision
                or not self.isLog or not isinstance(self._page, LogPreview)
                or destination.scheme() not in ("file", "content")):
            return False
        self._export_status, self._export_detail = "running", ""
        self._export = ExportJob(self._request, QUrl(destination), revision, self)
        self._export.completed.connect(self._export_received)
        self._export.finished.connect(self._export_finished)
        self._export.start()
        self.changed.emit()
        return True

    @Property(bool, notify=changed)
    def isArtifactList(self):
        return bool(self._request and self._request.kind == "github" and self._request.view == "artifacts")

    @Slot(int, int, QUrl, result=bool)
    def exportArtifact(self, index, revision, destination):
        if (self.busy or self.exportBusy or revision != self._revision
                or not self.isArtifactList or not isinstance(self._page, DetailPage)
                or not 0 <= index < len(self._page.rows)
                or destination.scheme() not in ("file", "content")):
            return False
        row = self._page.rows[index]
        if not row.action_id or len(row.cells) != 6 or row.cells[2] == "expired":
            return False
        if self._request.github_account and self._request.github_account != self._actors()[1]:
            return False
        artifact = (row.action_id, row.cells[0], int(row.cells[1]), row.cells[5])
        self._export_status, self._export_detail = "running", ""
        self._export = ExportJob(self._request, QUrl(destination), revision, self, artifact)
        self._export.completed.connect(self._export_received)
        self._export.finished.connect(self._export_finished)
        self._export.start()
        self.changed.emit()
        return True

    @Slot(object, str, str)
    def _export_received(self, job, status, detail):
        if job is self._export and job.revision == self._revision:
            self._export_status, self._export_detail = status, detail
            self.changed.emit()

    @Slot()
    def _export_finished(self):
        job, self._export = self._export, None
        job.deleteLater()
        self.changed.emit()

    def _reset_export(self):
        if self._export:
            self._export.cancelled.set()
        self._export_status = self._export_detail = ""

    @Slot(int, str, int, result=str)
    def commandTarget(self, index, action, revision):
        if ((self.busy and not (action == "package_refresh" and self._batch_result_ready(index))) or self.commandBusy or revision != self._revision or
                not isinstance(self._page, DetailPage) or not self._request):
            return ""
        row = self._command_row(index, action)
        if row is None or action not in command_options(self._request, row, *self._actors()):
            return ""
        if isinstance(row, RepairExistingSourceRow):
            p = row.reviewed
            text = row.cells[1] + "\n\n" + p.recipe + "\n" + p.archive + " · " + p.series
            if p.recipe_update:
                text += "\n" + p.recipe_update.previous_branch + " → " + p.branch + "\n" + "\n".join(p.recipe_update.series)
                text += "\n\n" + p.recipe_update.previous_text + "\n→\n" + p.recipe_text
            return text + "\n\nImport/build continue after restart with the same accounts; pause in setup jobs. / Import und Build nach Neustart mit denselben Konten fortsetzen; in Paketierungsaufträgen anhalten."
        if isinstance(row, DebianEditorRow):
            return row.snapshot.target.github + " · " + (row.path or row.snapshot.target.branch)
        if isinstance(row, (PackagingRepairRow, RepairFollowupRow)):
            return row.cells[1]
        if isinstance(row, RefreshRow):
            t = row.reviewed
            # Keep full exact PPA identity (including owner), but not API URL boilerplate.
            archive = t.archive.removeprefix("https://api.launchpad.net/devel/").replace("/ubuntu/+archive/", "/")
            series = t.series.rstrip("/").rsplit("/", 1)[-1]
            return t.name + "\nPPA: " + archive + "\nUbuntu: " + series + "\nGitHub: " + t.github + " · " + t.branch
        if isinstance(row, AdminRow):
            return row.target
        if isinstance(row, DeleteRow):
            return row.reviewed.name
        if isinstance(row, IssueCatalogRow):
            return self._request.value + (" · " + row.reviewed[0] if row.reviewed else "")
        if isinstance(row, PullCreateRow):
            return self._request.value + (" → " + row.destination if row.destination else "")
        if isinstance(row, PullActionRow):
            return self._request.value + " · #" + row.identity + ("\n" + row.filename if row.filename else "")
        if isinstance(row, (CreateRow, IssueCreateRow, LaunchpadBugCreateRow)):
            return self._request.value
        if action.startswith("lp_bug_"):
            return "#" + row.cells[1] + " · " + row.cells[0] + "\n" + row.cells[2]
        if action.startswith("issue_metadata_"):
            return self._request.value + " · #" + str(self._request.ids[0]) + "\n" + row.cells[0]
        if action in ("issue_edit", "issue_comment", "issue_close", "issue_reopen"):
            return self._request.value + " · #" + str(row.action_id) + "\n" + row.cells[0] + "\n" + row.cells[2]
        if row.github_name:
            return row.github_name
        if isinstance(row, BuildRow):
            return row.reviewed.title + "\n" + row.reviewed.link + "\n" + row.reviewed.state
        if action == "rerun_job":
            _, run, attempt = self._request.ids
            return (f"{self._request.value}\nRun {run} · Attempt {attempt} · Job {row.action_id}\n"
                    + row.cells[0] + "\nDependent jobs may also rerun. / Abhängige Jobs können ebenfalls erneut starten.")
        return self._request.value + "\n" + row.cells[0] + " · ID " + str(row.action_id) + (
            " · attempt " + str(row.action_attempt) if row.action_attempt else "")

    @Slot(int, int, result=str)
    def debianLocalDiff(self, index, revision):
        if self.busy or self.commandBusy or revision != self._revision or not self._request:
            return ""
        row = self._command_row(index)
        if (not isinstance(row, DebianEditorRow) or not row.path
                or "debian_edit_file" not in command_options(self._request, row, *self._actors())):
            return ""
        original = {f.path: f.before for f in row.snapshot.files}
        if row.path not in dict(self._request.editor_edits):
            return ""
        preview = editor_local_diff(row.path, original.get(row.path),
                                    dict(self._request.editor_edits)[row.path])
        return preview if preview is not None else ("Local preview too large; review changes for full diff. / "
                                                      "Lokale Vorschau zu groß; Änderungen für vollständigen Diff prüfen.")

    @Slot(int, str, int, result="QVariantList")
    def commandFields(self, index, action, revision):
        if not self.commandTarget(index, action, revision):
            return []
        row = self._command_row(index, action)
        if action in DEBIAN_LOCAL_COMMANDS and action != "debian_review":
            from admin_forms import field
            contents = editor_contents(row.snapshot, self._request.editor_edits)
            text = contents[row.path]
            if action == "debian_edit_file":
                new = not any(f.path == row.path for f in row.snapshot.files)
                return [field("text", "File: " + row.path, "Datei: " + row.path, "multiline", text),
                        field("discard", "Discard new patch" if new else "Restore original file",
                              "Neuen Patch verwerfen" if new else "Originaldatei wiederherstellen", "bool", False)]
            if action == "debian_quilt_change":
                entries = series_rows(text)
                options = tuple((str(index), f"{position + 1}. {name} · " +
                                 ("Enabled / Aktiv" if enabled else "Disabled / Deaktiviert"))
                                for position, (index, name, enabled) in enumerate(entries))
                return [field("entry", "Patch", "Patch", "select", options[0][0], options),
                        field("operation", "Operation", "Aktion", "select", "toggle",
                              (("toggle", "Toggle enabled / Aktivierung wechseln"),
                               ("up", "Move up / Nach oben"), ("down", "Move down / Nach unten")))]
            if action == "debian_quilt_add":
                options = tuple((name, name) for name in editor_available_patches(contents, row.path))
                return [field("name", "Existing patch", "Vorhandener Patch", "select", options[0][0], options)]
            return [field("name", "New patch filename (.patch or .diff)", "Neuer Patch-Dateiname (.patch oder .diff)"),
                    field("text", "Unified diff", "Unified Diff", "multiline")]
        if action.startswith("lp_bug_"):
            from admin_forms import field
            from launchpad_desktop.launchpad import LAUNCHPAD_BUG_STATES, LAUNCHPAD_BUG_IMPORTANCES
            if action == "lp_bug_create":
                return [field("title", "Title", "Titel"),
                        field("body", "Description", "Beschreibung", "multiline"),
                        field("tags", "Tags (space separated)", "Tags (Leerzeichen)"),
                        field("information_type", "Visibility", "Sichtbarkeit", "select", "Public",
                              (("Public", "Public / Öffentlich"), ("Private", "Private / Privat")))]
            if action == "lp_bug_milestone":
                return [field("name", "Exact project milestone (blank: remove)", "Exakter Projekt-Meilenstein (leer: entfernen)", value=row.cells[6])]
            if action == "lp_bug_comment":
                return [field("body", "Comment", "Kommentar", "multiline")]
            if action == "lp_bug_edit":
                return [field("title", "Title", "Titel", value=row.cells[0]),
                        field("body", "Description", "Beschreibung", "multiline", row.action_steps[0]),
                        field("tags", "Tags (space separated)", "Tags (Leerzeichen)", value=" ".join(row.tags))]
            if action == "lp_bug_task":
                return [field("status", "Status", "Status", "select", row.cells[3], [(v, v) for v in LAUNCHPAD_BUG_STATES]),
                        field("importance", "Importance", "Wichtigkeit", "select", row.cells[4], [(v, v) for v in LAUNCHPAD_BUG_IMPORTANCES]),
                        field("assignee", "Launchpad username (blank: unassigned)", "Launchpad-Benutzername (leer: keine Zuweisung)", value=row.cells[5].removeprefix("~"))]
        if action in ("catalog_create", "catalog_edit"):
            from admin_forms import field
            previous = row.reviewed or ("", "", "", "", "", "")
            label = self._request.view == "repo_labels"
            fields = [field("name", "Name" if label else "Title", "Name" if label else "Titel", value=previous[0]),
                      field("description", "Description", "Beschreibung", "multiline", previous[1])]
            if label:
                return fields + [field("color", "Color (HEX)", "Farbe (HEX)", value=previous[2] or "ededed")]
            return fields + [field("state", "State", "Status", "select", previous[2] or "open",
                                  (("open", "open"), ("closed", "closed"))),
                             field("due", "Due date (YYYY-MM-DD or keep current value)",
                                   "Fällig am (JJJJ-MM-TT oder bestehenden Wert belassen)", value=previous[3])]
        if action in ("pull_create", "pull_create_upstream"):
            from admin_forms import field
            fields = [field("source", "Source repository", "Quellrepository", value=self._request.value)] if action == "pull_create" else []
            return fields + [field("head", "Source branch", "Quellbranch"),
                             field("base", "Target branch", "Zielbranch", value=row.base_branch),
                             field("title", "Title", "Titel"),
                             field("body", "Description", "Beschreibung", "multiline"),
                             field("draft", "Draft", "Entwurf", "bool", False)]
        if action in (*PULL_DETAIL_COMMANDS, "pull_inline_comment"):
            from admin_forms import field
            if action == "pull_merge":
                return [field("method", "Merge method", "Merge-Methode", "select", "merge",
                              (("merge", "Merge commit"), ("squash", "Squash"), ("rebase", "Rebase")))]
            fields = []
            if action == "pull_review":
                fields.append(field("event", "Review", "Review", "select", "COMMENT",
                                    (("COMMENT", "Comment"), ("APPROVE", "Approve"), ("REQUEST_CHANGES", "Request changes"))))
            if action == "pull_inline_comment":
                from launchpad_desktop.git_discovery import pull_diff_lines
                anchors = pull_diff_lines(row.action_steps[0])
                fields.append(field("anchor", "Diff line", "Diff-Zeile", "select", "0",
                                    tuple((str(i), f"{side} {line}: {text}") for i, (side, line, text) in enumerate(anchors))))
            return fields + [field("body", "Comment", "Kommentar", "multiline")]
        if action in ("issue_create", "issue_edit", "issue_comment"):
            from admin_forms import field
            if action == "issue_comment":
                return [field("body", "Comment", "Kommentar", "multiline")]
            editing = action == "issue_edit"
            return [field("title", "Title", "Titel", value=row.cells[0] if editing else ""),
                    field("body", "Description", "Beschreibung", "multiline",
                          row.action_steps[0] if editing else "")]
        return form_fields(row, action)

    @Slot(int, int, str, str, str, str, result=str)
    def recipeTemplate(self, index, revision, branch, version, packaging_source, packaging_ref):
        if not self.commandTarget(index, "assistant_recipe", revision):
            return ""
        try:
            return assistant_template(self._command_row(index), branch, version, packaging_source, packaging_ref)
        except ValueError:
            return ""

    @Slot(int, str, int, str, str, result=bool)
    def runCommand(self, index, action, revision, ref, inputs):
        if not self.commandTarget(index, action, revision):
            return False
        if action == "dispatch":
            try:
                payload = json.loads(inputs) if inputs.strip() else {}
                if not ref.strip() or not isinstance(payload, dict) or any(
                        type(v) not in (str, bool, int, float) for v in payload.values()):
                    raise ValueError()
            except (ValueError, TypeError):
                self._command_message = "Invalid ref or JSON inputs / Ungültiger Ref oder JSON-Eingaben"
                self.changed.emit()
                return False
        row = self._command_row(index, action)
        if action in DEBIAN_LOCAL_COMMANDS:
            request = self._request
            if (request.lp_account != self.workspace.account or request.github_account != self._actors()[1]):
                return False
            if action == "debian_review":
                self._history.append(request)
                self._submit(replace(request, view="debian_editor_review"))
                return True
            try:
                payload = json.loads(inputs)
                specs = self.commandFields(index, action, revision)
                if not isinstance(payload, dict) or set(payload) != {f["key"] for f in specs}:
                    raise ValueError()
                for spec in specs:
                    value = payload[spec["key"]]
                    if spec["kind"] == "bool":
                        if type(value) is not bool:
                            raise ValueError()
                    elif not isinstance(value, str) or (spec["kind"] == "select"
                            and value not in {c["value"] for c in spec["choices"]}):
                        raise ValueError()
                original = {f.path: f.before for f in row.snapshot.files}
                contents = editor_contents(row.snapshot, request.editor_edits)
                edits = dict(request.editor_edits)

                def store(path, text):
                    if not text or "\x00" in text or "\r" in text or len(text.encode("utf-8")) > 65536:
                        raise ValueError()
                    if original.get(path) == text:
                        edits.pop(path, None)
                    else:
                        edits[path] = text

                if action == "debian_edit_file":
                    if payload["discard"]:
                        if row.path not in original:
                            # Only discard a locally created file and its local
                            # series references, never delete an existing Git file.
                            name = row.path[len(QUILT_PREFIX):]
                            for path, text in contents.items():
                                if not editor_series_path(path):
                                    continue
                                remove = {i for i, patch, _ in series_rows(text) if patch == name}
                                if remove:
                                    updated = "".join(line for i, line in enumerate(text.splitlines(keepends=True))
                                                      if i not in remove)
                                    if updated == original.get(path):
                                        edits.pop(path, None)
                                    else:
                                        store(path, updated or "\n")
                        edits.pop(row.path, None)
                    else:
                        store(row.path, payload["text"])
                elif action == "debian_quilt_change":
                    text, _ = change_series(contents[row.path], int(payload["entry"]), payload["operation"])
                    store(row.path, text)
                elif action == "debian_quilt_add":
                    store(row.path, append_patch(contents[row.path], payload["name"]))
                elif action == "debian_quilt_new":
                    name, text = payload["name"].strip(), payload["text"]
                    path = QUILT_PREFIX + name
                    known = {p.casefold() for p in (*contents, *row.snapshot.omitted)}
                    if (not valid_patch_name(name) or not name.endswith((".patch", ".diff"))
                            or path.casefold() in known or not text.strip()):
                        raise ValueError()
                    store(path, text if text.endswith("\n") else text + "\n")
                    store(row.path, append_patch(contents[row.path], name))
            except (ValueError, TypeError, KeyError):
                self._command_message = "Unsupported Debian file edit / Nicht unterstützte Dateiänderung"
                self.changed.emit()
                return False
            target = replace(request, editor_edits=tuple(edits.items()))
            self._submit(target, initial_page=debian_editor_page(row.snapshot, target.editor_edits))
            return True
        if action == "assistant_setup_review":
            if self._request.lp_account != self.workspace.account:
                return False
            try:
                plan, payload = automatic_setup_inputs(row, inputs)
            except (ValueError, TypeError):
                self._command_message = "Bitte Branch, Ziel-PPA und Ubuntu-Serien auswählen."
                self.changed.emit()
                return False
            self._history.append(self._request)
            self._submit(Request("assistant", self.workspace.account, "setup_review",
                                 lp_account=self.workspace.account, plan=plan,
                                 package_setup=True, setup_inputs=payload, github_account=self._actors()[1],
                                 template_sources=self.workspace.settings.value("packaging/template_sources", DEFAULT_SOURCES, type=str),
                                 github_template_sources=self.workspace.settings.value("packaging/github_template_sources", DEFAULT_GITHUB_SOURCES, type=str)))
            return True
        if action == "assistant_edit_sync":
            if self._request.lp_account != self.workspace.account:
                return False
            try:
                context = edit_sync_context(row, inputs)
            except (ValueError, TypeError):
                self._command_message = "Nicht unterstützte Dateiänderung."
                self.changed.emit()
                return False
            self._submit(replace(self._request, sync_review=context), initial_page=sync_comparison_page(*context))
            return True
        if action in ("assistant_compare_adoption", "assistant_prepare_sync"):
            try:
                f = validated_fields(row, action, inputs)
                if self._request.lp_account != self.workspace.account:
                    raise ValueError()
                if action == "assistant_compare_adoption":
                    if not all(f[key].strip() for key in ("repository", "branch", "source_branch", "archive")) or not f["series"]:
                        raise ValueError()
                    payload = (f["repository"].strip(), f["branch"].strip(), f["old"].strip(), f["new"].strip(), f["source_branch"].strip(), f["archive"], tuple(f["series"]))
                    view = "setup_sync_compare"
                else:
                    payload = prepare_sync_inputs(row, inputs)
                    view = "setup_sync_draft"
            except (ValueError, TypeError):
                self._command_message = "Bitte Branch, Ziel-PPA, Serie bzw. Changelog-Autor auswählen."
                self.changed.emit()
                return False
            origin = self._request
            if action == "assistant_prepare_sync":
                origin = replace(origin, sync_review=row.reviewed)
            self._history.append(origin)
            self._submit(replace(self._request, view=view, adoption_input=payload, sync_review=(), github_account=self._actors()[1]))
            return True
        if action == "assistant_edit_adoption":
            if self._request.lp_account != self.workspace.account:
                return False
            try:
                draft, notes, path, text = adoption_edit_inputs(row, inputs)
                if draft.setup.account != self._request.lp_account:
                    raise ValueError()
            except (ValueError, TypeError):
                self._command_message = "Nicht unterstützte Quilt-Dateiänderung."
                self.changed.emit()
                return False
            self._history.append(replace(self._request, adoption_revision=(draft, notes)))
            self._submit(replace(self._request, adoption_revision=(draft, notes, path, text)))
            return True
        if action == "assistant_adopt_template":
            try:
                fields = validated_fields(row, action, inputs)
                result, candidate = row.reviewed
                if self._request.lp_account != self.workspace.account or not fields["author"].strip():
                    raise ValueError()
            except (ValueError, TypeError):
                self._command_message = "Changelog-Autor erforderlich."
                self.changed.emit()
                return False
            self._history.append(self._request)
            self._submit(replace(self._request, view="setup_adoption",
                                 adoption_input=(result, candidate, fields["author"].strip(), fields["version"].strip()), adoption_revision=(),
                                 github_account=self._actors()[1]))
            return True
        if action == "inspect_project":
            try:
                plan = assistant_plan(row, inputs)
            except (ValueError, TypeError):
                self._command_message = "Invalid project plan / Ungültiger Projektplan"
                self.changed.emit()
                return False
            package_setup = self._request.package_setup
            if not package_setup:
                self._history.append(self._request)
            self._submit(Request("assistant", self.workspace.account, "inspect",
                                 lp_account=self.workspace.account, plan=plan, package_setup=package_setup))
            return True
        if action == "delete_repo" and (ref != row.reviewed.name or inputs != "confirmed"):
            return False
        lp_actor, github_actor = self._actors()
        actor = command_actor(action, row, lp_actor, github_actor)
        if action == "package_refresh" and self.busy:
            # User confirmed this completed result. Stop remaining reads;
            # the existing write adapter independently revalidates the target.
            self.cancelRead()
            self._package_reviews.pop(self._package_key(row), None)
        self._command_message = ""
        if action == "use_existing_repair":
            scope = self._repair_scope()
            if scope:
                # The exact source is already reviewed. Preserve intent before
                # a possible recipe update, without restoring write authority.
                record_tracking(self.workspace.settings, scope,
                                RepairReceipt(row.reviewed, row.reviewed.head), "waiting", create=True)
        self._command = CommandJob(self._request, row, action, actor, ref, inputs, self, self.cache)
        self._command.completed.connect(self._command_received)
        self._command.finished.connect(self._command_finished)
        self._command.start()
        self.changed.emit()
        return True

    @Slot(object, str, bool)
    def _command_received(self, job, message, success):
        if job is not self._command:
            return
        # Do not expose private command results after an identity switch.
        lp_actor, github_actor = self._actors()
        actor = command_actor(job.command, job.row, lp_actor, github_actor)
        same_actor = (actor == job.actor and (job.command != "use_existing_repair"
                      or github_actor == job.request.github_account)
                      and (job.command not in ("assistant_commit_adoption", "assistant_commit_sync") or lp_actor == job.request.lp_account))
        same_repair_scope = (job.request.lp_account == self.workspace.account == lp_actor
                             and job.request.github_account == github_actor)
        if (success and same_actor and same_repair_scope and getattr(job, "repair_receipt", None)):
            scope = self._repair_scope()
            if scope:
                record_tracking(self.workspace.settings, scope, job.repair_receipt, "waiting", create=True)
        self._command_message = message if same_actor else ""
        if self._request == job.request and same_actor:
            if job.command in ("lp_bug_edit", "lp_bug_task", "lp_bug_comment", "lp_bug_create", "lp_bug_milestone"):
                if success and getattr(job, "bug_result", None):
                    target = self._request
                    if job.command == "lp_bug_create":
                        self._history.append(target)
                        target = replace(target, view="lp_bug_detail", offset=0,
                                         bug_identity=job.bug_result.rows[0].bug_identity)
                    self._submit(target, preserve=target == self._request, initial_page=job.bug_result)
                elif not self.busy:
                    self._submit(self._request, preserve=True)
            elif job.command in PULL_WRITE_COMMANDS:
                if success and getattr(job, "pull_result", None):
                    result = job.pull_result
                    destination = result.rows[0][0] if result.kind == "upstream_created" else result.repository
                    view = "pull_inline" if result.kind == "pull_inline" else "pull_detail"
                    target = replace(self._request, value=destination, view=view, offset=0,
                                     source_path=result.path, github_head="" if result.kind == "upstream_created" else result.head)
                    if job.command in ("pull_create", "pull_create_upstream", "pull_inline_comment"):
                        self._history.append(self._request)
                    self._submit(target, preserve=target == self._request, initial_page=pull_result_page(result))
                elif not self.busy:
                    target = self._request
                    if job.command in PULL_DETAIL_COMMANDS:
                        target = replace(target, source_path=job.row.identity.split("@")[0])
                    self._submit(target, preserve=target == self._request)
            elif job.command in ("catalog_create", "catalog_edit"):
                if success and getattr(job, "catalog_result", None):
                    self._submit(self._request, preserve=True, initial_page=issue_page(self._request, job.catalog_result))
                elif not self.busy:
                    self._submit(self._request, preserve=True)
            elif job.command in ("issue_create", "issue_edit", "issue_comment", "issue_close", "issue_reopen",
                                "issue_metadata_add", "issue_metadata_remove", "issue_metadata_set"):
                if success and getattr(job, "issue_result", None):
                    result = job.issue_result
                    target = replace(self._request, view="issue_detail", offset=0, ids=(int(result.path),))
                    if job.command.startswith("issue_metadata_"):
                        # The current metadata page was opened from the detail.
                        if self._history and self._history[-1] == target:
                            self._history.pop()
                    elif target != self._request:
                        self._history.append(self._request)
                    self._submit(target, preserve=target == self._request,
                                 initial_page=issue_page(target, result))
                elif not self.busy:
                    self._submit(self._request, preserve=True)
            elif job.command == "assistant_commit_sync":
                if success and getattr(job, "sync_receipt", None):
                    self._setup_jobs_known = False
                    self._submit(replace(self._request, view="setup_sync_committed", adoption_input=(), adoption_receipt=(job.sync_receipt, job.row.reviewed)))
                else:
                    self._page = replace(self._page, rows=tuple(replace(r, commands=()) if isinstance(r, AdminRow) else r for r in self._page.rows))
                    self._revision += 1
            elif job.command == "assistant_commit_adoption":
                if success and getattr(job, "adoption_receipt", None):
                    target = replace(self._request, view="setup_committed", adoption_input=(), adoption_receipt=job.adoption_receipt, adoption_revision=())
                    self._submit(target, initial_page=committed_adoption_page(job.adoption_receipt))
                else:
                    self._page = replace(self._page, rows=tuple(replace(r, commands=()) if isinstance(r, AdminRow) else r for r in self._page.rows))
                    self._revision += 1
            elif job.command == "sync_continue":
                self._setup_jobs_known = False
                if success:
                    self._history.append(self._request)
                    self._submit(Request("account", job.actor, "setup_jobs", lp_account=job.actor))
                elif not self.busy:
                    self._submit(self._request, preserve=True)
            elif job.command.startswith("assistant_setup_"):
                self._setup_jobs_known = False
                if job.command == "assistant_setup_confirm" and success:
                    self._submit(Request("account", job.actor, "setup_jobs", lp_account=job.actor))
                elif not self.busy:
                    self._submit(self._request, preserve=True)
            elif job.command in ("commit_packaging_repair", "use_existing_repair"):
                # Consume the reviewed target after any attempt; a new explicit
                # analysis is required, never automatic re-submit.
                self._page = replace(self._page, rows=tuple(row for row in self._page.rows
                                     if not isinstance(row, (PackagingRepairRow, RepairExistingSourceRow))))
                self._revision += 1
                if success and getattr(job, "repair_receipt", None):
                    if job.request.view == "debian_editor_review":
                        # The reviewed snapshot is no longer the current HEAD.
                        if self._history and self._history[-1].view == "debian_editor":
                            self._history.pop()
                    else:
                        self._history.append(self._request)
                    if job.command == "use_existing_repair":
                        self._setup_jobs_known = False
                        self._submit(Request("account", job.request.lp_account, "setup_jobs", lp_account=job.request.lp_account,
                                             github_account=job.request.github_account))
                        self.changed.emit()
                        return
                    self._submit(Request("build", self._request.value, "repair_followup",
                                         lp_account=self._request.lp_account, github_account=self._request.github_account,
                                         repair_receipt=job.repair_receipt))
            elif job.command == "advance_repair_followup":
                # Read status after the explicit request, without another write.
                self._page = replace(self._page, rows=tuple(row for row in self._page.rows
                                     if not isinstance(row, RepairFollowupRow)))
                self._submit(self._request, preserve=True)
            elif job.command == "package_refresh" and self._is_package_list():
                self._queue_package_readback(((job.row.reviewed, message),))
            elif not self.busy:
                if success and job.command == "delete_repo" and self._history:
                    self._submit(self._history.pop())
                else:
                    self._submit(self._request, preserve=True)
        self.changed.emit()

    @Slot()
    def _command_finished(self):
        job, self._command = self._command, None
        job.deleteLater()
        self._start_package_readback()
        self.changed.emit()

    @Slot(int, str, int, result=bool)
    def follow(self, index, action, revision):
        if ((self.busy and not self._batch_result_ready(index)) or revision != self._revision or
                not isinstance(self._page, DetailPage) or not self._request or
                not 0 <= index < len(self._page.rows)):
            return False
        target = self._row_actions(self._page.rows[index]).get(action)
        if target is None:
            return False
        if target.view == "ppa_repository_links":
            from launchpad_desktop.project_profiles import planned_ppa_targets
            target = replace(target, planned_ppa_targets=planned_ppa_targets(
                self.workspace.settings, self._request.lp_account, target.value))
        if target.view == "project_overview" and self._request.view in ("repository_recipes", "ppa_repository_links"):
            from launchpad_desktop.project_profiles import planned_repository_targets
            row = self._page.rows[index]
            repository = self._request.value if self._request.kind == "github" else row.github_name
            if repository:
                target = replace(target, planned_repository_targets=planned_repository_targets(
                    self.workspace.settings, self._request.lp_account, repository))
        self._history.append(self._request)
        # A team package-status read can be public even while GitHub is
        # connected. Capture the current actor for the explicit editor entry.
        actor = self._actors()[1] if target.view == "debian_editor" else self._request.github_account
        self._submit(replace(target, github_account=actor, lp_account=self._request.lp_account))
        return True

    @Slot(result=bool)
    def back(self):
        if not self._history:
            self.clear()
            return False
        request = self._history.pop()
        saved = self._batch_return_page
        if saved is not None and saved[0] == request:
            # Display-only observations: _submit clears reviewed write targets.
            page = saved[1]
            self._batch_return_page = None
        else:
            page = self._home_task_page(request.lp_account) if request.home_inventory else None
        self._submit(request, initial_page=page)
        return True

    @Slot()
    def clear(self):
        self._reset_export()
        self._command_message = ""
        if hasattr(self, "_chain_auto"):
            if self._chain_auto is not None and (self._chain_auto != self._chain_context() or not self.chainAuthorized):
                self._stop_chain()
            self._chain_readback = self._chain_proposal = self._chain_failures = None
        if hasattr(self, "_setup_jobs_known"):
            self._setup_jobs_known = False
            self._setup_poll_error = ""
            command = self._command
            if (isinstance(command, ReadJob) and (not hasattr(command, "workflow_mode")
                    or command.workflow_context != self._chain_context() or not self.chainAuthorized)
                    or isinstance(command, CommandJob) and command.command.startswith("assistant_setup_")):
                command.cancelled.set()
        self._request = self._pending = self._page = None
        self._preflight = self._preflight_context = None
        self._preflight_error = ""
        self._preflight_selection = None
        self._failure_groups = self._failure_context = None
        self._failure_error = ""
        self._package_reviews.clear()
        self._package_errors.clear()
        self._package_command_results.clear()
        self._package_readback = None
        self._history.clear()
        self._batch_return_page = None
        self._revision += 1
        self._view_epoch += 1
        self._error = ""
        if self._job:
            self._job.cancelled.set()
        self.changed.emit()

    @Slot(str, str, str, result=bool)
    def open(self, kind, value, view):
        allowed = {"github_owner": ("repositories",), "github": ("branches", "workflows"),
                   "project": ("repositories", "import_create", "lp_bugs"), "ppa": ("packages", "builds", "dashboard", "binaries", "details", "architectures", "lp_bugs")}
        if view not in allowed.get(kind, ()) or not any(
                r["kind"] == kind and r["value"] == value for r in self.workspace.resources):
            return False
        self._history.clear()
        account = self.auth.githubAccount if self.auth and kind.startswith("github") else ""
        self._submit(Request(kind, value, view, github_account=account, lp_account=self.workspace.account))
        return True

    @Slot(str, result=bool)
    def openContextAccount(self, view):
        if view not in ("archives", "recipes", "personal_repositories"):
            return False
        from launchpad_desktop.project_profiles import load_owner_workspace
        context = load_owner_workspace(self.workspace.settings, self.workspace.account)
        owner = context.launchpad if context.team else self.workspace.account
        if not owner or self.commandBusy:
            return False
        self._history.clear()
        self._submit(Request("account", owner, view, lp_account=self.workspace.account))
        return True

    def _select_team_owner(self, owner):
        context = self.workspace.ownerContext
        if owner and context["launchpad"] == owner:
            return self.workspace.selectOwnerContext(context["name"], context["github"], owner, True)
        return self.selectMembership("launchpad", owner)

    @Slot(str, str, result=bool)
    def openTeamResource(self, owner, view):
        if self.commandBusy or view not in ("team_packages", "archives", "personal_repositories"):
            return False
        if not self._select_team_owner(owner):
            return False
        return self.openTeamPackages() if view == "team_packages" else self.openContextAccount(view)

    @Slot(str, str, result=bool)
    def openTeamRecipe(self, owner, key):
        if self.commandBusy or not any(p["owner"] == owner and any(e["key"] == key for e in p["entries"])
                                       for p in self.teamResources):
            return False
        if not self._select_team_owner(owner):
            return False
        self._history.clear()
        self._submit(Request("recipe", key, "team_package_status", lp_account=self.workspace.account,
                             package_owner=owner))
        return True

    @Slot(str, result=bool)
    def openDetectedTeamPackages(self, owner):
        if self.commandBusy or not self.selectMembership("launchpad", owner):
            return False
        return self.openTeamPackages()

    @Slot(result=bool)
    def openTeamPackages(self):
        context = self.workspace.ownerContext
        if not context["team"] or not context["launchpad"] or self.commandBusy:
            return False
        self._history.clear()
        self._submit(Request("account", context["launchpad"], "team_packages",
                             lp_account=self.workspace.account, package_owner=context["launchpad"]))
        return True

    @Slot(result=bool)
    def openContextRepositories(self):
        from launchpad_desktop.project_profiles import load_owner_workspace
        context = load_owner_workspace(self.workspace.settings, self.workspace.account)
        if not context.team:
            return self.openMyRepositories()
        if not context.github or self.commandBusy:
            return False
        actor = self.auth.githubAccount if self.auth else ""
        self._history.clear()
        self._submit(Request("github_owner", context.github, "repositories",
                             github_account=actor, lp_account=self.workspace.account,
                             repository_scope="organization" if actor else "team_public"))
        return True

    @Slot(str, result=bool)
    def openAccount(self, view):
        if not self.workspace.account or view not in ("archives", "recipes", "owned_projects", "personal_repositories", "ppa_create", "recipe_create", "copy_history", "project_assistant", "teams", "setup_jobs"):
            return False
        self._history.clear()
        self._submit(Request("account", self.workspace.account, view, lp_account=self.workspace.account))
        return True

    @Property(str, notify=changed)
    def repositoryScope(self):
        r = self._request
        if r and r.project_recipe_refs and self._is_team_package_list():
            return r.repository_scope
        return r.repository_scope if self._is_repository_list() and r.github_account and r.github_account.casefold() == r.value.casefold() else ""

    @Slot(result=bool)
    def openOrganizations(self):
        if not self.auth or not self.auth.githubAccount or self.commandBusy:
            return False
        self._history.clear()
        account = self.auth.githubAccount
        self._submit(Request("github_owner", account, "organizations", github_account=account,
                             lp_account=self.workspace.account))
        return True

    @Slot(str, result=bool)
    def openExactRepository(self, name):
        if not self.auth or not self.auth.githubAccount or self.commandBusy or not name.strip():
            return False
        account = self.auth.githubAccount
        context = self.workspace.ownerContext
        if not self.workspace.selectOwnerContext(context["name"], context["github"], context["launchpad"], False):
            return False
        self._history.clear()
        self._submit(Request("github_owner", account, "repositories", github_account=account,
                             lp_account=self.workspace.account, repository_scope="exact",
                             repository_refs=(name.strip(),)))
        return True

    @Slot(result=bool)
    def openPersonalRecipePackages(self):
        if self.commandBusy or not self.workspace.account:
            return False
        context = self.workspace.ownerContext
        if not self.workspace.selectOwnerContext(context["name"], context["github"], context["launchpad"], False):
            return False
        self._history.clear()
        actor = self.workspace.account
        self._submit(Request("account", actor, "team_packages", lp_account=actor, package_owner=actor))
        return True

    def _home_task_page(self, actor):
        page = self._membership_pages.get("launchpad_preview")
        if (not actor or actor != self.workspace.account or not isinstance(page, DetailPage) or
                self._membership_accounts.get("launchpad_preview") != actor):
            return None
        if self._membership_errors.get("launchpad_preview"):
            page = replace(page, package_statuses=tuple(
                (key, state, checked, True) for key, state, checked, _ in page.package_statuses))
        return replace(page, title=actor + " · Meine Pakete")

    @Slot(result=bool)
    def openPersonalTaskPackages(self):
        actor = self.workspace.account
        if not actor or self.commandBusy:
            return False
        page = self._home_task_page(actor)
        if page is None:
            return self.openPersonalRecipePackages()
        context = self.workspace.ownerContext
        if not self.workspace.selectOwnerContext(context["name"], context["github"], context["launchpad"], False):
            return False
        self._history.clear()
        self._submit(Request("account", actor, "team_packages", lp_account=actor,
                             package_owner=actor, home_inventory=True), initial_page=page)
        return True

    @Slot(result=bool)
    def openHomeOwnedRepositories(self):
        # Keep the existing public tile available; the personal dashboard
        # collection includes private repositories authorized to this login.
        actor = self.auth.githubAccount if self.auth else ""
        if not actor:
            return self.openHomeRepositories()
        if self.commandBusy:
            return False
        if self.workspace.account:
            context = self.workspace.ownerContext
            if not self.workspace.selectOwnerContext(context["name"], context["github"], context["launchpad"], False):
                return False
        self._history.clear()
        self._submit(Request("github_owner", actor, "repositories", github_account=actor,
                             lp_account=self.workspace.account, repository_scope="own"))
        return True

    @Slot(result=bool)
    def openHomeRepositories(self):
        # The dashboard opens the owner's complete public GitHub collection,
        # not a Launchpad team, recent preview or token-restricted subset.
        actor = self.auth.githubAccount if self.auth else ""
        stored = self.auth.githubStoredAccount if self.auth else ""
        owner = actor or stored or self.workspace.account
        if not owner or self.commandBusy:
            return False
        if self.workspace.account:
            context = self.workspace.ownerContext
            if not self.workspace.selectOwnerContext(context["name"], context["github"], context["launchpad"], False):
                return False
        self._history.clear()
        self._submit(Request("github_owner", owner, "repositories", github_account=actor,
                             lp_account=self.workspace.account, repository_scope="public"))
        return True

    @Slot(result=bool)
    def openMyRepositories(self):
        return self.openRepositoryScope("own")

    @Slot(str, result=bool)
    def openRepositoryScope(self, scope):
        if not self.auth or not self.auth.githubAccount or self.commandBusy:
            return False
        account = self.auth.githubAccount
        refs = ()
        name = ""
        if scope.startswith("project:"):
            profile = self.workspace.repository_profile(scope.removeprefix("project:"))
            if profile is None or not profile.repositories:
                return False
            refs, name = profile.repositories, profile.name
        elif scope not in ("own", "shared", "public"):
            return False
        if not self.repositoryScope:
            self._history.clear()
        self._submit(Request("github_owner", account, "repositories", github_account=account,
                             lp_account=self.workspace.account, repository_scope=scope,
                             repository_refs=refs, repository_profile_name=name))
        return True

    def _remember_batch_return(self):
        """Keep only the visible list observation when leaving a running batch."""
        job = self._job
        if (job is not None and job.request.package_batch
                and getattr(job, "inline_context", None) == (self._request, self._revision)
                and self._is_package_list() and isinstance(self._page, DetailPage)
                and self._history and self._history[-1] == self._request):
            self._batch_return_page = (self._request, self._page)

    def _submit(self, request, preserve=False, initial_page=None):
        if request.view == "setup_jobs" and request.lp_account == self.workspace.account:
            request = replace(request, github_account=self._actors()[1])
        if request.view in ("lp_bugs", "lp_bug_detail", "lp_bug_comments"):
            actor = self._actors()[0]
            request = replace(request, bug_actor=actor if actor == request.lp_account else "")
        if request != self._request:
            if not self._history:
                self._batch_return_page = None
            else:
                self._remember_batch_return()
        self._reset_export()
        self._revision += 1
        if not preserve or self._request != request:
            self._view_epoch += 1
        self._request = request
        self._pending = request if initial_page is None else None
        self._preflight = self._preflight_context = None
        self._preflight_error = ""
        self._preflight_selection = None
        self._failure_groups = self._failure_context = None
        self._failure_error = ""
        self._package_reviews.clear()
        self._package_errors.clear()
        self._package_command_results.clear()
        self._package_readback = None
        if initial_page is not None:
            self._page = initial_page
        elif not preserve:
            self._page = None
        self._error = ""
        if self._job:
            self._job.cancelled.set()
        else:
            self._start_pending()
        self.changed.emit()

    def _start_pending(self):
        if self._pending is None:
            return
        request, self._pending = self._pending, None
        self._job = ReadJob(request, self.reader, self)
        self._job.completed.connect(self._receive)
        self._job.finished.connect(self._finished)
        self._job.start()

    def _remember_overview_review(self, review):
        request = self._request
        if not request or not review.checked_at:
            return
        if request.view == "team_packages":
            key = (request.lp_account, request.package_owner)
            personal = request.lp_account == request.package_owner
            page = self._membership_pages.get("launchpad_preview") if personal else self._team_previews.get(key)
            if page is None or not any(row.recipe_link == review.github for row in page.rows):
                return
            updated = merge_package_observations(page, ((review.github, review.state, review.checked_at, False),),
                                                 recipe_review_upload_rejections(review), recipe_review_upload_cleared(review))
            if personal:
                self._membership_pages["launchpad_preview"] = updated
            else:
                self._team_previews[key] = updated
        elif request.kind == "github_owner":
            if request.lp_account == getattr(self, "_preview_account", ""):
                page = self._membership_pages.get("github_preview")
                if page is not None and any(row.github_name == review.github for row in page.rows):
                    self._membership_pages["github_preview"] = merge_package_observations(
                        page, ((review.github, review.state, review.checked_at, False),),
                        (review.github,) if package_review_has_upload_rejection(review) else (),
                        (review.github,) if review_upload_rejection(review) is False else ())
            # The dashboard counts recipes, not repositories. Reuse exactly
            # the already reviewed recipe identities, never name guesses.
            if request.lp_account == self._membership_accounts["launchpad_preview"]:
                page = self._membership_pages.get("launchpad_preview")
                if page is not None:
                    keys = {row.recipe_link for row in page.rows}
                    observations = tuple(s for s in recipe_review_observations(review) if s[0] in keys)
                    self._membership_pages["launchpad_preview"] = merge_package_observations(
                        page, observations, recipe_review_upload_rejections(review), recipe_review_upload_cleared(review))
        else:
            return
        self.membershipChanged.emit()

    def _record_package_result(self, key, review, error=""):
        """Retain the last observation on failure, never its write authority."""
        if error:
            self._package_errors[key] = error
            self._package_reviews.pop(key, None)
            if isinstance(self._page, DetailPage):
                self._page = replace(self._page, package_statuses=tuple(
                    (name, state, checked, True if name == key else stale)
                    for name, state, checked, stale in self._page.package_statuses))
            return
        if review is None:
            return
        self._package_errors.pop(key, None)
        self._package_reviews[key] = review
        if self._is_repository_list() and self._request.github_account and isinstance(self._page, DetailPage) and any(
                row.github_name == key and row.github_clone_url for row in self._page.rows):
            remember_review_association(self.workspace.settings, (self._request.lp_account, self._request.github_account, key), review)
        if review.checked_at and isinstance(self._page, DetailPage):
            self._page = merge_package_observations(self._page, ((key, review.state, review.checked_at, False),),
                (key,) if package_review_has_upload_rejection(review) else (),
                (key,) if review_upload_rejection(review, key if self._is_team_package_list() else None) is False else ())
        self._remember_overview_review(review)

    @Slot(object, object, str)
    def _receive(self, job, page, error):
        if getattr(job, "inline_context", None) is not None:
            if (job is self._job and not job.cancelled.is_set() and
                    job.inline_context == (self._request, self._revision)):
                if job.request.view == "package_failure_groups":
                    self._failure_groups = page
                    self._failure_error = error
                    self.changed.emit()
                    return
                if job.request.view == "package_preflight":
                    self._preflight = page
                    self._preflight_error = error
                    self.changed.emit()
                    return
                if page is not None:
                    failure = (page.page.summary if not page.checked_at and
                               page.state == "unknown" and page.page.summary.startswith("Paketvergleich fehlgeschlagen:") else "")
                    self._record_package_result(page.github, page, failure)
                    if job.request.package_batch:
                        job.batch_done += 1
                if page is None and error and job.request.view in ("package_compare_inline", "team_compare_inline"):
                    self._record_package_result(job.request.value, None, "Paketvergleich fehlgeschlagen: " + error)
                self._error = error
                self.changed.emit()
            return
        if job is self._job and not job.cancelled.is_set() and job.request == self._request:
            if page is not None:
                self._page = page
                request = job.request
                if request.view == "debian_editor" and isinstance(page, DebianEditorPage):
                    self._request = replace(request, editor_snapshot=page.snapshot)
                if (self.isRepositoryRecipeMapping and isinstance(page, DetailPage)
                        and page.repository_link):
                    # Subsequent pages and refreshes retain the resolved repository.
                    self._request = replace(request, refresh_repository=page.repository_link)
                if request.view == "repair_followup" and request.repair_receipt:
                    self._observe_repair(request.repair_receipt, page)
                if (request.view == "setup_options" and request.resume_setup and request.plan
                        and isinstance(page, DetailPage) and page.rows
                        and all(setup_job_data(row) for row in page.rows)):
                    # Keep the existing journal page owner and polling route.
                    # The worker found matching unfinished jobs, not a new plan.
                    self._request = Request("account", request.lp_account, "setup_jobs",
                                            lp_account=request.lp_account, plan=request.plan)
                if (isinstance(page, DetailPage) and request.view == "team_packages" and not request.project_recipe_refs and request.offset == 0
                        and request.lp_account == self._actors()[0]):
                    key = (request.lp_account, request.package_owner)
                    if request.lp_account == request.package_owner:
                        self._membership_pages["launchpad_preview"] = merge_recipe_preview(
                            self._membership_pages.get("launchpad_preview"), page)
                        self._membership_errors.pop("launchpad_preview", None)
                    else:
                        self._team_previews[key] = page
                        self._team_preview_errors.pop(key, None)
                    self.membershipChanged.emit()
            self._error = error
            self.changed.emit()

    @Slot()
    def _finished(self):
        job, self._job = self._job, None
        job.deleteLater()
        self._start_pending()
        self._start_package_readback()
        self.changed.emit()

    @Slot()
    def refresh(self):
        if self.isPackageChain and self._request.chain_plan:
            self.checkChain()
        elif self._request and not self.busy:
            request = self._request
            if request.view == "ppa_repository_links":
                from launchpad_desktop.project_profiles import planned_ppa_targets
                request = replace(request, planned_ppa_targets=planned_ppa_targets(
                    self.workspace.settings, request.lp_account, request.value))
            self._submit(request, preserve=True)

    @Slot(int)
    def turnPage(self, direction):
        if not self._request or self.busy or self.isLog or direction not in (-1, 1):
            return
        if direction == 1 and not self.hasNext:
            return
        offset = self.offset + direction * PAGE_SIZE
        if offset >= 0:
            self._submit(replace(self._request, offset=offset))

    def shutdown(self):
        self._setup_timer.stop()
        self._stop_chain()
        for job in tuple(self._membership_running):
            job.cancelled.set()
        for job in tuple(self._membership_running):
            job.wait()
        self.clear()
        if self._job:
            self._job.wait()
        if self._command:
            self._command.wait()
        if self._export:
            self._export.wait()
