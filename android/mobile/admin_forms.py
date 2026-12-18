"""Mobile form presentation and dispatch; all remote operations remain in the core."""
from dataclasses import dataclass
import json

from launchpad_desktop.launchpad import DetailPage, DetailRow, PAGE_SIZE, read_recipe_details, set_recipe_target
from launchpad_desktop.ppa_admin import PPAInfo, PPASettings, read_ppa, create_ppa, save_ppa
from launchpad_desktop.ppa_build_config import ArchitectureInfo, DependencyChange, read_architectures, save_architectures, change_dependency
from launchpad_desktop.recipe_admin import (
    RecipeConfig, RecipeSettings, CreateRecipe, CreateImport, ImportDetails, RecipeOptions,
    recipe_config, recipe_options, create_recipe, save_recipe_settings, read_import, request_import, create_import,
)
from launchpad_desktop.operations import (save_recipe_text, request_recipe_build, read_choices, CopyRequest,
                                          compare_publications, check_copy, remove_publication)
from launchpad_desktop.copy_workflow import batch_requests, copy_batch, submit_copy
from launchpad_desktop.packaging_draft import packaging_text, sync_text_editable
from launchpad_desktop.project_assistant import (ProjectPlan, inspect_project, recipe_template, execute_project_step,
    package_setup_choices, review_package_setup, package_setup_summary, start_package_setup,
    run_package_setup, package_setup_jobs, PackagingTemplateResult)


@dataclass(frozen=True)
class AdminRow(DetailRow):
    reviewed: object = None
    commands: tuple[str, ...] = ()
    target: str = ""
    dependency: tuple[str, ...] | None = None


@dataclass(frozen=True)
class RecipeReview:
    details: object
    config: RecipeConfig
    proposed_text: str = ""


@dataclass(frozen=True)
class CopyReview:
    owner: str
    ppa: str
    source: object
    choices: object


@dataclass(frozen=True)
class BatchReview:
    owner: str
    ppa: str
    sources: tuple
    choices: object


@dataclass(frozen=True)
class ProjectReview:
    plan: ProjectPlan
    status: object
    account: str


def copy_summary(result):
    return (result.request.name + " " + result.request.version + " · " + result.state
            + " · " + result.request.target + "/" + result.request.to_series
            + " · expected / erwartet: " + str(len(result.expected_binaries))
            + " · missing / fehlend: " + str(len(result.missing_binaries))
            + (" · " + result.checked_at if result.checked_at else ""))


def copy_binary_rows(result):
    rows = []
    for group, records in (("Expected / Erwartet", result.expected_binaries),
                           ("Missing / Fehlend", result.missing_binaries),
                           ("Observed / Beobachtet", result.observed_binaries)):
        rows.extend(DetailRow((group, " · ".join(str(v) for v in record))) for record in records)
    return rows


def copy_report(result):
    return "\n".join([copy_summary(result),
                      *(r.cells[0] + ": " + r.cells[1] for r in copy_binary_rows(result))])


def summarize_failure(exc):
    status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
    return "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__


def page(title, rows, summary=""):
    return DetailPage(title, ("Field", "Value"), tuple(rows), 0, False, summary)


def row(name, value, reviewed=None, commands=(), target="", dependency=None):
    return AdminRow((name, str(value)), reviewed=reviewed, commands=commands, target=target, dependency=dependency)


@dataclass(frozen=True)
class AutomaticSetupReview:
    plan: ProjectPlan
    choices: object
    preferred: tuple = ()


def setup_job_data(entry):
    """Project the journal receipts, not an inferred provider success."""
    from launchpad_desktop.project_assistant import PackageSetupJob
    job = getattr(entry, "reviewed", None)
    if not isinstance(job, PackageSetupJob):
        return {}
    progress = job.progress
    steps = []
    for key, raw_state, link in progress.steps:
        state, _, detail = raw_state.partition(" · ")
        steps.append(dict(key=key, state=state, detail=detail, link=link))
    return dict(jobId=progress.job_id, github=job.github, branch=job.branch,
                archive=job.archive.rsplit("/", 1)[-1], archiveLink=job.archive,
                state=progress.state, message=progress.message, steps=steps,
                syncRecipe=job.sync_recipe, repairJob=bool(job.repair_receipt), syncCommit=bool(job.sync_commit),
                done=sum(step["state"] in ("confirmed", "accepted", "observed") for step in steps),
                total=len(steps))


def setup_jobs_page(account, jobs, plan=None):
    rows = []
    for job in jobs:
        if plan is not None and job.github.casefold() != plan.full_name.casefold():
            continue
        progress = job.progress
        active = progress.state not in ("complete", "cancelled")
        detail = "\n".join((job.archive, progress.message,
                           *(step + " · " + state + (" · " + link if link else "")
                             for step, state, link in progress.steps)))
        rows.append(row(job.github + " · " + job.branch, detail, job,
                        (("assistant_setup_cancel",) if job.repair_receipt else
                         ("assistant_setup_advance", "assistant_setup_cancel")) if active else (),
                        job.github + "\n" + job.archive + "\n" + detail))
    return page(account + " · Package setup jobs", rows,
                "Confirmed setup jobs / Bestätigte Paketierungsaufträge · Import, recipe and build status are separate.")


@dataclass(frozen=True)
class TemplateSearchPage(DetailPage):
    global_url: str = ""


def adoption_result_page(result):
    from launchpad_desktop.packaging_templates import template_summary
    rows = tuple(row(candidate.name + " " + candidate.version,
                     candidate.archive + "\n" + candidate.series + "\n" + candidate.status + "\n" + candidate.upstream,
                     (result, candidate), ("assistant_adopt_template",), candidate.link)
                 for candidate in result.candidates)
    return TemplateSearchPage("Packaging templates / Paketierungsvorlagen", ("Field", "Value"),
                              rows, 0, False, template_summary(result), global_url=result.global_url)


