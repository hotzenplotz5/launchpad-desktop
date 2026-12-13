"""Read-only, bounded presentation of proven package observations.

An entry is a repository or recipe, not necessarily a published package.
Stale observations remain visible, but do not count as confirmed current.
"""
from .package_refresh import package_list_category


def overview_entries(page, kind, limit=4):
    if page is None:
        return []
    statuses = {key: (state, checked, stale) for key, state, checked, stale in page.package_statuses}
    rejected = set(page.package_upload_rejections)
    result = []
    for row in page.rows:
        key = row.github_name if kind == "github" else row.recipe_link
        if not key or not row.cells:
            continue
        state, checked, stale = statuses.get(key, ("unchecked", "", False))
        result.append(dict(key=key, name=row.cells[0], state=state,
                           category=package_list_category(state), checked=checked, stale=bool(stale),
                           uploadRejected=key in rejected,
                           ppa=row.cells[1] if kind != "github" and len(row.cells) > 1 else "",
                           private=kind == "github" and len(row.cells) > 4 and row.cells[4] == "Privat"))
        if limit is not None and len(result) >= limit:
            break
    return result


def package_task_categories(category, stale=False, upload_rejected=False):
    """Shared loaded-inventory tasks, not authority to perform an action.

    A stale update/current observation needs a new check. Last-known problems
    and running builds remain discoverable even when their status needs checking.
    """
    known = ("package_current", "available", "building", "failed")
    primary = category if not stale and category in known else "unknown"
    tasks = [primary]
    if category in ("building", "failed", "setup") and category != primary:
        tasks.append(category)
    if upload_rejected and "failed" not in tasks:
        tasks.append("failed")
    return tuple(tasks)


def overview_counts(entries):
    result = dict(total=0, package_current=0, available=0, building=0, failed=0, unknown=0)
    for entry in entries:
        result["total"] += 1
        for category in package_task_categories(entry["category"], entry["stale"], entry.get("uploadRejected", False)):
            if category in result:
                result[category] += 1
    return result


def overview_page_counts(page, kind, stale=False):
    """Count all rows already fetched, without another provider request."""
    entries = overview_entries(page, kind, limit=None)
    if stale:
        entries = [dict(entry, stale=True) for entry in entries]
    return dict(overview_counts(entries), partial=bool(page and page.has_next))


def stale_overview_group(previous, error):
    """Keep the last observed problem/build counts, even outside the preview."""
    counts = previous.get("counts", {})
    if counts:
        counts = dict(counts, package_current=0, available=0, unknown=counts["total"])
    return dict(previous, error=error, counts=counts,
                entries=[dict(entry, stale=True) if "state" in entry else entry
                         for entry in previous["entries"]])


def read_recipe_inventory(account, cache, cancelled, max_pages=20):
    """Explicit, cancellable metadata inventory; never compare every recipe."""
    from dataclasses import replace
    from .launchpad import Cancelled, PAGE_SIZE, list_public_recipes
    from .package_refresh import with_cached_team_statuses
    rows = {}
    first = None
    page = None
    for offset in range(0, max_pages * PAGE_SIZE, PAGE_SIZE):
        if cancelled.is_set():
            raise Cancelled()
        page = list_public_recipes(account, offset, cancelled)
        if first is None:
            first = page
        if page.offset != offset:
            raise ValueError("Unexpected recipe inventory page offset")
        for row in page.rows:
            if row.recipe_link:
                rows[row.recipe_link] = row
        if not page.has_next:
            break
    if first is None or cancelled.is_set():
        raise Cancelled()
    return with_cached_team_statuses(cache, account,
        replace(first, rows=tuple(rows.values()), has_next=page.has_next))


