"""PPA refresh use case, independent of Qt and safe for offline reads."""
from datetime import datetime, timezone
from threading import Event
from time import monotonic

from .cache import Cache, Snapshot
from .launchpad import Cancelled, list_public_archives, list_public_sources


def error_summary(exc: Exception) -> str:
    # Do not expose HTTP bodies, OAuth URLs or credentials in GUI diagnostics.
    from .auth import CredentialStoreUnavailable
    from .package_refresh import PackageReadError
    from .project_assistant import PackageSetupValidation
    if isinstance(exc, PackageSetupValidation):
        return str(exc)
    if isinstance(exc, PackageReadError):
        return str(exc)
    if isinstance(exc, CredentialStoreUnavailable):
        return "System-Anmeldeinformationsspeicher nicht verfügbar (Windows Credential Locker / Linux Secret Service). Öffentliche Daten bleiben lesbar."
    status = getattr(getattr(exc, "response", None), "status", None)
    if status is None:
        status = getattr(exc, "code", None)
    if isinstance(status, int) or (isinstance(status, str) and status.isdecimal()):
        return f"HTTP {status} ({type(exc).__name__})"
    if isinstance(exc, PermissionError):
        # Distinguish OS/filesystem failures from HTTP authorization. Do not
        # include filenames, URL, exception text, local variables or traceback.
        details = []
        for name in ("errno", "winerror"):
            number = getattr(exc, name, None)
            if type(number) is int:
                details.append(f"{name}={number}")
        tb = exc.__traceback__
        if tb is not None:
            while tb.tb_next is not None:
                tb = tb.tb_next
            module = tb.tb_frame.f_globals.get("__name__", "")
            if isinstance(module, str) and module.startswith(("launchpad_desktop.", "launchpadlib.", "lazr.", "httplib2", "tempfile", "os", "pathlib", "shutil")):
                details.append(module + ":" + tb.tb_frame.f_code.co_name)
        return "PermissionError" + (" (" + ", ".join(details) + ")" if details else "")
    return type(exc).__name__


