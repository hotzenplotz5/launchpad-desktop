"""Central German help texts and presentation metadata; no Qt or API dependency."""

NAV_HELP = (
    ("Dashboard", "Aktuelle Build- und Fehlerübersicht für die gewählte PPA."),
    ("PPAs / Pakete", "Quellpakete der gewählten PPA ansehen, vergleichen oder verwalten."),
    ("Rezepte", "Build-Rezepte, Daily-Einstellungen und Projektketten verwalten."),
    ("Binär-Builds", "Build-Zustände und Logs je Ubuntu-Serie und Architektur prüfen."),
    ("Binärpakete", "Veröffentlichte Binärpakete und ihren Publikationsstatus prüfen."),
    ("Kopieraufträge", "Status bereits angeforderter Paketkopien verfolgen."),
    ("Launchpad Git", "Launchpad-Projekte, Git-Repositories und Importe verwalten."),
    ("GitHub", "GitHub-Repositories, Branches und Actions verwalten."),
)

# Keep the existing provider-specific operations; only the navigation is split.
GIT_SCOPES = {
    6: (("Meine Projekte", "owned_projects"),
        ("Persönliche Repositories", "personal_repositories"),
        ("Repositories eines Projekts", "git_repositories")),
    7: (("Öffentliche Repositories", "github_repositories"),
        ("Repositories meines Kontos", "github_private_repositories")),
}

PPA_MODES = frozenset(("dashboard", "dashboard_multi", "sources", "builds", "binaries"))

MAIN_HELP = {
    "account": "Launchpad-Benutzername ohne ~. Enter lädt die öffentlichen PPAs des Kontos.",
    "button": "Kontodaten und öffentliche PPA-Liste neu laden.",
    "login_button": "Launchpad über OAuth verbinden; bei Bedarf öffnet sich die Freigabe im Browser.",
    "logout_button": "Lokal gespeicherte Launchpad-Anmeldung entfernen. Serverfreigabe bleibt bestehen.",
    "cancel_button": "Laufenden Anmeldevorgang abbrechen.",
    "project_assistant_button": "GitHub-Repository, Launchpad-Import und Rezept gemeinsam einrichten. Jeder Schreibschritt ist separat.",
    "table": "PPA anklicken, um die zur aktuellen Ansicht passenden Daten zu laden.",
    "open_button": "Quellpakete der ausgewählten PPA erneut laden.",
    "previous_button": "Vorherige Ergebnisseite laden.",
    "next_button": "Nächste Ergebnisseite laden, falls verfügbar.",
    "builds_button": "Binär-Builds der gewählten PPA mit den eingestellten Filtern laden.",
    "source_filter": "Exakten Paketnamen eingeben; Enter startet die gefilterte Abfrage.",
    "state_filter": "Build-Zustand filtern, z. B. Failed to build oder Dependency wait.",
    "binary_status": "Publikationsstatus filtern; ein erfolgreicher Build ist noch keine Veröffentlichung.",
    "git_scope": "Die Repository-Auswahl innerhalb des aktuellen Anbieters wechseln.",
    "github_owner": "Eigentümer öffentlicher Repositories; unabhängig vom verbundenen GitHub-Konto.",
    "git_search": "Nur die aktuell geladene Seite durchsuchen, keine globale Serversuche.",
    "git_project": "Exakten Launchpad-Projektnamen eingeben, nicht den GitHub-Repository-Namen.",
    "history_button": "Bisherige Recipe-Builds des gewählten Rezepts anzeigen.",
    "project_button": "Rezept, Import, GitHub-Quelle und Build-Referenzen nachvollziehen.",
    "project_refresh": "Die ausgewählte Projektkette erneut über die APIs prüfen.",
    "edit_button": "Rezepttext und Daily-Ziel-PPA des ausgewählten Rezepts ansehen oder bearbeiten.",
    "config_button": "Automatische Daily-Builds, Beschreibung und Ubuntu-Serien konfigurieren.",
    "create_button": "Ein neues Launchpad-Rezept mit eigenem Rezepttext und Ziel anlegen.",
    "manual_build": "Einen Recipe-Build für ein ausgewähltes Ziel und eine Serie anfordern.",
    "copy_package": "Quellpaket und optional Binärpakete in eine andere PPA oder Serie kopieren.",
    "copy_status": "Bereits angeforderte Paketkopien und ihren bestätigten Status ansehen.",
    "compare": "Quell- und Zielveröffentlichungen vergleichen, ohne Pakete zu kopieren.",
    "chain_button": "Von der exakten Quellpublikation zu ihren Binär-Builds und Binärpublikationen wechseln.",
    "chain_back": "Zur ursprünglichen Quellpaketseite zurückkehren.",
    "chain_refresh": "Die ausgewählte Paketkette erneut abfragen.",
    "remove": "Paketveröffentlichung nach ausdrücklicher Bestätigung aus der ausgewählten PPA entfernen.",
    "binary_refresh": "Binärpublikationen der gewählten PPA mit den aktuellen Filtern laden.",
    "order_refresh": "Den Remote-Status des ausgewählten Kopierauftrags erneut prüfen; keine neue Kopie auslösen.",
    "order_details": "Erwartete, veröffentlichte und noch fehlende Binärpakete eines Kopierauftrags ansehen.",
    "monitor_interval": "Intervall der automatischen lesenden Kopierstatusprüfung einstellen.",
    "log_button": "Build-Log als Textvorschau öffnen; vollständiger Export ist im Log-Fenster möglich.",
    "copy_button": "URL des ausgewählten Build-Logs in die Zwischenablage kopieren.",
    "build_details": "Details und verfügbare Aktionen des ausgewählten Builds öffnen.",
    "build_refresh": "Die aktuelle Build-Ansicht erneut abfragen.",
    "build_interval": "Intervall der automatischen lesenden Build-Statusprüfung einstellen.",
    "git_open_project": "Repositories des ausgewählten Launchpad-Projekts öffnen.",
    "github_branches": "Branches und ihre aktuellen HEAD-Commits anzeigen; kein historischer Build-Nachweis.",
    "github_actions": "Workflows, Runs, Jobs und Logs des ausgewählten GitHub-Repositories öffnen.",
    "actions_attempt": "Jobs eines früheren Ausführungsversuchs des ausgewählten Runs anzeigen.",
    "actions_back": "Eine Ebene innerhalb der GitHub-Actions-Ansicht zurückgehen.",
    "actions_refresh": "Die aktuelle Actions-Seite erneut laden.",
    "actions_steps": "Einzelne Schritte und ihre Ergebnisse im ausgewählten Job anzeigen.",
    "actions_log": "Job-Log öffnen; bei Bedarf vollständig als Datei exportieren.",
    "github_edit": "Nur die Beschreibung des ausgewählten GitHub-Repositories bearbeiten.",
    "github_create": "Ein neues GitHub-Repository mit explizit gewählter Sichtbarkeit erstellen.",
    "github_connect": "GitHub mit einem lokal gespeicherten Personal Access Token verbinden.",
    "github_disconnect": "Den lokal gespeicherten GitHub-Zugang entfernen; keine serverseitige Widerrufung.",
    "git_details": "Importquelle, Review-Status und letzten erfolgreichen Import prüfen.",
    "repo_recipes": "Assoziierte Rezepte des Launchpad-Repositories öffnen; GitHub-Zuordnung prüfen.",
    "repo_mapping_edit": "Gemerkten Launchpad-Pfad ändern oder lokale Zuordnung vergessen.",
    "repo_mapping_save": "Aufgelösten Launchpad-Pfad lokal merken; der Importbefund wird nicht gespeichert.",
    "repo_recipe_chain": "Projektkette des ausgewählten assoziierten Rezepts anzeigen.",
    "repo_recipe_back": "Zur vorherigen Repository- oder Rezeptseite zurückkehren.",
    "repo_recipe_refresh": "Die aktuell ausgewählte Repository- oder Rezeptansicht neu laden.",
    "git_path": "Ein Launchpad-Git-Repository über seinen exakten Pfad öffnen.",
    "git_create": "Öffentlichen Git-Import in einem vorhandenen Launchpad-Projekt erstellen.",
}