def merge_recipe_preview(previous, fresh):
    """Retain a wider observed inventory only while its first page matches."""
    from dataclasses import replace
    if previous is None or len(previous.rows) <= len(fresh.rows) or not fresh.has_next:
        return fresh
    keys = tuple(row.recipe_link for row in fresh.rows)
    if keys != tuple(row.recipe_link for row in previous.rows[:len(keys)]):
        return fresh
    statuses = tuple(s for s in previous.package_statuses if s[0] not in keys)
    return replace(previous, rows=fresh.rows + previous.rows[len(keys):],
                   package_statuses=fresh.package_statuses + statuses,
                   package_upload_rejections=fresh.package_upload_rejections + tuple(
                       key for key in previous.package_upload_rejections if key not in keys))


def read_overview(account, github, team, cache, cancelled, authenticated=False, full_inventory=False, expanded=False):
    """Normally one page per group; explicit recipe inventory is bounded."""
    from .application import error_summary
    from .git_discovery import github_repositories, launchpad_teams
    from .launchpad import Cancelled, list_public_recipes
    from .package_refresh import with_cached_package_statuses, with_cached_team_statuses
    result = []
    requests = []
    if github:
        requests.append(("github", github, lambda: with_cached_package_statuses(
            cache, account, github_repositories(github, 0, cancelled, recent=True, authenticated=authenticated))))
    if account:
        requests.append(("recipes", account, lambda: read_recipe_inventory(account, cache, cancelled)
                         if full_inventory else with_cached_team_statuses(
            cache, account, list_public_recipes(account, 0, cancelled))))
        requests.append(("memberships", account, lambda: launchpad_teams(account, 0, cancelled)))
    if team:
        requests.append(("team", team, lambda: with_cached_team_statuses(
            cache, team, list_public_recipes(team, 0, cancelled))))
    for kind, owner, reader in requests:
        if cancelled.is_set():
            raise Cancelled()
        try:
            page = reader()
            entries = ([dict(key=row.project_name, name=row.project_name) for row in page.rows if row.project_name]
                       if kind == "memberships" else overview_entries(page, kind, limit=None if expanded else 4))
            more = page.has_next or len(page.rows) > len(entries)
            result.append(dict(kind=kind, owner=owner, entries=entries, more=more, error="",
                               authenticated=kind == "github" and authenticated,
                               choices=([row.github_name for row in page.rows if row.github_name] if kind == "github" else []),
                               counts=overview_page_counts(page, kind) if kind != "memberships" else {}))
        except Cancelled:
            raise
        except Exception as exc:
            result.append(dict(kind=kind, owner=owner, entries=[], more=False, error=error_summary(exc),
                               authenticated=kind == "github" and authenticated))
    return result


def project_recipe_page(account, name, recipes, offset, cancelled, cache=None, ppas=()):
    """Exact selected own recipe links, independent of the GitHub inventory."""
    from .application import error_summary
    from .launchpad import Cancelled, DetailPage, PAGE_SIZE, public_session, _api_link, recipe_list_row
    prefix = "https://api.launchpad.net/devel/~" + account.casefold() + "/+recipe/"
    archives = {"https://api.launchpad.net/devel/~" + owner + "/+archive/ubuntu/" + ppa
                for owner, ppa in (value.split("/", 1) for value in ppas)}
    refs = tuple(dict.fromkeys(recipes))
    rows, errors = [], []
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    person = lp.people[account]
    for ref in refs[offset:offset + PAGE_SIZE]:
        if cancelled.is_set():
            raise Cancelled()
        try:
            if not ref.startswith(prefix) or "/" in ref[len(prefix):]:
                raise ValueError("Recipe outside selected owner")
            recipe = lp.load(_api_link(ref))
            if recipe.self_link != ref or recipe.owner_link != person.self_link:
                raise ValueError("Recipe identity changed")
            row = recipe_list_row(recipe)
            if archives and row.archive_link not in archives:
                errors.append(row.cells[0] + ": Ziel-PPA nicht in der Projektauswahl")
                continue
            rows.append(row)
        except Cancelled:
            raise
        except Exception as exc:
            errors.append(ref.rsplit("/", 1)[-1] + ": " + error_summary(exc))
    if cancelled.is_set():
        raise Cancelled()
    page = DetailPage(name + " · Launchpad", ("Rezept", "Daily-Ziel-PPA", "Daily", "Versionsmuster", "Geändert"),
                      tuple(rows), offset, offset + PAGE_SIZE < len(refs),
                      "Ausgewählte Projektrezepte" + ("\n" + "\n".join(errors) if errors else ""))
    # An account-wide cached recipe state may refer to a previous archive.
    # The scoped list starts with fresh read-only comparisons.
    return page


