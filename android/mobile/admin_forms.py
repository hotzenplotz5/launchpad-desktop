"""Mobile form presentation and dispatch; all remote operations remain in the core."""
from dataclasses import dataclass
import json

from launchpad_desktop.launchpad import DetailPage, DetailRow, read_recipe_details, set_recipe_target
from launchpad_desktop.ppa_admin import PPAInfo, PPASettings, read_ppa, create_ppa, save_ppa
from launchpad_desktop.ppa_build_config import ArchitectureInfo, DependencyChange, read_architectures, save_architectures, change_dependency
from launchpad_desktop.recipe_admin import (
    RecipeConfig, RecipeSettings, CreateRecipe, CreateImport, ImportDetails, RecipeOptions,
    recipe_config, recipe_options, create_recipe, save_recipe_settings, read_import, request_import, create_import,
)
from launchpad_desktop.operations import save_recipe_text, request_recipe_build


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


def page(title, rows, summary=""):
    return DetailPage(title, ("Field", "Value"), tuple(rows), 0, False, summary)


def row(name, value, reviewed=None, commands=(), target="", dependency=None):
    return AdminRow((name, str(value)), reviewed=reviewed, commands=commands, target=target, dependency=dependency)


def admin_page(request, cancelled):
    kind, view, value = request.kind, request.view, request.value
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
                            ("priority_dependency", "remove_dependency"), value, dep) for dep in info.dependencies)
        else:
            rows.append(row("Dependencies", "Unavailable"))
        return page(value, rows, "More dependencies available" if info.dependencies_more else "")
    if kind == "recipe" and view == "recipe_details":
        details = read_recipe_details(request.lp_account, value, cancelled)
        config = recipe_config(request.lp_account, value, cancelled)
        review = RecipeReview(details, config)
        return page(details.name, [
            row("Recipe", details.text, review, ("save_recipe_text",), value),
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


def admin_options(request, row, actor):
    if not isinstance(row, AdminRow) or not actor or actor != request.lp_account:
        return []
    if request.kind == "ppa" and request.value.split("/", 1)[0] != actor:
        return []
    if request.kind == "account" and request.value != actor:
        return []
    return list(row.commands)


def field(key, en, de, kind="text", value="", choices=()):
    return {"key": key, "en": en, "de": de, "kind": kind, "value": value,
            "choices": [{"value": v, "label": label} for v, label in choices]}


def options(values, names=False):
    return [(v.name if names else v.link, v.name) for v in values]


def form_fields(row, command):
    if not isinstance(row, AdminRow):
        return []
    b = row.reviewed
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
        return [field("text", "Recipe text", "Rezepttext", "multiline", b.details.text)]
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


def execute_admin(request, row, command, actor, inputs, cancelled):
    if command not in admin_options(request, row, actor):
        raise ValueError("Invalid reviewed administration command")
    v = validated_fields(row, command, inputs)
    b = row.reviewed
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