def adopted_draft_page(draft, notes):
    summary = package_setup_summary(draft.setup).replace("Keine GitHub-Änderungen. ", "GitHub: reviewed Debian files will be committed. ")
    detail = "\n".join((*notes, *draft.quilt_evidence, draft.diff, summary))
    rows = [row("Debian packaging", detail, draft, ("assistant_commit_adoption",), detail)]
    if draft.setup and draft.request and all(item.before is None for item in draft.files):
        for item in draft.files:
            if item.path.startswith("debian/patches/") and packaging_text(item.after, item.mode):
                rows.append(row(item.path, "Review Quilt file / Quilt-Datei prüfen",
                                (draft, tuple(notes), item.path), ("assistant_edit_adoption",), item.path))
    return page("Review adopted packaging / Übernommene Paketierung prüfen", rows)


def committed_adoption_page(receipt):
    sha, setup, error = receipt
    if setup is None:
        return page("GitHub commit confirmed", [row("Commit", sha + "\n" + error)],
                    "Reopen setup to review the Launchpad plan / Paketierungsplan erneut prüfen.")
    summary = package_setup_summary(setup)
    return page("Review setup plan", [row("Package setup plan", summary, setup,
                ("assistant_setup_confirm",), summary)], "GitHub commit confirmed: " + sha)


def sync_comparison_page(comparison, target, series, edits=()):
    """Local reviewed file choices; no GitHub or Launchpad writes."""
    context = (comparison, target, series, tuple(edits))
    overrides = dict(edits)
    rows = [row("Three-way comparison", comparison.report, context,
                ("assistant_prepare_sync",), comparison.repository + " · " + comparison.branch)]
    for item in comparison.files:
        if item.path == "debian/changelog" or item.new[0] is None or item.state not in ("donor-update", "conflict"):
            continue
        detail = item.state + (" · Manual edit / Eigener Entwurf" if item.path in overrides else "")
        if sync_text_editable(item):
            rows.append(row(item.path, detail, (*context, item.path), ("assistant_edit_sync",), item.path))
        else:
            rows.append(row(item.path, detail + " · Keep local or use incoming / Lokal oder Fremdfassung"))
    return page("Compare packaging / Fremdpaketierung vergleichen", rows,
                "Review files and optional manual edits before preparing the draft. / Dateien und eigene Änderungen vor Entwurf prüfen.")


def edit_sync_context(entry, inputs):
    comparison, target, series, edits, path = entry.reviewed
    values = validated_fields(entry, "assistant_edit_sync", inputs)
    item = next((f for f in comparison.files if f.path == path and f.path != "debian/changelog"
                 and f.new[0] is not None and f.state in ("donor-update", "conflict")), None)
    if item is None or not sync_text_editable(item):
        raise ValueError("File no longer reviewed as editable text")
    overrides = dict(edits)
    text = values["text"]
    if values["discard"]:
        overrides.pop(path, None)
    else:
        if "\x00" in text or "\r" in text or len(text.encode("utf-8")) > 65536:
            raise ValueError("Unsupported text edit")
        overrides[path] = text
    return comparison, target, series, tuple(sorted(overrides.items()))


def adoption_edit_inputs(entry, inputs):
    draft, notes, path = entry.reviewed
    text = validated_fields(entry, "assistant_edit_adoption", inputs)["text"]
    if (not path.startswith("debian/patches/") or not text or "\x00" in text or "\r" in text
            or len(text.encode("utf-8")) > 65536
            or not any(f.path == path and packaging_text(f.after, f.mode) for f in draft.files)):
        raise ValueError("Unsupported Quilt edit")
    return draft, notes, path, text


def prepare_sync_inputs(entry, inputs):
    comparison, target, series, edits = entry.reviewed
    values = validated_fields(entry, "assistant_prepare_sync", inputs)
    if not values["author"].strip():
        raise ValueError("Changelog author required")
    selected = tuple(values["selected"])
    return (comparison, selected, tuple((p, text) for p, text in edits if p not in selected),
            values["author"].strip(), values["version"].strip(), target, series)