def project_launchpad_choices(page, owner):
    """Only real recipe IDs and their observed canonical archive references."""
    prefix = "https://api.launchpad.net/devel/~"
    result = []
    for row in page.rows if page else ():
        if not row.recipe_link or not row.cells:
            continue
        ppa = ""
        if row.archive_link.startswith(prefix):
            parts = row.archive_link[len(prefix):].split("/")
            if len(parts) == 4 and parts[1:3] == ["+archive", "ubuntu"]:
                ppa = parts[0] + "/" + parts[3]
        result.append(dict(key=row.recipe_link, name=row.cells[0], ppa=ppa))
    return result


def home_recipe_checks(groups, limit=8, force=False):
    """Bounded selection from actual loaded own recipes; no team-wide scan."""
    group = next((g for g in groups if g["kind"] == "recipes" and not g["error"]), None)
    if group is None:
        return ()
    return tuple((group["owner"], entry["key"]) for entry in group["entries"]
                 if force or entry["stale"] or entry["state"] in ("unchecked", "unknown"))[:limit]


def home_recipe_observation(group, review):
    """Merge a real comparison result without inventing target evidence."""
    from .package_refresh import package_source_states, review_upload_rejection
    rejected = review_upload_rejection(review, review.github)
    entries = []
    for entry in group["entries"]:
        if entry["key"] == review.github:
            entries.append(dict(entry, state=review.state, checked=review.checked_at or entry["checked"],
                                category=package_list_category(review.state), stale=not bool(review.checked_at),
                                uploadRejected=(entry.get("uploadRejected", False) if rejected is None else rejected),
                                evidence=review.page.summary, targets=package_source_states(review)))
        else:
            entries.append(entry)
    return dict(group, entries=entries, counts=dict(overview_counts(entries), partial=group["more"]))


def project_repository_reviews(account, github, cancelled, cache=None, *, discovery=None, progress=None, known_only=False):
    """Reuse exact verified recipe mappings, checking each observed recipe independently."""
    from .application import error_summary
    from dataclasses import replace
    from .launchpad import Cancelled, DetailPage, PAGE_SIZE, RecipeChanged
    from .repository_links import account_recipe_matches
    from .package_refresh import compare_repository, compare_team_recipe, RepositoryComparison, RefreshRow

    def unknown(message, hint=None, state="unknown"):
        return RepositoryComparison(github, DetailPage(github, (), (), 0, False, message), state, recipe_hint=hint)

    try:
        if discovery is None:
            matches, complete, note = account_recipe_matches(account, github, cancelled, full_inventory=True)
        else:
            index, complete, note = discovery
            matches = index.get(github.casefold(), ())
        if cancelled.is_set():
            raise Cancelled()
        if not matches:
            if discovery is not None:
                # No per-repository full rescan or fallback path probes after
                # the shared project inventory, even when it was incomplete.
                state = "unmapped" if complete else "unknown"
                detail = ("Kein zugeordnetes eigenes Basisrezept im geprüften Kontobestand." if complete
                          else "Paketzuordnung nicht vollständig geprüft.")
                return (replace(unknown(note + " · " + detail, state=state), discovery_complete=complete),)
            result = compare_repository(account, ("", github), cancelled, cache=cache)
            if not complete and result.state == "unmapped":
                return (unknown(note + " · Paketzuordnung nicht vollständig geprüft."),)
            return (replace(result, discovery_complete=complete),)
        reviews = []
        hints = {r.recipe_link: r for r in matches if r.recipe_link}
        keys = tuple(hints)
        for key in keys[:PAGE_SIZE]:
            if cancelled.is_set():
                raise Cancelled()
            try:
                if progress is not None:
                    progress(hints[key].cells[0] if hints[key].cells else key.rsplit("/", 1)[-1])
                # Discovery already supplied the exact base and GitHub identity.
                # review_recipe validates both again, so the preliminary team
                # metadata read would only duplicate those provider requests.
                selection = ((hints[key].repository_link, github) if hints[key].repository_link else None)
                result = compare_team_recipe(account, key, cancelled, cache=cache,
                    **({"known_selection": selection} if selection else {}))
                if any(row.reviewed.github.casefold() != github.casefold() for row in result.page.rows
                       if isinstance(row, RefreshRow) and row.reviewed):
                    reviews.append(unknown("Rezeptzuordnung hat sich geändert.", hints[key], "recipe_error"))
                else:
                    reviews.append(replace(result, recipe_hint=hints[key]))
            except Cancelled:
                raise
            except RecipeChanged as exc:
                reviews.append(unknown(str(exc), hints[key], "recipe_error"))
            except Exception as exc:
                from .package_refresh import package_read_error
                reviews.append(unknown("Paketprüfung: " + package_read_error(exc), hints[key]))
        if (not complete and not known_only) or len(keys) > PAGE_SIZE:
            reviews.append(unknown(note + " · Weitere Rezeptziele nicht vollständig geprüft."))
        return tuple(replace(review, discovery_complete=complete and len(keys) <= PAGE_SIZE) for review in reviews)
    except Cancelled:
        raise
    except Exception as exc:
        return (unknown(error_summary(exc)),)