ASSISTANT_HELP = {
    "owner": "GitHub-Eigentümer; für die Erstellung muss der gespeicherte Zugang dazu gehören.",
    "repository": "Name des GitHub-Repositories, ohne Eigentümer oder URL.",
    "project": "Name eines vorhandenen Launchpad-Projekts.",
    "import_name": "Name des Git-Imports in diesem Launchpad-Projekt.",
    "recipe_name": "Name des Build-Rezepts im ausgewählten Launchpad-Konto.",
    "description": "Beschreibung für neu erstellte Ressourcen; vorhandene bleiben unverändert.",
    "inspect_button": "Vorhandene Ressourcen sowie verfügbare PPAs und Ubuntu-Serien lesend prüfen.",
    "repo_button": "Erstellt ein GitHub-Repository mit gewählter Sichtbarkeit und README-Option.",
    "import_button": "Erstellt einen Import aus der bestätigten öffentlichen GitHub-Quelle.",
    "target": "Ziel-PPA für das Rezept auswählen; Daily-Builds sind optional.",
    "series": "Gewünschte Ubuntu-Serien des neuen Rezepts auswählen.",
    "template_button": "Setzt eine einfache editierbare Rezeptvorlage ein und ersetzt den bisherigen Editorinhalt.",
    "editor": "Vollständiger Rezepttext; Packaging, Branch und Versionsmuster vor dem Erstellen prüfen.",
    "recipe_button": "Erstellt das Rezept mit den gewählten Daily-Einstellungen, ohne manuellen Build-Auftrag.",
}


def set_help(widget, message):
    # Keep metadata usable without Qt for contract tests.
    from .i18n import tr
    message = tr(message)
    widget.setToolTip(message)
    widget.setAccessibleDescription(message)


def apply_help(widgets, hints):
    for key, message in hints.items():
        set_help(widgets[key], message)


def dynamic_help(mode):
    kind = mode.replace("github_private_", "github_")
    return {
        "recipes_button": "Rezeptliste erneut laden." if mode == "recipes" else "Zurück zur allgemeinen Rezeptliste.",
        "git_load": "Zur Repository-Liste zurückkehren." if kind == "github_branches" else "Aktuelle Git-Repository-Auswahl laden.",
        "actions_next": "Runs des ausgewählten Workflows anzeigen." if kind == "github_workflows" else "Jobs des ausgewählten Run-Versuchs anzeigen.",
        "actions_command": "Workflow mit explizitem Branch oder Tag und optionalen Inputs starten." if kind == "github_workflows" else "Fehlgeschlagene Jobs erneut ausführen oder laufenden Run nach Bestätigung abbrechen.",
        "chain_switch": "Binärpublikationen der ausgewählten Quellpublikation anzeigen." if mode == "source_chain_builds" else "Zugehörige Binär-Builds anzeigen.",
    }