def admin_page(request, cancelled, cache=None):
    kind, view, value = request.kind, request.view, request.value
    if kind == "account" and view == "setup_jobs":
        return setup_jobs_page(value, package_setup_jobs(value, cache), request.plan)
    if kind == "assistant" and request.plan and view == "setup_options":
        if request.resume_setup and cache is not None:
            # Resume the same confirmed job, not a new POST or an inferred
            # import mapping. Conflict/cancelled plans can be reviewed anew.
            jobs = tuple(job for job in package_setup_jobs(value, cache)
                         if job.github.casefold() == request.plan.full_name.casefold()
                         and job.progress.state not in ("complete", "cancelled", "conflict"))
            if jobs:
                return setup_jobs_page(value, jobs, request.plan)
        choices = package_setup_choices(value, request.plan, cancelled)
        return page(request.plan.full_name + " · Package setup", [
            row("Configuration", "Select source, PPA and Ubuntu series / Quelle, PPA und Ubuntu-Serien auswählen",
                AutomaticSetupReview(request.plan, choices, request.setup_preferred),
                ("assistant_setup_review", "assistant_compare_adoption"), request.plan.full_name)],
            "Read-only configuration / Lesende Konfiguration; no changes yet.")
    if kind == "assistant" and request.plan and view == "setup_sync_compare":
        from launchpad_desktop.packaging_draft import compare_adoption
        if request.sync_review:
            return sync_comparison_page(*request.sync_review)
        repository, branch, old, new, source_branch, target, series = request.adoption_input
        comparison = compare_adoption(repository, branch, old, new, cancelled, source_context=(request.plan.full_name, source_branch))
        return sync_comparison_page(comparison, target, series)
    if kind == "assistant" and view == "setup_sync_draft":
        from launchpad_desktop.packaging_draft import prepare_sync_draft
        draft = prepare_sync_draft(*request.adoption_input, cancelled)
        detail = "\n".join((draft.repository + " · " + draft.branch + " @ " + draft.head, *draft.quilt_evidence, draft.diff))
        return page("Review synchronization", [row("Synchronization draft", detail, draft, ("assistant_commit_sync",), detail)])
    if kind == "assistant" and view == "setup_sync_committed":
        return page("GitHub commit confirmed", [row("Commit", request.adoption_receipt[0], request.adoption_receipt)],
                    "What next? Review existing recipes / Was als Nächstes? Vorhandene Rezepte prüfen.")
    if kind == "assistant" and view == "setup_sync_recipes":
        from launchpad_desktop.packaging_draft import sync_recipe_matches
        sha, draft = request.adoption_receipt
        from dataclasses import replace
        reviewed = sync_recipe_matches(value, draft, sha, cancelled, cache=cache)
        rows = []
        for item in reviewed.rows:
            commands = []
            if item.proposed_text:
                commands.append("sync_version")
            if any(not entry.ready for entry in item.imports):
                commands.append("sync_import")
            if item.imports_ready:
                commands.append("sync_build")
            elif item.imports:
                commands.append("sync_continue")
            context = item.recipe_link + "\n" + item.archive_link + "\n" + "\n".join(i.summary for i in item.imports)
            if item.proposed_text:
                context += "\n\n" + item.previous_text + "\n→\n" + item.proposed_text
            rows.append(AdminRow(item.cells, recipe_link=item.recipe_link, repository_link=item.repository_link,
                                 archive_link=item.archive_link, reviewed=item, commands=tuple(commands), target=context))
            for build in item.builds:
                detail = build.details
                rows.append(DetailRow(("Build · " + build.series.rsplit("/", 1)[-1], item.cells[1],
                                       build.state or build.outcome, item.archive_link, build.note, build.link),
                                      recipe_link=item.recipe_link if detail else "", archive_link=item.archive_link,
                                      build_link=detail.link if detail else "", build_kind="recipe" if detail else "",
                                      log_url=detail.log_url if detail else ""))
        return replace(reviewed, rows=tuple(rows))
    if kind == "assistant" and request.plan and view == "setup_review":
        from dataclasses import replace
        from launchpad_desktop.packaging_templates import preferred_sources, search_github_templates
        try:
            setup = review_package_setup(value, request.plan, *request.setup_inputs[:8], cancelled,
                                         template_owners=preferred_sources(request.template_sources),
                                         **({"packaging": request.setup_inputs[8]} if len(request.setup_inputs) > 8 else {}))
        except PackagingTemplateResult as exc:
            # Like desktop, enrich the Launchpad candidates with bounded,
            # read-only GitHub references. Only DSC candidates are adoptable.
            result = search_github_templates(exc.result, exc.source, request.github_template_sources, cancelled)
            result = replace(result, adoption_source=exc.source,
                             adoption_request=(request.plan, *request.setup_inputs))
            return adoption_result_page(result)
        summary = package_setup_summary(setup)
        return page(request.plan.full_name + " · Review setup plan", [
            row("Package setup plan", summary, setup, ("assistant_setup_confirm",), summary)],
            "Review the complete plan; one confirmation starts automatic setup / Einmal bestätigen.")
    if kind == "assistant" and view == "setup_adoption":
        if request.adoption_revision:
            from launchpad_desktop.packaging_draft import revise_adoption
            draft, notes, *edit = request.adoption_revision
            if draft.setup.account != value or request.lp_account != value:
                raise ValueError("Invalid reviewed adoption account")
            if edit:
                draft = revise_adoption(draft, *edit, cancelled)
            return adopted_draft_page(draft, notes)
        from launchpad_desktop.packaging_draft import prepare_adoption
        result, candidate, author, version = request.adoption_input
        if candidate not in result.candidates or not result.adoption_source or result.adoption_request[0] != request.plan:
            raise ValueError("Invalid selected template")
        draft, notes = prepare_adoption(value, result.adoption_source, result.adoption_request,
                                        candidate, author, cancelled, requested_version=version)
        return adopted_draft_page(draft, notes)
    if kind == "assistant" and view == "setup_committed":
        return committed_adoption_page(request.adoption_receipt)
    if kind == "account" and view == "project_assistant":
        return page(value + " · Project assistant", [row("Project chain", value, commands=("inspect_project",), target=value)],
                    "Inspect first; every creation/build step requires explicit confirmation.")
    if kind == "assistant" and request.plan:
        plan = request.plan
        status = inspect_project(value, plan, cancelled)
        review = ProjectReview(plan, status, value)
        github_cmd = () if status.github_exists or request.package_setup else ("assistant_repository",)
        project_cmd = ("assistant_project",) if status.project == "Nicht vorhanden" and (not request.package_setup or status.github_public) else ()
        import_cmd = ("assistant_import",) if status.github_public and status.project_exists and status.imported == "Nicht vorhanden" else ()
        recipe_cmd = ("assistant_recipe",) if status.github_public and status.import_matches and status.recipe == "Nicht vorhanden" and status.options else ()
        build_cmd = ("assistant_build",) if status.github_public and status.recipe_matches and status.options else ()
        target = plan.full_name + "\n" + plan.path(value) + "\n" + plan.recipe_name
        rows = [row("GitHub", status.github, review, github_cmd, target),
                row("Launchpad project", status.project, review, project_cmd, target),
                row("Git import", status.imported, review, import_cmd, target),
                row("Recipe", status.recipe, review, recipe_cmd, target),
                row("Build", status.recipe_target or "—", review, build_cmd, target)]
        if request.package_setup:
            rows.insert(1, row("Project chain", plan.project + " / " + plan.import_name + " / " + plan.recipe_name,
                               plan, ("inspect_project",), plan.full_name))
        if status.options_error:
            rows.append(row("Options", status.options_error))
        return page(plan.full_name + " · Project assistant", rows,
                    "No automatic chain execution. Refresh rechecks observed identities.")
    if kind == "account" and view == "copy_details" and request.copy_result is not None:
        result = request.copy_result
        rows = copy_binary_rows(result)
        start = request.offset
        return DetailPage(result.request.name + " · Copy details", ("Group", "Package / version / architecture / status"),
                          tuple(rows[start:start+PAGE_SIZE]), start, len(rows) > start+PAGE_SIZE,
                          copy_summary(result))
    if kind == "account" and view == "copy_history":
        if cache is None:
            return page("Copy history", [], "Local history unavailable")
        results = sorted(cache.load_copies(value), key=lambda r: r.checked_at, reverse=True)
        start = request.offset
        rows = [row(r.request.name, copy_summary(r), r, ("check_copy",), copy_summary(r)) for r in results[start:start+PAGE_SIZE]]
        return DetailPage(value + " · Copy history", ("Package", "State"), tuple(rows), start, len(results)>start+PAGE_SIZE)
    if kind == "ppa" and view == "copy_batch_review":
        owner, name = value.split("/", 1)
        sources = request.sources
        if not sources or len(sources) > PAGE_SIZE or any(not p.link or p.status != "Published" for p in sources):
            raise ValueError("Invalid reviewed source selection")
        review = BatchReview(owner, name, sources, read_choices(owner, cancelled))
        return page(value + " · Batch copy", [row("Published sources", len(sources), review, ("copy_batch",), value)],
                    "Select exact packages on the loaded page. Orders are separate, not atomic. The source remains unchanged.")
    if kind == "ppa" and view in ("copy_review", "remove_source") and request.source:
        owner, name = value.split("/", 1)
        source = request.source
        if not source.link or source.status != "Published":
            raise ValueError("A published source reference is required")
        target = value + "\n" + source.name + " " + source.version + " · " + source.series + " / " + source.pocket
        if view == "remove_source":
            return page(value, [row(source.name, target, CopyReview(owner, name, source, None), ("remove_source",), target)],
                        "Removal affects the selected source and its binaries.")
        choices = read_choices(owner, cancelled)
        return page(value, [row(source.name, target, CopyReview(owner, name, source, choices),
                                ("compare_copy", "copy_package"), target)],
                    "Copy leaves the source unchanged. Binaries from another Ubuntu series may be incompatible.")
    if kind == "account" and view == "ppa_create":
        return page(value + " · Ubuntu PPA", [row("Public PPA", value, commands=("create_ppa",), target=value)])
    if kind == "account" and view == "recipe_create":
        options = recipe_options(value, cancelled)
        return page(value + " · Recipe", [row("New recipe", value, options, ("create_recipe",), value)])
    if kind == "project" and view == "import_create":
        return page(value + " · Git import", [row("Public Git import", value, commands=("create_import",), target=value)])
    if kind == "ppa" and view in ("details", "architectures"):
        owner, name = value.split("/", 1)
        if view == "architectures":
            info = read_architectures(owner, name, cancelled)
            return page(value, [row("Enabled architectures", ", ".join(info.enabled), info, ("save_architectures",), value)],
                        "Architecture selection replaces the enabled set.")
        info = read_ppa(owner, name, cancelled)
        s = info.settings
        rows = [row("Settings", info.status, info, ("save_ppa",), value),
                row("Name", s.displayname), row("Description", s.description),
                row("Publish", s.publish), row("Build debug symbols", s.build_debug_symbols),
                row("Publish debug symbols", s.publish_debug_symbols),
                row("Processors", ", ".join(info.processors) if info.processors is not None else "Unavailable")]
        if info.dependencies is not None:
            rows.append(row("Dependencies", len(info.dependencies), info, ("add_dependency",), value))
            rows.extend(row(dep[0], " | ".join(dep[1:]), info,
                            ("priority_dependency", "remove_dependency"), value + "\n" + " | ".join(dep), dep) for dep in info.dependencies)
        else:
            rows.append(row("Dependencies", "Unavailable"))
        return page(value, rows, "More dependencies available" if info.dependencies_more else "")
    if kind == "recipe" and view == "recipe_details":
        details = read_recipe_details(request.lp_account, value, cancelled)
        config = recipe_config(request.lp_account, value, cancelled)
        from launchpad_desktop.packaging_draft import applicable_sync_version
        proposed = applicable_sync_version(request.adoption_receipt[0], details) if len(request.adoption_receipt) == 1 else ""
        review = RecipeReview(details, config, proposed)
        return page(details.name, [
            row("Recipe", details.text, review, ("save_recipe_text",), value),
            *([row("Version proposal / Versionsvorschlag", proposed)] if proposed else []),
            row("Daily target", details.current_target, review, ("set_recipe_target",), value),
            row("Daily / series", str(config.settings.daily) + " / " + ", ".join(config.settings.series),
                review, ("save_recipe_settings",), value),
            row("Description", config.settings.description),
            row("Manual build", "Release", review, ("request_recipe_build",), value),
        ])
    if kind == "repository" and view == "import_details":
        info = read_import(value, cancelled)
        commands = ("request_import",) if info.link and info.review_status == "Reviewed" else ()
        return page(info.name, [row("Repository", info.repository, info, commands, info.name),
                               row("Source", info.source_url), row("Review", info.review_status),
                               row("Last success", info.last_success), row("Branch", info.branch),
                               row("Web", info.web_link)])
    return None


