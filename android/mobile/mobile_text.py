"""Translate known application-owned messages; never provider names, logs or descriptions."""
import re

_EXACT = (
    ("Last commit (UTC)", "Letzter Commit (UTC)"),
    ("Newest commits first", "Neueste Commits zuerst"),
    ("Oldest commits first", "Älteste Commits zuerst"),
    ("HEAD commit date; sorting the loaded page.", "Datum des HEAD-Commits; Sortierung der geladenen Seite."),
    ("Commit dates require a signed-in GitHub account.", "Commit-Daten benötigen einen angemeldeten GitHub-Zugang."),
    ("Some commit dates are unavailable; unknown dates are last.", "Nicht alle Commit-Daten verfügbar; unbekannte Daten stehen am Ende."),
    ("Project assistant", "Projektassistent"),
    ("Workflow runs", "Workflow-Runs"),
    ("Import details", "Importdetails"),
    ("Build details", "Build-Details"),
    ("PPA details", "PPA-Details"),
    ("Log", "Log"),
    ("Recipe build", "Recipe-Build"),
    ("Recipe builds", "Recipe-Builds"),
    ("Launchpad repository", "Launchpad-Repository"),
    ("GitHub repository", "GitHub-Repository"),
    ("GitHub upstream", "GitHub-Upstream"),
    ("GitHub HEAD", "GitHub-HEAD"),
    ("Associated (not established as base)", "Assoziiert (nicht als Basis belegt)"),
    ("Base repository (explicit reference)", "Basisrepository (explizite Referenz)"),
    ("Restricted", "Eingeschränkt"),
    ("Reviewed", "Geprüft"),
    ("Scheduled", "Vorgemerkt"),
    ("Accepted", "Angenommen"),
    ("Unconfirmed", "Unbestätigt"),
    ("Not published", "Nicht veröffentlicht"),
    ("Source published", "Quelle veröffentlicht"),
    ("Published", "Veröffentlicht"),
    ("No target", "Kein Ziel"),
    ("True", "Ja"),
    ("False", "Nein"),
    ("Copy details", "Kopierdetails"),
    ("Copy history", "Kopierhistorie"),
    ("Batch copy", "Mehrfachkopie"),
    ("Recipe", "Rezept"),
    ("Git import", "Git-Import"),
    ("Public recipes", "öffentliche Rezepte"),
    ("Binary builds", "Binär-Builds"),
    ("Recipe builds", "Rezept-Builds"),
    ("Owned Launchpad projects", "Eigene Launchpad-Projekte"),
    ("Personal Launchpad repositories", "Persönliche Launchpad-Repositories"),
    ("GitHub branches", "GitHub-Branches"),
    ("Public GitHub repositories", "Öffentliche GitHub-Repositories"),
    ("Accessible own and shared GitHub repositories", "Freigegebene eigene und gemeinsame GitHub-Repositories"),
    ("Accessible own GitHub repositories", "Freigegebene eigene GitHub-Repositories"),
    ("Git repositories", "Git-Repositories"),
    ("Project chain", "Projektkette"),
    ("Associated recipes", "Assoziierte Rezepte"),
    ("Project management", "Projektverwaltung"),
    ("Build dashboard (binary builds)", "Build-Dashboard (Binär-Builds)"),
    ("Multi-PPA build dashboard", "PPA-übergreifendes Build-Dashboard"),
    ("Binary publications", "Binärpublikationen"),
    ("Inspect first; every creation/build step requires explicit confirmation.", "Zuerst prüfen; jeder Erstellungs- und Build-Schritt erfordert eine ausdrückliche Bestätigung."),
    ("No automatic chain execution. Refresh rechecks observed identities.", "Keine automatische Ausführung der Projektkette. Aktualisieren prüft die beobachteten Identitäten erneut."),
    ("Local history unavailable", "Lokale Historie nicht verfügbar"),
    ("Select exact packages on the loaded page. Orders are separate, not atomic. The source remains unchanged.", "Exakte Pakete auf der geladenen Seite auswählen. Die Aufträge sind getrennt und nicht atomar. Die Quelle bleibt unverändert."),
    ("Removal affects the selected source and its binaries.", "Das Entfernen betrifft die ausgewählte Quelle und deren Binärpakete."),
    ("Copy leaves the source unchanged. Binaries from another Ubuntu series may be incompatible.", "Die Quelle bleibt beim Kopieren unverändert. Binärpakete anderer Ubuntu-Serien können inkompatibel sein."),
    ("Architecture selection replaces the enabled set.", "Die Architekturauswahl ersetzt die bisher aktivierte Menge."),
    ("More dependencies available", "Weitere Abhängigkeiten vorhanden"),
    ("Nur öffentlich sichtbare Repositories dieses Eigentümers.", "Nur öffentlich sichtbare Repositories dieses Eigentümers."),
    ("Only public repositories of this owner.", "Nur öffentliche Repositories dieses Eigentümers."),
    ("Only repositories accessible to the saved token; no private data in cache.", "Nur für den gespeicherten Token freigegebene Repositories; keine privaten Daten im Cache."),
    ("GitHub branch HEADs; not proof of the commit built by Launchpad.", "GitHub-Branch-HEADs; kein Nachweis des von Launchpad gebauten Commits."),
    ("Authenticated access", "angemeldeter Zugriff"),
    ("Public access", "öffentlicher Zugriff"),
    ("GitHub run HEAD SHA; not proof of a Launchpad build", "HEAD-SHA des GitHub-Runs, kein Launchpad-Build-Nachweis"),
    ("Read-only overview of the selected recipe · at most five recipe builds · no name matching or mutation.", "Lesende Übersicht des ausgewählten Rezepts · maximal fünf Recipe-Builds · keine Namenszuordnung oder Mutation."),
    ("Direct Launchpad publication reference; not proof of a particular recipe build.", "Direkte Launchpad-Publikationsreferenz; kein Nachweis eines bestimmten Recipe-Builds."),
    ("Automatic association through confirmed import URL.", "Automatische Zuordnung über bestätigte Import-URL."),
    ("No matching default paths; choose the Launchpad association manually.", "Keine passenden Standardpfade; Launchpad-Zuordnung manuell wählen."),
    ("Multiple matching imports; choose the Launchpad association.", "Mehrere passende Importe; bitte Launchpad-Zuordnung auswählen."),
    ("No confirmed import at the two default paths.", "Kein bestätigter Import an den beiden Standardpfaden."),
    ("Other names/owners are possible; choose the Launchpad association manually.", "Andere Namen/Eigentümer sind möglich; Launchpad-Zuordnung manuell wählen."),
    ("Import back-reference does not match.", "Import-Rückreferenz stimmt nicht überein."),
    ("No code import linked.", "Kein Code-Import verknüpft."),
    ("Association: import URL matches (not proof of build provenance).", "Zuordnung: Import-URL stimmt überein (kein Build-Provenienznachweis)."),
    ("Association: NOT CONFIRMED. The list belongs only to the Launchpad repository.", "Zuordnung: NICHT BESTÄTIGT. Die Liste gehört ausschließlich zum Launchpad-Repository."),
    ("All publicly visible associated recipes, including other owners; not proof of the built commit.", "Alle öffentlich sichtbaren assoziierten Rezepte, auch anderer Eigentümer; kein Nachweis des gebauten Commits."),
    ("Not present", "Nicht vorhanden"),
    ("Not checked", "Nicht geprüft"),
    ("Not established", "Nicht nachgewiesen"),
    ("Unknown", "unbekannt"),
    ("Present, but no code import", "Vorhanden, aber kein Code-Import"),
    ("Source confirmed", "Quelle bestätigt"),
    ("MISMATCHED / UNCONFIRMED SOURCE", "ABWEICHENDE / UNBESTÄTIGTE QUELLE"),
    ("Publicly confirmed", "Öffentlich bestätigt"),
    ("Private confirmed", "Privat bestätigt"),
    ("Anonymous Git import unavailable", "anonymer Git-Import nicht verfügbar"),
    ("Not publicly visible (HTTP 404; existence not ruled out)", "Öffentlich nicht sichtbar (HTTP 404; Existenz nicht ausgeschlossen)"),
    ("Present · base repository confirmed", "Vorhanden · Basisrepository bestätigt"),
    ("Present · base repository not confirmed", "Vorhanden · Basisrepository nicht bestätigt"),
    ("Unavailable", "Nicht verfügbar"),
    ("None configured", "Keine konfiguriert"),
    ("Inactive", "Inaktiv"),
    ("No fork", "Kein Fork"),
    ("Identical", "Identisch"),
    ("Different", "Unterschiedlich"),
    ("No visible builds", "Keine sichtbaren Builds"),
    ("Configuration, not a package publication", "Konfiguration, keine Paketveröffentlichung"),
    ("Explicit recipe reference", "Explizite Rezeptreferenz"),
    ("No Git base repository specified", "Kein Git-Basisrepository angegeben"),
    ("Not necessarily the ref built by the recipe", "Nicht zwingend der im Rezept gebaute Ref"),
    ("Current ref, not historical import or build evidence", "Aktueller Ref, kein historischer Import- oder Build-Nachweis"),
    ("No unambiguous default branch", "Kein eindeutiger Standardbranch"),
    ("Explicit repository reference", "Explizite Repositoryreferenz"),
    ("No import linked", "Kein Import verknüpft"),
    ("Not a queue or running status", "Kein Queue-/Laufstatus"),
    ("From exact import URL, not name matching", "Aus exakter Import-URL, keine Namensheuristik"),
    ("API identity differs from import URL", "API-Identität weicht von Import-URL ab"),
    ("Public GitHub API", "Öffentliche GitHub-API"),
    ("Snapshot of matching branch names; not build provenance", "Momentaufnahme gleicher Branchname; keine Build-Provenienz"),
    ("No comparable Launchpad default branch", "Kein vergleichbarer Launchpad-Standardbranch"),
    ("No unambiguous public GitHub repository URL", "Keine eindeutige öffentliche GitHub-Repository-URL"),
    ("No confirmed GitHub import", "Kein nachgewiesener GitHub-Import"),
    ("No readable Git base repository", "Kein lesbares Git-Basisrepository"),
    ("Source-package recipe build does not export a commit SHA", "Source-Package-Recipe-Build exportiert keinen Commit-SHA"),
    ("Package chain available separately; no unambiguous API link from recipe build to source publication", "Paketkette separat verfügbar; kein eindeutiger API-Link vom Recipe-Build zur Quellpublikation"),
    ("Source code, branches, issues and other GitHub data may be lost.", "Quellcode, Branches, Issues und weitere GitHub-Daten können verloren gehen."),
    ("Launchpad may remove linked import data and other dependencies. Recipes and PPAs are not deleted separately.", "Launchpad kann verbundene Importdaten und weitere Abhängigkeiten entfernen. Rezepte und PPAs werden nicht separat gelöscht."),
    ("Write unconfirmed — refresh; do not resend automatically.", "Schreibauftrag unbestätigt – aktualisieren; nicht automatisch erneut senden."),
    ("Invalid ref or JSON inputs", "Ungültiger Ref oder JSON-Eingaben"),
    ("Invalid project plan", "Ungültiger Projektplan"),
    ("Repository creation unavailable", "Repository-Erstellung nicht verfügbar"),
    ("Deletion unavailable", "Löschung nicht möglich"),
    ("Expected", "Erwartet"),
    ("Missing", "Fehlend"),
    ("Observed", "Beobachtet"),
    ("Active", "Aktiv"),
    ("Archived", "Archiviert"),
    ("More available", "weitere vorhanden"),
    ("All", "Alle"),
    ("all", "alle"),
    ("Total", "Gesamt"),
    ("Waiting / running", "Wartend / laufend"),
    ("Errors / dependencies", "Fehler / Abhängigkeiten"),
    ("Successful", "Erfolgreich"),
    ("Superseded", "Überholt"),
)
_PREFIX = (
    ("Present: ", "Vorhanden: "),
    ("Not confirmed: ", "Nicht bestätigt: "),
    ("Launchpad unavailable: ", "Launchpad nicht erreichbar: "),
    ("Default branch: ", "Standardbranch: "),
    ("Last success: ", "letzter Erfolg: "),
    ("Read failed: ", "Abruf fehlgeschlagen: "),
    ("Import review: ", "Import-Review: "),
    ("Last successful import: ", "Letzter erfolgreicher Import: "),
    ("Import unreadable: ", "Import nicht lesbar: "),
    ("GitHub import source: ", "GitHub-Importquelle: "),
    ("Selected GitHub repository: ", "Ausgewähltes GitHub-Repository: "),
    ("Source publication: ", "Quellpublikation: "),
    ("Archive: ", "Archiv: "),
    ("Counters: ", "Zähler: "),
    ("Build list: ", "Build-Liste: "),
    ("Build preview per PPA", "Build-Vorschau pro PPA"),
    ("Filter: ", "Filter: "),
    ("Counters for this PPA group (not the whole account): ", "Zähler dieser PPA-Gruppe (nicht des gesamten Kontos): "),
    ("Complete history in the individual PPA view.", "vollständige Historie in der einzelnen PPA-Ansicht."),
    ("Attempt ", "Versuch "),
    ("Repository deleted: ", "Repository gelöscht: "),
    ("Repository created: ", "Repository erstellt: "),
    ("Description updated: ", "Beschreibung aktualisiert: "),
    ("Publication removal: ", "Publikation entfernen: "),
    ("Confirmed: ", "Bestätigt: "),
    ("Build requested: ", "Build angefordert: "),
    ("Import request: ", "Importauftrag: "),
    ("GitHub repository confirmed: ", "GitHub-Repository bestätigt: "),
    ("Launchpad project confirmed: ", "Launchpad-Projekt bestätigt: "),
    ("Import resource confirmed: ", "Import-Ressource bestätigt: "),
    ("Recipe confirmed: ", "Rezept bestätigt: "),
    ("GitHub accepted the request (HTTP ", "GitHub hat den Auftrag angenommen (HTTP "),
    ("Workflow start accepted (HTTP ", "Workflow-Start angenommen (HTTP "),
)
_TITLES = frozenset(("repositories", "branches", "workflows", "runs", "jobs", "archives",
                     "recipes", "owned_projects", "personal_repositories", "builds", "dashboard",
                     "multi_dashboard", "binaries", "source_builds", "source_binaries", "recipe_builds",
                     "repository_recipes", "project_overview", "project_assistant", "inspect",
                     "copy_details", "copy_history", "copy_batch_review", "recipe_create", "import_create"))