def refresh_archives(account: str, cache: Cache, cancelled: Event, publish,
                     reader=list_public_archives):
    """Publish cached data first, then a confirmed complete live snapshot."""
    try:
        cached = cache.load(account)
        if cached is not None and not cancelled.is_set():
            publish("cache", cached)
    except Exception as exc:
        publish("warning", "Cache konnte nicht gelesen werden: " + error_summary(exc))
    if cancelled.is_set():
        return
    try:
        archives = reader(account, cancelled)
        if cancelled.is_set():
            return
    except Cancelled:
        return
    except Exception as exc:
        publish("error", "Launchpad-Abfrage fehlgeschlagen: " + error_summary(exc))
        return
    try:
        snapshot = cache.save(account, archives)
    except Exception as exc:
        snapshot = Snapshot(archives, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        publish("warning", "Cache konnte nicht gespeichert werden: " + error_summary(exc))
    if not cancelled.is_set():
        publish("live", snapshot)


def fetch_sources(account, ppa, offset, cancelled, publish, reader=list_public_sources):
    try:
        page = reader(account, ppa, offset, cancelled)
        if not cancelled.is_set():
            publish("sources", page)
    except Cancelled:
        return
    except Exception as exc:
        if not cancelled.is_set():
            publish("source_error", "Paketabfrage fehlgeschlagen: " + error_summary(exc))


def fetch_detail(mode, account, target, offset, source_name, build_state, cancelled, publish, cache=None):
    from .launchpad import (
        list_public_recipes, list_public_builds, list_public_recipe_builds, read_public_log,
        read_recipe_details, set_recipe_target, RecipeChanged, WriteUnconfirmed, export_public_log,
    )
    from .operations import (read_choices, check_copy, save_recipe_text, request_recipe_build,
                             compare_publications, list_binary_publications, remove_publication)
    from .build_management import dashboard, read_build, change_build
    from .git_discovery import (owned_projects, personal_repositories, github_repositories, github_branches,
                                connect_github, forget_github, GitHubLoginRequired, GitHubAccountMismatch,
                                update_github_description, create_github_repository, GitHubRepositoryExists)
    from .recipe_admin import (recipe_config, recipe_options, save_recipe_settings, create_recipe,
                               list_project_repositories, read_import, read_import_by_path, request_import, create_import, NameAlreadyUsed)
    try:
        if mode == "project_launchpad_inventory":
            from .package_overview import read_recipe_inventory, project_launchpad_choices
            from .launchpad import list_public_archives
            page = read_recipe_inventory(account, cache, cancelled)
            choices = project_launchpad_choices(page, account)
            ppas = tuple(account + "/" + a.name for a in list_public_archives(account, cancelled))
            if not cancelled.is_set():
                publish("project_launchpad_inventory", (choices, ppas, page.has_next))
            return
        if mode == "project_repository_inventory":
            from .git_discovery import repository_inventory
            owner, authenticated = target
            page = repository_inventory(owner, cancelled, authenticated=authenticated)
            if not cancelled.is_set():
                publish("project_repository_inventory", page)
            return
        if mode == "project_pr_watch":
            from .git_discovery import fork_pull_watch
            identity, repository, actor = target[:3]
            try:
                if len(target) == 4 and actor and cache is not None:
                    cache.acknowledge_fork_pulls(actor, repository, target[3])
                result = fork_pull_watch(repository, actor, cancelled, cache)
                if not cancelled.is_set():
                    publish("project_pr_watch", (identity, actor, result, ""))
            except Cancelled:
                return
            except Exception as exc:
                if not cancelled.is_set():
                    publish("project_pr_watch", (identity, actor, repository, error_summary(exc)))
            return
        if mode == "home_project":
            from .package_overview import project_repository_reviews
            from .repository_links import project_recipe_inventory, package_read_progress
            from .package_refresh import package_github_reads
            identity, refs = target[:2]
            known_index = target[2] if len(target) == 3 else None
            if cancelled.is_set():
                return
            publish("home_project_start", (identity, refs))
            if known_index is not None:
                discovery = (known_index, False, "Bekannte Rezeptziele erneut geprüft.")
            else:
                publish("home_project_phase", (identity, "Launchpad-Rezeptbestand wird einmalig geladen …", monotonic()))
                try:
                    with package_read_progress(lambda message: publish("home_project_phase", (identity, "Rezeptbestand · " + message, monotonic())) if not cancelled.is_set() else None):
                        discovery = project_recipe_inventory(account, refs, cancelled)
                except Cancelled:
                    return
                except Exception as exc:
                    discovery = ({}, False, "Rezeptbestand: " + error_summary(exc))
                    publish("home_project_phase", (identity, discovery[2], monotonic()))
            for index, github in enumerate(refs, 1):
                if cancelled.is_set():
                    return
                publish("home_project_active", (identity, github, index, len(refs)))
                current_recipe = ""
                def detail(message):
                    if not cancelled.is_set():
                        prefix = f"{index}/{len(refs)} · {github}"
                        if current_recipe:
                            prefix += " · Rezept: " + current_recipe
                        publish("home_project_phase", (identity, prefix + " · " + message, monotonic()))
                def phase(recipe=""):
                    nonlocal current_recipe
                    current_recipe = recipe
                    detail("Rezept prüfen" if recipe else "Zuordnung prüfen")
                phase()
                with package_read_progress(detail), package_github_reads(build_state):
                    reviews = project_repository_reviews(account, github, cancelled, cache, discovery=discovery, progress=phase, known_only=known_index is not None)
                if not cancelled.is_set():
                    publish("home_project_review", (identity, github, reviews, index, len(refs)))
            return
        if mode == "home_preview":
            from .package_overview import read_overview, home_recipe_checks, home_recipe_observation
            from .package_refresh import compare_team_recipe, iter_repository_comparisons
            github, team, authenticated = target
            data = read_overview(account, github, team, cache, cancelled, authenticated=authenticated,
                                 full_inventory=source_name == "full_inventory", expanded=True)
            if cancelled.is_set():
                return
            publish("home_preview", data)
            if source_name in ("auto_check", "check"):
                selections = home_recipe_checks(data, limit=8, force=source_name == "check")
                group = next((g for g in data if g["kind"] == "recipes" and not g["error"]), None)
                if group is not None and selections:
                    publish("home_check_progress", (0, len(selections)))
                    for index, result in enumerate(iter_repository_comparisons(
                            selections, cancelled, lambda selection: compare_team_recipe(
                                selection[0], selection[1], cancelled, cache=cache)), 1):
                        group = home_recipe_observation(group, result)
                        publish("home_preview", [group])
                        publish("home_check_progress", (index, len(selections)))
            return
        if mode == "ppa_architectures":
            from .ppa_build_config import read_architectures
            data = read_architectures(account, target, cancelled)
        elif mode == "ppa_architectures_save":
            from .ppa_build_config import save_architectures
            data = save_architectures(account, target, cancelled)
        elif mode == "ppa_dependency_change":
            from .ppa_build_config import change_dependency
            data = change_dependency(account, target, cancelled)
        elif mode in ("ppa_details", "ppa_dependencies"):
            from .ppa_admin import read_ppa
            data = read_ppa(account, target, cancelled)
        elif mode in ("ppa_save", "ppa_create"):
            from .ppa_admin import save_ppa, create_ppa
            data = (save_ppa if mode == "ppa_save" else create_ppa)(account, target, cancelled)
        elif mode in ("repository_delete_preview", "repository_delete"):
            from .repository_delete import preview_repository, delete_repository
            data = (preview_repository if mode == "repository_delete_preview" else delete_repository)(account, target, cancelled)
        elif mode.startswith("project_assistant_setup_"):
            from .project_assistant import (package_setup_choices, review_package_setup,
                                            start_package_setup, run_package_setup, poll_package_setups,
                                            package_setup_jobs, PackageSetupProgress)
            action = mode.removeprefix("project_assistant_setup_")
            if action == "targets":
                data = list_public_archives(account, cancelled)
            elif action == "options":
                data = package_setup_choices(account, target, cancelled)
            elif action == "review":
                from .project_assistant import PackagingTemplateResult
                options = {"packaging": target[9]} if len(target) > 9 else {}
                if len(target) > 10:
                    from .packaging_templates import preferred_sources
                    options["template_owners"] = preferred_sources(target[10])
                try:
                    data = review_package_setup(account, *target[:9], cancelled, **options)
                except PackagingTemplateResult as exc:
                    result = exc.result
                    if len(target) > 11:
                        from .packaging_templates import search_github_templates
                        result = search_github_templates(result, exc.source, target[11], cancelled)
                    if len(target) > 12 and target[12] and not exc.source.packaging_github:
                        from .codex_repair import add_packaging_draft
                        result = add_packaging_draft(result, exc.source, target[6], target[12], cancelled)
                    from .packaging_draft import prepare_draft
                    draft, reason = prepare_draft(account, exc.source, result, target, cancelled)
                    if reason:
                        from dataclasses import replace
                        result = replace(result, notes=result.notes + ("KI-Übernahme nicht möglich: " + reason,))
                    from dataclasses import replace
                    result = replace(result, adoption_source=exc.source, adoption_request=tuple(target[:10]))
                    if not cancelled.is_set():
                        publish("package_setup_templates", (str(exc), result, draft))
                    return
            elif action == "adopt_template":
                from dataclasses import replace
                from .packaging_draft import prepare_adoption
                result, candidate, author, version = target
                if candidate not in result.candidates or not result.adoption_source or not result.adoption_request:
                    raise ValueError("Paketierungsvorlage nicht bestätigt.")
                draft, notes = prepare_adoption(account, result.adoption_source, result.adoption_request,
                                                candidate, author, cancelled, requested_version=version)
                result = replace(result, notes=result.notes + notes + draft.quilt_evidence,
                                 proposal="", proposal_patch="")
                if not cancelled.is_set():
                    publish("package_setup_templates", ("Übernommene Paketierung", result, draft))
                return
            elif action == "revise_adoption":
                from .packaging_draft import revise_adoption
                result, draft, path, text = target
                if draft.setup.account != account:
                    raise ValueError("Paketierungsentwurf gehört nicht zu diesem Konto.")
                draft = revise_adoption(draft, path, text, cancelled)
                if not cancelled.is_set():
                    publish("package_setup_templates", ("Patch-Entwurf erneut geprüft", result, draft))
                return
            elif action == "compare_adoption":
                from .packaging_draft import compare_adoption
                data = compare_adoption(*target[:4], cancelled, source_context=target[4] if len(target) > 4 else ())
            elif action == "prepare_sync":
                from .packaging_draft import prepare_sync_draft
                data = prepare_sync_draft(*target, cancelled)
            elif action == "commit_sync":
                from .packaging_draft import commit_sync_draft
                data = commit_sync_draft(*target, cancelled)
            elif action == "sync_recipes":
                from .packaging_draft import sync_recipe_matches
                data = sync_recipe_matches(account, *target, cancelled, cache=cache)
            elif action in ("sync_version", "sync_import", "sync_build", "sync_continue"):
                from .packaging_draft import apply_sync_version, request_sync_import, request_sync_build, continue_sync_build
                if action == "sync_version":
                    data = apply_sync_version(account, *target, cancelled)
                elif action == "sync_import":
                    data = request_sync_import(account, *target, cancelled, cache=cache)
                elif action == "sync_build":
                    data = request_sync_build(account, *target, cancelled, cache=cache)
                else:
                    data = continue_sync_build(account, *target, cancelled, cache=cache)
            elif action == "commit_draft":
                from .packaging_draft import commit_setup_draft
                actor, draft = target
                data = commit_setup_draft(actor, account, draft, cancelled)
            elif action == "confirm":
                data = start_package_setup(account, target, cache, cancelled)
            elif action in ("repair_continue", "repair_register"):
                from .repair_tracking import start_durable_repair, register_durable_repair
                if action == "repair_register":
                    job_id = register_durable_repair(account, build_state, target, cache, cancelled)
                    data = next(job.progress for job in package_setup_jobs(account, cache) if job.progress.job_id == job_id)
                else:
                    data = start_durable_repair(account, build_state, target, cache, cancelled)
            elif action == "advance":
                data = run_package_setup(account, target, cache, cancelled, actor=build_state or "")
            elif action == "list":
                data = package_setup_jobs(account, cache)
            elif action == "tick":
                authorized, interval = target
                data = poll_package_setups(account, cache, cancelled, interval, authorized=authorized, actor=build_state or "")
            elif action == "cancel":
                cache.cancel_package_setup(account, target)
                jobs = package_setup_jobs(account, cache)
                data = next((job.progress for job in jobs if job.progress.job_id == target),
                            PackageSetupProgress(target, "cancelled", "Kein Auftrag vorhanden.", ()))
            else:
                raise ValueError("Unknown package setup operation")
            if not cancelled.is_set():
                publish("package_setup_tick" if action == "list" else "package_setup_" + action, data)
                if action in ("confirm", "advance", "cancel", "sync_continue", "repair_continue", "repair_register"):
                    publish("package_setup_tick", package_setup_jobs(account, cache))
            return
        elif mode == "project_assistant_inspect":
            from .project_assistant import inspect_project
            data = inspect_project(account, target, cancelled)
        elif mode == "project_assistant_write":
            from .project_assistant import execute_project_step
            data = execute_project_step(account, target, cancelled)
        elif mode == "github_issue_write":
            from .git_discovery import write_github_issue
            data = write_github_issue(*target, cancelled)
        elif mode == "github_pull_write":
            from .git_discovery import write_github_pull
            data = write_github_pull(*target, cancelled)
        elif mode == "github_source_page":
            from .git_discovery import github_source_page
            data = github_source_page(*target, cancelled, cache=cache) if target[2] == "fork_pulls" else github_source_page(*target, cancelled)
        elif mode in ("github_workflows", "github_private_workflows", "github_runs", "github_private_runs",
                    "github_jobs", "github_private_jobs", "github_artifacts", "github_private_artifacts",
                    "github_comparison", "github_private_comparison"):
            from .github_actions import actions_page
            data = actions_page(mode.rsplit("_", 1)[1], target, offset, cancelled)
        elif mode in ("github_dispatch", "github_run_command"):
            from .actions_commands import dispatch_workflow, change_run
            data = (dispatch_workflow if mode == "github_dispatch" else change_run)(target, cancelled)
        elif mode == "github_job_rerun":
            from .actions_commands import rerun_job
            data = rerun_job(target, cancelled)
        elif mode == "github_job_log":
            from .github_actions import read_job_log
            data = (target, read_job_log(target, cancelled))
        elif mode == "github_artifact_export":
            from .github_actions import export_artifact
            data = export_artifact(*target, cancelled)
        elif mode == "github_job_log_export":
            from .github_actions import export_job_log
            data = export_job_log(*target, cancelled)
        elif mode in ("source_chain_builds", "source_chain_binaries"):
            from .publication_chain import publication_chain, build_publication_chain
            from .build_management import BuildDetails
            kind = "Binär-Builds" if mode == "source_chain_builds" else "Binärpublikationen"
            if isinstance(target, BuildDetails):
                data = build_publication_chain(target, kind, offset, cancelled)
            elif len(target) == 4:
                ppa, selected, parent_offset, owner = target
                data = publication_chain(owner, (ppa, selected, parent_offset), kind, offset, cancelled)
            else:
                data = publication_chain(account, target, kind, offset, cancelled)
        elif mode == "repository_compare_batch":
            from .package_refresh import compare_repository, iter_repository_comparisons
            for result in iter_repository_comparisons(
                    target, cancelled, lambda selection: compare_repository(account, selection, cancelled, cache=cache)):
                publish("repository_compared_inline", result)
            return
        elif mode == "team_compare_batch":
            from .package_refresh import compare_team_recipe, iter_repository_comparisons
            for result in iter_repository_comparisons(target, cancelled,
                    lambda selection: compare_team_recipe(selection[0], selection[1], cancelled, cache=cache,
                        **({"expected_archive": selection[2]} if len(selection) == 3 else {}))):
                publish("repository_compared_inline", result)
            return
        elif mode == "team_compare_inline":
            from .package_refresh import compare_team_recipe
            data = compare_team_recipe(target[0], target[1], cancelled, cache=cache,
                                       **({"expected_archive": target[2]} if len(target) == 3 else {}))
        elif mode == "repository_compare_inline":
            from .package_refresh import compare_repository
            data = compare_repository(account, target, cancelled, cache=cache)
        elif mode == "repository_refresh":
            from .package_refresh import refresh_page
            data = refresh_page(account, target[0], cancelled, target[2], cache=cache)
        elif mode == "package_refresh_batch_write":
            from .package_refresh import refresh_package_batch
            owner, targets = target
            data = refresh_package_batch(account, owner, targets, cancelled, cache=cache)
        elif mode == "package_refresh_write":
            from .package_refresh import advance_refresh
            if isinstance(target, tuple):
                owner, reviewed = target
                data = advance_refresh(account, reviewed, cancelled, cache=cache, owner=owner)
            else:
                data = advance_refresh(account, target, cancelled, cache=cache)
        elif mode == "repository_recipes":
            from .repository_links import repository_recipes
            data = repository_recipes(target[0], offset, cancelled, account)
        elif mode in ("project_overview", "repository_recipe_project"):
            from .project_overview import project_overview
            if mode == "repository_recipe_project" and len(target) > 3:
                data = project_overview(target[0], cancelled, planned=target[3])
            elif mode == "project_overview" and isinstance(target, tuple):
                data = project_overview(target[0], cancelled, planned=target[1])
            else:
                data = project_overview(target[0] if mode == "repository_recipe_project" else target, cancelled)
        elif mode == "lp_bugs":
            from .launchpad import launchpad_bug_page
            data = launchpad_bug_page(*target, offset, cancelled, account=account if source_name == "lp_authenticated" else "")
        elif mode in ("lp_bug_detail", "lp_bug_comments"):
            from .launchpad import launchpad_bug_detail
            data = launchpad_bug_detail(target, mode, offset, cancelled, account=account if source_name == "lp_authenticated" else "")
        elif mode == "lp_bug_write":
            from .launchpad import write_launchpad_bug
            data = write_launchpad_bug(account, *target, cancelled)
        elif mode == "lp_bug_create":
            from .launchpad import create_launchpad_bug
            data = create_launchpad_bug(account, *target, cancelled)
        elif mode == "owned_projects":
            data = owned_projects(target or account, offset, cancelled)
        elif mode == "personal_repositories":
            data = personal_repositories(account, offset, cancelled)
        elif mode == "team_repositories":
            data = personal_repositories(target, offset, cancelled)
        elif mode == "github_repositories":
            if source_name.startswith("project:"):
                import json
                from .git_discovery import project_repositories
                project_name, refs = json.loads(source_name.removeprefix("project:"))
                data = project_repositories(target, refs, offset, cancelled, authenticated=False, name=project_name)
            else:
                data = github_repositories(target, offset, cancelled, **({"exact_name": source_name.removeprefix("exact:")} if source_name.startswith("exact:") else {}))
            from .package_refresh import with_cached_package_statuses
            data = with_cached_package_statuses(cache, account, data)
        elif mode == "github_branches":
            data = github_branches(target, offset, cancelled)
        elif mode == "github_private_repositories":
            if source_name.startswith("project:"):
                import json
                from .git_discovery import project_repositories
                project_name, refs = json.loads(source_name.removeprefix("project:"))
                data = project_repositories(target, refs, offset, cancelled, authenticated=True, name=project_name)
            else:
                data = github_repositories(target, offset, cancelled, authenticated=True, include_shared=source_name == "shared",
                                           **({"exact_name": source_name.removeprefix("exact:")} if source_name.startswith("exact:") else {}))
            from .package_refresh import with_cached_package_statuses
            data = with_cached_package_statuses(cache, account, data)
        elif mode == "github_private_branches":
            owner, repository = target
            data = github_branches(repository, offset, cancelled, account=owner)
        elif mode == "github_connect":
            data = connect_github(*target, cancelled)
        elif mode == "github_disconnect":
            data = forget_github(target, cancelled)
        elif mode == "github_archive":
            from .git_discovery import change_github_archived
            data = change_github_archived(*target, cancelled)
        elif mode == "github_description":
            data = update_github_description(*target, cancelled)
        elif mode == "github_create":
            data = create_github_repository(*target, cancelled)
        elif mode == "recipe_config":
            data = recipe_config(account, target, cancelled)
        elif mode == "recipe_options":
            data = recipe_options(account, cancelled)
        elif mode == "save_recipe_config":
            data = (target[0].link, save_recipe_settings(account, target, cancelled))
        elif mode == "create_recipe":
            data = create_recipe(account, target, cancelled)
        elif mode == "git_repositories":
            data = list_project_repositories(target, offset, cancelled)
        elif mode == "import_details":
            data = read_import(target, cancelled)
        elif mode == "import_path":
            data = read_import_by_path(target, cancelled)
        elif mode == "request_import":
            data = request_import(account, target, cancelled)
        elif mode == "create_import":
            data = create_import(account, target, cancelled)
        elif mode == "dashboard_multi":
            from .multi_dashboard import multi_dashboard
            data = multi_dashboard(account, target, offset, cancelled, build_state,
                                   current=source_name != "history")
        elif mode == "team_archives":
            from .launchpad import list_public_archives, DetailPage, DetailRow, PAGE_SIZE
            archives = list_public_archives(target, cancelled)
            data = DetailPage(target + " · PPAs", ("PPA", "Name"),
                              tuple(DetailRow((a.name, a.display_name)) for a in archives[offset:offset+PAGE_SIZE]),
                              offset, len(archives) > offset+PAGE_SIZE)
        elif mode == "team_recipes":
            if source_name.startswith("project:"):
                import json
                from .package_overview import project_recipe_page
                name, refs, ppas = json.loads(source_name.removeprefix("project:"))
                data = project_recipe_page(target, name, refs, offset, cancelled, cache=cache, ppas=ppas)
                if not cancelled.is_set():
                    publish("detail", data)
                return
            data = list_public_recipes(target, offset, cancelled)
            from dataclasses import replace
            from .package_refresh import with_cached_team_statuses
            title = "Meine Pakete" if target.casefold() == account.casefold() else "Teampakete"
            data = with_cached_team_statuses(cache, target, replace(data, title=target + " · " + title))
        elif mode == "team_package_status":
            from .package_refresh import team_recipe_status
            data = team_recipe_status(target[0], target[1], cancelled, cache=cache,
                                      **({"expected_archive": target[2]} if len(target) == 3 else {}))
        elif mode == "team_github":
            actor, owner = target
            data = (github_repositories(owner, offset, cancelled, organization_actor=actor) if actor
                    else github_repositories(owner, offset, cancelled))
        elif mode == "ppa_repository_links":
            from .repository_links import ppa_repository_links
            owner, ppa, planned = target
            data = ppa_repository_links(owner, ppa, offset, cancelled, planned)
        elif mode in ("profile_ppa_sources", "profile_ppa_binaries", "profile_ppa_details"):
            from .launchpad import DetailPage, DetailRow
            owner, ppa = target
            archive = owner + "/" + ppa
            if mode == "profile_ppa_sources":
                from .launchpad import SourceDetailRow
                page = list_public_sources(owner, ppa, offset, cancelled)
                data = DetailPage(archive + " · Quellpakete", ("Quellpaket", "Version", "Ubuntu-Serie", "Pocket", "Status"),
                                  tuple(SourceDetailRow((r.name, r.version, r.series, r.pocket, r.status), source=r) for r in page.rows),
                                  page.offset, page.has_next, page.description)
            elif mode == "profile_ppa_binaries":
                from dataclasses import replace
                page = list_binary_publications(owner, ppa, offset, cancelled, source_name, build_state or "Published")
                data = replace(page, title=owner + "/" + page.title)
            else:
                from .ppa_admin import read_ppa
                info = read_ppa(owner, ppa, cancelled)
                settings = info.settings
                fields = (("Name", settings.displayname), ("Beschreibung", settings.description),
                          ("Status", info.status), ("Publish", str(settings.publish)),
                          ("Build debug symbols", str(settings.build_debug_symbols)),
                          ("Publish debug symbols", str(settings.publish_debug_symbols)),
                          ("Architekturen", ", ".join(info.processors) if info.processors is not None else "—"))
                rows = tuple(DetailRow((key, value)) for key, value in fields)
                data = DetailPage(archive + " · PPA-Einstellungen", ("Feld", "Wert"), rows, 0, False,
                                  "Öffentliche PPA-Informationen")
        elif mode == "profile_ppa":
            owner, ppa = target
            data = dashboard(owner, ppa, offset, cancelled, current=source_name != "history")
            from dataclasses import replace
            data = replace(data, title=owner + "/" + data.title,
                           summary="Öffentliche PPA: " + owner + "/" + ppa + " · " + data.summary)
        elif mode == "dashboard":
            data = dashboard(account, target, offset, cancelled, current=source_name != "history")
        elif mode == "build_details":
            if len(target) == 3:
                from .build_management import read_scoped_recipe_build
                data = read_scoped_recipe_build(*target, cancelled)
            else:
                data = read_build(*target, cancelled)
        elif mode == "change_build":
            data = change_build(account, target, cancelled)
        elif mode == "export_log":
            data = export_public_log(*target, cancelled)
        elif mode == "load_copies":
            data = cache.load_copies(account)
        elif mode == "compare_choices":
            data = (target, read_choices(account, cancelled))
        elif mode == "compare_copy":
            data = compare_publications(account, target, cancelled)
        elif mode == "binaries":
            data = list_binary_publications(account, target, offset, cancelled, source_name, build_state)
        elif mode == "remove_source":
            data = (target[1].link, remove_publication(account, target, cancelled))
        elif mode in ("copy_choices", "copy_batch_choices"):
            data = (target, read_choices(account, cancelled))
        elif mode == "build_choices":
            data = (target, read_choices(account, cancelled))
        elif mode == "copy_package":
            from .copy_workflow import submit_copy
            previous = next((r for r in cache.load_copies(account) if r.request == target), None) if cache is not None else None
            data = submit_copy(account, target, cancelled, cache, previous)
        elif mode == "copy_batch":
            from .copy_workflow import copy_batch
            data = copy_batch(account, target, cancelled, cache, publish, error_summary)
        elif mode in ("check_copy", "monitor_copy"):
            data = check_copy(account, target, cancelled)
        elif mode == "recipe_text":
            data = save_recipe_text(account, target, cancelled)
        elif mode == "request_build":
            data = request_recipe_build(account, target, cancelled)
        elif mode == "recipe_details":
            data = read_recipe_details(account, target, cancelled)
        elif mode == "recipe_save":
            data = (target[0], set_recipe_target(account, target, cancelled))
        elif mode == "recipes":
            data = list_public_recipes(account, offset, cancelled)
        elif mode == "builds":
            data = list_public_builds(account, target, offset, cancelled, source_name, build_state)
        elif mode == "recipe_builds":
            data = list_public_recipe_builds(target, offset, cancelled)
        elif mode == "github_packaging_repair":
            from .git_discovery import commit_packaging_repair
            from .package_refresh import repair_receipt
            data = repair_receipt(target[1], commit_packaging_repair(*target, cancelled))
            if data.repair.auto_followup and not data.repair.recipe_update:
                from .repair_tracking import register_durable_repair
                try:
                    register_durable_repair(account, target[0], data, cache, cancelled)
                    publish("packaging_repair_registered", (data, ""))
                except Exception as exc:
                    # The GitHub commit is already confirmed; do not hide it or
                    # start an unjournaled mutation when local persistence fails.
                    publish("packaging_repair_registered", (data, error_summary(exc)))
                return
        elif mode == "repair_followup":
            from .package_refresh import repair_followup_page, package_github_reads
            with package_github_reads(build_state):
                data = (target, repair_followup_page(target, cancelled, cache=cache))
        elif mode == "repair_followup_write":
            from .package_refresh import advance_repair_followup, package_github_reads
            with package_github_reads(build_state):
                data = (target.receipt, advance_repair_followup(account, target, cancelled, cache=cache))
        elif mode == "repair_cycle":
            from .package_refresh import advance_repair_cycle, package_github_reads
            with package_github_reads(build_state):
                data = advance_repair_cycle(account, target, cancelled, cache=cache)
        elif mode == "codex_account":
            from .chatgpt_auth import account_action as chatgpt_account_action
            data = chatgpt_account_action(*target, cancelled)
        elif mode in ("job_chain_failure", "job_chain_repair_plan"):
            from .chain_execution import chain_failure_choices, propose_chain_repair
            from .package_refresh import package_github_reads
            raw, index, repairs = target
            with package_github_reads(build_state):
                data = (chain_failure_choices(account, raw, index, cancelled, cache, repairs)
                        if mode == "job_chain_failure" else propose_chain_repair(raw, index, cancelled, repairs))
        elif mode == "job_chain_check":
            from .chain_execution import inspect_chain
            from .package_refresh import package_github_reads
            raw, repairs = target
            with package_github_reads(build_state):
                data, _ = inspect_chain(account, raw, cancelled, cache, repairs)
        elif mode == "job_chain_tick":
            from .chain_execution import automatic_chain_tick
            from .package_refresh import package_github_reads
            raw, attempted, repairs = target
            with package_github_reads(build_state):
                data = automatic_chain_tick(account, raw, attempted, cancelled, cache, repairs)
        elif mode == "job_chain_execute":
            from .chain_execution import execute_chain_step
            from .package_refresh import package_github_reads
            raw, index, action, repairs = target
            with package_github_reads(build_state):
                data = execute_chain_step(account, raw, index, action, cancelled, cache, repairs)
        elif mode == "project_preflight":
            from .preflight import run_preflight
            data = run_preflight(target, cancelled, build_state)
        elif mode == "project_failure_groups":
            from .package_overview import group_project_failures
            data = group_project_failures(target, cancelled)
        elif mode == "project_advice":
            from .codex_repair import project_advice
            kind, original, evidence, config, german = target
            data = (kind, original, project_advice(kind, evidence, config, cancelled, german))
        elif mode in ("deb_publications", "deb_published_inspection"):
            from .publication_chain import published_deb_choices, inspect_published_deb
            data = (published_deb_choices(target, cancelled) if mode == "deb_publications"
                    else inspect_published_deb(*target, cancelled))
        elif mode == "deb_inspection":
            from .deb_inspection import DebInspectionError, inspect_deb
            try:
                data = inspect_deb(target, cancelled)
            except DebInspectionError as exc:
                if not cancelled.is_set():
                    publish("source_error", str(exc))
                return
        elif mode in ("debian_editor_read", "debian_editor_review"):
            from .packaging_draft import read_debian_editor, prepare_debian_editor
            from .package_refresh import package_github_reads
            with package_github_reads(build_state):
                data = (read_debian_editor(target, cancelled) if mode == "debian_editor_read"
                        else prepare_debian_editor(*target, cancelled))
        elif mode == "packaging_analysis":
            from .package_refresh import analyze_failed_packaging, package_github_reads
            with package_github_reads(build_state):
                data = analyze_failed_packaging(*target[:5], cancelled)
                if len(target) >= 6 and target[5]:
                    from .codex_repair import add_codex_suggestion
                    data = add_codex_suggestion(data, target[5], cancelled)
        elif mode == "log":
            data = (target, read_public_log(target, cancelled))
        else:
            raise ValueError("Unknown detail mode")
        if mode in ("copy_package", "check_copy", "monitor_copy") and cache is not None:
            try:
                cache.save_copy(account, data)
            except Exception as exc:
                publish("warning", "Kopierstatus lokal nicht gespeichert: " + error_summary(exc))
        if not cancelled.is_set():
            kind = {"codex_account": "codex_account", "repair_followup": "repair_followup", "repair_followup_write": "repair_followup_written",
                    "repair_cycle": "repair_cycle", "job_chain_check": "job_chain_check", "job_chain_execute": "job_chain_executed", "job_chain_tick": "job_chain_tick", "job_chain_failure": "job_chain_failure",
                    "job_chain_repair_plan": "job_chain_repair_plan", "project_failure_groups": "project_failure_groups", "project_preflight": "project_preflight", "project_advice": "project_advice",
                    "github_packaging_repair": "packaging_repair_committed", "packaging_analysis": "packaging_analysis",
                    "deb_publications": "deb_publications", "deb_published_inspection": "deb_inspection",
                    "deb_inspection": "deb_inspection", "debian_editor_read": "debian_editor_read", "debian_editor_review": "debian_editor_review", "log": "log", "recipe_details": "recipe_details", "recipe_save": "recipe_saved",
                    "copy_choices": "copy_choices", "copy_batch_choices": "copy_batch_choices",
                    "copy_batch": "copy_batch_finished", "build_choices": "build_choices",
                    "copy_package": "copy_result", "check_copy": "copy_result", "monitor_copy": "copy_result",
                    "recipe_text": "text_saved", "request_build": "build_requested",
                    "load_copies": "copies_loaded", "compare_choices": "compare_choices",
                    "compare_copy": "comparison", "remove_source": "source_removed",
                    "build_details": "build_details", "change_build": "build_changed", "export_log": "log_exported",
                    "recipe_config": "recipe_config", "recipe_options": "recipe_options",
                    "save_recipe_config": "recipe_config_saved", "create_recipe": "recipe_created",
                    "import_details": "import_details", "import_path": "import_details",
                    "request_import": "import_requested", "create_import": "import_created",
                    "github_source_page": "github_source_page", "github_pull_write": "github_pull_written",
                     "github_issue_write": "github_issue_written", "lp_bug_write": "lp_bug_written", "lp_bug_create": "lp_bug_created",
                    "github_connect": "github_connected", "github_disconnect": "github_disconnected",
                    "github_description": "github_description_saved", "github_create": "github_repository_created",
                    "github_archive": "github_repository_archived",
                    "repository_delete_preview": "repository_delete_preview", "repository_delete": "repository_deleted",
                    "github_job_log": "github_job_log", "github_job_log_export": "github_job_log_exported",
                    "github_artifact_export": "github_artifact_exported",
                    "github_dispatch": "github_action_accepted",
                    "github_run_command": "github_action_accepted",
                    "github_job_rerun": "github_action_accepted",
                    "project_assistant_inspect": "project_assistant_status",
                    "project_assistant_write": "project_assistant_written",
                    "package_refresh_write": "package_refresh_written",
                    "package_refresh_batch_write": "package_refresh_batch_written",
                    "repository_compare_inline": "repository_compared_inline",
                    "team_compare_inline": "repository_compared_inline",
                    "ppa_details": "ppa_details", "ppa_save": "ppa_written",
                    "ppa_create": "ppa_written", "ppa_architectures": "ppa_architectures",
                    "ppa_dependencies": "ppa_dependencies", "ppa_architectures_save": "ppa_config_written",
                    "ppa_dependency_change": "ppa_config_written"}.get(mode, "detail")
            publish(kind, data)
    except Cancelled:
        return
    except GitHubLoginRequired:
        publish("source_error", "Kein GitHub-Zugang gespeichert. Bitte GitHub verbinden.")
    except GitHubAccountMismatch:
        publish("source_error", "GitHub-Token gehört zu einem anderen Konto. Nicht gespeichert.")
    except GitHubRepositoryExists:
        publish("source_error", "Das GitHub-Repository existiert bereits. Es wurde nichts neu erstellt.")
    except NameAlreadyUsed:
        publish("source_error", "Der gewählte Name existiert bereits. Es wurde nichts neu erstellt.")
    except RecipeChanged:
        publish("source_error", "Remote-Daten wurden inzwischen geändert. Bitte Details erneut laden.")
    except WriteUnconfirmed as exc:
        reason = " · " + error_summary(exc.__cause__) if exc.__cause__ else ""
        publish("source_error", "Änderung nicht bestätigt. Remote-Status neu laden; nicht blind erneut ausführen." + reason)
    except Exception as exc:
        if not cancelled.is_set():
            message = "Abfrage fehlgeschlagen: " + error_summary(exc)
            if mode.startswith("github_"):
                status = getattr(exc, "code", None)
                message = "GitHub-Vorgang fehlgeschlagen: " + error_summary(exc)
                if status == 401:
                    message += " · Token ungültig oder abgelaufen. GitHub erneut verbinden."
                elif status == 403:
                    message += " · Token-Berechtigungen, Repository-Freigabe oder API-Limit prüfen."
                    if mode in ("github_description", "github_create", "github_archive"):
                        message += " Administration: Read and write erforderlich."
                    elif mode == "github_issue_write":
                        message += " Issues: Write für dieses Repository prüfen."
                    elif mode == "github_pull_write":
                        message += " Pull requests: Write bzw. Contents: Write (Merge) prüfen."
                    elif mode in ("github_dispatch", "github_run_command", "github_job_rerun"):
                        message += " Actions: Write für dieses Repository prüfen."
                    elif mode.endswith(("_workflows", "_runs", "_jobs", "_artifacts", "_comparison")) or mode in ("github_job_log", "github_job_log_export", "github_artifact_export"):
                        message += " Actions: Read für dieses Repository prüfen."
                elif status == 404:
                    message += " · Repository nicht gefunden oder für diesen Token nicht freigegeben."
                elif status == 422 and mode == "github_issue_write":
                    message += " · GitHub hat die Issue-Aktion abgelehnt. Eingaben und Issue-Zustand prüfen."
                elif status == 422 and mode == "github_pull_write":
                    message += " · GitHub hat die PR-Aktion abgelehnt. Branches, PR-Zustand und Repository-Regeln prüfen."
                elif status == 422:
                    message += (" · GitHub hat die Eingaben abgelehnt. Workflow-Ref und Inputs bzw. Run-Zustand prüfen."
                                if mode in ("github_dispatch", "github_run_command", "github_job_rerun") else
                                " · GitHub hat die Eingaben abgelehnt. Name oder Beschreibung prüfen.")
                elif status == 410 and mode == "github_artifact_export":
                    message += " · Artefakt nicht mehr verfügbar (abgelaufen oder entfernt)."
                elif status == 429:
                    message += " · API-Limit erreicht."
            publish("source_error", message)


def account_action(mode, account, cancelled, publish):
    from .auth import connect_account, forget_account
    try:
        if mode == "logout":
            forget_account(account)
            if not cancelled.is_set():
                publish("auth_status", False)
        else:
            result = connect_account(account, mode == "login", cancelled)
            if not cancelled.is_set():
                publish("auth_status", result)
    except Cancelled:
        return
    except Exception as exc:
        if not cancelled.is_set():
            publish("auth_error", "Kontozugriff fehlgeschlagen: " + error_summary(exc))