def admin_options(request, row, actor, github_actor=""):
    if not isinstance(row, AdminRow):
        return []
    public = [c for c in ("compare_copy", "inspect_project", "assistant_setup_review", "assistant_adopt_template", "assistant_compare_adoption", "assistant_prepare_sync") if c in row.commands]
    if "assistant_edit_sync" in row.commands:
        return ["assistant_edit_sync"] if request.view == "setup_sync_compare" else []
    if "assistant_edit_adoption" in row.commands:
        draft, _, _ = row.reviewed
        return ["assistant_edit_adoption"] if (request.view == "setup_adoption"
                and request.lp_account and draft.setup.account == request.lp_account) else []
    if any(c in row.commands for c in ("sync_version", "sync_import", "sync_build", "sync_continue")):
        return list(row.commands) if (request.view == "setup_sync_recipes" and actor
                                     and actor == request.lp_account) else []
    if "assistant_commit_sync" in row.commands:
        return ["assistant_commit_sync"] if (request.view == "setup_sync_draft" and actor and actor == request.lp_account
                 and github_actor and github_actor == request.github_account) else []
    if "assistant_commit_adoption" in row.commands:
        return ["assistant_commit_adoption"] if (request.view == "setup_adoption" and actor and actor == request.lp_account
                 and github_actor and github_actor == request.github_account and row.reviewed.setup.account == actor) else []
    if ("assistant_repository" in row.commands and github_actor
            and github_actor.casefold() == row.reviewed.plan.github_owner.casefold()):
        public.append("assistant_repository")
    if not actor or actor != request.lp_account:
        return public
    if request.kind == "ppa" and request.value.split("/", 1)[0] != actor:
        return public
    if request.kind == "account" and request.value != actor:
        return public
    return list(dict.fromkeys(public + [c for c in row.commands if c != "assistant_repository"]))