_GENERATED_SUMMARIES = _TITLES | frozenset(("copy_review", "remove_source", "architectures",
                                            "details", "delete_preview"))
_BILINGUAL = {
    "WriteUnconfirmed — refresh / Aktualisieren; do not resend automatically.":
        ("Write unconfirmed — refresh; do not resend automatically.",
         "Schreibauftrag unbestätigt – aktualisieren; nicht automatisch erneut senden."),
    "Invalid ref or JSON inputs / Ungültiger Ref oder JSON-Eingaben":
        ("Invalid ref or JSON inputs", "Ungültiger Ref oder JSON-Eingaben"),
    "Invalid project plan / Ungültiger Projektplan": ("Invalid project plan", "Ungültiger Projektplan"),
    "Deletion unavailable / Löschen nicht möglich": ("Deletion unavailable", "Löschen nicht möglich"),
    "Expected / Erwartet": ("Expected", "Erwartet"),
    "No target / Kein Ziel": ("No target", "Kein Ziel"),
    "Missing / Fehlend": ("Missing", "Fehlend"),
    "Observed / Beobachtet": ("Observed", "Beobachtet"),
}
_COMMAND_PREFIXES = (
    ("Confirmed / Bestätigt: ", "Confirmed: ", "Bestätigt: "),
    ("Build requested / Build angefordert: ", "Build requested: ", "Build angefordert: "),
    ("Import request / Importauftrag: ", "Import request: ", "Importauftrag: "),
)
_ERRORS = {
    "Cancelled": ("Cancelled", "Abgebrochen"),
    "RecipeChanged": ("Reviewed state changed", "Geprüfter Zustand hat sich geändert"),
    "CredentialStoreUnavailable": ("Credential store unavailable", "Anmeldedatenspeicher nicht verfügbar"),
    "GitHubLoginRequired": ("GitHub login required", "GitHub-Anmeldung erforderlich"),
    "GitHubAccountMismatch": ("GitHub account mismatch", "GitHub-Konto stimmt nicht überein"),
    "NameAlreadyUsed": ("Name already used", "Name bereits vergeben"),
    "GitHubRepositoryExists": ("Repository already exists", "Repository existiert bereits"),
    "TimeoutError": ("Request timed out", "Zeitüberschreitung"),
    "PermissionError": ("Permission denied", "Zugriff verweigert"),
    "ValueError": ("Invalid input or response", "Ungültige Eingabe oder Antwort"),
    "ConnectionError": ("Connection failed", "Verbindung fehlgeschlagen"),
    "IncompleteRead": ("Server response interrupted. Retry sign-in; do not remove saved credentials.", "Serverantwort unvollständig. Anmeldung erneut versuchen; gespeicherte Anmeldedaten nicht entfernen."),
    "URLError": ("Network request failed", "Netzwerkanfrage fehlgeschlagen"),
    "gaierror": ("DNS name resolution failed. Check your connection and retry.", "DNS-Namensauflösung fehlgeschlagen. Verbindung prüfen und erneut anmelden."),
    "ServerNotFoundError": ("Server name could not be resolved. Check your connection and retry.", "Servername konnte nicht aufgelöst werden. Verbindung prüfen und erneut anmelden."),
    "HTTPError": ("HTTP request failed", "HTTP-Anfrage fehlgeschlagen"),
    "OSError": ("System operation failed", "Systemvorgang fehlgeschlagen"),
    "DocumentWriteError": ("Document could not be saved", "Dokument konnte nicht gespeichert werden"),
    "SettingsUnavailable": ("Android settings unavailable", "Android-Einstellungen nicht verfügbar"),
}