def project_known_recipe_index(refs, observations):
    """Reuse exact observed recipe identities only for a scoped readback."""
    index = {}
    for github in refs:
        hints = {r.recipe_hint.recipe_link: r.recipe_hint
                 for r in observations.get(github.casefold(), ())
                 if r.recipe_hint and r.recipe_hint.recipe_link}
        if not hints:
            return None
        index[github.casefold()] = tuple(hints.values())
    return index


def merge_project_reviews(previous, fresh):
    """Keep earlier recipe targets on incomplete reads, never as actionable."""
    from dataclasses import replace
    from .package_refresh import RefreshRow
    def key(review):
        return review.recipe_hint.recipe_link if review.recipe_hint else ""
    def stale(review, reason):
        rows = tuple(replace(row, reviewed=replace(row.reviewed, state="unknown",
                     recipe_check="stale", build_history="", evidence="Letzter Stand (veraltet): "
                     + row.reviewed.evidence + "\n" + reason))
                     if isinstance(row, RefreshRow) and row.reviewed else row
                     for row in review.page.rows)
        return replace(review, state="unknown", discovery_complete=False,
                       page=replace(review.page, rows=rows, summary=reason))
    old = {key(r): r for r in previous if key(r)}
    result = []
    for review in fresh:
        prior = old.pop(key(review), None)
        if prior and review.state == "unknown" and not any(
                isinstance(row, RefreshRow) and row.reviewed for row in review.page.rows):
            result.append(stale(prior, review.page.summary))
        else:
            result.append(review)
    if not fresh or not all(r.discovery_complete for r in fresh):
        reason = "Rezeptbestand nicht erneut vollständig bestätigt."
        for review in old.values():
            result.append(stale(review, reason))
    return tuple(result)


def project_monitor_sources(repositories, observations):
    """Only known sources with ongoing or requested work; never a discovery scan."""
    refs = []
    for row in project_package_rows(repositories, observations):
        github, _, _, _, _, target, _, _ = row
        if not target or target.state == "diverged":
            continue
        receipt = target.build_receipt
        from .build_management import FAILED_BUILD_STATES
        # A previous unrelated failure cannot settle a new explicit request.
        receipt_open = bool(receipt and receipt[0] in ("accepted", "unconfirmed")
                            and target.requested_build_state not in FAILED_BUILD_STATES)
        if target.state == "failed" and not receipt_open:
            continue
        if target.state == "package_current" and not (
                target.binary_publication_state == "waiting" or
                (target.binary_publication_state == "unknown" and receipt and receipt[0] in ("accepted", "unconfirmed"))):
            continue
        pending = (target.state in ("import_waiting", "building") or
                   target.binary_build_state == "building" or target.binary_publication_state == "waiting" or
                   receipt_open)
        if pending and github not in refs and project_known_recipe_index((github,), observations) is not None:
            refs.append(github)
    return tuple(refs)