def field(key, en, de, kind="text", value="", choices=()):
    return {"key": key, "en": en, "de": de, "kind": kind, "value": value,
            "choices": [{"value": v, "label": label} for v, label in choices]}


def options(values, names=False):
    return [(v.name if names else v.link, v.name) for v in values]


def form_fields(row, command):
    if not isinstance(row, AdminRow):
        return []
    b = row.reviewed
    if command == "sync_version":
        return []
    if command == "sync_import":
        return [field("component", "Git import", "Git-Import", "select", "",
                      [("", "Select"), *((str(i), item.github + " · " + item.branch) for i, item in enumerate(b.imports) if not item.ready)])]
    if command in ("sync_build", "sync_continue"):
        return [field("series", "Ubuntu series", "Ubuntu-Serie", "select", "",
                      [("", "Select"), *((link, link.rsplit("/", 1)[-1]) for link in b.selected_series)])]
    if command in ("assistant_compare_adoption", "assistant_setup_review"):
        p, choices = b.plan, b.choices
        archive, series, branch = b.preferred or ("", (), "")
        from launchpad_desktop.package_overview import archive_policy_name
        target = next((a.link for a in choices.options.archives if archive and
                       (a.link == archive or archive_policy_name(a.link) == archive)), "")
        selected = [s.link for s in choices.options.series if s.link in series or s.name in series]
        selected_branch = branch or choices.default_branch
    if command == "assistant_compare_adoption":
        return [field("source_branch", "Source branch", "Quellbranch", value=selected_branch),
                field("repository", "Packaging repository", "Packaging-Repository", value=p.full_name),
                field("branch", "Packaging branch", "Packaging-Branch", value=selected_branch),
                field("old", "Old source publication (blank: changelog)", "Alte Quellpublikation (leer: Changelog)"),
                field("new", "New source publication (blank: search)", "Neue Quellpublikation (leer: Suche)"),
                field("archive", "Target PPA", "Ziel-PPA", "select", target, [("", "Select"), *options(choices.options.archives)]),
                field("series", "Ubuntu series", "Ubuntu-Serien", "multi", selected, options(choices.options.series))]
    if command == "assistant_edit_adoption":
        draft, _, path = b
        item = next(f for f in draft.files if f.path == path)
        if not packaging_text(item.after, item.mode):
            return []
        return [field("text", "Quilt file: " + path, "Quilt-Datei: " + path, "multiline", item.after)]
    if command == "assistant_edit_sync":
        comparison, _, _, edits, path = b
        item = next(f for f in comparison.files if f.path == path)
        if not sync_text_editable(item):
            return []
        text = dict(edits).get(path, item.local[0] if item.local[0] is not None else item.new[0])
        return [field("text", "Merged file: " + path, "Zusammengeführte Datei: " + path, "multiline", text),
                field("discard", "Discard manual edit", "Eigenen Entwurf verwerfen", "bool", False)]
    if command == "assistant_prepare_sync":
        comparison, _, _, edits = b
        candidates = [(f.path, f.path + " · " + f.state) for f in comparison.files if f.path != "debian/changelog"
                      and f.new[0] is not None and f.state in ("donor-update", "conflict")]
        selected = [f.path for f in comparison.files if f.path != "debian/changelog" and f.state == "donor-update" and f.path not in dict(edits)]
        return [field("selected", "Use incoming files", "Fremddateien übernehmen", "multi", selected, candidates),
                field("author", "Changelog author (Name <email>)", "Changelog-Autor (Name <E-Mail>)"),
                field("version", "Debian version (blank: automatic)", "Debian-Version (leer: automatisch)")]
    if command == "assistant_adopt_template":
        return [field("author", "Changelog author (Name <email>)", "Changelog-Autor (Name <E-Mail>)"),
                field("version", "Debian version (blank: automatic)", "Debian-Version (leer: automatisch)")]
    if command == "assistant_setup_review":
        branches = tuple(dict.fromkeys((choices.default_branch, *choices.branches)))
        return [field("branch", "Source branch", "Quellbranch", "select",
                      selected_branch if selected_branch in branches else "",
                      [(v, v) for v in branches] + [("", "Other / Anderer Branch")]),
                field("branch_other", "Exact other branch (optional)", "Anderer exakter Branch (optional)",
                      value=selected_branch if selected_branch not in branches else ""),
                field("project", "Launchpad project", "Launchpad-Projekt", value=p.project),
                field("archive", "Target PPA", "Ziel-PPA", "select", target,
                      [("", "Select / Auswählen"), *options(choices.options.archives)]),
                field("series", "Ubuntu series", "Ubuntu-Serien", "multi", selected, options(choices.options.series)),
                field("daily", "Daily builds", "Daily-Builds", "bool", False),
                field("first_build", "Request first builds", "Erste Builds anfordern", "bool", True),
                field("recipe", "Recipe name", "Rezeptname", value=p.recipe_name),
                field("import_name", "Import name", "Importname", value=p.import_name),
                field("version", "Version template", "Versionsmuster", value="{debupstream}-0~{revtime}"),
                field("packaging_repository", "Separate packaging owner/repository (optional)", "Separates Packaging-Repository (optional)"),
                field("packaging_branch", "Packaging branch (optional)", "Packaging-Branch (optional)"),
                field("packaging_import", "Packaging import name (optional)", "Packaging-Importname (optional)")]
    if command == "inspect_project":
        if isinstance(b, ProjectPlan):
            return [field("project", "Launchpad project", "Launchpad-Projekt", value=b.project),
                    field("import_name", "Git import name", "Git-Importname", value=b.import_name),
                    field("recipe", "Recipe name", "Rezeptname", value=b.recipe_name)]
        return [field("owner", "GitHub owner", "GitHub-Eigentümer"),
                field("repository", "Repository", "Repository"),
                field("project", "Launchpad project", "Launchpad-Projekt"),
                field("import_name", "Git import name", "Git-Importname"),
                field("recipe", "Recipe name", "Rezeptname")]
    if command == "assistant_repository":
        return [field("description", "Description", "Beschreibung", "multiline"),
                field("private", "Private (not suitable for anonymous import)", "Privat (kein anonymer Import)", "bool", False),
                field("auto_init", "Initialize with README", "Mit README initialisieren", "bool", True)]
    if command == "assistant_project":
        return [field("title", "Project title", "Projekttitel", value=b.plan.project),
                field("summary", "Public summary", "Öffentliche Kurzbeschreibung"),
                field("description", "Description", "Beschreibung", "multiline")]
    if command == "assistant_recipe":
        branch = b.status.default_branch.removeprefix("refs/heads/")
        text = recipe_template(b.account, b.plan, branch)
        return [dict(field("text", "Recipe text", "Rezepttext", "multiline", text),
                     templateBranch=branch),
                field("description", "Description", "Beschreibung", "multiline"),
                field("daily", "Daily builds", "Daily-Builds", "bool", False),
                field("archive", "Daily target", "Daily-Ziel", "select", "", [("", "No target / Kein Ziel"), *options(b.status.options.archives)]),
                field("series", "Ubuntu series", "Ubuntu-Serien", "multi", [], options(b.status.options.series))]
    if command == "assistant_build":
        return [field("archive", "Build target", "Build-Ziel", "select", "", options(b.status.options.archives, True)),
                field("series", "Ubuntu series", "Ubuntu-Serie", "select", "", options(b.status.options.series, True))]
    if command == "copy_batch":
        archives = [(v, v) for v in b.choices.archives if v != b.ppa]
        series = [(v, v) for v in dict.fromkeys((*[p.series for p in b.sources], *b.choices.series))]
        packages = [(str(i), f"{p.name} · {p.version} · {p.series}/{p.pocket}")
                    for i, p in enumerate(b.sources)]
        return [field("packages", "Select exact source publications", "Exakte Quellpublikationen auswählen", "multi", [], packages),
                field("archive", "Target PPA", "Ziel-PPA", "select", "", archives),
                field("series", "Target series (Release)", "Zielserie (Release)", "select", b.sources[0].series, series),
                field("binaries", "Include existing binaries (only if compatible)", "Vorhandene Binärpakete mitkopieren (nur wenn kompatibel)", "bool", False)]
    if command in ("copy_package", "compare_copy"):
        archives = [(v, v) for v in b.choices.archives if v != b.ppa]
        series = [(v, v) for v in dict.fromkeys((b.source.series, *b.choices.series))]
        return [field("archive", "Target PPA", "Ziel-PPA", "select", "", archives),
                field("series", "Target series (Release)", "Zielserie (Release)", "select", b.source.series, series),
                field("binaries", "Include existing binaries (only if compatible)", "Vorhandene Binärpakete mitkopieren (nur wenn kompatibel)", "bool", False)]
    if command == "remove_source":
        return [field("comment", "Removal reason", "Entfernungsgrund"),
                field("confirm", "Remove this exact source and its binaries", "Diese exakte Quelle und ihre Binärpakete entfernen", "bool", False)]
    if command == "create_ppa":
        return [field("name", "PPA name", "PPA-Name"),
                field("title", "Display name", "Anzeigename"),
                field("description", "Description", "Beschreibung", "multiline")]
    if command == "save_ppa":
        s = b.settings
        return [field("title", "Display name", "Anzeigename", value=s.displayname),
                field("description", "Description", "Beschreibung", "multiline", s.description),
                field("publish", "Publishing enabled", "Publishing aktiv", "bool", s.publish),
                field("build_debug", "Build debug symbols", "Debug-Symbole bauen", "bool", s.build_debug_symbols),
                field("publish_debug", "Publish debug symbols", "Debug-Symbole veröffentlichen", "bool", s.publish_debug_symbols)]
    if command == "save_architectures":
        choices = dict(b.choices)
        for name in b.enabled:
            choices.setdefault(name, False)
        return [field("architectures", "Enabled architectures", "Aktive Architekturen", "multi",
                      list(b.enabled), [(n, n if available else n + " (restricted / eingeschränkt)") for n, available in sorted(choices.items())])]
    if command == "add_dependency":
        return [field("dependency", "Source owner/ppa", "Quelle owner/ppa"),
                field("pocket", "Pocket", "Pocket", value="Release"),
                field("component", "Component", "Komponente", value="main"),
                field("priority", "Pin priority", "Pin-Priorität", value="500")]
    if command == "priority_dependency":
        return [field("priority", "Pin priority", "Pin-Priorität", value=row.dependency[3])]
    if command == "save_recipe_text":
        return [field("text", "Recipe text", "Rezepttext", "multiline", b.proposed_text or b.details.text)]
    if command == "set_recipe_target":
        return [field("archive", "Daily target", "Daily-Ziel", "select", b.details.current_target, options(b.details.targets))]
    if command == "request_recipe_build":
        return [field("archive", "Build target", "Build-Ziel", "select", "", options(b.config.options.archives, True)),
                field("series", "Ubuntu series", "Ubuntu-Serie", "select", "", options(b.config.options.series, True))]
    if command in ("save_recipe_settings", "create_recipe"):
        create = command == "create_recipe"
        opts = b if create else b.config.options
        s = RecipeSettings("", False, ()) if create else b.config.settings
        fields = [field("description", "Description", "Beschreibung", "multiline", s.description),
                  field("daily", "Daily builds", "Daily-Builds", "bool", s.daily),
                  field("series", "Ubuntu series", "Ubuntu-Serien", "multi", list(s.series),
                        options(opts.series) + [(v, v) for v in s.series if v not in {x.link for x in opts.series}])]
        if create:
            fields = [field("name", "Recipe name", "Rezeptname"),
                      field("text", "Recipe text", "Rezepttext", "multiline"),
                      field("archive", "Daily target", "Daily-Ziel", "select", "", [("", "No target / Kein Ziel"), *options(opts.archives)])] + fields
        return fields
    if command == "create_import":
        return [field("name", "Import repository name", "Import-Repository-Name"),
                field("url", "Public Git URL", "Öffentliche Git-URL")]
    return []