def exact_text(value, german):
    if value in _BILINGUAL:
        return _BILINGUAL[value][int(german)]
    for en, de in _EXACT:
        if value == en or value == de:
            return de if german else en
    return value


def generated_segment(value, german):
    translated = exact_text(value, german)
    if translated != value:
        return translated
    for en, de in _PREFIX:
        source, target = (en, de) if german else (de, en)
        if value.startswith(source):
            return target + value[len(source):]
    return value


def choice_text(value, german):
    if value == "No target / Kein Ziel":
        return exact_text(value, german)
    suffix = " (restricted / eingeschränkt)"
    if value.endswith(suffix):
        return value[:-len(suffix)] + (" (eingeschränkt)" if german else " (restricted)")
    return value


def error_text(value, german):
    if value in _ERRORS:
        return _ERRORS[value][int(german)] + " (" + value + ")"
    if re.fullmatch(r"HTTP \d{3}", value):
        code = int(value[-3:])
        labels = {401: ("Sign-in invalid or expired", "Anmeldung ungültig oder abgelaufen"),
                  403: ("Access denied", "Zugriff verweigert"),
                  404: ("Resource not found or not accessible", "Ressource nicht gefunden oder nicht zugänglich"),
                  429: ("Rate limit reached", "Anfragelimit erreicht")}
        if code in labels:
            return value + " — " + labels[code][int(german)]
        if 500 <= code <= 599:
            return value + (" — Serverfehler" if german else " — Server error")
    return value