def project_actionable_targets(repositories, observations):
    from .package_refresh import ACTIONABLE
    return tuple(dict.fromkeys(row[5] for row in project_package_rows(repositories, observations)
                               if row[5] and row[5].state in ACTIONABLE))


def project_package_rows(repositories, observations):
    """Stable rows with observed archive/recipe identity even on failed reads."""
    from .package_refresh import RefreshRow, ACTIONABLE
    rows = []
    for repo in repositories:
        if repo.endswith("/*"):
            continue
        reviews = observations.get(repo.casefold())
        if reviews is None:
            rows.append((repo, "—", "—", "—", "unchecked", None, "", ""))
            continue
        seen = set()
        for review in reviews:
            targets = [row.reviewed for row in review.page.rows if isinstance(row, RefreshRow) and row.reviewed]
            if not targets:
                hint = review.recipe_hint
                name = hint.cells[0] if hint and hint.cells else "—"
                archive = (hint.archive_link or (hint.cells[3] if len(hint.cells) > 3 else "")) if hint else ""
                rows.append((repo, name, archive or "—", "—", review.state, None, review.page.summary,
                             hint.recipe_link if hint else ""))
            for t in targets:
                key = (t.recipe, t.archive, t.series)
                if key in seen:
                    continue
                seen.add(key)
                state = "available" if t.state in ACTIONABLE else t.state
                if state == "package_current" and t.binary_publication_state in ("waiting", "unknown"):
                    state = "publishing" if t.binary_publication_state == "waiting" else "publication_unknown"
                exact_built = t.state == "package_current" and t.binary_build_state == "built"
                if t.build_history == "failed" and state != "building" and not exact_built and t.state not in ("import_available", "import_waiting"):
                    state = "failed"
                elif t.build_history == "never" and state not in ("package_current", "building", "failed"):
                    state = "not_built"
                elif t.build_history == "no_success" and state not in ("package_current", "building", "failed"):
                    state = "no_success"
                rows.append((repo, t.name + (" · " + t.publication_version_label if t.publication_version_label else ""),
                             t.archive, t.series.rstrip("/").rsplit("/", 1)[-1],
                             state, t, t.evidence, t.recipe))
    return rows


PROJECT_TASK_CATEGORIES = ("failed", "available", "pending", "current", "unknown", "github_only")


def project_task_category(row, github_only=()):
    """Classify the existing observed target, not a new inference about a build.

    A retained stale target or unverified publication never counts as current.
    GitHub-only intent is honored only when the existing policy check confirmed it.
    """
    repo, _, _, _, state, target, _, _ = row
    if target and target.recipe_check == "stale":
        return "unknown"
    if not target and state in ("github_only", "unmapped") and repo.casefold() in github_only:
        return "github_only"
    if state == "github_only":
        return "github_only"
    if state in ("failed", "recipe_error"):
        return "failed"
    if state in ("available", "not_built", "no_success"):
        return "available"
    if state in ("building", "publishing", "import_waiting"):
        return "pending"
    if state == "package_current" and target and target.binary_publication_state == "observed":
        return "current"
    return "unknown"


def project_task_categories(row, github_only=()):
    """A pending update and an observed upload problem can coexist."""
    from .package_refresh import observed_upload_rejection
    primary = project_task_category(row, github_only)
    if primary != "failed" and observed_upload_rejection(row[5]):
        return (primary, "failed")
    return (primary,)