def validated_fields(row, command, inputs):
    spec = form_fields(row, command)
    values = json.loads(inputs) if inputs.strip() else {}
    if not isinstance(values, dict) or set(values) != {f["key"] for f in spec}:
        raise ValueError("Invalid form")
    for f in spec:
        value = values[f["key"]]
        allowed = {c["value"] for c in f["choices"]}
        if f["kind"] == "bool":
            valid = type(value) is bool
        elif f["kind"] == "multi":
            valid = isinstance(value, list) and all(isinstance(v, str) and v in allowed for v in value)
        elif f["kind"] == "select":
            valid = isinstance(value, str) and value in allowed
        else:
            valid = isinstance(value, str)
        if not valid:
            raise ValueError("Invalid form value")
    return values


def assistant_template(row, branch, version, packaging_source, packaging_ref):
    if not isinstance(row, AdminRow) or not isinstance(row.reviewed, ProjectReview) or "assistant_recipe" not in row.commands:
        raise ValueError("No reviewed assistant recipe")
    b = row.reviewed
    return recipe_template(b.account, b.plan, branch.strip(), version.strip(),
                           packaging_ref.strip(), packaging_source.strip())


def assistant_plan(row, inputs):
    v = validated_fields(row, "inspect_project", inputs)
    if isinstance(row.reviewed, ProjectPlan):
        return ProjectPlan(row.reviewed.github_owner, row.reviewed.repository, v["project"].strip(),
                           v["import_name"].strip(), v["recipe"].strip())
    return ProjectPlan(v["owner"].strip(), v["repository"].strip(), v["project"].strip(),
                       v["import_name"].strip(), v["recipe"].strip())