def account_error_text(value, german):
    parts = []
    for part in value.split(" · "):
        provider, sep, error = part.partition(": ")
        if sep and provider in ("github", "launchpad", "store"):
            provider = {"github": "GitHub", "launchpad": "Launchpad",
                        "store": "Anmeldedatenspeicher" if german else "Credential store"}[provider]
            parts.append(provider + sep + error_text(error, german))
        else:
            parts.append(error_text(part, german))
    return " · ".join(parts)


def title_text(view, value, german):
    if view == "setup_review":
        if value == "Packaging templates / Paketierungsvorlagen":
            return "Paketierungsvorlagen" if german else "Packaging templates"
        head, sep, suffix = value.rpartition(" · ")
        if sep and suffix == "Review setup plan":
            return head + sep + ("Paketierungsplan prüfen" if german else "Review setup plan")
        return value
    if view not in _TITLES:
        return value
    if view == "multi_dashboard":
        return exact_text(value, german)
    if view == "jobs":
        match = re.fullmatch(r"(.* · Jobs · )(?:Versuch|Attempt) (\d+)", value)
        return match[1] + ("Versuch " if german else "Attempt ") + match[2] if match else value
    head, sep, suffix = value.rpartition(" · ")
    if not sep:
        return exact_text(value, german) if view == "copy_history" else value
    if view == "binaries":
        match = re.fullmatch(r"(?:Binärpublikationen|Binary publications) \((.*)\)", suffix)
        if match:
            return head + sep + ("Binärpublikationen" if german else "Binary publications") + " (" + exact_text(match[1], german) + ")"
    return head + sep + exact_text(suffix, german)