def project_task_rows(rows, *, category="", archive="", series="", query="", github_only=()):
    """Filter only observed project rows. Empty filters mean all, not a scan."""
    needle = query.strip().casefold()
    return tuple(row for row in rows
                 if (not category or category in project_task_categories(row, github_only))
                 and (not archive or row[2] == archive)
                 and (not series or row[3] == series)
                 and (not needle or needle in " ".join((row[0], row[1], row[2], row[3])).casefold()))


def project_task_counts(rows, github_only=()):
    counts = dict.fromkeys(PROJECT_TASK_CATEGORIES, 0)
    for row in rows:
        for category in project_task_categories(row, github_only):
            counts[category] += 1
    return counts


def project_compatibility_matrix(rows):
    """Only observed exact-source binary relations; missing cells are unknown.

    One row per existing project target (including unconfirmed mappings).
    Multiple attempts on the same architecture are shown separately, not ranked.
    Build success and aggregate publication coverage remain distinct.
    """
    architectures = set()
    result = []
    for row in rows:
        target = row[5]
        grouped = {}
        if (target and target.recipe_check != "stale" and target.github_sha
                and target.published_sha == target.github_sha and target.source_publication_link):
            for arch, state, link in target.binary_builds:
                if arch and state and link:
                    architectures.add(arch)
                    grouped.setdefault(arch, []).append((state, link))
        result.append((row, {arch: tuple(dict.fromkeys(values)) for arch, values in grouped.items()}))
    return tuple(sorted(architectures)), tuple(result)


def project_failure_candidates(rows):
    """Only current exact-source binary failures; no historical recipe guesses."""
    candidates = {}
    for row in rows:
        t = row[5]
        if (not t or t.recipe_check == "stale" or not t.github_sha
                or t.published_sha != t.github_sha or not t.source_publication_link
                or t.binary_build_state != "failed" or row[4] != "failed"):
            continue
        observed = {(arch, state, link) for arch, state, link in t.binary_builds}
        for build in t.failed_builds:
            if (build.kind == "binary" and build.log_url.startswith("https://")
                    and (build.architecture, build.state, build.link) in observed):
                context = (t.github, t.recipe, t.archive, t.series, t.github_sha,
                           t.source_publication_link, t.published_version)
                candidates.setdefault(build.link, (context, build))
    return tuple(candidates.values())


def activity_failure_candidates(page, indices):
    """Use only the displayed current-build snapshot, not historical rows."""
    from .build_management import FailedBuild, FAILED_BUILD_STATES
    if not page or not page.dashboard_metrics or not page.dashboard_metrics.current:
        return ()
    candidates = {}
    for index in indices:
        if type(index) is not int or not 0 <= index < len(page.rows):
            continue
        row = page.rows[index]
        if (row.build_kind != "binary" or not row.build_link or len(row.cells) != 7
                or not row.log_url.startswith("https://")):
            continue
        name, version, series, architecture, state, _, archive = row.cells
        if not all((name, version, series, architecture, archive)) or state not in FAILED_BUILD_STATES or state == "Cancelled build":
            continue
        # A current binary attempt does not establish a Git SHA or a source
        # publication identity. Keep it separate even if its log matches.
        context = (name, "", archive, series, "", "", version)
        candidates.setdefault(row.build_link, (context, FailedBuild(
            "binary", row.build_link, row.log_url, state, architecture)))
    return tuple(candidates.values())


def failure_signature_summary(signature, german):
    """Reuse the existing plain-language log diagnosis for stored evidence."""
    from .launchpad import BuildLogFinding, LogPreview, build_log_problem_summary
    missing, findings = [], {}
    for code, line in signature:
        if code == "missing_install":
            missing.append(line)
        else:
            findings.setdefault(code, []).append((len(findings.get(code, ())) + 1, line))
    return build_log_problem_summary(LogPreview("", False, tuple(missing), tuple(
        BuildLogFinding(code, tuple(lines)) for code, lines in findings.items())), german)