def automatic_setup_inputs(row, inputs):
    v = validated_fields(row, "assistant_setup_review", inputs)
    before = row.reviewed.plan
    plan = ProjectPlan(before.github_owner, before.repository, v["project"].strip(),
                       v["import_name"].strip(), v["recipe"].strip())
    branch = v["branch_other"].strip() or v["branch"]
    if not branch or not v["archive"] or not v["series"]:
        raise ValueError("Source branch, PPA and series required")
    payload = (branch, v["version"].strip(), (plan.project, plan.repository, ""), "",
               v["archive"], tuple(v["series"]), v["daily"], v["first_build"])
    packaging = tuple(v[key].strip() for key in ("packaging_repository", "packaging_branch", "packaging_import"))
    return plan, payload + (packaging,) if any(packaging) else payload


def execute_admin(request, row, command, actor, inputs, cancelled, cache=None):
    if command not in admin_options(request, row, actor, actor):
        raise ValueError("Invalid reviewed administration command")
    v = validated_fields(row, command, inputs)
    b = row.reviewed
    if command in ("sync_version", "sync_import", "sync_build", "sync_continue"):
        if request.view != "setup_sync_recipes" or len(request.adoption_receipt) != 2:
            raise ValueError("Invalid reviewed synchronization")
        from launchpad_desktop.packaging_draft import apply_sync_version, request_sync_import, request_sync_build, continue_sync_build
        sha, draft = request.adoption_receipt
        if command == "sync_version":
            return apply_sync_version(actor, draft, sha, b, cancelled)
        if command == "sync_import":
            if not v["component"]:
                raise ValueError("Import selection required")
            return request_sync_import(actor, draft, sha, b, int(v["component"]), cancelled, cache=cache)
        if not v["series"]:
            raise ValueError("Ubuntu series required")
        if command == "sync_continue":
            return continue_sync_build(actor, draft, sha, b, v["series"], cancelled, cache=cache).message
        return request_sync_build(actor, draft, sha, b, v["series"], cancelled, cache=cache)
    if command == "assistant_setup_confirm":
        return start_package_setup(actor, b, cache, cancelled).message
    if command == "assistant_setup_advance":
        return run_package_setup(actor, b.progress.job_id, cache, cancelled, actor=request.github_account).message
    if command == "assistant_setup_cancel":
        cache.cancel_package_setup(actor, b.progress.job_id)
        return "Paketierungsauftrag angehalten; vorhandene Ressourcen bleiben erhalten."
    if command.startswith("assistant_"):
        step = command.removeprefix("assistant_")
        if step == "repository":
            payload = (v["description"], v["private"], v["auto_init"])
        elif step == "project":
            payload = (v["title"], v["summary"], v["description"])
        elif step == "import":
            payload = None
        elif step == "recipe":
            if not v["text"].strip():
                raise ValueError("Recipe text required")
            payload = CreateRecipe(b.plan.recipe_name, v["text"], v["archive"],
                                   RecipeSettings(v["description"], v["daily"], tuple(sorted(set(v["series"])))))
        elif step == "build":
            payload = (v["archive"], v["series"])
        else:
            raise ValueError("Unknown assistant step")
        return execute_project_step(b.account, (b.plan, step, payload), cancelled)
    if command == "copy_batch":
        if cache is None:
            raise RuntimeError("Copy history unavailable")
        if actor != b.owner:
            raise ValueError("Copy owner mismatch")
        selected = tuple(b.sources[int(i)] for i in dict.fromkeys(v["packages"]))
        requests = batch_requests(b.ppa, selected, v["archive"], v["series"], v["binaries"])
        outcomes = copy_batch(actor, requests, cancelled, cache,
                              lambda *_: None, summarize_failure)
        lines = ["Processed / Ausgewertet: " + str(len(outcomes)) + " (not atomic / nicht atomar)"]
        for item in outcomes:
            r = item.request
            lines.append(f"{r.name} · {r.version} · {r.from_series}/{r.from_pocket} → {r.target}/{r.to_series}/Release\n"
                         + item.state + (" · " + item.note if item.note else ""))
        return "\n\n".join(lines)
    if command in ("copy_package", "compare_copy"):
        source = b.source
        copy = CopyRequest(b.ppa, v["archive"], source.name, source.version, source.series,
                           v["series"], source.pocket, v["binaries"])
        if command == "compare_copy":
            return copy_report(compare_publications(b.owner, copy, cancelled))
        if cache is None:
            raise RuntimeError("Copy history unavailable")
        previous = next((r for r in cache.load_copies(actor) if r.request == copy), None)
        result = submit_copy(actor, copy, cancelled, cache, previous)
        cache.save_copy(actor, result)
        return copy_summary(result)
    if command == "check_copy":
        if cache is None:
            raise RuntimeError("Copy history unavailable")
        result = check_copy(actor, b, cancelled)
        cache.save_copy(actor, result)
        return copy_report(result)
    if command == "remove_source":
        if not v["confirm"] or not v["comment"].strip():
            raise ValueError("Removal confirmation and reason required")
        return "Publication removal: " + remove_publication(actor, (b.ppa, b.source, v["comment"].strip()), cancelled)
    if command == "create_ppa":
        result = create_ppa(actor, (v["name"].strip(), v["title"].strip(), v["description"]), cancelled)
    elif command == "save_ppa":
        desired = PPASettings(v["title"].strip(), v["description"], v["publish"], v["build_debug"], v["publish_debug"])
        result = save_ppa(actor, (b, desired), cancelled)
    elif command == "save_architectures":
        result = save_architectures(actor, (b, tuple(v["architectures"])), cancelled)
    elif command in ("add_dependency", "priority_dependency", "remove_dependency"):
        action = command.split("_")[0]
        if action == "add":
            change = DependencyChange(b.name, b.link, action, v["dependency"].strip(),
                                      v["pocket"].strip(), v["component"].strip(), int(v["priority"]))
        else:
            change = DependencyChange(b.name, b.link, action, row.dependency[0],
                                      priority=int(v["priority"]) if action == "priority" else 500,
                                      previous=row.dependency)
        result = change_dependency(actor, change, cancelled)
    elif command == "save_recipe_text":
        result = save_recipe_text(actor, (b.details.link, b.details.text, v["text"]), cancelled)
    elif command == "set_recipe_target":
        result = set_recipe_target(actor, (b.details.link, b.details.current_target, v["archive"]), cancelled)
    elif command == "save_recipe_settings":
        desired = RecipeSettings(v["description"], v["daily"], tuple(sorted(set(v["series"]))))
        save_recipe_settings(actor, (b.config, desired), cancelled)
        result = b.config.name
    elif command == "create_recipe":
        if not v["name"].strip() or not v["text"].strip() or (v["daily"] and (not v["archive"] or not v["series"])):
            raise ValueError("Recipe name/text and daily target/series required")
        desired = RecipeSettings(v["description"], v["daily"], tuple(sorted(set(v["series"]))))
        result = create_recipe(actor, CreateRecipe(v["name"].strip(), v["text"], v["archive"], desired), cancelled)
    elif command == "request_recipe_build":
        link, state = request_recipe_build(actor, (b.details.link, v["archive"], v["series"]), cancelled)
        return "Build requested / Build angefordert: " + link + " · " + state
    elif command == "create_import":
        if not v["name"].strip():
            raise ValueError("Import name required")
        info = create_import(actor, CreateImport(request.value, v["name"].strip(), v["url"].strip()), cancelled)
        result = info.name
    elif command == "request_import":
        info = request_import(actor, b, cancelled)
        return "Import request / Importauftrag: " + info.outcome + " · " + info.details.review_status
    else:
        raise ValueError("Unknown administration command")
    return "Confirmed / Bestätigt: " + str(result)