def generated_text(value, german):
    # The caller selects only application-owned fields. Translate complete
    # phrases first, then known structural segments; dynamic suffixes stay raw.
    direct = exact_text(value, german)
    if direct != value:
        return direct
    return "\n".join(" · ".join(generated_segment(part, german) for part in line.split(" · "))
                     for line in value.split("\n"))


def copy_text(value, german):
    # Copy summary format is generated by admin_forms.copy_summary; translate
    # only the state token in its documented position and the fixed counters.
    parts = value.split(" · ")
    states = {"accepted": ("Accepted", "Angenommen"), "unconfirmed": ("Unconfirmed", "Unbestätigt"),
              "published": ("Published", "Veröffentlicht"), "not_published": ("Not published", "Nicht veröffentlicht"),
              "source_published": ("Source published", "Quelle veröffentlicht")}
    if len(parts) >= 5 and parts[1] in states and parts[3].startswith("expected / erwartet: "):
        parts[1] = states[parts[1]][int(german)]
        value = " · ".join(parts)
    return value.replace(" · expected / erwartet: ", " · erwartet: " if german else " · expected: ").replace(
        " · missing / fehlend: ", " · fehlend: " if german else " · missing: ")


def summary_text(view, value, german):
    if view == "setup_review" and value == "Review the complete plan; one confirmation starts automatic setup / Einmal bestätigen.":
        return ("Vollständigen Plan prüfen; eine Bestätigung startet die automatische Einrichtung."
                if german else "Review the complete plan; one confirmation starts automatic setup.")
    if view == "copy_details":
        return copy_text(value, german)
    if view not in _GENERATED_SUMMARIES:
        return value
    if view == "multi_dashboard":
        # These markers are generated by the bounded dashboard, not by
        # provider description fields. Keep PPA names and API states intact.
        for en, de in (("Total / Waiting / running / Errors / dependencies / Successful / Superseded",
                        "Gesamt / Wartend / laufend / Fehler / Abhängigkeiten / Erfolgreich / Überholt"),
                       (" (more available)", " (weitere vorhanden)"),
                       ("; Counters: ", "; Zähler: "), ("; Build list: ", "; Build-Liste: ")):
            source, target = (en, de) if german else (de, en)
            value = value.replace(source, target)
    return generated_text(value, german)