def failure_log_signature(preview):
    """Match concrete messages, not just error categories; incomplete logs stay separate."""
    import re
    if preview.truncated:
        return ()
    evidence = []
    for path in preview.missing_install_files:
        evidence.append(("missing_install", path.strip()))
    for finding in preview.findings:
        for _, line in finding.evidence:
            # Whitespace only: retain identifiers, versions, paths and source locations.
            normalized = re.sub(r"[ \t]+", " ", line.strip())
            if normalized:
                evidence.append((finding.code, normalized))
    return tuple(sorted(set(evidence)))


def group_project_failures(candidates, cancelled, *, limit=12, reader=None):
    """Explicit, bounded read-only log comparison. Never authorize a repair."""
    from .launchpad import Cancelled, read_public_log
    reader = reader or read_public_log
    candidates = tuple(candidates)
    groups, unresolved = {}, []
    for context, build in candidates[:limit]:
        if cancelled.is_set():
            raise Cancelled()
        try:
            signature = failure_log_signature(reader(build.log_url, cancelled))
        except Cancelled:
            raise
        except Exception as exc:
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            unresolved.append((context, build, "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__))
            continue
        if not signature:
            unresolved.append((context, build, "No complete concrete log signature"))
            continue
        identity = "" if context[4] and context[5] else build.link
        groups.setdefault((context, signature, identity), []).append(build)
    if cancelled.is_set():
        raise Cancelled()
    return (tuple((context, signature, tuple(builds)) for (context, signature, _), builds in groups.items()),
            tuple(unresolved), max(0, len(candidates) - limit))


def project_package_groups(rows):
    """Group by canonical archive, never by display name or a guessed recipe."""
    groups = {}
    for row in rows:
        groups.setdefault(row[2], []).append(row)
    return [(archive, sorted(entries, key=lambda row: (row[0].casefold(), row[7], row[3])))
            for archive, entries in sorted(groups.items(), key=lambda item: (item[0] == "—", item[0].casefold()))]


def project_recipe_check(row):
    """Only the verified base and target are checked, not intended policy or extra recipe branches."""
    target = row[5]
    if row[4] == "recipe_error":
        return "Rezept prüfen"
    if target:
        return {
            "base_target_confirmed": "Basis / Ziel bestätigt",
            "base_ref_unverified": "Basis-Ref offen",
            "github_ref_unverified": "GitHub-Ref offen",
            "launchpad_ref_unverified": "Import-Ref offen",
            "target_unverified": "Zielprüfung offen",
            "stale": "Letzter Stand · veraltet",
        }.get(target.recipe_check, "Nicht bestätigt")
    return "Nicht bestätigt" if row[7] else "—"


def project_correction_action(state, recipe_link, diagnostic):
    """Choose a read/assist action, never an implicit remote mutation."""
    if state == "github_only":
        return ""
    if recipe_link and (state == "recipe_error" or diagnostic == "Soll-Abweichung"):
        return "recipe_editor"
    if state == "unmapped" and not recipe_link:
        return "assistant"
    if state in ("unknown", "unchecked"):
        return "recheck"
    if recipe_link and diagnostic not in ("Basis / Ziel bestätigt", "Soll bestätigt"):
        return "recheck"
    return ""


def project_package_counts(rows):
    return (len({row[7] for row in rows if row[7]}),
            len({row[2] for row in rows if row[2] != "—"}))


def project_archive_label(archive):
    if archive == "—":
        return "Ohne bestätigtes PPA"
    return archive.split("/+archive/ubuntu/", 1)[-1] + " · " + archive.split("/~", 1)[-1].split("/", 1)[0] if "/+archive/ubuntu/" in archive else archive


def archive_policy_name(link):
    prefix = "https://api.launchpad.net/devel/~"
    if link.startswith(prefix):
        parts = link[len(prefix):].split("/")
        if len(parts) == 4 and parts[1:3] == ["+archive", "ubuntu"]:
            return parts[0] + "/" + parts[3]
    return ""


def project_assistant_defaults(rules, github):
    """Prefill only unambiguous user-defined expectations, not inferred resources."""
    relevant = [r for r in rules if r.repository.casefold() == github.casefold() and r.mode == "package"]
    recipes = {r.recipe for r in relevant}
    archives = {r.ppa for r in relevant}
    branches = {r.branch for r in relevant if r.branch}
    if not relevant or len(recipes) != 1 or len(archives) != 1:
        return "", "", (), ""
    return (next(iter(recipes)), next(iter(archives)),
            tuple(sorted({r.series for r in relevant})),
            next(iter(branches)) if len(branches) == 1 else "")


def observed_package_expectations(rows):
    """Offer verified observed targets as an explicit user-confirmed starting point."""
    from .project_profiles import PackageExpectation
    result = []
    for row in rows:
        t = row[5]
        if t and t.recipe_check == "base_target_confirmed" and archive_policy_name(t.archive):
            rule = PackageExpectation(row[0], "package", t.name, archive_policy_name(t.archive), row[3], t.branch)
            if rule not in result:
                result.append(rule)
    return tuple(result)


def project_policy_results(rules, observations):
    """Separate desired topology from build currency; absence needs complete discovery."""
    from .package_refresh import RefreshRow
    results = []
    for rule in rules:
        reviews = observations.get(rule.repository.casefold(), ())
        complete = bool(reviews) and all(r.discovery_complete for r in reviews)
        targets = [row.reviewed for review in reviews for row in review.page.rows
                   if isinstance(row, RefreshRow) and row.reviewed]
        hints = [review.recipe_hint for review in reviews if review.recipe_hint]
        if rule.mode == "github_only":
            if targets or hints or any(r.page.rows for r in reviews):
                state, detail = "abweichung", "Launchpad-Rezept gefunden, obwohl nur GitHub erwartet."
            elif complete and all(r.state == "unmapped" for r in reviews):
                state, detail = "ok", "Nur GitHub vorgesehen."
            else:
                state, detail = "offen", "Paketfreiheit nicht vollständig bestätigt."
        else:
            matching = [t for t in targets if t.name == rule.recipe]
            hinted = [h for h in hints if h.cells and h.cells[0] == rule.recipe]
            exact = [t for t in matching if archive_policy_name(t.archive) == rule.ppa
                     and t.series.rstrip("/").rsplit("/", 1)[-1] == rule.series]
            if exact:
                if any(t.recipe_check == "base_target_confirmed" and (not rule.branch or t.branch == rule.branch) for t in exact):
                    state, detail = "ok", "Erwartetes Basis-/Paketierungsziel bestätigt."
                elif rule.branch and all(t.branch and t.branch != rule.branch for t in exact):
                    state, detail = "abweichung", "Branch erwartet: " + rule.branch + "; gefunden: " + ", ".join(sorted({t.branch for t in exact}))
                else:
                    state, detail = "offen", "Basis/Branch nicht vollständig bestätigt."
            elif matching:
                # A partially reviewed recipe may hide other series. Do not
                # infer absence of a target from a failed read.
                if complete and all(t.recipe_check == "base_target_confirmed" for t in matching) and not any(
                        r.recipe_hint and r.recipe_hint.cells and r.recipe_hint.cells[0] == rule.recipe and
                        not any(isinstance(row, RefreshRow) and row.reviewed for row in r.page.rows) for r in reviews):
                    state, detail = "abweichung", "Erwartetes PPA/Ubuntu-Ziel nicht gefunden."
                else:
                    state, detail = "offen", "PPA/Ubuntu-Ziel nicht vollständig geprüft."
            elif hinted:
                state, detail = "offen", "Rezept gefunden; Ziel oder Basis nicht bestätigt."
            elif complete and not any(r.state in ("unknown", "choose", "recipe_error") and not r.recipe_hint for r in reviews):
                state, detail = "abweichung", "Erwartetes Rezept nicht im zugeordneten Kontobestand gefunden."
            else:
                state, detail = "offen", "Rezeptbestand nicht vollständig bestätigt."
        results.append((rule, state, detail))
    return tuple(results)