def row_text(view, heading, label, value, german):
    if view == "inspect" and heading in ("GitHub", "Launchpad project", "Git import", "Recipe", "Options") and label == "Value":
        return generated_text(value, german)
    if view == "project_overview" and label in ("Wert / Status", "Nachweis / Hinweis"):
        return generated_text(value, german)
    if view == "delete_preview" and label == "Warning":
        return exact_text(value, german)
    if view == "copy_history" and label == "State":
        return copy_text(value, german)
    if view == "details" and heading in ("Publish", "Build debug symbols", "Publish debug symbols") and label == "Value":
        return exact_text(value, german)
    if view == "import_details" and heading == "Review" and label == "Value":
        return exact_text(value, german)
    if view == "repository_recipes" and label == "Beziehung":
        return exact_text(value, german)
    return value


def command_text(value, german):
    diagnostic = error_text(value, german)
    if diagnostic != value:
        return diagnostic
    for source, en, de in _COMMAND_PREFIXES:
        if value.startswith(source):
            return (de if german else en) + value[len(source):]
    if value.startswith("Processed / Ausgewertet: "):
        value = value.replace("Processed / Ausgewertet: ", "Ausgewertet: " if german else "Processed: ", 1)
        value = value.replace(" (not atomic / nicht atomar)", " (nicht atomar)" if german else " (not atomic)", 1)
        return value
    if value.startswith("Build: "):
        states = {"Successfully built": "Erfolgreich gebaut", "Needs building": "Wartet auf Build",
                  "Currently building": "Wird gebaut", "Cancelling build": "Build wird abgebrochen",
                  "Cancelled build": "Build abgebrochen", "Failed to build": "Build fehlgeschlagen"}
        state = value[7:]
        return "Build: " + (states.get(state, state) if german else state)
    # Action responses use fixed prefixes and a numeric HTTP status.
    dispatch = re.fullmatch(r"Workflow-Start angenommen \(HTTP (\d+)\)\. Run-Liste aktualisieren; Ausführung noch nicht bestätigt\.", value)
    if dispatch and not german:
        return f"Workflow start accepted (HTTP {dispatch[1]}). Refresh the run list; execution not yet confirmed."
    return generated_text(copy_text(value, german), german)
