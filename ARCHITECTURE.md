# Launchpad App – Architekturvertrag

Stand 2026-12-07 | LPD.0 | [AGENTS.md](AGENTS.md) | [ROADMAP.md](ROADMAP.md)

## Ziel und Entscheidungen

Ein gemeinsamer Python-Anwendungskern für Windows/Linux (Qt Widgets) und Android (Qt Quick/QML). Native Oberfläche statt Browserhülle, ohne eigenen Server und VDR-Abhängigkeit. Launchpad und GitHub sind die Autoritäten ihrer jeweiligen Remote-Ressourcen; SQLite hält lokale Daten und Cache, nicht eine zweite Remote-Autorität. Lokale Projektprofile und Provider-Identitäten bleiben getrennt.

### Aktueller Architekturüberblick

- Desktop-Composition-Root: `src/launchpad_desktop/__main__.py`; mobile Composition-Root: `android/mobile/main.py`, Darstellung in `Main.qml`.
- Gemeinsame fachliche Adapter und Anwendungslogik unter `src/launchpad_desktop/`: Launchpad, GitHub, Projektprofile, Kopier-, Build-, Recipe- und Refresh-Abläufe. Kein paralleler API-Owner in QML.
- Plattformadapter: Windows Credential Store, Linux Secret Service, Android Keystore mit app-privater verschlüsselter Ablage. GUI- und Worker-Lebenszyklen sind plattformspezifisch.
- Update- und Distributionseinheiten: Windows Setup, Linux DEB, Android signierte APK. Die koordinierte Produktversion und Androids monotone native versionCode sind unterschiedliche Identitäten.
- Branding: Launchpad App als Produktname; interne Modulnamen, QSettings/QStandardPaths-Namensräume, AppId, Paketnamen, Android Application-ID, Signer und Update-Artefaktverträge bleiben stabil. Eine Änderung eines sichtbaren Namens darf keinen Profilverlust oder Neuinstallationszwang verursachen.
- Paketrefresh: ein gemeinsamer Owner für Zuordnungs-, Git-Ref- und Rezeptvergleich; explizite Zielauswahl und autorisierte Aktionen. Importstand, Recipe-/Binärbuild und Publikationsstand getrennt darstellen. Vollständige Paket-Provenienz und dauerhafte Fortsetzung offen.

Die folgenden Abschnitte enthalten die ursprünglichen Architekturentscheidungen und deren Erweiterungen in zeitlicher Folge. Ältere Windows-only- und Prototypbeschreibungen sind historische Baselines, nicht das aktuelle Produktziel.

Entwicklungsbaseline: CPython 3.14 (3.14.5 auf dem Maintainer-PC),
launchpadlib 2.3.0 mit erfolgreicher öffentlicher Windows-Live-Abfrage.
PySide6 6.11.3 als zunächst zu testende Qt-Version mit Python-3.14-Wheels,
keyring für OAuth, stdlib sqlite3 und unittest. Qt-Start und öffentliche PPA-UI 0.1.0 wurden auf dem Maintainer-PC
nachgewiesen; Credential Store noch nicht. Keine separate 3.12-Installation
für den nachweislich funktionierenden API-Client erforderlich. PySide6 stellt
Windows-x64-Wheels bereit; konkrete Windows-10/11- und Qt-Versionen
im Runtime-Test prüfen. Kein Zwang zum jeweils neuesten Qt.
Windows-CI später für relevante Tests und Installer, keine neuen
Branch-Protection- oder Installations-Gates.

## Modulgrenzen (Zielstruktur; erster vertikaler Slice implementiert)

```text
src/launchpad_desktop/
  __main__.py            Composition root, QApplication
  ui/                    MainWindow, Qt models, screens, commands
  application/           PPA/build/recipe use cases, request lifecycle
  launchpad/             API adapter, version mapping, OAuth
  cache/                 SQLite snapshots and migrations
  settings.py            Preferences, account selection
tests/                   Unit, contract, integration
```

Der erste Slice verwendet flache Module launchpad.py, cache.py,
application.py und __main__.py; Aufteilung in Pakete erst bei fachlichem
Bedarf. Ein begrenzter Qt-Threadpool führt Cache und API sequenziell aus.
Module erst bei konkretem Bedarf anlegen, keine leeren Schichten.
UI kennt weder rohe HTTP-URLs noch OAuth-Tokens. Ein Application Service
besitzt den fachlichen Ablauf und entscheidet, wann der Adapter liest
oder mutiert; derselbe Adapter verarbeitet öffentliche und autorisierte
API-Zugriffe über den passenden Sessionkontext. Domain-DTOs enthalten
nur die benötigten Felder, unveränderliche IDs/Links und Statuswerte.
API-Objekte mit Lazy Loading verlassen den Worker nicht. Keine zweite
produktive REST-Implementierung neben launchpadlib ohne belegten Bedarf.
Die separate LPD.0-HTTP-Diagnose ist kein Produktadapter.

## Start, Datenfluss, Lebenszyklus

1. QApplication und Navigation starten ohne Netzwerk.
2. Cache-Worker öffnet SQLite, migriert bei Bedarf und liefert zuletzt
   gültigen Snapshot für den gewählten Kontokontext.
3. UI zeigt Datenstand bzw. echten Leerzustand, nicht Beispieldaten.
4. Application Service plant gezielte Aktualisierung; Qt-Worker führt
   API-I/O, Parsing und Cache-Schreibvorgang aus.
5. Resultat als DTO über Qt-Signal an GUI-Thread; betroffene Zeilen
   aktualisieren statt Navigation oder Fenster neu zu erzeugen.
6. Bei Fehler letzte gültige Daten behalten und Fehler mit Zeit anzeigen.

Worker besitzen ihre Session und SQLite-Verbindung; keine konkurrierende
Nutzung derselben launchpadlib-Session oder SQLite-Verbindung über Threads.
Zunächst ein begrenzter API-Worker und ein Cache-/I/O-Kontext, keine
unbegrenzten Pools. Request-ID und Kontogeneration verhindern, dass alte
Ergebnisse nach Tab- oder Kontowechsel die neue Ansicht überschreiben.
Leseaufträge kooperativ zwischen Seiten abbrechen; HTTP-Timeout begrenzt
laufenden Transport. Schreibaktionen nicht blind abbrechen/wiederholen.

## Cache

SQLite unter lokalem Anwendungsdatenverzeichnis (Qt QStandardPaths);
keine Daten im Installationsordner. Persistente Benutzerpräferenzen
separat von entbehrlichen Snapshots. Cache-Key enthält API-Version,
Ressource/Filter und Kontokontext (public oder authentifizierter Account).
Snapshot enthält Fetch-Zeit, Payload und Vollständigkeit; vollständige
aktualisierte Liste atomar ersetzen, keine Teilantwort als komplette Liste
speichern. Erst benötigte Seite laden, weitere gezielt. Cache-Zeitstempel
ist niemals Beweis eines aktuellen Remote-Zustands oder einer Berechtigung.
Private Daten beim Logout aus sichtbaren Modellen entfernen, nicht einem
anderen Konto anzeigen. Keine Secrets in SQLite. Keine private Log-
Persistenz als Standard. Migrationen versionieren und testen; keine
ungefragten Löschungen vorhandener Nutzerdaten.

## Authentifizierung und Sicherheit

Öffentlicher Lesezugriff ohne Login. Offizielle OAuth-Desktop-Anmeldung
via launchpadlib, zunächst separater LPD.0-Test mit read-only scope.
Für spätere Schreibfunktionen nur passende von Launchpad angebotene
Berechtigung und aktive Nutzeraktion. Identität via lp.me abgleichen.
Windows Credential Locker via keyring evaluieren; keinen Klartext-
Fallback als Produktdesign. Persistenz erst nach Backend-Prüfung;
temporäre Credentials bei fehlendem sicheren Store sind möglich.
Keine OAuth-Secrets, privaten Logs oder Auth-Header in Fehlermeldungen,
Git, Tests, Zwischenablage-Diagnosen oder Telemetrie. Keine Telemetrie.
TLS-Zertifikatsprüfung nicht deaktivieren. Externe Links aus API-Daten
nicht mit OAuth-Signaturen an fremde Hosts weiterleiten. API- und
Log-Downloads gemäß tatsächlichem Launchpad-Link-/Autorisierungsvertrag.

### OAuth- und Rezeptziel-Implementierung 0.1.3

auth.py verwendet die offizielle launchpadlib-Credentials-API für
Browserautorisierung und Token-Austausch, anwendungsspezifischer
Consumer Launchpad Desktop mit angefordertem WRITE_PUBLIC-Scope.
Die Credential wird erst nach bestätigter Identität ausschließlich
im WinVaultKeyring unter eigenem Service und Kontonamen gespeichert.
Beim öffentlichen Refresh wird eine vorhandene Credential ohne
Browser auf Wiederverwendbarkeit geprüft. Kein automatischer
Browser-Neustart bei ungültigem Token; lokale Abmeldung entfernt nur
den Anwendungseintrag. Serverseitiger Widerruf bleibt separat.
Authentifizierter HTTP-Cache ist temporär und von anonymen Reads
getrennt; keine automatische Reautorisierung im Schreibvorgang.
Die tatsächliche Windows-Kompatibilität dieser Implementierung und
der gewährte Scope sind noch NOT_VERIFIED. Öffentliche Listen bleiben
auch bei fehlender oder fehlerhafter Anmeldung lesbar.

Rezeptdetails werden bedarfsgerecht geladen. Daily-Zieländerung
verwendet das dokumentierte schreibbare daily_build_archive_link
über launchpadlib-Ressource und lp_save(); vorher aktuellen Wert
mit der angezeigten Auswahl vergleichen und danach in frischer
Session lesen. Bereits passendes Ziel führt zu keinem Schreibaufruf.
Ungewisser Ausgang wird angezeigt, kein automatisches erneutes
Speichern. Nur eine explizite UI-Aktion darf die Mutation auslösen.
Rezepttext und Daily-Schalter zunächst nur lesend; keine automatischen
Builds, Paketkopien oder Löschungen. Keine parallelen Schreibaktionen.
27 lokale Mock-/Contract-Tests PASS, produktiver Write und Windows
Credential Store noch nicht abgenommen.

## API-Verträge und Fehler

[API-Evaluation](API_EVALUATION.md) beschreibt den geprüften Katalog.
devel als Standard des ersten produktiven launchpadlib-Adapters:
öffentliche Profil- und PPA-Abfrage auf Windows bestätigt. 1.0-Profil
via curl HTTP 200; einzelne Methoden gegen devel dokumentieren und testen.
API-Version nicht ohne Vertragsprüfung wechseln; kein automatischer
Schreib-Fallback. beta nicht pauschal als stabilere Alternative behandeln.
Links, Pagination, ETags und Remote-Status im Adapter übersetzen.
HTTP 401/403/429/5xx, Transport, Parse-Fehler, leerer Datensatz und
abgebrochene Leseoperation unterscheiden. Retry-After respektieren;
kein aggressives Retry. Mutation: bestätigte Ressource bzw. Readback,
bei Ungewissheit Ergebnis als unbestätigt zeigen und gezielt nachlesen.
Annahme eines Copy-Jobs ist noch keine Veröffentlichung.

## Build-Status, Logs und UI

Binärbuild, Source-Recipe-Build und Publishing sind getrennte Objekte.
Dashboard zeigt echte Zustände und keinen falschen aggregierten Erfolg.
Keine Abfrage aller Paketdetails beim Start. Aktualisierung aktiver
Builds begrenzt und konfigurierbar; dokumentierte Webhooks sind an
erreichbare HTTP-Empfänger gebunden, kein belegter direkter Desktop-Push.
Deshalb für diese Architektur Hintergrundrefresh mit Backoff und
manuellem Refresh, kein eigener Webhook-Server. Logs erst bei Auswahl
abrufen; komprimierte/umfangreiche Logs im Worker verarbeiten, große
Textdarstellung begrenzen ohne den exportierbaren Log zu verfälschen.
Fehlerhervorhebung darf nicht aus einem Wort allein den Build-Status
ableiten. Zwischenablage und Export nur auf Benutzeraktion.

0.1.2 erweitert den vorhandenen Adapter und Application-Service um
öffentliche Recipe- und Binär-Build-Collections sowie den ausgewählten
Recipe-Build-Verlauf. Die generische DetailPage enthält reine DTOs,
keine Lazy-Loading-Objekte. Eine bestehende Request-Generation und ein
gemeinsamer Worker verwerfen überholte Antworten. Die Filter werden
an getBuildRecords weitergegeben; Rezept-Builds bleiben unabhängig
von Binär-Builds und Published-Quellpaketen. Log-Abruf erfolgt nur auf
Klick aus dem API-gelieferten HTTPS-Link ohne OAuth-Credentials,
Text/Gzip, klar gekennzeichnete maximal 2 MiB große Vorschau.
Vollständiger Export, private Logs und echte Qt-/Live-Abnahme offen.

### Verwaltungsworkflow 0.1.4

operations.py erweitert den bestehenden Launchpad-Adapter um die expliziten
Kopier-, Textänderungs- und Build-Anforderungen. Der gemeinsame Worker
führt sie aus; keine zweite API-Implementierung. CopyRequest/CopyResult
sind unveränderliche DTOs. Ein Copy-Auftrag referenziert eine exakte
Published-Quellveröffentlichung. Ziel-PPA und aktive Ubuntu-Serien werden
aus Launchpad gelesen. copyPackage mit move=False; Annahme ist kein
Publikationsnachweis. Frische Zielabfrage und, bei ausgewählter
Binärkopie, Vergleich der beobachteten veröffentlichten Binärsignaturen.
Statusabruf manuell; pro Konto gehaltene Aufträge nur im Arbeitsspeicher
der App-Sitzung. Kein automatischer Retry eines ungewissen POST.
Rezepttext separat mit lp_save() und frischem Readback; requestBuild
liefert die konkrete Build-Ressource und Zustand. Bei ungewissem Build-
Ausgang Pending-Info lesen und keine automatische Wiederholung.
Navigation links schaltet kontextbezogene Aktionen um. Keine
Mutation bei Navigation, keine automatische Paketentfernung.
12 isolierte Contract-Tests PASS, vollständiger Checkout-Test,
Qt-/Windows- und Live-Schreibabnahme offen.

### Publikations- und Auftragsworkflow 0.1.5

Das bestehende SQLite-Schema erhält eine kontogetrennte Tabelle
copy_result_v1. Ein unveränderlicher Request-Key identifiziert
PPA, Paketversion, Serien, Pocket und Binäroption. Ein vor dem
Copy-POST persistierter unbestätigter Intent und späterer Readback
vermeiden unkontrolliertes Wiederholen bei Neustart. Der lokale
Datensatz bleibt Beobachtung, nicht Autorität für Launchpad.
Die bestehende Worker-Dispatch-Kette lädt und schreibt die Daten.
Binärstatus werden aus API-Records abgeleitet; fehlende erwartete
Signaturen und tatsächlich beobachtete Pending/Published-Records
werden separat angezeigt. Der historische Vergleich erzeugt keinen
Copy-POST und keine nachträglich erfundene Auftragshistorie.
Ein Qt-Timer prüft einen offenen Auftrag pro konfigurierbarem
Intervall (60/120/300 Sekunden oder aus) nur bei freiem Worker,
angemeldetem Konto und ohne modalen Dialog; begrenzter Fehler-Backoff.
Die eigene Binäransicht nutzt archive.getPublishedBinaries seitenweise
und filtert serverseitig. Entfernung einer Source-Publikation wird nur
per expliziter Aktion und exakter Identitätsprüfung angestoßen;
requestDeletion umfasst zugehörige Binärpakete, kein impliziter Move.
8 isolierte Tests PASS; Gesamtregression und produktive Qt-/Windows-
und Löschabnahme offen.

### Build-Management 0.1.6

build_management.py verwendet den bestehenden Launchpad-Adapter und
Application-Service. Das Dashboard ruft für die ausgewählte PPA
serverseitige Binär-Build-Zähler plus eine Build-Seite ab; kein Scan
aller historischen Builds. Recipe-Builds bleiben getrennt. DetailRow
enthält kanonischen Build-Link und Typ, DetailPage optionalen Summary-
Text. BuildDetails enthält ausschließlich DTO-Werte. Retry/Cancel
prüfen in authentifizierter Session dieselbe Build-ID, Typ, Archiv,
Serie, Architektur und beobachteten Versuch sowie aktuelle Remote-
Fähigkeit. Ein POST, anschließend frischer Readback. Unbestätigter
Ausgang löst keine Wiederholung aus. Der bestehende Worker führt
gezielte Lese- und Schreiboperationen aus. Ein Qt-Timer aktualisiert
nur die sichtbare Build-Seite mit konfigurierbarem Intervall und Backoff.
Log-Preview und vollständiger Export teilen denselben HTTPS/Gzip-
Decoder. Export schreibt dekodierte Bytes in temporäre Datei am
gewählten Ziel und ersetzt dieses atomar erst nach vollständigem
Erfolg. Such-/Fehlerhervorhebung nur Anzeige, kein Statusbeweis.
12 fokussierte Tests mit exakten Produkt- und Test-Blobs PASS;
Qt-/Windows-/Live-Abnahme und Gesamtregression noch offen.

### Rezept- und Importverwaltung 0.1.7

recipe_admin.py ergänzt die bestehenden Recipe-Text-/Ziel-Operationen
um Beschreibung, build_daily und distroseries. Die DTOs enthalten
kanonische Serienlinks und die beobachtete Zielzuordnung. Ein PATCH
ändert nur die ausgewählten Einstellungen; neue Rezepte werden mittels
Person.createRecipe angelegt und per getRecipe nachgelesen. Bestehende
Namen werden nicht ersetzt. Serienreferenzen als Liste von API-Links;
die Produktionsserialisierung ist noch live zu verifizieren.
Projektbezogene Git-Repositories werden paginiert über getRepositories
geladen, alternativ getByPath. Importdetails nur auf Anforderung über
code_import_link, kein N+1-Detailabruf. requestImport und project.newCodeImport
nutzen die bestehende OAuth-Session und den gemeinsamen Worker.
Der Review-Status ist kein Laufzeitstatus; angenommene Anfragen oder
angelegte Ressourcen bestätigen keinen erfolgreichen Import. Keine
lokale zweite Autorität und keine automatischen POST-Wiederholungen.
14 isolierte Tests PASS; vollständige Regression, Qt/Windows und
Live-Abnahme offen.

### Kontobezogene Git-Übersicht 0.1.8

git_discovery.py ergänzt die bestehende Projekt-/Importverwaltung mit
Person.getOwnedProjects und persönlichen Git-Repositories via
getRepositories(target=person). Fremdprojekt-Repositories werden nicht
durch Vollscan gesucht. Projektbezogene Abfrage bleibt im vorhandenen
recipe_admin.py. GitHub als zusätzliche externe Quelle verwendet die
offizielle REST-API, GET mit fester API-Origin, API-Version 2022-11-28,
50 Zeilen pro Seite und Link-Header; Branches erst auf Auswahl.
Öffentlicher Zugriff benötigt keinen GitHub-Token. Für private eigene
Repositories optional Fine-grained PAT, Identitätsabgleich über /user,
separater Windows Credential Locker Service pro GitHub-Konto. Keine
Weitergabe von Authorization bei HTTP-Redirect, keine GitHub-Mutation,
kein privater Cache. Lokale Abmeldung löscht nur den GitHub-Token.
UI nutzt die vorhandene DetailPage, Navigation, Worker und Generation;
lokaler Filter nur auf aktueller Seite. Öffentliche Clone-URL füllt
den vorhandenen expliziten Importdialog vor; keine private Clone-URL
an Launchpad übergeben. HEAD-SHA ist kein Build-Provenienznachweis.
10 fokussierte Tests mit Mock-Transport/Store und Adapter-Harness PASS;
Windows-/Qt-/Live-Abnahme und vollständige Regression ausstehend.

### GitHub-Repository-Verwaltung 0.1.9

Der bestehende GitHub-Adapter unterstützt explizite PATCH- und POST-Aufrufe
mit JSON-Body. Derselbe kontogetrennte PAT-Service wird aus Gründen der
Kompatibilität beibehalten; der bisherige Name metadata-read ist kein
Berechtigungsnachweis. Serverseitige Token-Freigaben entscheiden.
Identität vor jeder Mutation über /user prüfen. Beschreibung vor PATCH
neu lesen und mit UI-Ausgangswert vergleichen, ausschließlich description
schreiben. Repository-Erstellung mit Name, Beschreibung, Sichtbarkeit
und optionalem auto_init; sichtbare Namenskonflikte vor POST erkennen.
Bestätigung über die von GitHub zurückgegebene Repository-Repräsentation,
keine Behauptung eines zusätzlichen unabhängigen GET-Readback. Unklare
Antworten nicht erneut senden. Bestehende Worker-/Generationslogik und
Schreib-Lebenszyklus werden wiederverwendet; Beschreibung lokal nur in
betroffener Zeile aktualisieren, nach Erstellung Liste manuell auffrischen.
18 fokussierte Tests mit Mock-Transport/Store und Adapter-Harness PASS.
Windows-/Live-Schreibabnahme für Beschreibung in 0.1.10 am 2026-12-05
vom Maintainer bestätigt, einschließlich Sichtprüfung auf GitHub.
Repository-Erstellung, weitere Qt-Integration und Gesamtregression offen.

### Rezeptbezogene Projektkette 0.1.11

project_overview.py ist ein eigenständiger lesender Adapter-/Mapping-Slice
und liefert die bestehenden DetailPage/DetailRow-DTOs an die Qt-Ansicht.
Der vorhandene Application-Dispatcher und gemeinsame Worker führen die
Abfragen aus. Es werden nur die ausgewählte Rezeptreferenz, ihre expliziten
Repository-/Importverweise, Standardref, öffentliche GitHub-Metadaten und
maximal fünf Recipe-Builds gelesen. Keine Suche anhand ähnlicher Namen,
kein Vollscan, kein neuer Cache und keine Mutation. GitHub-Fehler lassen
bereits lesbare Launchpad-Informationen bestehen; fehlende Beziehungen
bleiben ausdrücklich unbekannt. Die aktuelle Ref-Gleichheit ist keine
historische Build-Provenienz. 6 fokussierte isolierte Tests PASS; vollständige
Regression, Qt-/Windows- und Live-Abnahme offen. Kein Architekturwechsel.

### Start und Navigation 0.1.12

Der Start initialisiert das gespeicherte Konto vor dem ersten UI-Event;
I/O bleibt im vorhandenen Worker. Detailnavigation während eines laufenden
Konto-Bootstraps desselben Kontos merkt die letzte Abfrage vor, ohne den
Bootstrap zu verwerfen. Kontoweite PPA-/Cache-/Auth-Ergebnisse dürfen bei
geänderter Detailgeneration nur vom noch aktiven, nicht abgebrochenen
Bootstrap für dasselbe Konto stammen. Alte Detailresultate und Resultate
anderer Konten bleiben verworfen. Ein Rezept-Refresh ermöglicht Wiederholung
ohne Seitenwechsel. Direkter Rezepteinstieg unter Windows in 0.1.12
am 2026-12-05 vom Maintainer bestätigt. Drei Qt-Regressionsfälle ergänzt,
separater Ausführungsnachweis bleibt offen.

### GitHub Actions 0.1.13

github_actions.py nutzt den vorhandenen REST-Adapter und kontogetrennten
PAT. DetailRow enthält zusätzliche optionale Actions-ID, Versuch und
Step-Zeilen. Die UI hält die explizite Repository-/Workflow-/Run-Auswahl
im vorhandenen Detailquery; Seiten und Refresh nutzen denselben Worker.
Jobs werden pro Run-Versuch gelesen. Logs nur bei Benutzeraktion, HTTPS-
Textvorschau bis 2 MiB; Authorization ist nicht redirectbar. Keine
Log-Persistenz, kein Export über den Launchpad-Logpfad, kein Write.
6 isolierte Adaptertests PASS; Qt-/Windows-/Live-Abnahme offen.

### Actions-Befehle 0.1.14

actions_commands.py kapselt Dispatch, Retry fehlgeschlagener Jobs und
regulären Cancel im vorhandenen Worker. Der bestehende GitHub-Transport
kann explizit erwartete HTTP-Statuscodes ohne JSON-Body zurückgeben;
abweichende Antwort/Redirect ist kein bestätigter Auftrag. Vor Run-POST
werden ID, Workflow, Versuch, Status und Ergebnis erneut geprüft. Readback
und HTTP-Annahme bleiben getrennt, kein automatisches Wiederholen.
UI verwendet die bestehende Schreibauftragslogik und zeigt Rückmeldung.
8 isolierte Tests PASS; Transportintegration und Qt noch nicht geprüft.

### Actions-Job-Log-Export 0.1.15

Vorschau und vollständiger Export verwenden denselben account-scoped
Job-Log-Download in github_actions.py. Export streamt die unveränderten
Bytes mit 64-KiB-Leseoperationen und prüft bei vorhandener numerischer
Content-Length die Länge. Temporäre Datei im Zielverzeichnis und atomarer
Ersatz nach Erfolg; kein stiller Teil-Export. Dialog hält Job-ID und Konto,
Export läuft im bestehenden Worker; Konto-/Loginwechsel schließt den
GitHub-Log-Dialog. 5 isolierte Dateitests PASS, Qt-/Live-Abnahme offen.

### Direkte Paketkette 0.1.16

publication_chain.py verwendet die kanonische ausgewählte Source-Publikation
und deren getBuilds/getPublishedBinaries-Collections. Die DTOs und bestehende
Worker-/Pagination-Logik bleiben gleich. Source-Identität und Archiv prüfen;
Build-Archiv aus Build-Objekt statt Publikationsarchiv, Binärpublikation
mit ihrer expliziten Build-Referenz. Keine Suche nach ähnlich benannten
Paketen und keine nicht belegte Verbindung zum Recipe-Build. 5 isolierte
Tests PASS, Gesamtregression und Live-/Qt-Abnahme offen.

### Repositorybezogene Rezepte 0.1.17

repository_links.py liest ein ausgewähltes Launchpad-Git-Repository
und dessen recipes-Collection, optional den expliziten Code-Import.
Eine GitHub-Auswahl kann den erwarteten Repository-Namen mitgeben;
Import-Rückreferenz und normalisierte öffentliche Import-URL liefern
Nachweis bzw. klaren Hinweis auf fehlende Zuordnung. Kein Scan, kein
privater Cache und kein neuer Store. Bestehende DetailPage-DTOs,
Generation und Worker; Detailquery hält Rücksprungkontext. Die
Rezeptassoziation beweist weder einen historischen Ref noch einen
gebauten Commit. 6 isolierte Tests PASS, Qt-/Windows-/Live-Abnahme offen.

### Lokale Repository-Zuordnungen 0.1.18

repository_preferences.py verwaltet eine explizite Benutzerpräferenz pro
Launchpad-/GitHub-Konto und Repository in QSettings. Schlüssel als Hash,
Wert nur öffentlich aufgelöster kanonischer Launchpad-Git-Link. Kein
Token und keine Speicherung des geprüften Importzustands. DetailPage
transportiert den aufgelösten Repository-Link. Die UI speichert nur nach
Benutzeraktion und verwirft den Speicherkandidaten bei Ansichtwechsel;
aktueller Worker/Generation bestimmen das gültige Ergebnis. Der gemerkte
Link wird beim Aufruf erneut gelesen und geprüft. 11 isolierte Tests
PASS, Qt-/Windows-/Live-Abnahme offen.

### Projektassistent 0.1.19

project_assistant.py komponiert bestehende GitHub-/Launchpad-Adapter für
explizite Einzelaktionen und lesende Statusprüfung; kein zweiter Schreib-
Owner, keine automatische Folgeoperation. project_assistant_dialog.py ist
native UI ohne Netzwerkzugriff. MainWindow nutzt bestehende Generation,
Worker und Schreibauftragslogik und zeigt Befunde getrennt. Der Assistent
benötigt ein vorhandenes Launchpad-Projekt und eine öffentliche Quelle.
Vorlagentext ist editierbar, Daily-Builds bleiben aus. 7 isolierte Tests
PASS, Dialogsyntax geprüft, Qt-/Windows-/Live-Abnahme offen.

### UI-Hilfe und Ansichtsflächen 0.1.20

ui_help.py kapselt die statischen und kontextabhängigen deutschen
Hilfetexte und PPA-Sichtbarkeitsmetadaten ohne Qt-Abhängigkeit.
Hauptfenster und Assistent wenden ToolTip und AccessibleDescription
auf vorhandene Widgets an; Navigation verwendet dieselben Metadaten.
Ansichts- und Verwaltungsaktionen in getrennten Layoutzeilen, PPA-
Tabelle nur in den PPA-Hauptansichten sichtbar; Daten, Auswahl, Worker
und API-Verträge bleiben unverändert. Drei isolierte Tests PASS,
zwei Qt-Tests ergänzt, Qt-/Windows-Ausführung noch offen.

### Design und Build-Dashboard 0.1.21

dashboard_metrics.py kapselt die unveränderten Serverzähler und validiert
fehlende/ungültige Werte ohne Qt. DetailPage transportiert die optionalen
DashboardMetrics. ui_appearance.py kapselt native Icons, Qt-Farbschema-
Wunsch und Karten; QSettings speichert nur die Designpräferenz. MainWindow
nutzt bestehenden Worker und Generation, setzt Karten bei Kontextwechsel
zurück und kennzeichnet fehlgeschlagene Aktualisierung. Keine zusätzliche
Remote-Abfrage; Plattformstil bestimmt die Unterstützung der Designwahl.
Vier isolierte Tests PASS; Adapter-/Qt-/Windows-Ausführung noch offen.

### Fensteraufteilung und Statusindikatoren 0.1.22

ui_state.py definiert ausschließlich Präsentationsklassifikation für
bekannte Statusspalten sowie die Validierung lokaler Splitter-Präferenzen.
ui_layout.py kapselt QSettings-Geometrie, Splitter-Größen und Statusitems
mit farbigem Icon/Originaltext. MainWindow nutzt weiterhin dieselben
Widgets, Aktionen, DTOs und Worker. Ausgeblendete PPA-Fläche darf den
letzten sichtbaren Größenwert nicht überschreiben. Statusindikatoren
leiten keinen zusätzlichen Remote-Zustand ab. Fünf isolierte Tests PASS;
Qt-/Windows-/DPI-Abnahme offen.

### Tabellendarstellung 0.1.23

table_state.py definiert stabile Darstellungsidentitäten, eindeutige
Wiederherstellung und versionierte Schema-Schlüssel für Spaltenbreiten.
ui_tables.py kapselt die Qt-Tabellenbefüllung und den Seitenfilter, ohne
DTO-Reihenfolge oder Aktionsziele zu ändern. MainWindow bleibt Owner der
fachlichen Auswahl und Worker-Abfragen. Nur Darstellungspräferenzen in
QSettings. Unbekannte oder nicht eindeutige Identitäten werden nicht
wiederhergestellt. Sechs isolierte Tests PASS; Qt-/Windows-Abnahme offen.

### PPA-Verwaltung 0.1.24

ppa_admin.py verwendet vorhandene öffentliche und authentifizierte
Launchpad-Sitzungen. PPAInfo/PPASettings sind DTOs für die native
ppa_dialogs.py-Oberfläche. Ein bestehender Worker führt die lesenden
und expliziten Schreibaktionen aus. Eigentümer, Distribution, Name und
bei Änderungen Link/Ausgangszustand werden vor der Mutation abgeglichen.
Nach einem einmaligen Schreibaufruf erfolgt frisches Readback; keine
automatische Folgeaktion. Prozessoren und begrenzte Abhängigkeitsvorschau
sind unabhängig von der Bearbeitung lesbar. Sechs isolierte Adaptertests
PASS; Qt- und Live-Verträge offen.

### PPA-Build-Konfiguration 0.1.25

ppa_build_config.py nutzt die bestehenden PPA-Identitäts- und Sitzungs-
helfer. ArchitectureInfo und DependencyChange transportieren explizite
Auswahl und Vorzustand; ppa_dialogs.py erstellt DTOs, keine Netzwerk-
zugriffe. Worker führt jeweils einen Schreibvorgang aus und liest den
Remote-Zustand frisch. Prozessoren werden nach exaktem Namen aufgelöst;
getArchiveDependency statt globaler Suche. Pin-Priorität ist eine
Eigenschaft der Abhängigkeit, kein lokaler APT-Eingriff. Keine neuen
Stores, kein automatisches Wiederholen. 12 isolierte Tests PASS; Live-
Serialisierung und Qt-/Windows-Abnahme offen.

### PPA-übergreifendes Dashboard 0.1.26

multi_dashboard.py verwendet die bestehenden PPA-Identitätshelfer,
getBuildCounters und getBuildRecords in einem Worker. DetailPage und
DashboardMetrics bleiben unverändert. Gruppenweise Abfrage (fünf PPAs,
zehn Builds je Archiv plus Lookahead), isolierte Fehlerbehandlung und
unbekannte Summen bei fehlenden Werten. Kein persistenter Cache und keine
zusätzliche automatische Abfrage. Sechs isolierte Tests PASS; Qt und
Live-Integration offen.

### Paket-Mehrfachauswahl 0.1.27

copy_workflow.py teilt die Dispatch-Entscheidung zwischen Einzel- und
Sammelkopie und verarbeitet bis zu einer Seite konkreter CopyRequests
sequenziell. Keine neue Remote-Schreibmethode; operations.copy_package
bleibt Owner des Kopierauftrags und des Readbacks. Vorhandener lokaler
Copy-Store bewahrt Einzelaufträge; offene Aufträge nur lesen, Duplikate
innerhalb der Auswahl entfernen. Einzelresultate und Fehlerberichte
bleiben getrennt. copy_batch_dialogs.py ist native Qt-Darstellung ohne
Netzwerkzugriff. Sechs isolierte Tests PASS; Integration/Live offen.

### Windows-Desktop-Integration 0.1.28

build_notices.py ist eine reine Zustandsvergleichslogik mit einer Baseline
pro Konto/Ansicht/Seite; keine persistente Build-Historie. ui_desktop.py
kapselt QSystemTrayIcon, lokale Opt-in-Präferenzen und explizites Öffnen/
Beenden. MainWindow liefert vorhandene Detailresultate und behält den
Worker-Lifecycle. Kein zusätzlicher Timer oder API-Aufruf, kein Autostart.
Sechs isolierte Tests PASS. Native Zustellung/Tray-Verhalten und Qt-
Integration bleiben auf Windows zu prüfen.

### Windows-Buildweg 0.1.29

scripts/windows_entry.py benutzt denselben main()-Einstieg. Der lokale
Windows-x64-Build-Helfer startet PyInstaller 6.22.3 in einem eigenen
Ausgabeverzeichnis, vermerkt Quellstand und tatsächliche Paketversionen
und hasht die erzeugten Dateien. Optionales Inno Setup erzeugt eine
benutzerbezogene Setup-EXE, ohne Cache-/Credential-/Einstellungsdaten
zu kopieren oder zu löschen. Kein separater App-Laufzeitpfad, kein
Release-Upload und kein automatisches Update. Fünf isolierte Tests PASS;
Windows-Build, Installer, vollständige Reproduzierbarkeit und Rechte-/
Lizenzprüfung vor Distribution offen.

### Windows-Testbuild in GitHub Actions

.github/workflows/windows-installer.yml orchestriert den bestehenden
lokalen Buildweg auf einem Windows-x64-Runner. Keine zweite Packaging-
Implementierung. Nur lesende Repository-Berechtigung, kein privater
App-Token, private Artefakte statt Release. Build-Manifest und SHA-256
verknüpfen die Setup-EXE mit dem Checkout. Regression und installierter
Start sind separate Prüfergebnisse, keine neuen Pflicht-Gates.
Erste CI-Ausführung und reale Laptop-Abnahme offen.

### Eigenständiges Branding (0.1.30)

Ein originales SVG unter launchpad_desktop/assets/app.svg als einzige
Grafikquelle; app_brand.py rendert sie mit QtSvg in festen Größen
für QIcon. Der Windows-Build erzeugt daraus ein mehrgrößiges 32-Bit-ICO
für PyInstaller und Inno Setup; SVG wird ins Bundle aufgenommen.
Kein Markenlogo und keine neue Grafikabhängigkeit. Vier reine Tests
PASS, sieben ICO-Größen unabhängig dekodiert; Qt/Windows-Build offen.

### Erweiterung des Produktziels

LPD.8 umfasst nun Qt-Internationalisierung (DE/EN), native
Linux-Integration mit geprüftem Secret-Service/Keyring-Backend,
plattformbezogene Paketierung, verifizierbare Updates und
praktische Abnahme aller Schreiboperationen. Bestehende UI-/Worker-/
Adaptergrenzen erhalten; keine zweite Linux-Implementierung.
Dokumentation, Screenshots, Video-Demo und Community-Vorstellung
sind Release-Arbeit, keine zusätzlichen Installationsgates.

### Kontoaufträge unabhängig von der Ansicht (0.1.31)

MainWindow hält zusätzlich zum letzten Ansichtsauftrag einen einzelnen
Kontoauftrag; derselbe I/O-Worker verarbeitet diesen vor der Ansicht.
Ein laufender Kontoauftrag bleibt bei Navigation im selben Konto gültig.
Auth-Resultate werden anhand des tatsächlich laufenden Auftrags,
Kontos und Cancel-Events akzeptiert, nicht allein der View-Generation.
Kontowechsel, explizite Abmeldung/Abbruch bleiben maßgeblich; kein
zusätzlicher Worker oder API-Aufruf. Qt-Regressionsfälle ergänzen den
bestehenden Start-Navigationstest. Windows-/Live-Abnahme offen.

### Private Update-Erkennung (0.1.32)

updates.py nutzt die bestehende REST-/Credential-Integration lesend
für das feste private Produktrepository. Versionsvergleich,
Artefaktidentität (Repository/Run/HEAD/main), Ablaufdatum und
Workflow-Abschluss werden getrennt geprüft. CI schreibt ein
Ready-Manifest erst nach erfolgreichen Regressionen und Starttest,
ohne manuelle Artefakte zu blockieren. ui_updates.py nutzt den
bestehenden Einzelworker nur im Leerlauf, keine neue Authentifizierung,
keine Hintergrundserver. Ergebnis getrennt von Ansichts-/OAuth-Status;
keine ungefragte Installation. Browser-Download bewusst als erster
Slice; integrierter Installer und Signaturprüfung noch offen.

### Integrierter Update-Download (0.1.33)

update_download.py prüft Run/Artefakte erneut, lädt das Ready-Manifest
über die dokumentierte REST-Download-Route, prüft Manifest- und EXE-
SHA-256 sowie Quellstand und Plattform. Begrenztes Streaming, keine
Pfadübernahme aus ZIPs, keine Token-Weitergabe bei Redirects.
Windows-Internetmarkierung und normale Shell-Ausführung erhalten
Betriebssystemschutz. UI-Download im bestehenden Worker, gesonderter
expliziter Installationsklick, regulärer App-Exit. Kein automatischer
Neustart oder behauptete Authenticode-Signatur. Windows-Live offen.

### Versionsanzeige, Release Notes und Setup-Startoption (0.1.34)

Die UI nutzt __version__ für Fenster und dauerhaft sichtbare
Versionsanzeige; der vorhandene Build-Helfer liest dieselbe Quelle
und den exakten Abschnitt aus CHANGELOG.md. Versionsbezogene Notes
liegen im bestehenden Ready-Manifest, werden bedarfsgerecht über
denselben prüfenden Download-Adapter geladen und als Klartext gezeigt.
Inno Setup bietet den Start nach erfolgreicher interaktiver
Installation an; keine separate Update-EXE, kein Autostart, kein
Start bei silent Setup. Upgrade und Startoption auf Windows offen.

### Zentraler GitHub-Zugang (0.1.35)

github_connection.py trennt Kontoidentität von Repository-Eigentümer-
Filter. Expliziter Account in QSettings, Token unverändert im Windows
Credential Store. Legacy-Migration nur bei eindeutiger gespeicherter
Zuordnung, /user-Identität prüfen; keine Token-Ausgabe. Globale Qt-
Steuerung, Probe im vorhandenen Einzelworker, Update- und private
Repository-Liste verwenden zentralen Zugang. Zugang vorhanden ist
nicht gleich Zugriff auf das Produktrepository oder Actions: Read.
Kein automatischer Tokenwechsel. CI und Live offen.

### Fenstergeometrie und Wiederherstellung (0.1.37)

Der rechte Inhaltsbereich liegt in einer QScrollArea; kontextabhängige
Mindestbreiten können die native Hauptfensterbreite nicht erzwingen.
Geometrie erst nach Initialansicht wiederherstellen, normales Fenster
auf einen sichtbaren Bildschirm begrenzen. Maximierte Fenster bleiben
maximiert. Expliziter Reset von layout/* und desktop/keep_open,
keine Änderung von Credentials oder Cache. Windows-Fokusproblem
gemeldet, nicht reproduziert; offscreen Klick-/Geometrie-Regressionen.

### Kompakter Arbeitsbereich (0.1.38)

Konten und Einstellungen als einklappbarer Bereich, Statuszeile und
Update-Menü bleiben unabhängig sichtbar. ui_action_menu.py ordnet
bestehende Buttons nach Kontext; Menüaktionen nutzen dieselben
Callbacks und übernehmen aktuelle Texte und Enabled-Zustände.
Keine parallelen produktiven Operationen, keine Änderung der API-
oder Auth-Verträge. Kontexttests prüfen erreichbare Operationen,
visuelle Windows-Abnahme bleibt separat.

### Globaler Header und eigenes Einstellungsfenster (0.1.39)

ConnectionMark rendert Zustandsicons aus expliziten Auth-/Probe-
Ergebnissen, nicht aus Textheuristiken. Hauptfenster mit festem
Header und QMainWindow-Statusleiste; vorhandene Konten- und
Einstellungswidgets im separaten, nichtmodalen QDialog mit Tabs.
Keine neuen API-Operationen. Dashboard begrenzt PPA-Höhe, blendet
leere Detailtabelle aus und kennzeichnet fehlgeschlagene Abfrage.
Keine Änderung an Credentials, Operationen oder Worker-Verträgen.

### Header-Geometrie und Update-Status (0.1.40)

Header/Verbindungszeile als Widgets mit vertikal fester SizePolicy;
vertikaler Stretch nur am Navigationssplitter. Unabhängiger
Update-Status am Update-Menü: nur erfolgreiche Artefaktabfrage
bestätigt den Zugriff, /user bestätigt lediglich die Identität.
Keine Ausweitung von Token-Rechten; Browser-Verwaltung und Builds
direkt erreichbar. Geometrie- und Status-Regressionen ergänzt.

### Anonymer HTTP-Cache (0.1.41)

Die Komposition setzt launchpadlib_dir für öffentliche Sitzungen auf
AppLocalDataLocation/anonymous-http (offizieller Parameter). Kein
Löschen alter Caches, keine Verwendung authentifizierter Credentials
für öffentliche Leseabfragen. error_summary ergänzt bei PermissionError
numerische OS-Fehler und bekannte Bibliotheksfunktion, nie Pfade,
HTTP-Bodies, URLs oder lokale Variablen. Windows-Live-Ursache offen.

### Kompakte PPA-/Paketansicht (0.1.42)

PPA-Tabelle bleibt die einzige Quelle der Auswahl und begrenzt
ihre sichtbare Höhe auf fünf Zeilen. cellClicked führt vorhandene
Abfrageaktionen aus, programmatische Snapshot-Auswahl bleibt
rein darstellend. Paket-Leerzustand als separates Label; ResultTable
und DTO-Verträge unverändert. Keine zusätzliche Initialabfrage
oder automatische Wiederholung. Fehlertexte stammen aus dem
vorhandenen Worker; vorhandene Paketergebnisse bleiben bei
Refresh-Fehler sichtbar.

### Gemeinsame Ergebnistabelle (0.1.43)

ResultTable bleibt Owner der Darstellung und verwendet native Qt-Widgets,
kompakte schriftabhängige Zeilen und vollständige Zell-Tooltips. Die
Projektansichten behalten mehrzeilige Darstellung. ui_layout.status_item
maskiert Remote-Text für die Tooltip-Darstellung, Statusklassifikation und
Originaltext bleiben unverändert. Kein Eingriff in Auswahlidentitäten,
Spaltenpräferenzen, DTO-Reihenfolge oder API-Verträge. Qt-Tests ergänzt;
Ausführung und Windows-Sichtprüfung offen.

### Getrennte Git-Navigation (0.1.44)

NAV_HELP und GIT_SCOPES in ui_help.py beschreiben die beiden Anbieter.
MainWindow selektiert den Anbieter anhand des bestehenden View-Modus
und filtert die lokale Scope-Auswahl ohne zusätzlichen Request.
Verknüpfte Rezeptansichten behalten den Ursprungsanbieter. Die bisherigen
Repository-, Action- und Recipe-Callbacks bleiben einzige Owner der
fachlichen Vorgänge. Qt-Regressionen ergänzt; CI/Live offen.

### Einheitliche Navigationsicons (0.1.45)

ui_appearance.py besitzt acht originale SVG-Pfade und rendert sie mit
vorhandenem QtSvg in mehreren Auflösungen. QPalette bestimmt die Farbe
für normale und selektierte Einträge, NavigationList aktualisiert bei
Paletten-, Schrift- und Stiländerung. Keine neue Grafikabhängigkeit;
keine Änderung der fachlichen Anmelde- oder Aktionsverträge. Qt-Test
für Vollständigkeit, sichtbare Pixel und Palettenwechsel ergänzt.

### Qt-Internationalisierung erster Slice (0.1.46)

Ein Qt-TS-Katalog mit deutschem Quelltext und englischer Übersetzung
wird mit dem PySide6-lrelease-Werkzeug zu QM kompiliert und vom bestehenden
Windows-Build eingebunden. i18n.py installiert einen QTranslator beim
Start anhand der lokalen Sprachpräferenz. Deutsche Quelltexte bleiben
Fallback; Englisch ist als Vorschau gekennzeichnet. Tabellenschema,
Auswahl, Statusklassifikation und API-Werte verwenden weiter Originale.
Kein zweiter UI-Pfad; dynamische Fehler und Dialoge bleiben offen.

### Plattform-Credential-Store (0.1.47)

credential_store() in auth.py wählt explizit WinVaultKeyring oder den
SecretService-Keyring. Vorhandene Service-/Kontoschlüssel, OAuth-Ablauf,
GitHub-Identitätsprüfung und Tokenformate bleiben gleich. Linux verwendet
SecretStorage über die vorhandene keyring-Abhängigkeit, keinen generischen
Backend-Resolver. CredentialStoreUnavailable wird ohne sensible Details
angezeigt; öffentliche Daten bleiben unabhängig lesbar. Kein zusätzlicher
Speicher, keine Plattformkopie der Anwendung. Linux-Live-Test offen.

### Ubuntu-Testpaket (0.1.48)

scripts/build_linux.py verwendet den gemeinsamen Composition-Root und
bestehende PyInstaller-/Qt-Katalog-Technik; Ubuntu 24.04 amd64 als erste
Build-Baseline (PyInstaller bindet glibc nicht ein). Staging in eigenem
.build/linux-Verzeichnis, .deb unter /opt/launchpad-desktop, Launcher in
/usr/bin, Desktop-Datei und SVG in /usr/share. Keine Maintainer-Scripts
oder Root-Ausführung der App. Paketversion und Hash mit Git-Head und
Dependency-Versionen im Manifest. Separater Linux-CI-Workflow nur mit
Leserechten, keine Pflicht-Gates; reale GNOME-/Wayland- und OAuth-Abnahme
bleibt separat. Windows-Packaging unverändert. Quellen: Qt Linux
Requirements und https://pyinstaller.org/en/stable/usage.html.

### Erweiterte UI-Übersetzung (0.1.49)

PPA-Dialoge, Mehrfachkopie und Projektassistent nutzen denselben QTranslator.
Fachliche Schlüssel, Auswahl-UserRole, Rezepttexte und API-Statuswerte
werden nicht übersetzt. Zentrale Tooltips bleiben über set_help() Owner.
Qt-Katalogtests prüfen Hilfetexte und formatierte Mengen. Weitere dynamische
Hauptfenster-Dialoge und Fehler bleiben als Vorschau gekennzeichnet.

### Reparatur i18n-Startfehler (0.1.50)

Syntaxfehler in i18n.py verhinderte statische PyInstaller-Analyse und
führte zu ModuleNotFoundError im ausgelieferten Programm. Der vorhandene
Windows-Smoke-Test vergleicht den erwarteten Titel mit der tatsächlichen
Version, damit ein PyInstaller-Fehlerdialog nicht als Hauptfenster gilt.
Bestehende CI-Semantik und Ready-Manifest-Bedingung bleiben unverändert.

### Ein-Klick-Update (0.1.51)

UpdateIntegration hält die explizite Auswahl (Konto, AvailableUpdate)
und verarbeitet sie im bestehenden Worker nach Abschluss anderer Aufträge.
Keine zweite Bestätigung und kein ungefragter Update-Start. Vor der
Installation erneute lokale SHA-256-Prüfung; Windows-Shell bleibt der
Startweg. Inno Setup nutzt einen expliziten /LPDUPDATE=1-Parameter mit
/SILENT; der zusätzliche Run-Eintrag gilt nur für diesen Modus und startet
nach erfolgreichem Setup. Normale manuelle und CI-Silent-Installationen
behalten ihr Verhalten. Windows-Sicherheitsmeldungen bleiben möglich.
Qt-Vertragstests ergänzt; realer Upgradepfad noch nicht abgenommen.

### Automatische Paketliste nach Kontostart (0.1.52)

MainWindow.on_finished startet nach dem bestehenden Archive-Worker
bei aktiver Paketansicht und ausgewählter PPA genau einen Source-Request.
Cache-/Live-Snapshots bleiben darstellend; explizite Navigation und
vorgemerkte Kontoaufträge behalten Vorrang. Kein zusätzlicher Worker.

### Geführter Einstieg „Projekt neu“ (LPD.8.0b, 0.1.53)

Erweiterung des vorhandenen Projektassistenten, kein zweiter Workflow-
Owner. Kontextbezogene Neu-Aktionen öffnen denselben nativen Assistenten
am passenden Einstieg; Einzelaktionen bleiben erhalten. Die UI führt
durch GitHub-Repository, Launchpad-Projekt, Git-Import, Rezept und
optional ersten Build. Vorhandene Ressourcen werden durch gezielte
lesende Statusprüfung erkannt und bei Bedarf wiederverwendet.
Jede explizite Schrittaktion nutzt bestehende Adapter und Worker mit
Remote-Readback. Bei unbestätigtem Ergebnis erst Zustand prüfen; kein
blindes Retry, keine automatische Rückabwicklung oder Veröffentlichung.
Neue API-Fähigkeiten (Projektanlage, private Importquellen) zunächst
offiziell evaluieren. Keine unnötigen Dialoge oder neuen Pflicht-Gates;
Daily und Build nur auf ausdrückliche Auswahl. Implementiert: QStackedWidget
im bestehenden Dialog, strukturierte bestätigte Zustände, gezielte
Statusprüfung nach Schreibschritten, lokaler kontobezogener Entwurf;
projects.new_project nach devel-Evaluation mit authentifiziertem Readback.
Kontextaktionen nutzen bestehende Einzelaktionen. CI und Live-Abnahme offen.

## Tests und Distribution

Unit: DTO/Status, Cache, Pagination, Fehler, Versionsvergleich.
Contract: dokumentierte API-Antworten, Mapping, Readback, keine
unbeabsichtigte Mutation. Integration: reale Qt-Komposition mit
Test-Transport, Offline, Navigation, Worker und Cache. Windows:
echter App-Start, native Darstellung, Credential Store, Login und
Installer. Live Launchpad: echte lesende Abfragen, autorisierte
Mutationen separat. Testdaten nur in Tests. Kein grünes CI als Ersatz
für Windows-/Live-Abnahme. Installer-Stack in LPD.7 evaluieren;
keine Veröffentlichung oder Installation auf Produktiv-PC durch Agent.

## Offene technische Nachweise

- Erledigt: Python-3.14.5-Installation, launchpadlib 2.3.0 und öffentliche
  Profil-/PPA-Abfrage auf Windows (siehe API-Evaluation).
- Erledigt: sichtbarer Windows-Start 0.1.0 und öffentliche PPA-Liste
  mit echten Live-Daten (Maintainer-Screenshot 2026-12-05).
- Offline-Start, konkrete Windows-Architektur und Qt-Integration weiter prüfen.
- Erledigt: OAuth-Token-Austausch und authentifizierte Identität.
- Scope, sichere Speicherung und erneute Anmeldung prüfen.
- Weitere API-Operationen einzeln gegen devel live bestätigen.
- Konkrete Dependency-Versionen nach erfolgreichem Windows-Test festlegen.
- 0.1.1 ergänzt die veröffentlichte Source-Package-Seitenansicht über
  getPPAByName/getPublishedSources, 50 Einträge plus Lookahead.
  Ein gemeinsamer I/O-Worker, Request-Generation und Cancel-Event
  verhindern das Anzeigen überholter Detailergebnisse. Paketdaten sind
  zunächst nur live; kein zusätzlicher persistenter Cache in diesem Slice.
  Windows-/Live-Paketabnahme 0.1.1 offen.


Der Windows-Upgrade-Smoke-Test lädt ein vorhandenes älteres freigegebenes Artefakt über die produktive Download- und Manifestprüfung mit einem auf Actions-Lesen beschränkten CI-Token. Auf dem isolierten Runner wird der ältere Installer installiert und gestartet, danach der aktuelle Installer mit dem Update-Schalter ausgeführt und der automatisch gestartete Fenstertitel geprüft. Das Ergebnis wird getrennt berichtet und ist keine zusätzliche Freigabebedingung. Persönliche Anmeldedaten werden nicht verwendet.

Automatische Repository-Zuordnung (0.1.56): vorhandener repository_recipes-Adapter prüft bei fehlender lokaler Zuordnung maximal zwei accountbezogene getByPath-Kandidaten. Nur eindeutiger Import mit bestätigter Rückreferenz und exakter GitHub-URL wird genutzt. Gefundener Import wird für die erste Rezeptseite wiederverwendet; weitere Seiten verwenden den kanonischen Pfad. Keine globale Suche, keine automatische Speicherung, manuelle Auswahl bleibt möglich.

0.1.57: Der bestehende Assistent erhält beim Einstieg aus repository_recipes die vorhandene GitHub- und Launchpad-Repository-Auswahl sowie das ausgewählte eigene Rezept. Nach lesender Statusprüfung übernimmt Weiter die konkret beschriftete Aktion, ohne zusätzliche Bestätigung. Bestätigte private GitHub-Quellen beenden den GitHub-Teil ohne Launchpad-Abfragen oder Änderungen; keine neue API oder zusätzlicher Worker.

Der zusätzliche Upgrade-Test ist zeitlich begrenzt und bleibt separat/nicht blockierend. Er entfernt ausschließlich die vorangegangene Testinstallation auf dem isolierten Runner, installiert einen verifizierten älteren Stand, prüft dessen Fenster, startet das Update und prüft Neustart sowie Erhalt eines synthetischen QSettings-Markers. Das ist kein Nachweis echter OAuth-Anmeldedaten oder eines Klicks auf dem Maintainer-PC. Fortschrittsmeldungen und Setup-Logs grenzen mögliche Hänger ein.

Projektprofile (0.1.58): QSettings pro aktivem Launchpad-Konto speichert nur explizite lokale Ressourcenreferenzen und Logo-Pfade. ProjectProfilesPanel zeigt native Kacheln und öffnet ausgewählte Ressourcen über MainWindow.request_detail. GitHub-Token bleibt der verbundene Benutzer; PPA-Leseabfrage nutzt ausdrücklich gewählten Eigentümer und vorhandenen dashboard-Adapter. Kein Authentifizierungswechsel, keine globale automatische Abfrage und keine Remote-Löschung beim Entfernen einer Kachel.

Repository-Löschung: repository_delete.py nutzt bestehende authentifizierte Adapter. GitHub DELETE erst nach Admin-Metadaten und erneutem ID-Abgleich, 204 plus anschließender 404; Launchpad canBeDeleted, kanonische Identität und lp_delete, anschließend frische authentifizierte Abfrage. Keine automatischen Wiederholungen, keine clientseitige Kaskade. API-Referenzen: https://docs.github.com/en/rest/repos/repos#delete-a-repository ; https://api.launchpad.net/devel/#git_repository ; https://documentation.ubuntu.com/launchpad-lazrrestfulclient/entries.html .

0.1.60: Launchpad-Git-ID ist in devel dokumentiert und wird statt Erstellungszeit für den Identitätsabgleich verwendet; derselbe geprüfte Entry wird gelöscht, Readback erzwingt lp_refresh. Der CI-Upgrade-Runner entblockt ausschließlich den vorher über Produktionspfad hash-verifizierten älteren Testinstaller. Produktiver Download behält Mark of the Web. Damit wird kein Windows-Sicherheitsdialog auf einem echten Benutzer-PC abgenommen.

0.1.61: Projektprofil erlaubt owner/* als explizite öffentliche Eigentümergruppe und nutzt bestehende paginierte GitHub-Liste. Authentifizierter Scope /user/repos verwendet affiliation=owner,collaborator,organization_member, ohne zweite API-Implementierung. Schreibaktionen nutzen authentifizierten Actor getrennt vom Repository-Eigentümer; serverseitige Berechtigungen bleiben maßgeblich.

0.1.62: Einzelne Profil-Repositories öffnen den bestehenden repository_recipes-Adapter mit kontoabhängiger Zuordnung und korrektem Rücksprung. Fremd-PPA-Dashboards verwenden vorhandene Build-Detail-/Log-Aktionen; authentifizierte Build-Schreiboperation bleibt an die tatsächlich angemeldete Launchpad-Identität und serverseitige Autorisierung gebunden.

0.1.64: aktive Projekt-ID und Kachelreihenfolge kontobezogen in QSettings. Ein Projektwechsler im Seitenkopf synchronisiert mit der Dashboard-Kachel und öffnet die Ressourcenauswahl; vorhandene Detailansichten werden beim Wechsel verworfen. Ressourcen- und Schreibziele bleiben explizit.

0.1.65: GitHub-Archivierung nutzt denselben Worker und REST-Adapter; PATCH setzt ausschließlich archived. Zustandsvergleich vor Ausführung und Antwortprüfung nach Mutation, Fehler bleiben sichtbar. Quelle: https://docs.github.com/en/rest/repos/repos#update-a-repository .

0.1.66: resource_entries und single_navigation_resource sind reine lokale Funktionen. Dashboard und Seitenkopf teilen explizite Ressourcenidentitäten. Hauptnavigation nutzt ein eindeutiges PPA-/GitHub-/Launchpad-Projektziel; mehrere Ziele verbleiben im Ressourcenmenü, kein Provider-Vollscan. PPA-Mutationen bleiben bei bestehendem explizitem Account-/Ressourcenziel.

### Launchpad Mobile (LPD.AND.0)

Native Qt Quick/QML als eigener mobiler Composition-Root, keine WebView.
Bestehende fachliche Module und Adapter sind gemeinsamer Core, keine
parallele Implementierung. Android-spezifisch: Navigation, Lifecycle,
Systembrowser, Keystore, Benachrichtigungen und APK-Paketierung.
Die Desktop-Composition, PyInstaller und Windows-/Linux-Workflows bleiben
unverändert. Erst konkrete Android-Kompatibilitätsprobleme lösen.
Qt 6.11.3 Target-Wheels verwenden CPython 3.11; Desktop 3.14.5 bleibt.
Die isolierte Diagnose-App nutzt unveränderte Core-Module aus dem Checkout.
Android-Toolchain, launchpadlib-Target-Bündelung und lesende HTTPS-
Kommunikation wurden in Run 47658354577 unter Android API 35 (x86_64)
bestätigt. ARM64-Build erfolgreich, Hardware und OAuth/Keystore offen.
Expliziter verifizierter SSLContext für urllib, gebündelte CA-Datei und
Android-System-CAs, app-privater Cache; keine API-Duplikation. Details und Nachweise: [ANDROID_EVALUATION.md](ANDROID_EVALUATION.md).

Der nächste mobile Composition-Root nutzt project_profiles als einzigen
Owner der lokalen Profilvalidierung, Speicherung und Ressourcenidentität.
Ein lokal gewählter Workspace-Account ist keine bestätigte Remote-Identität;
keine Login- oder Schreibberechtigung daraus ableiten.

android/mobile ist vom Diagnoseprogramm android/probe getrennt. QSettings
nutzt einen separaten Mobile-Namespace und das unveränderte project_profiles-
Schema. QML zeigt DTO-artige lokale Ressourcen, ohne API-Aufrufe oder
Berechtigungsableitung. Host-Smoke separat vom Android-Evaluationsworkflow;
mobile APK-Paketierung und Remote-Worker folgen, keine Desktop-CI-Änderung.

RemoteViews ist mobile Präsentationslogik, kein neuer API-Owner: eine
QThread-Abfrage, maximal ein vorgemerkter neuer Auftrag, Event-Cancellation,
veraltete Ergebnisse bei Projekt-/Accountwechsel verwerfen. Direktaufrufe
bestehender read-only Adapter, DTO-Umsetzung für QML, explizite Zielreferenz
und Seite; keine implizite Authentifizierung oder Schreibaktionen.

Gemeinsames android/build_apk.sh und enable_kvm.sh für Diagnose- und
Produkt-Workflow; separater Staging-Root, APK-Identität und QSettings.
Mobile APK bündelt nur die tatsächlich verwendeten Core-Module und den
bereits verifizierten HTTPS-Helper; kein zweiter REST-Transport.
Debug-Artefakt, keine Veröffentlichung oder produktive Update-Freigabe.

Mobile Drilldown leitet Folgeaufträge ausschließlich aus aktuell bestätigten
DetailRow-Referenzen (action_id, action_attempt, github_name, log_url) ab.
Seitengeneration und Zeilenindex verhindern veraltete UI-Auswahl; zurück
zur expliziten vorherigen Anfrage, Stack bei Workspacewechsel verwerfen.
Logs über bestehende 2-MiB-Preview-Adapter, Klartext, keine Persistenz.

Mobile Auth: Der Composition-Root wählt einen expliziten Store-Provider
für die bestehenden Auth-/GitHub-Adapter. Der vorläufige SessionStore
hält Zugangsdaten ausschließlich im Prozessspeicher, nicht in QSettings
oder SQLite. OAuth-Browseraufruf auf dem GUI-Thread via Qt Desktop Services;
Token-Austausch und Identitätsprüfung im Worker. GitHub-Akteur getrennt
vom Ressourceneigentümer; bei Login/Logout Remote-Modelle verwerfen.
Keystore, Login-Persistenz und authentifizierte Launchpad-Detailansichten
sind nicht als abgeschlossen zu betrachten.

Mobile Android-CredentialStore (Kandidat): AndroidKeyStore erzeugt pro
Dienst/Konto nicht exportierbare AES-256-Schlüssel; Ciphertext mit GCM-Tag
und zufälliger IV atomar in app-privaten Dateien, keine Klartextablage oder
Secret-Werte in QSettings. QSettings enthält ausschließlich GitHub-Kontonamen
für erneute Identitätsprüfung; Launchpad nutzt den gewählten Workspace.
Host verwendet SessionStore, Desktop weiter die nativen Stores. Der
Qt/JNI-Bridge-Backport betrifft ausschließlich den isolierten Produkt-Build;
Android-Laufzeitnachweis, AES-Roundtrip und Live-Login stehen noch aus.

Mobile UI redesign uses presentation-only QML components in Main.qml (Panel, ActionButton, Metric, NavItem), shared color tokens for light/dark and responsive action grids. Dashboard derives local metrics solely from existing Workspace and BuildMonitor properties; PPA dashboard renders the shared DashboardMetrics DTO through RemoteViews without parsing summaries or issuing an additional request. Local account settings are shown only on Accounts. All existing RemoteViews row index/revision and explicit command confirmation routes remain unchanged. The offscreen regression exercises actual QML navigation and PPA drilldown using isolated fixture DTOs; no provider credentials or mutations.

Mobile APK test signing is separate from runtime AndroidKeyStore credential encryption. The existing CI build optionally re-signs with the same maintainer-owned PKCS12 key across runs and ABIs, exposing only certificate fingerprint and artifact identity; signing secrets are scoped to a dedicated post-build step. Package identity remains unchanged. No public release, no automatic removal of existing app data.

Mobile complete log export: RemoteViews binds an explicit save action to the reviewed log request and revision. ExportJob calls the existing full-log core exporters, with temporary app-private staging only for Android content URIs selected through Qt Quick FileDialog. No new transport, storage permission or implicit persistent log cache. Local files retain core atomic export; Android document providers may not support atomic replacement. Stale results are discarded, and write failures are reported without claiming success.

Mobile native notifications: AndroidBuildNotifications is an optional presentation sink of BuildMonitor, using a small Java helper included in the existing isolated mobile Qt bootstrap. The shared BuildNoticeTracker remains the sole transition owner; no extra API reads, background service or mandatory permission. Android 13+ runtime permission is requested only after explicit user opt-in. Clear the single app notification on acknowledgement, workspace reset or opt-out; Android denial does not affect app monitoring. Background lifecycle remains unchanged.

Mobile assistant recipe templates reuse project_assistant.recipe_template with the reviewed ProjectReview and current row/revision. Branch/version/packaging inputs are presentation-only; explicit template replacement updates the existing editable recipe text, without a second write path or automatic mutation.

Mobile localization maps exact presentation field/status labels only at the UI boundary. Raw DTO values and request filters stay canonical; arbitrary repository names, descriptions, recipe bodies and logs are not translated. Unknown provider values pass through unchanged.

Android credential JNI boundary: LpdCredentialCrypto owns the typed AndroidKeyStore AES/GCM operations; Python owns identity hashing, encrypted file format/persistence and account separation. Base64 encodes scalar strings across JNI only, never persisted as plaintext. LPD1 format, alias names, randomized 12-byte IV and 128-bit GCM tag unchanged; no exportable key or insecure fallback.

Android update path: MobileUpdates uses the common GitHub token/API, artifact_identity and fetch_artifact helpers; only platform-specific selection and Android installer adaptation live in mobile_updates. CI embeds ABI/run number and monotonic package versionCode. Candidate remains app-private; a non-exported provider grants the Android installer read access to a single ready APK only after explicit install request. OS permission and confirmation are scoped to installation; no silent upgrade or credential data changes. Artifact and installed signer/package/version verified; failures remain visible, no automatic install.

Android background monitoring: explicit opt-in schedules one periodic network-constrained JobService in a separate process, using the existing p4a nativeStart entry and shared public Launchpad reader and BuildNoticeTracker. MonitorJournal is a bounded app-private observation snapshot (not a provider authority or new database); generation/foreground lease and short file lock coordinate both processes. No provider credentials or private reads, no automatic mutations. Foreground monitoring remains independent if scheduling is unavailable; Android controls execution timing. No persistent boot receiver or wake lock.

Mobile list presentation: one ListView viewport, inline header for existing page forms/log viewer and footer for server paging. Only filtered remote result rows are virtualized/reused; original DTO row index/revision remains the action identity. No nested result scroll, new remote requests or change to server pagination.

Mobile generated text localization stays at the presentation boundary. mobile_text handles known app-generated titles, summaries, project evidence and command messages in view-specific contexts. Provider descriptions, identifiers, logs and recipe text are not translated; command and request identity remains raw. Unknown text is retained instead of inventing a translation.

Mobile form choice and diagnostic localization remains presentation-only: choice labels may change while their submitted values stay canonical, and HTTP codes/exception identifiers remain visible. Explicit dialog labels follow the selected app language; Android-native file and installation dialogs follow OS language.

The mobile JNI lookup uses the application classloader captured at JNI_OnLoad for org.kivy.android and org.jnius classes; framework class resolution retains the standard JNI path. No activity is retained for class lookup. Keystore probe separates bridge resolution and store opening without logging credential values.

Manual mobile update checks now report missing verified GitHub identity or unavailable Keystore instead of a silent disabled action. No change to private repository authentication, artifact provenance, package identity or signer checks.

Mobile bootstrap compares installed versionCode to extracted build-info before Python starts. A mismatch invalidates the existing p4a extraction marker, reusing normal program replacement; no whole-app data reset. Build label comes from explicit verified payload metadata plus native versionCode. Extraction failures are not stamped as successful. Account feedback is visible next to the affected provider.


Android native deployment must preserve a deterministic QtCore-first
Java library load order; ELF dependency resolution alone does not
initialize QtCore's JNI JavaVM pointer. The isolated pinned PySide
deployment config normalizes the current detected module inventory
before p4a receives it. Application Qt libraries, JNI credential bridge,
package name and signing key remain unchanged. Native payload recovery
also checks the QML digest and both p4a extraction markers; only the
replaceable program directory is re-extracted. Artifact downloads reuse
the existing verified Android SSLContext without weakening TLS or
forwarding GitHub credentials to redirected storage.


Mobile application shutdown: the QML engine must be destroyed while its Python context objects are still alive. Run 47855734855 host entry-point smoke emitted null-context TypeErrors after the start marker. Explicit engine destruction precedes worker shutdown in the follow-up candidate, including the failed-load path; an isolated subprocess regression exercises the actual entry point. No provider, storage, deployment or CI workflow contract changes. Runtime verification of this follow-up is pending.


2026-12-07 maintainer device screenshot: signed #37 starts on Xiaomi Android 17 and shows exact build 5ae49dc686ec / 100037. Launchpad reports gaierror; GitHub login, restart restoration, actual workspace/settings preservation and in-app update remain unverified. A DNS resolution error is not proof of a Keystore failure, and the failing network host/stage or cause is not established by this screenshot. Maintainer reports the account-entry and authorization separation is confusing. The combined Launchpad account panel places explicit sign-in directly beside account entry, with a separate local-only workspace action, current identity and inline error. Explicit login changes the workspace without triggering a competing automatic restore; local-only selection retains existing noninteractive restoration behavior. Shared OAuth reports fixed diagnostic stages to the mobile caller, and DNS errors receive localized feedback, without logging URLs, account names, credentials or changing resolver/TLS policies. Focused controller and QML regressions added; new build and live DNS diagnosis pending.


### GitHub → Launchpad package refresh (2026-12-07)

IN_PROGRESS: Maintainer approved shared repository-level update workflow. First core slice: confirmed import/recipe association, actual simple recipe branch, public GitHub ref/compare, imported ref, recipe stale and pending states, explicit own PPA/series, existing authenticated import/build adapters. Bounded import observation; longer import requires explicit continuation. No false package-current claim; exact publication provenance, durable continuation and cross-platform UI still to complete. Unknown/pinned/multi-input recipes not auto-built. Offline contracts added; runtime not yet verified. No production mutation or new CI gate.


### Coordinated multi-platform builds (0.1.67, 2026-12-07)

Maintainer explicitly requests that all platform versions be updated together. At each coordinated product update, increment the shared desktop version in `src/launchpad_desktop/__init__.py`, add the matching CHANGELOG section, and build Windows x64, Linux amd64 and Android from the same main commit. Existing Windows/Linux workflows now also trigger on changes to that version file on main; Android already triggers on it, with its independent monotonically increasing versionCode. Manual workflows and Android path-triggered CI remain available. No extra required gate, no public release, no change to updater eligibility, signing, credentials or installation contracts. Documentation-only and unversioned intermediate changes do not trigger desktop builds. This supersedes earlier manual-only desktop build policy. 0.1.67 includes the initial package refresh slice, which remains IN_PROGRESS; Android #39 (47889846435 / 277c9f01a8120c121522ae54c971d01d550757c6) passed 101 host tests and all four jobs including the x86_64 in-place upgrade 100038 -> 100039 and synthetic credential/payload repair. New coordinated build and live platform/update acceptance NOT_VERIFIED.


2026-12-07 – Inline repository comparison (0.1.68): explicit comparison for a single repository in its list; no full-account scan. Desktop inline table column, Android inline card button, reviewed action target retained in memory only, reset on reload/account changes, green actionable, neutral import-current with explicit package provenance caveat, multiple targets selected separately, manual Launchpad repository path when mapping missing. One exact recipe-name fallback still verifies import URL/back-reference, never trusts name alone. Added shared and mobile contracts. Exact published package provenance and durable queued import continuation remain open; CI and runtime NOT_VERIFIED. Coordinated 0.1.68 version bump triggers existing desktop and mobile workflows; no new gates or provider mutations.

### Verifizierter Buildstand 0.1.68 (2026-12-07)

Quellstand `d0f89bd12e0953a30dbceb9b77dcfc3fe825faa6`. Windows [#54](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897317924) und Linux [#35](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897317947) PASS. Android [#41](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897318096) FAIL: Host und x86_64 PASS, ARM64 Gradle-Abhängigkeitsauflösung von Maven Central mit HTTP 429; Emulator übersprungen. Kein Nachweis einer Code-Regression aus diesem Fehler. Live-Abnahme der neuen Repository-Aktion weiterhin NOT_VERIFIED.

### Repository mapping fallback (0.1.71)

Shared repository_links.account_recipe_matches indexes the selected public account's own recipe base references on demand, resolves distinct bases and confirms import URL plus back-reference. A bounded paginated inventory and short-lived process-local cache of immutable result rows avoids repeated resolution across repository comparisons. Partial results are not cached as complete; multiple candidates require explicit recipe selection. Existing refresh review still re-reads the selected recipe, import, ref and target, and the write path revalidates the reviewed identity. No permanent automatically pinned mapping, no background account scan and no provider API changes. Existing manual associations remain unchanged.

### Durable import continuation (LPD.6 / LPD.AND)

The shared package_refresh owner records a local import intent/outcome in Cache.refresh_import_v1 (existing SQLite database, account/API scoped). Key is a hash of repository/import identity and branch, payload is HEAD, observed local timestamp and outcome; a new HEAD invalidates the previous receipt. Receipt is not remote authority and does not authorize a build. On explicit comparison after restart, the fresh GitHub/Launchpad review determines whether the prior import remains unresolved or its ref has been observed. An unresolved intent is observed rather than silently resent, with separate existing explicit import management available. Matched refs retire the receipt; only existing actionable fresh recipe state enables a build. No new service, background write or credential storage. Desktop fetch_detail and mobile read_page/execute_command pass their established Cache instance. Cache errors are visible without disabling independent remote reads. Shared focused offline test suite passed 15/15 on hash-verified product/test files with adapter doubles and real SQLite; complete integration, CI and live acceptance not verified. All changes staged on main with skip-ci per maintainer request; shared release version unchanged.

### Repository update indicator – maintainer requirement

Shared package_refresh.review_recipe compares GitHub branch HEAD/committer date and imported ref against the latest successful recipe build for each configured archive, series and Release pocket. The date/recipe-stale fallback is explicitly approximate, never an exact built SHA or publication claim. Already imported but newer than the latest successful build start is actionable. Pending builds, incomplete history and divergent refs retain distinct states. Additional packaging instructions do not replace the base GitHub branch and the complete server recipe remains untouched. Both UI clients present green Update and neutral Current, with comparison evidence. No background scan or new write adapter; existing explicit import/build action and bounded continuation retained.


0.1.73: package_refresh separates current import, successful recipe checkout and actual PPA source/binary-build evidence. publication_chain reads the exact published source via getPublishedSources and sourceFileUrls, validates git-build-recipe.manifest root repository and full SHA in bounded archive reads (no filesystem extraction), then checks related getBuilds only for matching HEAD. A historical recipe log can identify its checkout but cannot by itself establish current binaries in the PPA. No date-only current status. Repository mapping prioritizes matching base metadata, verifies CodeImport URL and back-reference; caches confirmed matches, with bounded fallback for unusual names. Android start shortcut uses the existing repository action and shared comparison core. Tests added; live and CI verification pending.

LPD.8.0b: Desktop package setup is a contextual entry to the existing ProjectAssistantDialog, not a second assistant or write adapter. The clicked GitHub identity is read-only; inspection uses existing worker, explicit named actions and confirmed readback. Separate per-repository draft keys avoid mixing generic project creation and existing repositories. Confirmed import/recipe writes invalidate only the account's recipe discovery cache. No AI service or autonomous provider mutation introduced.

0.1.74: task-oriented desktop shortcuts route into the existing detail and dashboard owners rather than a second navigation stack. Android home offers the corresponding task entry points. Contextual mobile package setup retains immutable GitHub identity in Request.plan, reuses admin_forms/inspect_project and existing explicit write adapters, and permits editing only the Launchpad names. Existing repository creation is excluded in that contextual mode. Back navigation returns to the originating repository list; no new API or credential store. Manual mapping remains an independent alternative.

0.1.75: Mobile package setup and target selection use a persistent Main.qml window function for navigation and subsequent search/scroll reset, following the existing followResult contract. The originating list delegate may be synchronously destroyed by the existing RemoteViews transition; no delegate-owned continuation. No changes to provider adapters or authorization. Regression added; CI pending.

0.1.76: Android consumes the same packaged launchpad_desktop.__version__ as desktop for QGuiApplication and the QML product version. The build label, commit identity and monotonic native versionCode remain independent diagnostics/update metadata. Existing installer and artifact naming contracts are unchanged.

0.1.77: Mobile repository scope is part of the immutable Request. Own/shared scope uses the existing GitHub affiliation adapter; project selection uses saved profile repository names and owner wildcards, filtering each provider page without additional remote scans. Pagination and exact row identities are retained; local project selection does not implicitly modify global workspace or write targets.

Package comparison responsiveness: account_recipe_matches checks an elapsed search budget between network operations and limits unique base-repository lookups. Partial discovery is never cached as complete; manual mapping remains available. Mobile RemoteViews exposes active comparison identity and cooperative read cancellation, preserves the displayed page and leaves write jobs untouched. In-flight synchronous HTTP requests may finish or time out before the cancellation completes; no hard total latency guarantee.

0.1.78: iter_repository_comparisons streams one result per selected repository of a bounded page, retaining existing comparison and readback semantics. The desktop worker publishes repository_compared_inline events; mobile ReadJob emits per-result signals guarded by the original request/revision. Error results remain unknown and do not imply missing mappings. Cancellation prevents later results from overwriting the current view. An explicit completed-target action supersedes remaining reads; a confirmed mobile write uses the existing CommandJob and may overlap only the already-cancelled read until its HTTP request unwinds. No persistent comparison-cache authority or automatic page traversal added.


0.1.79: shared Cache stores only public repository package status observations with UTC timestamp and GitHub push metadata, keyed by Launchpad account/API version/repository. The existing worker enriches each fetched repository page; cached display does not contain a reviewed RefreshTarget and cannot authorize a mutation. Fresh explicit comparison remains the owner. The 15-minute freshness heuristic and changed push metadata select candidates for another explicit batch, not a proof of remote package freshness. Existing authorization and write readback remain unchanged. Android separates personal lists from explicitly selected provider team/organization lists; cross-provider team context and Desktop parity remain outstanding.


0.1.83: team comparison uses existing team_recipe_status and RepositoryComparison; the result identity for a team list is the exact recipe link rather than the GitHub source name. Android reuses the bounded incremental read worker and selected-result command route, retaining explicit actor/owner separation. Team list results are in-memory only; no new persistent cache or batch mutation. Desktop direct team entry and single reviewed target refresh reuse the same shared adapters. Unsupported source types remain unknown. No new remote endpoint or credential format.


0.1.84: team status cache reuses public_package_status_v1 with a disjoint recipe: key and team owner; only anonymous public observations and timestamps are persisted. Team freshness is time/status based, not proof of remote freshness. Both clients use the existing incremental comparison worker semantics. Shared refresh_package_batch accepts explicitly selected reviewed targets, deduplicates, invokes advance_refresh separately for each target with the authenticated actor and explicit owner, and returns per-target outcomes including uncertainty. No automatic resend, new remote endpoint, or persisted write target. Desktop and Android select exact targets through native dialogs; cached observations cannot authorize writes. Batch results are not atomic and do not establish publication success.


0.1.85: package list presentation categories derive from existing comparison state, not from a new cache or provider query. Unknown and import-only evidence cannot be promoted to package_current. Loaded-page filters preserve original row identity and revision; desktop uses row visibility, Android retains original result indices. Personal authenticated desktop repositories use GitHub owner affiliation by default; the explicit shared repository entry uses the existing broader affiliation. Verified target summaries use existing RefreshRow evidence only. No new remote endpoint, credentials, or write policy.


0.1.86: Paket-Build-Historie nutzt ausschließlich beobachtete Rezeptidentitäten (Teamzeile oder geprüfte Refresh-Ziele). Mehrdeutige Desktop-Ziele werden explizit gewählt; Mobile nutzt bei mehreren Zielen die bestehende Zielübersicht. Kurzbezeichnungen sind reine Darstellung; vollständige Zielidentitäten und Schreibbestätigung bleiben unverändert.


0.1.87: Lokale Sortierung behält auf Desktop die geordnete DTO-Seite als Aktionsquelle, Android filtert/sortiert die Darstellung mit unveränderten Originalindizes und Revision. Mobile Batch-Dialog filtert geprüfte Zielidentitäten nach sichtbaren Paketzeilen. Keine neuen Netzwerkabfragen durch Filter oder Sortierung.


0.1.88: explicit public-owner repository list and exact personal repository lookup use existing GitHub REST reader and DetailPage DTO; exact lookup validates owner and repository identity, may retry anonymously on authenticated 404 only, no automatic scans or persisted private data. Existing package comparison and confirmation routes remain unchanged.


0.1.89: mobile account discovery reuses existing bounded read jobs and cancellation/identity checks for separate public repository and personal recipe previews; no membership inference, no private preview cache, no writes, no automatic package comparison. GitHub REST API 2022-11-28 public repository collection uses documented sort=pushed and direction=desc. Preview is a subset, never a package publication claim.


0.1.90: read-only package_overview presentation module uses existing bounded DetailPage reads and persisted package observations. A repository/recipe entry is not a publication; stale evidence is excluded from confirmed counters. Desktop PackageHome uses existing worker, navigation and reviewed write flows. Mobile reuses existing asynchronous preview jobs; no new cache, external icon dependency or API endpoint. Bulk checking uses the loaded page independent of status filtering; write choices still honor visible selection and reviewed targets.


0.1.91: responsive QML shell keeps one result viewport, switching bottom navigation to a side rail on tablet widths. Team resource actions validate an observed membership or configured team and route through existing account/recipe reads. Original vector glyphs are rendered locally. Failed desktop preview refresh marks retained observations stale.


0.1.92: Mobile dashboard retains bounded team recipe pages only in memory keyed by authenticated actor and explicit team owner; selected team preview uses one existing recipe collection read. Preview action validates the observed recipe identity. Existing inline comparison observations update matching preview rows; no preview data authorizes a write. Both native clients expose an update entry into existing reviewed-target flows.


0.1.93: verified personal GitHub preview reuses authenticated /user/repos with owner affiliation, sort=pushed; public desktop access remains possible when no verified identity exists. Private preview rows never enter the public comparison cache. Desktop scope includes authentication and owner identity; mobile preview cleared on identity changes. Team preview request is explicit and bounded to one page; failure retains prior stale observations and is visible even without a previous page.


0.1.94: personal recipe package lists reuse the owner-scoped team_recipes/team_packages implementation with owner equal to the personal Launchpad account. Internal route names are retained; displayed scope and mutation target are explicit. No new API or write path. Home metrics count only recipe preview entries, not duplicated repository and recipe records. Personal preview receives matching review observations separately from team previews.


0.1.95: Android ListView uses a presentation-only ListModel reconciled by original row revision/index. Status notifications update changed payload roles in place, not the complete list model. Local search/sort retains original action identities; no persistent data, provider calls or changes to confirmation. Single read status is scoped to the exact inline request. Runtime acceptance pending.


0.1.96: shared overview_page_counts derives counts from the already fetched complete provider page, independently of the four-entry preview, marks additional pages and stale results. No extra reads. Mobile empty-state uses visible DTOs rather than asynchronous ListView count. In-flight single package command only marks its exact row. Existing reviewed command contract unchanged.


0.1.97: mobile ListView uses visible row count as model and index-bound DTO presentation, retaining delegate identity for same-length updates; row identity changes reset expanded details. Explicit recipe inventory uses the existing paginated reader and cache enrichment, capped at 20 pages per invocation with a partial marker, no per-recipe remote comparisons. Default preview remains bounded to one page; full inventory requested by user only.


0.1.98: dashboard GitHub action routes directly to existing public owner repository collection with original pagination, independent of Launchpad team context and GitHub token scope. Authenticated scope selection remains available for private repositories; no new API or write route. Account label derives from verified/stored GitHub identity or personal workspace fallback.


0.1.99: mobile list status and action are independent; comparison exceptions produce a non-actionable row-specific unknown result. Personal public recipe preview derives from the personal workspace account; membership discovery and writes retain verified identities. No new provider API or automatic repository fan-out.


0.1.100: Android explicit module staging includes package_overview. Import it at controller startup rather than silently failing inside a QML property getter; final private.tar diagnostic checks payload source bytes. No new provider API or CI approval gate.


0.1.101: inline review results keep a page-local read-only observation. Failed reads invalidate the actionable DTO, preserve the last observation as stale and report the row-specific error. Recipe status derived from already reviewed exact recipe targets is shared with the personal preview and public recipe cache; no additional provider reads.


0.1.102: shared package read phases wrap idempotent provider reads only; one bounded cancellable retry on 502/503/504 and sanitized phase-specific error propagated through desktop and mobile. No retry of remote writes. Android quick filters count the loaded page and retain advanced scope/filter options.


0.1.103: native overview import is explicitly logged; final APK diagnostic distinguishes source and bytecode without conflating module source absence with QML identity. Personal preview refresh merges unchanged first page into existing larger observed inventory. Scope summary remains visible with collapsed advanced controls.


0.1.104: package command completion schedules a single targeted read-only comparison batch after existing read/write workers finish. Keep page-local previous status stale, invalidate reviewed write DTO, keep command outcome on the row, invalidate affected overview observations. Scope, revision and actor prevent late readback across navigation/identity changes. No polling or duplicate mutation.


0.1.105: exact archive/series/source-name publication metadata is available independently of import/build state. Metadata-only mode does not fetch manifests or builds and does not establish provenance; publication version labels explicitly distinguish candidates from manifest-confirmed associations. Optional publication evidence preserves already observed version and SHA on subsequent read failure. Shared target DTO retains published SHA separately from recipe build checkout. No extra write routes.


0.1.106: Android explicit home/list entry may start a bounded read batch (up to three stale/unobserved rows, first page only). Per-scope session cooldown of 15 minutes applies only to automatic entry checks; opt-out persisted in existing settings. No timer, additional provider adapter or automatic pagination. Manual compare and write confirmation unchanged; QML deferred entry checks capture revision.


0.1.107: Android dashboard presents the existing verified owner repository preview, locally expandable across the already loaded page, with exact repository navigation and separate authenticated own listing. Import relation is derived from observed branch SHAs and GitHub comparison response, not inferred from package status; PPA/build evidence remains independent.


0.1.108: actual owned recipe inventory takes precedence over guessed import paths, bounded direct review of up to three recipes on one mapped base. Partial HTTP failures after import observation preserve confirmed source SHAs in non-actionable targets; no PPA-current claim without publication proof. Dashboard click uses persistent root scope.


### Project package workspace (0.1.109–0.1.110)

The existing project_profiles store remains the single owner of explicit project membership. project_repositories reads the selected explicit references in bounded pages using the existing GitHub adapter; provider failures are reported, not converted to fabricated package rows. Both native clients route directly to the existing package list and comparison actions. The picker uses repository_inventory only on explicit request, without package comparisons. Confirmed public import relationships reuse repository_preferences; every later review still validates recipe ownership and import back-reference. Wildcard profiles retain their previous resource navigation. No new database or remote write path. Live package evidence and full runtime acceptance remain open.


0.1.112: project_profiles adds optional exact recipe links without changing legacy profile identity. project_recipe_page uses existing public Launchpad session and verifies the recipe owner and canonical link before rendering the existing team recipe/package DTO. Selected PPAs are resource shortcuts, not an implicit change of recipe build target. No new mutation path. Existing comparison and readback remain authoritative. Picker reads metadata only; per-recipe comparisons run in existing workers.


0.1.113: exact selected project archive identities constrain the recipe list without mutating remote configuration. A scoped recipe read preserves its observed archive through single and batch comparisons, including mobile readback, and rejects changed archive observations. Project list starts with fresh evidence rather than the unscoped recipe cache. Existing reviewed write flow remains the only mutation owner.


0.1.114: public package diagnosis runs the production recipe inventory and compare_team_recipe adapters with anonymous Launchpad access, a disposable HTTP cache and no stored credentials. It reports source/import/build/publication evidence independently and isolates read errors per recipe. The optional GitHub workflow is independent of release jobs; no gate or remote mutation.


0.1.116: ui_appearance is the owner of the complete desktop light/dark palette and semantic status colors. Fusion renders the existing Qt widgets consistently across platform styles. PackageHome applies paired palette colors to its existing cards, headers, rows and actions; theme changes recolor existing observations without provider calls. System color-scheme changes update the palette when the preference is System. No data or credential changes.


0.1.117: Existing project resource actions retain their ordering and provider identities; explicit project package overview is offered for exact repository selections, legacy wildcard owner profiles retain owner navigation. Clearing the project context returns to PackageHome. No update-discovery eligibility or installer verification changes.


0.1.118: PackageHome reuses the existing home_preview worker and compare_team_recipe for a bounded automatic read of the loaded own recipe page. Incremental results update the same home model; no navigation or new source of truth. Explicit project profiles remain independent of account-level recipe inventory. No automatic remote mutations.


0.1.119: PackageHome is project-first; ProjectProfilesPanel creates a named local profile and exposes inline source selection from the verified GitHub inventory. A project-scoped read-only worker reuses account_recipe_matches and compare_team_recipe, isolates errors per observed recipe and renders individual targets from RefreshTarget, not inferred names or mocked counts. Direct update action delegates to the existing verified write owner; account-level administration stays in the existing navigation. No new persistent data store.

0.1.120: Project read cancellation is scoped to the entire selected membership. Package action results and errors in PackageHome do not consume legacy detail-query state. Incomplete mapping remains unknown; wildcard identities are not package candidates.

0.1.121: project_package_rows/groups/counts are presentation projections of the same production observations. Canonical archive and recipe metadata survive failed comparisons. RefreshTarget retains independent observed build history and bounded base/target validation. No duplicate provider or mutation path; intended branch/packaging policy is not inferred. Full bounded recipe-index discovery may be incomplete and remains explicitly unverified.

0.1.122: local package expectations use the existing settings owner, scoped by Launchpad account and project id. Policy comparison is a pure projection of observed recipe/target data and explicit bounded discovery completeness. The UI can adopt verified observed targets only by explicit user action; no remote reads or writes are added by policy editing. Absence and incomplete evidence remain separate.

0.1.123: the home_project worker owns one bounded account recipe discovery per request and passes its complete or partial immutable observations to the existing comparison owner. Other callers retain legacy targeted discovery. No per-source repeated inventory or path probes in the project path. Progress events identify current source/recipe, while incomplete evidence remains unknown. No new timeout, concurrency or remote write path.

0.1.124: the existing package review owner preserves observed recipe/series identities on phase-specific transport failures. RefreshTarget.recipe_check separates unresolved base, GitHub ref, imported ref and target identity from package build state. Project rows project the same evidence; no new API owner, request fan-out or persistence.

0.1.125: RefreshTarget retains immutable observed failed build references separately from last successful recipe build provenance. PublishedSourceEvidence carries failed binary references only for already inspected source publication builds with matching base HEAD. The dashboard dispatches the selected log or existing build-details worker, with recipe history as explicit fallback. No additional discovery or write path.


0.1.126: project_correction_action is a pure projection of existing dashboard evidence. PackageHome delegates to the existing assistant, recipe editor and home_project worker. Dashboard assistant entry takes the exact selected repository rather than hidden detail-table state. Post-action readback is scoped to the current project identity and affected GitHub source; the existing account inventory reader remains in use. No new provider or mutation owner.


0.1.127: home_project optionally receives an in-memory index of previously observed recipe identities for a scoped readback only, with discovery completeness false. merge_project_reviews preserves previous targets on incomplete reads as stale, nonactionable observations. Project batch selection delegates to the existing refresh_package_batch owner and readback reuses the same project worker. No new persistence, API or remote mutation path.


0.1.128: DashboardBuildContext carries the observed exact failed build and source/target identities through existing log/build-details/change-build worker jobs as UI-only context (ignored by providers). Contextual actions reuse existing owners and do not infer diagnoses. Retry readback schedules the existing scoped project read. Log keyword search and highlighting remain purely local.

0.1.129: project_assistant_defaults projects unambiguous local policy into existing wizard fields, not remote identity. Archive/series choices resolve against existing fetched options. Existing recipe_config and save_recipe_config owners remain unchanged; targeted home readback and recipe-discovery cache invalidation reuse existing helpers.

0.1.130: existing read_recipe_details owner attaches advisory recipe_component_notes from the shared package-refresh module. Uses same public Launchpad session and documented Git repository lookup/ref reads, bounded to six distinct reference reads and a local time budget between requests. No recipe execution, external provider calls, write gate or dashboard-wide extra scan.

0.1.131: RefreshTarget carries independent observed recipe attempt, binary-build evidence and exact publication link; package_chain_summary is read-only. Existing SQLite Cache stores account/target-scoped build receipts using hashed recipe identity, never recipe text or credentials. Receipts are advisory and do not alter action eligibility. Existing publication_chain adapter and recipe/history workers remain the only detail owners. No additional provider queries in the ordinary comparison.

0.1.132: project_monitor_sources selects already observed ongoing source chains. The desktop foreground timer is explicit and reuses the same home_project read worker with the known recipe index, one source per tick, independent of the existing build-list timer. No new mutation or provider owner. Incomplete results back off; hidden/minimized window, dialogs and busy worker skip polling.

0.1.133: published_source_evidence delegates bounded binary publication coverage to the existing publication_chain owner only after current source manifest and successful builds are observed. Coverage is per actual observed build link and exact target/source identity, not a proof of all expected binaries. Transport errors preserve independent build evidence. Project display and opt-in polling distinguish publication waiting/unknown from build success; mutation eligibility unchanged.

0.1.134: observe_requested_build correlates only the returned receipt link to the observed recipe attempt or reuses the existing read_build owner for one exact read per target. It validates archive and series, preserves unrelated observations, and never claims the requested build's source provenance from the receipt. Monitoring distinguishes exact request failure from an older failure. No new mutation path.

0.1.135: package_read_progress is a worker-context-only callback scope in the existing repository_links module. Existing adapter read phases report activity without changing arguments, provider reads or mutations; fetch_detail emits start/active/phase/review events on the existing worker signal. PackageHome projects real source completion and active/waiting row markers; other callers have no progress callback. No new threads, database or API.

0.1.136: compare_team_recipe optionally reuses the already observed project base/source selection and delegates directly to refresh_page, which retains full review_recipe verification. Explicit archive-scoped callers retain their existing path. The UI measures actual monotonic elapsed time via a local timer only; no provider calls are scheduled by the clock.

0.1.137: existing home_project worker receives the verified GitHub actor as UI-selected context. package_github_reads scopes the existing credential-store token to package GitHub GET calls only, never persists it or exposes it in messages. Existing anonymous path retained. Phase errors distinguish rate-limit headers and HTTP codes. Project presentation prioritizes observed import availability over older build history, preserving both independent facts. No new mutation path.

0.1.138: test-only contract correction for existing DashboardBuildContext dispatch and stale project rejection. Existing Windows updater eligibility, ready manifest, verification and explicit installation remain unchanged; version bump delivers the corrected regression suite through the coordinated build.

0.1.139: late GitHub connection probes update legacy preview scope without repeating an already observed explicit project when anonymous evidence is upgraded or the same verified actor remains. Real authenticated actor changes invalidate the old scope. Project reopen reuses existing observations. PackageHome stores only bounded local phase/status diagnostics, with worker monotonic timestamps, no raw provider bodies or tokens; the existing worker signals remain the only delivery path. No new I/O owner.

0.1.140: actual desktop startup with a selected explicit project defers the account-wide archive inventory until a PPA-dependent view needs it or the user requests account refresh. Existing resume/auth owner runs independently as a mode of the same serialized worker, no extra thread. Deferred archives reuse the existing cache/live reader without repeating resume. Project queue feedback names the blocking job and supports cancelling the queued project without cancelling unrelated account work. Explicit account refresh retains existing behavior.

0.1.141: Windows regression test fixture follows the existing explicit resume_wait=False project-selection contract. The Windows workflow retains independent packaging and runtime evidence; its final report fails on an actual regression failure instead of reporting overall success. Existing ready manifest conditions and installer verification unchanged.

0.1.142: final regression failure reporting uses a separate native Actions conditional step rather than a PowerShell comparison. The unconditional summary, existing artifacts and update eligibility remain unchanged. The 0.1.141 run passed all 417 tests and both runtime checks but failed to parse the final summary; successful workflow conclusion remains required by the updater.

0.1.143: deferred archive inventory remains eligible until the serialized worker consumes the pending archive request. Replacing a pending detail view does not lose the deferred account marker. PPA navigation reuses a queued or running deferred inventory, and clears superseded detail requests without cancelling account work. No new I/O owner or provider operation.

### LPD.8.DND – API and initial shared read contract (2026-12-09)

The existing project_assistant remains the owner of the setup workflow; recipe_admin and operations remain remote mutation owners. The desktop PackageHome already delegates exact repository corrections to open_project_assistant; Android admin_forms uses the same ProjectPlan. Extend these paths rather than creating a second writer. Existing serialized worker and account-scoped SQLite Cache receipts are the intended persistence and scheduling owners. No new service, CI gate, or automatic remote write in this slice.

Official documentation checked: https://api.launchpad.net/devel/ (projects.new_project, project.newCodeImport, person.createRecipe, code_import.date_last_successful, git_repository.getRefByPath, source_package_recipe.requestBuild and pending_builds); https://ubuntu.com/docs/launchpad/user/how-to/source-package-recipe/ (anonymous Git import and git-build-recipe 0.4 syntax); https://docs.github.com/en/rest/branches/branches and https://docs.github.com/en/rest/repos/contents (exact branch and commit-pinned file reads). Import creation and review status alone do not prove a usable ref. New shared read helpers inspect the three Debian files at an observed GitHub commit and observe the matching Launchpad import and exact branch SHA. Private sources are not automatically imported. Packaging presence is not build success.

The helpers are not yet wired to UI/worker; no automated recipe creation workflow or durable setup receipt is claimed yet. Focused offline regression cases added; execution, CI, Windows/Linux/Android runtime and LIVE-LAUNCHPAD NOT_VERIFIED. No production Launchpad mutation. Local Git access unavailable (DNS); GitHub connector remains usable.

LPD.8.DND shared setup journal: PackageSetupPlan freezes exact source, project/import/recipe identities, recipe text, archive, series and initial-build option; review is read-only. Confirmed plans and step receipts are kept in the existing account/API-scoped SQLite Cache (package_setup_v1), with compare-and-swap updates before writes. An uncertain step is read back, not automatically repeated. Existing create_project/create_import/create_recipe/request_recipe_build adapters remain the sole mutation owners. Each worker pass can return waiting/conflict/unconfirmed/complete. The current first slice accepts public sources with Debian files in the chosen branch and personally owned target PPAs. Branch changes require review of a new plan. Desktop/mobile scheduling and UI are not yet wired; test execution and runtime remain NOT_VERIFIED.

LPD.8.DND Desktop: PackageHome uses selected profile sources and loaded/pinned PPA identities for internal Qt drag/drop or button entry. The compact automatic mode in project_assistant_dialog uses the shared read-only plan and existing serialized fetch_detail worker; exact PPA/series are revalidated before confirmation. Manual assistant remains unchanged. No separate provider write adapter. Scheduler, mobile parity and runtime acceptance still open.

LPD.8.DND continuation: shared poll_package_setups selects at most one due confirmed account-scoped job per serialized worker pass; persisted retry schedule with backoff, no sleep or remote scan. Desktop timer resumes only for the current authenticated account, exposes local journal status, manual readback/continuation and cancellation; read-only journal remains available without authentication. Conflict stops automatic continuation; uncertain POSTs remain readback-only. No new remote endpoint. Tests added, execution NOT_VERIFIED.

LPD.8.DND mobile: existing AdminRow/Request/ReadJob/CommandJob and native QML form present the shared exact plan and invoke start_package_setup only after explicit confirmation. Existing manual setup remains available. Foreground timer reuses the existing serialized command slot and shared poll_package_setups; account identity is checked before starting and before presenting results. No second mutation adapter. Touch-drag and runtime verification remain open.

LPD.8.DND separate packaging: explicitly selected second GitHub branch or repository is read at its own exact commit; base must not already contain debian/ for nest-part. The existing recipe_template owner emits documented format 0.4 nest-part syntax (https://ubuntu.com/docs/launchpad/user/explanation/packaging/packaging/). Separate repository uses the same project and distinct explicitly presented import name, existing import owner and journal step; both refs must be observed before recipe creation. Existing direct-packaging journal hashes preserved. No guessed packaging, no GitHub mutation. Tests added, actual build compatibility and runtime NOT_VERIFIED.

LPD.8.DND duplicate protection: local Cache transaction claims exact project/import/recipe/build identities across jobs before provider writes, including cancelled jobs with unresolved receipts. A second plan cannot replay an uncertain POST; remote observation can still confirm a resource. Expected pending steps are projected in both clients; mobile cancels safe continuation at identity/context changes; dashboard can explicitly load the existing account PPA list without forcing startup inventory. Tests added, execution NOT_VERIFIED.

0.1.144: coordinated test-build candidate for LPD.8.DND. Dashboard can prefill an unambiguous already observed exact source/recipe mapping, always revalidated by shared review; optional first build receipts preserve returned/observed provider state separately from acceptance. Existing build/update workflows unchanged. Qt drag target regression and shared/mobile contracts added; runtime and LIVE-LAUNCHPAD remain NOT_VERIFIED.

0.1.146 mobile home uses only existing personalResources and personalSummary projections. Four-item mixed preview is a view-only bounded selection, preserving provider/key identity; count chips open existing filtered recipe list. Project management moved to existing resources page; teams and archive/tools remain reachable. No new read or write owner. Mockup values not used as data. 0.1.145 QML test request expectation corrected from inspect to setup_options.

0.1.151 mobile settings have a dedicated Flickable, separating the account/update form's content origin from virtualized result-list header layout. Only existing page navigation resets the active scroll viewport; async update status remains view-local. No new updater or auth owner. Other pages retain their existing ListView.

0.1.153 Phase A: buildDetails projects existing read_build DetailPage fields in RemoteViews, no new network adapter. Mobile header uses this projection; original field rows retained behind technical toggle and exact observed log URL unchanged. Background setup readback shares existing command slot but does not insert generic banner; setup detail expansion keyed by journal job ID. Vector glyphs reuse OverviewGlyph.

0.1.154 RemoteViews viewEpoch identifies navigation separately from revision (still required for every command). Existing rows keyed by exact package/job identity retain detail expansion during same-request refresh; no new model or network path. Scheduler read errors stay in setupPollError, cleared on successful observation and account change.

0.1.155 Phase A: QML window owns expanded detail-row identities for the active viewEpoch instead of storing expansion in recycled ListView delegates. Clear on genuine navigation or page change; same-view action revisions remain independent. Existing package and setup-job identity keys, ListView virtualization, and all command validation unchanged. No persisted UI state or additional provider requests.

0.1.156 Phase A: account Flickable anchors update controls across asynchronous layout changes, releases on navigation and manual scroll. Existing update checks and release policy unchanged. package_source_states projects observed recipe state, binary build/publication evidence and exact observed build references; mobile opens the existing read_build/log route only for a matching current row revision. No additional background request or inferred publication.

0.1.157 Phase A: normal package setup entry routes to the existing journal for exact repository matches with unfinished, non-conflict jobs before obtaining fresh setup options. Journal view scopes by ProjectPlan.full_name and existing account; background polling retains the scope. New/re-reviewed plans use existing setup_options and confirmation, including existing-resource verification. Raw manual mapping stays in repository tools. No new mutation owner or API.

0.1.158 Phase A: existing package_read_progress context feeds mobile ReadJob.progress, GUI validates active job, revision and package key; no new read path. Pinned package read strip and separate card observation vs. read activity, unknown diagnostics from existing review. No new persistence or write authority.

0.1.159 Phase A: desktop PackageHome separates existing project table, setup controls and local job journal into tabs; explicit repository picker temporarily replaces tabs. No new state owner, provider reads, mutations or journal changes. Android setup device failure still open.

0.1.160: automatic setup form defaults first_build to true on desktop and mobile, explicit reviewed plan and optional opt-out unchanged. Shared journal/adapter still own exact per-series request and readback. No retroactive mutation.

0.1.161: desktop GitHub list placeholder separates loading/empty/error from the actual result table; clear resets old columns. Existing repository scope buttons grouped in menu, callbacks unchanged. Same-query refresh keeps rows. No provider or scheduler changes.

0.1.162: ResultTable adapts widths to viewport using measured content and separately persisted preferred widths; automatic resizing never writes preferences. Existing schema keys, row identities, DTOs and action indices unchanged.

0.1.163: explicitly resized columns remain exact; saved legacy width vectors lock all columns until reset, new vectors record manually resized indices. Only unlocked flexible columns consume spare width. Viewport event filter does not dereference owner during teardown. Existing table keys preserved.

0.1.164: desktop build lists append presentation-only Buildlog action column, using current DetailRow identity and existing log/build_details worker paths. No extra reads until explicit click; no new API or mutation path. Existing DTO order retained.

0.1.165: desktop presentation separates global workspace selection, package-list actions and dashboard filters. Existing PPA table is still selection owner; compact dashboard combo mirrors it. Dashboard filters only the loaded observed rows; aggregate provider counters and read/write workers unchanged. Project administration stays in Overview.

0.1.166: dashboard same-mode transitions preserve local filter until new results arrive. Project-resource menu remains the explicit foreign-PPA navigation surface; Overview owns project administration. Status classification covers profile_ppa.


0.1.167: binary build and binary publication views reuse the compact PPA selector; existing table remains the selection owner, and selection dispatches through open_selected_ppa. PPA administration is exposed in sources only. Filter refresh uses existing read handlers; recipe-build refresh retained. No adapter or mutation changes.

0.1.168: the existing read_public_log worker attaches conservative missing-install-file evidence to LogPreview only for explicit fatal dh_install failures. Desktop and mobile project the bounded list and exact original log URL; no extra network requests, persistence, retry or inferred cause from warning-only logs. Existing preview limit and complete log export remain unchanged.


0.1.169: desktop source and recipe inventories reuse ResultTable.filter_page and the existing search input. The original source/detail row arrays remain authoritative for actions; hidden selected rows are cleared, same-query refresh reapplies the local filter, new query resets it. Pagination and batch-copy scope unchanged. Existing refresh and PPA creation handlers remain the only operation owners.

0.1.170: read_public_log remains the single diagnostic owner. BuildLogFinding carries explicit tool-message classes and bounded line evidence, with a shared DE/EN presentation formatter. The existing dh_install evidence and raw preview are preserved; partial trailing lines of truncated previews are excluded from diagnosis. No second provider, persistence, extra download, or remote mutation; findings are observed messages, not a proof of root cause.

0.1.171: refine explicit undefined-reference evidence with linker or object/section context, recognize APT package-prefix dependency and pytest collection errors; retain same worker, limits, and UI projection.

0.1.172: shared pure repair-hint projection consumes existing LogPreview evidence only; localized advisory checks for each class and an exact observed search fragment reuse the existing desktop/mobile log-search paths. No extra network, API owner, mutation, dependency, persistence or guessed source link. Existing project-bound navigation remains unchanged; hint panels are local view state.

0.1.173: explicit packaging analysis is a read operation owned by package_refresh and the existing desktop/mobile workers. Reuses public PPA reader, GitHub transport, recipe checkout and source manifest evidence. Report is a bounded DetailPage with current configuration clearly separated from observed base revision. Only verified file links; no inferred historical APT solution, write or diff. No extra reads until explicit log action; no new dependencies or persistence.

0.1.174: pure propose_control_diff inside the existing package_refresh analysis uses only observed compiler evidence and the exact base control file bytes. Small explicit header/package candidate map; preserve existing field formatting and constraints, decline complex or duplicate dependencies. Advisory unified diff and rationale are rows in the existing DetailPage, desktop/mobile copy only exact patch text. No extra reads, write endpoint, repo mutation, persistence or automatic retry; assembled source and candidate availability still need verification.

0.1.175: package_refresh prepares one immutable PackagingRepair from an observed candidate and an exact current recipe branch/control match; the existing git_discovery adapter owns the explicit write via createCommitOnBranch (expectedHeadOid) and commit/branch readback. The existing worker and mobile CommandJob own scheduling; no additional transport, credentials, background scan, persistence, retry or launchpad mutation. Confirmation shows repository, branch, expected HEAD and exact diff. A changed HEAD or control file requires a new review; unsupported provenance remains advisory. Real writes require existing authorization and are subject to GitHub branch rules.

0.1.176: immutable in-memory RepairReceipt binds the confirmed GitHub commit to the original recipe, import, owner, archive and series. package_refresh owns the follow-up projection using existing refresh_page and advance_refresh; existing receipts prevent blind repeated requests. Exact current SHA/recipe/target required for an explicit repair action. Source manifest plus observed successful binary builds and publications are the repair result, not a queued request or successful source build. Desktop and mobile keep the existing worker, navigation, auth and command owners; status refresh is read-only, no new polling, persistent repair store or provider API.

0.1.177: both mobile read paths use the shared module-level package_github_reads context; no local shadowing of the existing import.

0.1.178: the existing package_refresh analysis derives bounded literal file paths from confirmed log findings, retains only actually read base text/404 observations, and projects manifest, ABI, quilt series, changelog and current recipe composition evidence into the existing DetailPage. Known missing linker library tokens and additional known headers feed the same control candidate and existing review/write path. No second diagnostic owner, dependency solver, automatic removal or version rewrite, extra persistence, or network activity outside explicit analysis. Current recipe configuration is not historical assembled source.

0.1.179: package_refresh reuses publication_chain's bounded Debian/native archive reader after matching exact binary build, archive, series, source name and version to a unique observed source publication. Historical packaging text and manifest are read once, independently of current recipe; selected literal paths only, no disk extraction, no link following, ambiguous roots/duplicates rejected. Existing DetailPage projects archived install/series evidence and text comparisons with the observed base. Current recipe and base stay distinct from archived source and the actual patched build tree. No orig archive, checksum verification, Quilt execution, extra persistence, new provider or mutation path.

0.1.180: existing publication_chain owns DSC reads and checksum-verified logical source archive overlay; reuse bounded public download, no new provider, subprocess, extraction, persistence or mutation path. 3.0 native/quilt including orig components; selected file state/text is archive evidence before Quilt, no link traversal, signature trust, build execution or inferred generated files. package_refresh keeps independent unverified archive evidence when reconstruction is unavailable, except contradictory identity/checksum. Existing DetailPage and workers carry the result on all platforms. Actual Quilt application remains open.

0.1.181: publication_chain retains the checksum-verified Debian archive long enough to read the actual vendor/generic Quilt series and bounded patch texts, then reads the targeted preimages during the existing overlay. source_patches is a pure exact unified-diff text algorithm, not another provider or writer. Apply series to an independent logical tree, project patched selected text/state only after all supported hunks match exactly; otherwise keep pre-patch archive evidence. No second download, filesystem extraction, subprocess, patch fuzz/offset simulation, generated files, signature trust, mode or link emulation. package_refresh exposes exact/partial results through the existing DetailPage; automatic write eligibility unchanged.

0.1.182: desktop log dialog exposes the existing packaging_analysis worker directly, independent of recognized log categories, with an explicit unavailable result. Existing build identity, confirmation and mutation owners unchanged.

0.1.183: desktop project status/details and build-list failure actions invoke the existing packaging_analysis worker directly. The existing analysis accepts a missing preview for explicit repair entry, reuses the verified build and public log reader, projects concrete log evidence first, and preserves existing commit confirmation. No new mutation or transport owner.

0.1.184: chatgpt_auth owns the official OSS OAuth registration, validated identity and rotating plan credentials in the existing native credential store; no token in QSettings or model evidence. codex_repair owns the temporary local stdio App Server transport, explicit ChatGPT OAuth Responses provider and structured advisory result. Desktop codex controls opt into the existing packaging_analysis worker; no separate chat, background inference, paid API fallback or new mutation owner. The existing deterministic report is retained on provider failures. AI patch output is unverified and copy-only; no autonomous shell, GitHub token or Launchpad writes. Actual provider/Windows validation and wider repair support remain open.

0.1.185: packaging_templates provides bounded read-only exact-source candidate discovery for the existing package setup review when direct packaging is incomplete. Public Ubuntu archive and preferred VDR owners (Seahawk/yaVDR) use launchpadlib's person.ppas and archive.getPublishedSources; no global coverage claim, source identity inference, new write owner or provider calls from the GUI thread. Candidate source retrieval and Codex adaptation remain planned.

0.1.186: existing packaging_templates owner extended with configured public account/PPA scope, historical fallback and selected read-only archive/build evidence. Desktop setup worker projects a template result within its existing dialog. No new mutation or provider, no global search coverage claim. Existing manual setup retained; template generation and validated reuse still open.

0.1.187: extend packaging_templates with public GitHub repository/commit template evidence and bounded selected source file context. Existing codex_repair read-only App Server handles optional packaging draft through the same provider and structured response; no second transport or writer. Existing package setup result view shows advisory output alongside observed templates. Generation is not validation, application or publication; existing confirmed manual setup remains available.

0.1.188: existing packaging_templates explicitly queries the public PPA web search for bounded archive hints, then validates exact source publications with launchpadlib. No new provider or write owner; existing preferred sources and Codex draft path remain unchanged. Global search availability and coverage are reported separately from API-confirmed candidates.

0.1.189: packaging_draft prepares exact multi-file Debian text edits using the existing source_patches parser and shared packaging identity/plan validation. git_discovery owns confirmed Git Data mutation with explicit modes, pinned tree/commit readback and non-forced ref advance; existing package assistant revalidates the resulting commit and presents the ordinary setup plan. No model write credentials or execution, no separate build owner, no live success claim. Ref update is not a CAS against a concurrent backward branch move.

0.1.190: package_refresh attaches observed, bounded repair preimages to the existing analysis page; binary eligibility requires checksum-verified archive reconstruction and unchanged relevant Quilt preimages from the single-base manifest. codex_repair calls the existing packaging_draft preparation with exact allowed preimages; git_discovery reuses its multi-file Git Data writer via PackagingRepair and returns the ordinary RepairReceipt. Upstream paths are restricted to observed existing text files, not arbitrary model-supplied paths; no additional transport, provider or write owner. Manual follow-up and readback remain unchanged; composed recipe and automatic follow-up are still open. Existing ref-update race limitation applies.

0.1.191: immutable RepairCycle and RepairCycleStep orchestrate bounded read/dispatch steps through the existing desktop worker and package_refresh owners; explicit combined consent precedes GitHub mutation and exact target import/build. A repair-phase option of advance_refresh stops after the import request, preserves existing persisted intent and requires a separate confirmed import read before build. Existing manual callers unchanged. The Qt repair-status dialog schedules bounded single-shot observations only while idle, stops on cancellation/context change/uncertain errors, offers a new explicit review only for exact new failures, and accepts success only after published binaries. No persistent cycle journal, additional transport or automatic repeated POST.

0.1.192: PackagingComponent binds the historical root and exactly one debian-to-debian nest-part to its verified GitHub branch and Launchpad import. The existing publication manifest reader optionally matches both root and component, with component-aware cache keys. The repair-specific review projects the component onto RefreshTarget; advance_refresh remains the sole import/build mutation owner. The root must remain unchanged and imported. Unsupported composition fails closed. No new transport or persistent state.

0.1.193: the existing analysis owner resolves missing binary recipe context only from a checksum-verified source manifest and a complete unique associated recipe target. No guessed package or repository names. The bounded repair dialog schedules a new read-only analysis for one exact new failure while idle; multiple failures retain explicit selection. Existing commit confirmation and cancellation remain in control. No extra provider or write owner.

0.1.194: package_refresh retains the existing selected-build identity and source-publication path when the log is missing or unreadable. At most one related failed log from the same verified source publication is advisory only; codex_repair does not expose a patch based solely on that evidence. The existing DetailRow carries the selected build identity into the desktop's existing build-details/explicit retry flow. No guessed URL, new transport, automatic retry or write owner.

0.1.195: build_management owns the bounded unfiltered current-build snapshot, with pure Debian version ordering before presentation filtering. Same source/PPA/series/architecture group, higher version takes precedence over creation date, ambiguous ties remain visible and aggregate unknown. multi_dashboard reuses this owner per archive; desktop application selects current by default and existing paged history explicitly. Current snapshot rows and counters derive from the same observation; truncated or ambiguous observations do not claim exact totals. Existing history adapter, mutation owners, Android navigation, and provider credentials unchanged. No new dependency or persistent state.

0.1.196: equal-version candidates are reduced by creation timestamp only if every candidate has a comparable date. The existing multi-dashboard status selector retains the selected scope and filters current data only after version grouping. No additional queries or state owner.

0.1.197: publication_chain normalizes the sourceFileUrls(include_meta=True) response at the existing reader boundary: actual Launchpad metadata dictionaries contain url, size and sha256; only the validated URL enters the existing download path. DSC declarations remain the archive identity, size and hash verification owner. Malformed URL records produce a concrete reconstruction diagnostic. Realistic metadata fixtures exercise both full reconstruction and checksum mismatch; no additional provider, request or write path.

0.1.198: package_refresh separates historical manifest repository identity from unique current recipe resolution. For exact native/Quilt evidence of missing install paths, the same owner uses existing PinnedTree reads of up to three literal paths at the confirmed public repository's default-branch SHA. RepairReferenceRow keeps bounded reference text separate from RepairSourceRow target preimages; codex_repair projects both without conflating them. No guessed repository, extra provider, new write owner or permission change. Reference HEAD is not proof of recipe membership or an applicable restoration patch.

0.1.199: package_refresh prepares one bounded missing-install-file recovery on a verified single-base recipe. Full reference blobs and modes remain separate from truncated model context. Existing packaging_draft.prepare_files validates exact absent paths and original bytes/modes, yielding the same PackagingDraft and commit owner. A verified newer descendant of the actual recipe branch containing all declared files instead yields RepairExistingSourceRow; explicit UI confirmation constructs a receipt for that existing SHA and enters the same bounded repair cycle, with no GitHub write. The existing cycle revalidates recipe/target/HEAD and receipts before any Launchpad request. Unsupported or ambiguous sources remain diagnostic; no new transport or write owner.

0.1.200: the missing-file recovery owner can project exact absent-path additions onto the verified current recipe HEAD if it is a descendant and all involved historical install declarations remain byte-identical. Only still-absent paths enter the existing draft owner; original source SHA remains provenance, current HEAD remains the reviewed write precondition. No rebase of arbitrary model edits or replacement of existing source files.

0.1.201: the existing reference reader checks bounded actual listed descendant branches only when default-branch files are incomplete, preferring main if present. Alternative reference provenance requires ahead comparison and all missing paths in one pinned tree; it never changes the recipe branch. Full historical manifest SHA resolution uses the Git Data commit endpoint; short log prefixes retain the ordinary commit endpoint. Read failures expose sanitized phase/repository/SHA/status.

0.1.202: desktop repair commit confirmation uses a bounded modal QDialog with explicit repository/branch/HEAD and optional Launchpad target, read-only QPlainTextEdit for the complete diff, and fixed cancel/accept buttons. Cancel is the default; accepted actions revalidate the existing account/write context and enter the unchanged worker owner. No change to review data or mutation semantics.


0.1.203: build_management reuses its bounded current-build projection with an exact source/PPA/series/architecture scope for the explicit historical binary repair entry; successful newer build evidence terminates analysis before log and model reads, not proof of publication. codex_repair skips provider initialization for verified existing source or original-file restoration. Desktop prioritizes existing source action. No new transport, writer, polling or CI gate.


0.1.204: package_refresh extends the existing missing-install repair owner with a conservative alternative-branch review. A forward descendant must provide all literal missing files and the exact complete current debian subtree identity (including modes and nested Quilt files); changed packaging and composed recipes remain advisory. RecipeBranchUpdate binds the old text/branch/HEAD, all target series, daily flag, version template and unchanged packaging tree to the reviewed new source. Only an explicit single-base ref is replaced. Desktop reuses the scrollable confirmation and RepairCycle. The existing operations.save_recipe_text is the only recipe-text writer; optional verification checks current authenticated recipe/import identity, full target series/settings and both GitHub HEADs before writing, then checks readback. The cycle retains its receipt and runs the normal refresh owner after confirmed update, allowing a positively observed absent imported ref in this explicit context. No new transport, provider, mutation endpoint, cache schema or CI gate. Only the selected series receives the explicit build request; recipe-wide changes are visible before consent.


0.1.205: reuse the exact existing _control_candidate result as one additional read-only existing-fix proof for recognized compiler/linker missing dependencies. Historical attributable control, forward branch, exact resulting bytes and mode are required; alternative recipe branches additionally preserve every other Debian tree entry (including nested trees). The same RecipeBranchUpdate, confirmation and refresh owners are used; no dependency resolver, new model call or second writer. Other changes remain advisory.


0.1.206: codex_github is a per-analysis read-only dynamic-tool broker inside the existing codex_repair worker. It uses package_refresh's existing account-scoped GitHub GET and packaging_draft.PinnedTree, validates public repository identity and restricts reads to observed full commit IDs. Branch/history observations extend the known refs; directory/file/compare reads are bounded and cached. The app-server accepts only the registered read callbacks for the active thread/turn, returns text evidence and denies unrelated server requests. No credentials in tool results, no new provider, transport, mutation owner, persistence or CI gate. Newly fetched evidence remains advisory, not a repair preimage; existing draft/commit validation remains authoritative. Model/CLI protocol and runtime verification remain separate.


0.1.207 / LPD.WF.0: product principle classical-first with visible optional AI. Desktop repair and package-setup standard actions pass no Codex config to the existing workers, even when the account is enabled. Explicit AI actions use the same worker contracts, with visible AI-required text and settings navigation when unavailable. No second diagnostic or mutation owner. Classic template preferences use a distinct settings group, existing keys unchanged. Follow-up analysis remains classical; further AI requests are explicit. New UI tests, Android parity and runtime acceptance separate. Subsequent LPD.WF phases extend existing project, refresh and publication owners.


0.1.208: desktop separates template settings into their own tab, keeping existing keys and owner; the optional AI settings tab retains its explicit index. Android uses visible, localized availability hints in the log and package setup contexts, without implying a functional Codex runtime. No Android provider, extra gate or mutation path introduced.


0.1.209 / LPD.WF.1: pure task category/count/filter projection over existing project_package_rows in package_overview, no provider or persistent state. PackageHome applies local filters to existing native target table and preserves exact row actions; counts describe observed rows, not account-wide completeness. Per-source last check attempt timestamp is scoped to the current project identity; filters reset on context switch. Stale and unconfirmed publication evidence are not counted as current. Compatibility matrix and grouping remain separate next slices.


0.1.210: publication_chain retains observed architecture/state/build link tuples from the existing bounded exact source publication getBuilds read. RefreshTarget transports them only for the matching HEAD; package_overview projects the matrix without provider calls. Stale or historical mismatched source observations do not populate cells; ambiguous multiple attempts are retained rather than resolved by guesswork. Desktop matrix opens the existing build-details owner with the observed link. Aggregate binary publication coverage keeps its existing observed/unknown/waiting contract and is not inferred per architecture.


0.1.211: explicit project_failure_groups worker reuses read_public_log and a pure package_overview signature projection. Only observed exact-source current binary failures enter; same recipe/archive/series/source publication/SHA and matching concrete non-truncated log evidence are required. No cross-target repair reuse, persistence, additional writer or model call. Mobile package_observed_builds exposes existing exact architecture tuples in the current package card and existing validated build navigation. Full mobile project matrix remains open.


0.1.212: package_source_states exposes canonical target identifiers and a separate exact-current architecture list. Mobile compatibility dialog projects the visible package page into scrollable target cards, filters by exact archive/series and task category, shows missing observations as unknown, uses the existing revision-bound openPackageBuild action. No provider, writer, polling or persisted data added.


0.1.213: preflight is an explicit read-only worker over observed RefreshTarget snapshots, using the existing account-scoped GitHub transport and PinnedTree. It validates the selected HEAD and bounded Debian metadata, retains unresolved stages and refuses to infer assembled composed recipes. No new writer, provider, persistent state, APT solver, build execution or mandatory preflight gate. Control metadata is a conservative deb822 projection for subsequent graph work.


0.1.214: dependency graph is a pure projection of preflight reports with exact observed target scope and declared binary names. Ambiguous/versioned/qualified relationships remain unresolved; Kahn layers and actual cycle membership distinguish downstream blockage. Existing preflight UI displays advisory ordering, no dispatch or additional provider query. Successful GitHub reads are memoized only within one selected operation. Mobile matrix uses Qt-supported array iteration.


0.1.215 / LPD.WF.2: explicit preflight extends the existing worker with bounded public binary publication observations using launchpadlib, read_ppa and compare_debian_versions. Per-run caches reuse configuration and exact series/name/archive reads; limits and unavailable data remain visible. Matching versions/alternatives are publication evidence only, not APT resolution, architecture eligibility, virtual Provides or build success. No writer, new provider, mandatory gate or persistence. Mobile matrix uses the same numeric ListView model pattern as the existing package list, with independently bound row data. CI and runtime verification remain open.


### LPD.WF.2 – Architekturbezogene Publikationsbelege (0.1.216)
Der bestehende Preflight-Worker wertet bereits geladene Binärpublikationen je konfigurierter PPA-Architektur aus; literal eingeschränkte Alternativen werden pro Architektur ausgewertet. Cache, Lesegrenzen und API-Adapter bleiben unverändert. Keine Gleichsetzung fehlender Belege mit Nichtverfügbarkeit, kein APT-Solver. PinnedTree-Control liefert deklarierte virtuelle Provides als unverbindliche Graphhinweise, nicht als veröffentlichte Pakete oder Pflichtkanten. Die Android-QML-Regression sucht Matrixelemente im eigenen Popup-Content-Baum statt im Seitenbaum.


0.1.217: existing preflight reuses package_refresh._resolve_packaging_component for the single explicit nest-part debian/debian recipe shape, with fresh recipe/base/target identity checks and no Debian path in the pinned root. The existing GitHub transport/PinnedTree verifies the component HEAD and reads only its Debian files; the observed Launchpad component import ref stays distinct. One lazy public session per bounded preflight run. No recipe execution, general merge/nest/run emulation, new transport, write owner or build gate. Other compositions remain unresolved.


0.1.218: ui_dependency_graph is native presentation only, consuming the existing immutable reports and DependencyGraph with exact indices. QGraphicsScene layers and directional edges, cycles and unresolved nodes; text evidence remains available. PackageHome validates project/account/selected target before forwarding to existing package-chain, recipe-detail and recipe-build navigation owners. No additional read until explicit navigation, no provider, persistence, build dispatch or gate.


0.1.219: shared preflight.run_preflight owns the existing desktop and mobile read orchestration. Android uses the existing serialized ReadJob with immutable selected RefreshTarget DTOs and origin request/revision, retains the original package list, and discards late results. The same pure DependencyGraph projection runs in the worker; native QML layers and incoming arrows present exact node identities and complete checks without provider calls. Explicit target navigation validates current review identity and delegates to existing package status, recipe detail and recipe history paths. Closing the dialog cancels only its own read. No new provider, worker, persistence, mutation or gate. Native and CI acceptance pending.


0.1.220: mobile bounded Canvas draws the same DependencyGraph edges and numbered layers, with accessible textual evidence and exact observed build navigation via openPackageBuild. No provider read on paint. The shared relation parser handles common Ubuntu architecture wildcards, explicit qualifiers and Debian build profile AND/OR formulae. Unknown processor mappings, active build profiles and Multi-Arch metadata remain conditional rather than assumed; exact same publication cache and read budget, no APT solver or new write gate. Existing pure graph stays conservative for complex relations.


0.1.221: publication_chain reuses its existing public bounded download owner to read the exact Published binary record's binaryFileUrls metadata, verifies complete size/SHA256, and reads only the bounded ar control tar with no execution or filesystem extraction. Core preflight verifies binary name/version/architecture before trusting actual Provides and Multi-Arch fields. A declared in-scope provider name seeds at most three exact publication lookups; no archive-wide scan. Per-run metadata cache, four attempts at 2 MiB each, original time/query budget; unsupported compression or identities remain unknown. Python 3.14 stdlib zstd optional, unavailable older runtime explicitly unknown. Graph declarations remain separate from actual publication and no APT solver/write gate is introduced.

0.1.222: shared package_refresh component resolver retains the single packaging workflow contract and supports read-only preflight of up to three explicit flat disjoint nest/nest-part destinations, using existing PinnedTree and exact Git import identities. In-report component snapshots reused. Collision, nested directive, merge/run, unsupported ref and unverified source directory do not establish assembled metadata. No recipe execution, extra provider, mutation or gate.

0.1.223: Android failure grouping projects existing current visible reviews through shared package_overview project_package_rows/project_failure_candidates and runs group_project_failures in the existing inline ReadJob. Same immutable context/revision, bounded log reads and cancellation; exact Build navigation revalidates the candidate. Classic and optional unavailable mobile AI labels separated; no provider, write or duplicated grouping implementation.

0.1.224: project_advice uses existing detail worker, CodexControls AIActionButton, ChatGPT plan OAuth and isolated run_agent transport. Only the already computed bounded classical evidence is sent after explicit click; no extra provider query for the classical data, GitHub evidence tools or patch handover. Original immutable report/group data returns alongside optional advisory text even on AI failure. Existing project/account navigation identity retained; no mutation or mandatory model. Mobile displays unavailable runtime hint.

0.1.225: PreflightReport preserves source relationship field identities; shared bounded publication observations distinguish positive dependencies from build-conflict candidates. No installation or solver outcome inferred. Build-target-specific relationships without confirmed target mode remain unresolved graph annotations, never unconditional ordering edges. Direct evidence includes exact publication links where validated. Alternative-order caveat follows Debian Policy without assuming Launchpad's actual builder policy; same read caches and budgets, no mutation or gate.

0.1.226: conditional foreign-architecture candidates use the same bounded publication and SHA256-verified binary-control caches; do not treat foreign or arch-independent files as publications for a different target architecture. Existing read-only public diagnostic workflow optionally checks a real Noble debconf binary record and selected observed recipe targets through existing production readers. Separate live evidence markers, no mutation or new gate. Native APT solver / installed architecture context remain unverified.

0.1.227: explicit mobile selection captures immutable reviewed target DTOs and validates selection/revision against the current package view before dispatch to the same preflight worker; no provider call for selection. Exact graph package-status navigation narrows the existing refresh/team status request to a stable source/repository/import/branch/recipe/archive/series scope; refresh can show a new revision for that exact scope, absent or ambiguous targets stay unconfirmed. Public diagnostic runs first eligible preflight before remaining inventory; rate-limit headers distinguish quota from generic denial. No new writer or gate.

0.1.228: compact Android package status presentation consumes exact existing RefreshRow DTOs only, hides repeated technical summary and per-target raw fields behind native disclosure controls, explains pending import/build and unverified publication separately. Existing command authorization/confirmation/readback owner unchanged; no provider call for details, no mutation or gate. Full raw evidence remains accessible.

0.1.229: package_refresh.package_status_card is the shared compact status projection; exact current publication requires matching SHA and observed binary publication. Desktop keeps existing DetailRow selection/commands, compact columns plus separate technical dialog, project package chain disclosure. Shared preflight_findings counts immutable checks and unresolved edges, desktop overview and mobile collapsed evidence preserve existing exact navigation and optional AI. No additional read/write owner.

0.1.230: canonical Launchpad PPA identity follows observed /~owner/+archive/ubuntu/name; exact self_link validation remains. Explicit diagnostic getter passes through run_preflight to the existing pinned tree reads, uses existing fixed-origin GitHub GET and a read-only Actions token only for public repositories confirmed by metadata; no ambient application token, no new transport or mutation. Public live evidence remains independent of CI status.

0.1.231: regression-only correction binds the existing diagnostic transport mock before the getter captures it, and asserts exact token forwarding; the virtual-provider regression preserves observed configured architecture while requiring unknown for each dependency whose binary-control identity fails. No change to production transport, preflight semantics, UI, permissions or write owners. Public 0.1.230 live evidence records two verified pinned recipe controls and one SHA256-verified binary control, not an APT solution or build guarantee.

0.1.232: existing Launchpad adapter preferred_build_log is the single selection for build/recipe rows, BuildDetails and FailedBuild references: for Failed to upload prefer the observed upload_log_url, otherwise prefer build_log_url, retaining fallback. No inferred upload rejection cause or additional HTTP read. Mobile compatibility view uses existing exact source/build evidence and navigation; display names preserve canonical filter identities, unobserved architecture coverage is grouped, and observed source/binary upload failures open the existing build details. No new writer, provider or persistent state.

0.1.233: mobile normal package list prioritizes existing per-package actions and hides project-wide tools behind the existing disclosure. Observed last source upload failures retain exact target/attempt identity independently of aggregate task state; existing failed_builds evidence supplies an exact log URL for the existing serialized read owner, with build-details fallback. Build history separates technical fields from primary status. Shared build_log_findings recognizes explicit archive filename/content collision and formats the affected file and version-template guidance, without assuming causes from status or dispatching a write. No additional provider, persistence, or gate.

0.1.234: package_refresh.observed_upload_rejection projects the last observed exact recipe attempt independently of update eligibility, excludes stale/missing attempt identity and does not infer a current revision failure. Desktop project_task_categories permits overlapping problem/update filters; Android packageUploadRejected comes from the same existing review and uses the same predicate. No duplicate authority, additional API read or new mutation. Desktop tools disclosure and existing exact build repair navigation, Android direct observed-log navigation retained. Counts are scoped to loaded data and categories may overlap.

0.1.235: shared launchpad.upload_collision_summary derives the explicit upload rejection explanation and next step only from the existing log evidence. Same formatter feeds technical findings and primary Desktop/Android diagnosis, with distinct original tarball guidance. Raw log, search and export remain reachable in a disclosure; unknown/non-collision causes retain existing diagnostics. No new reader/writer, AI dependency or mutation. Host QML test uses a fresh observation time and retains the actual visibility contract. Android upgrade failure is not inferred to be a QML or Keystore defect without evidence.

0.1.236: a verified upload collision in a recipe log with retained exact recipe identity offers direct read-only recipe_details navigation through the existing Mobile request owner; stale revision and missing/ambiguous context do not navigate. Desktop project upload failure selects the observed log through the existing log worker and DashboardBuildContext, exposing its existing recipe editor navigation. No automatic retry, recipe write, provider, or gate. Multi-target test separates rejected and running target observations.

0.1.237: Android start prioritizes existing personalSummary and existing recipe-list filters ahead of provider navigation; the check action and bounded inventory expansion are reachable directly. Scope and incomplete error coverage are explicit, no new provider call for rendering. Desktop task buttons select the existing project_task_filter state and use the same project_task_counts/project_task_rows; no independent classification or write authority. UI regression coverage added; runtime acceptance pending.

0.1.238: build_log_problem_summary projects the existing LogPreview findings and missing-install evidence to bounded, localized next actions; no new classifier or log reader. The same projection is consumed by Desktop and Android, technical findings and raw log remain available via disclosure. No inferred root cause from unrecognized logs; collision-specific recipe navigation and existing read/analysis/write authorities remain unchanged.


0.1.239: existing account-scoped SQLite public package status cache stores the independent last-known upload rejection marker atomically with the status observation in an additive keyed table; existing caches remain readable. DetailPage transports only identity markers, no cached action authority, recipe text or log. Shared overview counts overlapping problems and updates, merges preview observations, and mobile filter retains cached problems with explicit read-only recheck. Confirmed newer observation or existing mutation invalidation clears the marker; unknown observations cannot establish a successful repair. No new provider, database, mutation or gate.


0.1.240: shared review_upload_rejection projects tri-state evidence from exact reviewed recipe attempts. Missing/partial/running history cannot clear a cached last-known rejection even if another stage reports an update. A concrete contrary completed observation across all reviewed targets permits clearing. SQLite status updates preserve the independent marker on None; mobile/desktop overview merge uses explicit cleared identities, not aggregate task state. Existing mutation invalidation remains unchanged; no provider, writer, or gate.


0.1.241: the shared upload rejection projection also uses the exact last completed recipe failure already carried by failed_builds while observed_recipe_build points at a pending attempt. Both references are projected for mobile navigation; stale observations and binary upload failures cannot create a source rejection marker. No extra reads or mutation.


0.1.243: package_overview.package_task_categories is the shared read-only task projection for loaded inventory counts and mobile list filters. Stale available/current observations require rechecking; last-known failed/running observations remain discoverable alongside unknown status, and independent source rejection remains a problem task. No cached write authority, new provider call or mutation.


0.1.244: personal mobile home-task navigation reuses the already observed account-specific recipe DetailPage in the existing team_packages view, without an additional read on entry. The request explicitly scopes the loaded inventory; refresh uses the existing bounded read_recipe_inventory worker, normal provider pagination remains separately available. Cached rows retain no reviewed action authority. Desktop stale_overview_group retains full observed problem/running counts and marks freshness separately on read errors. No new provider or writer.


0.1.245: package_problem_builds derives unique nonstale failed attempt identities from existing review evidence. Mobile single-problem navigation and Desktop selected failure open the existing log owner when an exact HTTPS log exists; missing/ambiguous evidence uses existing target/build/analysis navigation. Home inventory check selects the visible task/search intersection using the existing bounded batch owner; back uses the same account-scoped observed snapshot, never cached reviewed action authority.


0.1.246: package_stage_summary is the shared bilingual read-only four-stage presentation for Desktop selected target/project dialog and mobile target status cards. Exact import equality, last observed source attempt, binary evidence for the current source identity and publication are independent. Stale data is explicitly last-known; technical chain detail remains unchanged. No provider, writer, or gate.


0.1.247: mobile task categories during checking/queued derive from the last observed status, not the transient worker state; stale update observations are explicitly distinguished from confirmed task counts. Read activity shares the card action row with the existing details disclosure. No new read or write owner.


0.1.248: mobile activity page promotes the existing context-scoped archive/dashboard navigation, existing buildMonitor observations, and setup job reader. Administrative navigation remains under a disclosure. Home distinguishes explicit local project profiles (existing project owner) from loaded provider previews; no inferred grouping, additional API call, or duplicate monitor.


0.1.249: team_recipe_status reuses the already observed anonymous session, repository, recipe, owner and import objects only within the same synchronous worker review; existing identity and target checks remain. A sequential read-only comparison batch shares its anonymous session through a scoped context reset before each result is yielded. Initial DNS failure receives one cancellable retry, persistent DNS bootstrap failure is retained only for that batch. New explicit reads may reconnect; unrelated failures stay independent. No write operation shares this scope, no persisted credentials or remote authority, no DNS/TLS/proxy changes. Android falls back to the actual recipe title with explicit unverified source label.


0.1.250: mobile_updates retains the successful-workflow fast path and existing artifact provenance/installer checks. For an ARM64 phone only, a completed failed mobile workflow may qualify when its exact latest job set proves shared mobile-workspace and ARM64 success, x86_64 failure and dependent emulator skipped, all with matching run and commit. One bounded jobs read for that fallback, repeated before download; x86_64 eligibility unchanged. No workflow/gate, signing, package identity, versionCode, account or installation changes.


0.1.251: package_next_step is the shared bilingual read-only action explanation derived from exact RefreshTarget observations, not a second decision or repair engine. Mobile groups identical explanations and puts the existing action row ahead of expanded technical target evidence; detailed stage/version/commit/diagnostic data remains available. The pinned p4a Python recipe's optional liblzma/libbz2 dependencies are included for the mobile archive reader; real native codec round trips are diagnostic only. ModuleNotFoundError records a sanitized module identifier in technical evidence, without inferring a remote build failure. No new provider, permission, writer, or gate.


0.1.252: the isolated mobile Android build installs autopoint/gettext for the pinned native liblzma recipe's autoreconf step. The probe and runtime remain unchanged. No new gate or permission.


Android CI reliability: reuse the existing setup-java Gradle dependency cache across both Android ABIs with a key derived from checked-in toolchain inputs. In the isolated pinned p4a checkout, only the Gradle assembly is retried once after a detected Maven Central HTTP 429; other failures propagate unchanged. No mirror, signing or permission changes, no runtime dependency or new CI gate.


0.1.253: the existing sequential repository comparison batch shares complete plain account recipe inventories through a scoped ContextVar, reset before each yielded result. Partial inventories are not reused. The existing per-source import verification, target validation, bounded discovery and mutation readback remain unchanged. Debug timing records only ordinal, elapsed milliseconds and state; no repository/account names or tokens. No new persistence or provider.


0.1.254: RemoteViews permits existing read navigation for completed rows in the active package batch. Leaving a running batch for a child page retains one exact request and display page for Back, cancels remaining reads through the existing worker, and rejects late results by revision/context. Returning restores observations only; _submit clears reviewed write DTOs. Identity/workspace clear discards the snapshot. No parallel worker or automatic mutation.


0.1.255: Android current_activity reuses multi_dashboard(current=True) with explicitly selected qualified owner/PPA identities from the existing project or loaded archive list. The shared adapter verifies archive identity via _lookup/_public and preserves the qualified archive label per row, retaining existing bounded groups and current_build_snapshot as the sole version/state projection. Existing historical dashboard stays distinct; filter after version grouping; unknown aggregate on incomplete observations. No extra monitoring worker, API or write owner.


0.1.256: activity_failure_candidates projects the current bounded binary snapshot into existing group_project_failures. Missing SHA/publication keeps each attempt separate; exact-source grouping remains unchanged. The shared build_log_problem_summary renders signature evidence as bilingual next-action guidance. Android uses existing inline read and exact log navigation, without extra polling, provider or write owner.


0.1.257: the first WF.3 Android slice stores a bounded advisory preflight chain snapshot in the existing account-scoped QSettings store, one explicitly replaceable plan per account. The immutable target identity digest and dependency layers preserve intent, not write authority. Opening is offline; explicit status checking uses review_recipe in the existing read worker and only marks exact confirmed publication. No automatic mutation, new database, worker or remote API. Execution journal integration remains a subsequent slice.


0.1.258: desktop log and packaging analysis dialogs prioritize the existing repair preparation and typed outcome actions, with raw evidence behind disclosure. Classic reviewed repairs can use the existing combined confirmation and bounded RepairCycle when the full target is available; no change to remote writer, receipts, revalidation or publication success criteria. No additional provider or state owner.


0.1.259: RepairFollowupPage carries the exact observed RefreshTarget for a pure repair_progress presentation. The existing followup phase remains publication authority; accepted request, build, and publication are distinct. Desktop automatic and manual status dialogs share the progress projection and disclosure of technical evidence; terminal publication queues the existing targeted project readback. No new mutation, worker, polling or storage owner.

0.1.260: Desktop confirm_packaging_repair is the shared review for new commits, existing same-branch fixes and explicit recipe branch updates. A bilingual plain-text summary projects the immutable reviewed DTO and optional observed missing-file evidence; exact PPA, recipe, selected series and recipe-wide series remain visible. Full raw evidence is disclosed on demand, with the original fixed cancel/accept actions. Existing source takes visual priority over a competing patch. No additional read, mutation, confirmation gate, worker or state owner; all existing context revalidation and RepairCycle semantics remain unchanged.

0.1.261: desktop repair tracking keeps the live confirmed RepairCycle timers on the main window, retaining the progress dialog as a reopenable view. A scoped QSettings journal stores only exact target/commit and necessary recipe identity (no patch, source contents or credentials); decoded receipts never restore auto_followup. The idle existing serialized worker reads one waiting receipt per 60s, backs off after errors, and never invokes a write from persisted state. Existing repair_followup_page remains status authority; changed observations trigger existing targeted project readback and optional existing tray notifications. Explicit pause, same-account checks, terminal result and existing mutation safeguards retained. After restart or live limit the observer is read-only; continued writes require the existing review path. No new transport, database, parallel worker or gate.

0.1.262: Desktop JobCenter is a modeless read-only projection of existing account-scoped setup job observations, repair tracking journal, advisory package-chain snapshot, and current loaded project observations. Entries are typed and can overlap; no aggregate unique-job or publication inference. Existing setup owner exposes a local journal-list operation (no POST); repair actions reuse the same existing exact-receipt checks and pause owner. The preflight UI saves the same package_chain/v1 account-keyed proposal used by Android; explicit readback calls package_chain_page in the serialized worker, retaining only an ephemeral matching account/raw-plan result. No new queue, timer, database, write authority, or automatic chain execution. UI reloads on existing worker completion and tracking changes.

0.1.263: Desktop chain execution adds one account-scoped, plan-digest-bound QSettings record with draft/active/paused phase, timestamp and typed last observations, not reviewed DTOs or write authority. package_chain_page remains the exact remote identity/publication read owner and exposes observations to the execution projection; import/build, exact matching setup and repair receipts remain owned by existing stores. Explicit per-step action rechecks the full bounded plan and predecessor publication in the serialized worker, then uses advance_refresh with its existing phase-specific intent/readback contract; accepted or uncertain build receipts prevent replay. Persisted observations are not actionable after restart; fresh read and explicit confirmation required. No new queue, timer, remote API, or automatic chain execution.

0.1.264: a session-bound exact account/GitHub actor/raw-plan authorization is created only by explicit chain start; persisted plan phase or previous observations never restore it. The existing repair tracking timer shares idle serialized worker slots with the chain, alternating when both have work; waiting backs off to 480 seconds. automatic_chain_tick reuses inspect_chain, selects at most one topologically ready action, and delegates to advance_refresh with its existing phase-specific intent and target revalidation. Accepted/unconfirmed owner receipts and session-attempted (index, phase) prevent automatic replay. Changed source/target, observed failed build or uncertain worker failure pause automation; completion requires all planned publications observed. Existing manual actions remain separate, no new queue, timer, transport or database. No automatic repair of changed plan identity or implicit APT-resolution guarantee.

0.1.265: chain failure action performs a fresh exact-plan read, resolves the observed failed build reference, and delegates to the existing repair_build/packaging_analysis UI. Chain repair adoption is read-only: published scoped repair receipt plus fresh exact source/binary publication and old identity digest (including prior recipe text for a branch update) must match. A bounded metadata preflight of the same selected targets recalculates the graph, preserving other exact identities. Explicit adoption stores the new plan paused; existing manual/automatic chain controls remain the only execution owners and require the existing new-plan confirmation. Component-specific repairs and unrelated changed targets are not silently mapped to a base-source plan. No new mutation path, queue, timer, or database.

0.1.266: Android Activity owns entry points to existing setup/build views, mobile chain projection, and scoped shared repair journal. RemoteViews uses the existing command worker slot and setup timer for fair bounded chain ticks and read-only repair tracking; typed readbacks and execution state are the shared chain_execution contract. Session context matches account, GitHub actor and raw plan; persisted state never restores automatic write authority. Explicit QML confirmation binds revision and target text; the shared core independently rechecks plan before any write. Repair failure opens existing mobile packaging analysis; verified adoption uses shared propose_chain_repair and stores paused replacement. No Android OS background writer or parallel provider owner. Existing source fix selection uses the existing recipe branch update owner (no extra commit); explicit continuation uses the shared bounded RepairCycle. Repair authorization remains in memory, not in the local journal; Android process termination stops writes. Mobile layout reuses Activity sections rather than duplicating the desktop table.

0.1.267 desktop usability correction: PackageHome owns visible project tabs and inline chain planning; uses existing project_preflight request with exact project identity marker and the same project_dependency_graph/package_chain_draft. Shared JobCenter projection embedded in chain/activity tabs, existing modeless fallback for account without project. Persisted plan graph projects stored needs/layers and observed status from existing journal, not reviewed DTOs; selection delegates to existing job actions. No new polling, remote adapter, write authority, or plan store. Planning/replacement is explicit and uses the existing bounded account-wide plan; technical evidence remains optional.

0.1.268: repair_tracking extends the existing account/actor-scoped receipt serialization with a digest of exact recognized failure evidence, original build reference/type/architecture and fix digest. Current packaging analysis stamps fresh attributable source/candidate rows; known_repair_matches compares only published historical receipts with independently reverified candidates, exact repository/recipe/target/failure identity and identical diff digest or already-published commit. No raw log or patch restoration, no extra requests, no new authorizations or mutation owner. Missing/old evidence never blocks the normal repair path. Desktop and mobile show an advisory provenance hint; the existing publication readback still determines success of the new build.

0.1.269: desktop Debian editor uses the selected RefreshTarget and existing serialized read worker. Bounded pinned regular-text snapshot, explicit multi-file edits and fresh exact recipe/branch/repository/tree/preimage review feed the shared packaging_draft finalizer and existing PackagingRepair/DraftFile contract. No separate Git write owner, no local repository checkout, no automatic mutation; optional confirmed import/build uses the existing RepairCycle. Existing file modes and unedited metadata are preserved. Initial scope: single base recipe, existing UTF-8 LF files, no file creation/deletion, no full Quilt manager. Desktop only; live acceptance pending.


0.1.270: native Quilt series controls project existing editor text and loaded patch files only. Explicit series selection, lossless line-position ordering, reversible comment marker for disabled entries, append existing patch and open in the same editor. All changes remain ordinary local editor edits and pass through the existing fresh preimage review and shared commit owner. No new writer, provider, worker, or gate. New patch file creation and exact replay integration are not yet implemented.


0.1.271: explicit new flat .patch/.diff creation from supplied unified diff requires a loaded existing series reference and a fresh missing preimage; existing DraftFile(before=None, mode=100644), Git tree commit and readback remain the sole write path. Bounded advisory exact replay uses source_patches, pinned regular source text and projected edits, with each observed series independently identified. Unsupported formats, read limits and exact context mismatches are evidence, not a new gate or a dpkg-source/build result. No new worker, remote writer, local checkout or AI dependency.


0.1.272: Android's explicit shared-module staging includes quilt_series and quilt_review because packaging_draft now imports the former. Existing mobile UI and mutation owners remain unchanged. Desktop advisory replay distinguishes exact context conflict and edited inactive files, with explicit flat-series UI scope; no new gate.


0.1.273: desktop project workspace redesign moves the existing ProjectProfilesPanel to the navigation rail in home mode and projects its existing selected profile through a compact native list. PackageHome projects its existing observed rows into a master-detail table and selected-target inspector; actions delegate to the same MainWindow methods with exact row/target identity. Selection is restored by repository/recipe/archive/series after existing incremental updates. No new read, mutation, cache or worker owner. Light/dark rail and inspector share the palette. Visual runtime acceptance pending.


0.1.274: existing DebianEditor and project-associated build-log dialog are embedded as temporary project tabs using native widget flags; their original application callbacks remain authoritative. Quilt controls share the editor splitter, diff appears beside text. Editor context changes invalidate reviewed draft presentation, retain local edits, and preserve the original exact-context checks. Read-only log page is scoped to the current project; close and context change remove it. No extra worker, writer, or cache. Offscreen and visual acceptance pending.


0.1.275: package status reuses the exact reviewed target and existing stage/chain projections in a read-only project tab; the prior follow-up routes are retained with identity/account checks. Project-context changes discard read-only status pages. A common palette-based native widget stylesheet covers both themes; existing local home styling remains. No new API, cache, worker, or write owner. Mockup parity and device acceptance remain unverified.


0.1.276: the project rail is persistent across the existing resource views, not reparented on every navigation. The existing ProjectProfilesPanel remains selection/persistence authority; its project-open signal enters the existing project workspace while exact resource menu actions remain unchanged. No new provider, worker, or authorization. The old tile-parent regression now verifies persistent rail placement and foreign-PPA identity.


0.1.277: reactivating the selected project emits the existing project-open signal without rebuilding profile state. Compact project management menu delegates to the original local profile edit/reorder/remove methods. Removal clears the visible local project workspace, no remote mutation. No new state owner.


0.1.279: project recipe details carry the existing workspace identity in the read request; the same recipe editor controls are embedded, drafts retained across project switches, actions retain original account/project identity. Project-associated build details and packaging analysis reuse existing result presenters as workspace tabs; read-only views close on project change. Existing confirmation dialogs and remote mutation owners unchanged. Nonproject callers retain their dialog presentation. No new provider, worker, or cache.


0.1.280: existing Daily recipe configuration and manual repair status use project workspace tabs. Configuration and recipe draft presentation retain independent local edits and exact context. Account-wide automatic repair cycle retains the existing modeless owner and scheduling semantics. No new remote action or authority.


0.1.281: the approved light Windows mockup is the explicit visual reference. PackageHome gains a separate selected-package overview that projects only the existing current row identified by repository/archive/series/recipe; observation updates refresh the page, disappearance or project change removes it. Header, informational cards, contextual actions and observed builds reuse the existing target projection and MainWindow owners. No new I/O, cache, worker, remote write route, or fabricated upstream/package metadata.


0.1.283: embedded dialog presentation has explicit detach on project-context change and replacement, then rejects the old dialog even when hidden. The same detach owner handles ordinary finished signals; pending actions are never accepted by disposal. Recipe/Daily drafts remain retained on project changes. Windows design reference clarification: the maintainer-confirmed dark IDE mockup (workspace tree, Quilt patch list, editor/diff split, bottom logs and right inspector) takes precedence; the light package overview is supplemental.


0.1.284: the existing DebianEditor projects the pinned snapshot through a three-column native splitter with Quilt controls above the editor/diff split, read-only review output below, and target facts/actions at right. Bounded debounced local per-file diff is explicitly not the reviewed aggregate draft; only the existing worker result enables commit. Existing exact observed build navigation and context checks remain authoritative. No new provider, worker, or write route.


0.1.285: Quilt table is a read-only projection of the existing series_rows and local patch text, with physical-line identity attached to the row. Existing modify_series and draft methods remain the sole mutation owner. The displayed series state is not a replay or build verdict.


0.1.286: Qt navigation tests explicitly dispatch DeferredDelete without an application exec loop and verify MainWindow destruction. Theme refresh applies application-wide palette and stylesheet only when changed; existing local appearance and theme-switch contracts remain. Windows CI emits unbuffered unittest output and all test durations, with its existing coverage and timeout unchanged. Runtime improvement requires measurement in the new CI run.


0.1.287: ProjectProfilesPanel owns the native project tree; the current context-valid DebianEditor provides its bounded pinned file projection via file_tree_changed. Loaded paths are selected through the existing editor; omitted files are disabled and dirty labels derive only from original/edits. The local editor list remains the existing selection owner and is hidden when the shared tree is attached. Switching view/project or closing the editor removes its projection without altering drafts, commit authority or remote requests.


0.1.288: Active DebianEditor embeds the existing build details, log and repair-analysis presenters in scrollable output tabs when their exact observed build context matches the pinned editor target. The original presenter callbacks and remote owners remain authoritative. Other contexts retain project tabs; context invalidation and editor close dispose of embedded pages without accepting actions.


0.1.289: the right IDE inspector reads the bounded editor control paragraphs and existing packaging_identity contract for source/changelog version. Declared source and binary dependency expressions remain separate and unresolved; current local draft and observed PPA version are explicitly distinguished. The read-only projection is advisory and does not change validation, remote I/O or mutation ownership.


0.1.290: a shared package section bar projects the currently visible package overview, Debian editor or matching observed build/log page. Navigation derives identity from existing rows or pinned editor context; source/patch switches preserve the same draft, and observed build actions use existing callbacks. No parallel remote or history owner. DEB inspection remains unimplemented.


0.1.291: local DEB inspection uses the existing cancellable detail worker to read bounded ar and tar streams. It exposes literal control metadata and file/control-member listings, never extracts or executes package content. The project presenter binds the result to the original package/account scope, and explicitly does not claim published-artifact provenance. Direct Launchpad artifact selection is not implemented in this slice.


0.1.292: exact current source publication relationships select published binary records, rechecked before a single bounded artifact read. Existing publication_chain binary metadata/hash transport is shared with the existing control-only reader. Both local and in-memory remote inspection use the same read-only DEB parser. Remote control identity and publication evidence are explicit; no assertion of Git commit provenance, no new mutation owner.


0.1.293: GitHub source browsing uses git_discovery's existing transport/credential owner and PinnedTree for immutable commit/tree resolution. Read-only text previews verify Git blob hashes; commit pages and details use official REST pagination. Project-scoped native page uses the existing cancellable detail worker; no mutation or packaging draft ownership transfer.


0.1.294: read-only repository branch/tag collections use existing paginated transport. Selected ref SHA is an immutable browser snapshot; same-repository compare uses explicit pinned base/head and reports provider status/counts and available files, not a local merge or complete diff guarantee.


0.1.295: existing source browser/worker projects GitHub's fork parent/source repository metadata. Cross-repository comparisons pin the selected fork snapshot and a freshly resolved upstream default-branch SHA, using the existing compare transport. No sync, merge, or patch-removal authority is added; fork-only and upstream-only counts are directional observations, not proof of patch equivalence.


0.1.296: read-only pull requests share the existing project-scoped GitHub source presenter, credentials and cancellable worker. PR detail uses actual head/base SHAs; paginated files, reviews, conversation and inline comments are checked against the selected PR before and after each collection read. Provider mergeability is advisory, never merge authority. No writes in this slice.


0.1.297: the project inspector and overview quick actions open the existing native GitHub source workspace directly for a repository row, including rows without a PPA or recipe. The same package navigation context and GitHub read owner are reused; no synthetic publication or additional remote authority. Repository-only overview labels and actions distinguish missing packaging identity.


0.1.298: native PR action dialogs bind the selected repository, workspace account and displayed PR identity. The existing serialized detail worker invokes git_discovery.write_github_pull through the same verified token and _write owner; no new transport or authorization. Creation reads explicit repository/branch identities, comment/review/merge revalidate the selected PR SHAs, merge sends the expected head SHA. Specific resource readback precedes refreshed PR detail; uncertain writes are not replayed. No independent mutation state or additional gate. Desktop slice; live acceptance pending.


0.1.299: outgoing PR actions select existing observed parent/source relationships and reuse write_github_pull after fresh relationship and destination identity checks. Confirmed upstream detail projects into the original fork context without substituting a foreign repository as the current workspace. Inline single-line comments derive old/new coordinates from complete reported unified diff hunks; the same PR file page and head/base identity are rechecked before the existing write owner sends the exact path/side/line/commit. Specific resource readback precedes refreshed comments. No new transport, worker, permission gate or write owner. Native multi-line review and upstream workspace parity remain open.


0.1.300: the persistent rail gives its remaining vertical space to the existing resource navigation. WorkspaceProjectTree reports a bounded content-based preferred height instead of an expanding empty viewport; tree expansion/editor projections update layout geometry. The same ProjectProfilesPanel and resource navigation remain authoritative; no new state, provider or worker. Small windows and long trees retain native scrolling. Visual acceptance pending.


0.1.301: MainWindow owns a bounded in-memory route history for resource requests and home navigation, scoped by existing account/actor workspace identity. PackageHome tracks still-present project tabs within the current project; Back selects rather than rejects or closes them. GitHub source uses a bounded history of already observed page DTOs in the same project/repository context; restoration does not issue a mutation or a new provider read. The existing worker and context checks remain authoritative, no persistent navigation store or new write owner. Modal dialogs, full editor substate and Android parity remain pending.


0.1.302: DebianEditor maintains a bounded in-memory history of existing file paths, Quilt visibility, series choice and still-present output widgets. The shared Back action delegates to that history before changing project tabs. Restoration uses existing editor selection methods, never draft replacement or remote operations. Same-output refresh does not record the transient default tab; invalid contexts clear history. Existing draft and review authority remains unchanged. Modal and Android navigation parity pending.


0.1.303: Android's persistent QML shell owns only bounded main-page history and the actual origin of a remote page; RemoteViews remains authoritative for provider request history. Header Back and existing system shortcut share one action, account/project changes clear the shell history. Desktop build-details-to-log navigation retains the embedded parent page and passes a scoped read-only return route for standalone logs; restoration reads fresh build details through the existing worker. No remote write on Back. No general modal history or complete device acceptance claimed.


0.1.304: pinned GitHub source snapshots project paginated Check Runs and their annotations using existing source read owner and credential context. Annotation reads verify selected check identity and commit. Existing Actions page owner lists run-scoped artifact metadata after checking workflow/run/head identity; no automatic download, extraction or installation. Both use the existing asynchronous navigation. Artifact export, comparison and individual job retry remain open.


0.1.305: the existing artifact streaming transport accepts a repository path for explicit Actions ZIP exports without changing installer-specific callers or installation policy. Actions export validates the selected run and fresh artifact metadata, streams into a temporary directory on the destination filesystem, compares a supplied SHA-256 and replaces the destination only after verification. Missing provider digest is reported separately from a verified match; no extraction or execution. Existing detail worker owns the transfer and cancellation.


0.1.306: targeted job retry uses the existing actions_commands write owner. The observed attempt page and current run identity are revalidated before the explicit POST to the selected job; acceptance and readback are distinct and uncertain requests are not repeated. The existing worker serializes the operation. No new authorization mechanism or background mutation.


0.1.307: the Actions read owner compares two explicit workflow run attempts by verified run/workflow/attempt/head identity and bounded paginated job observations. Unique job names are presentation-level matching keys only; ambiguous or incomplete inventories are not paired. Run status, per-job duration/delta and step evidence remain separate. Existing resource navigation and detail worker present the comparison; no new persistent cache or write path.


0.1.308: Mobile RemoteViews projects commit-pinned check/annotation DTOs and run-scoped artifact rows from the shared GitHub source and Actions adapters. Attempt/candidate selection is local presentation of the observed run page, with the shared comparison adapter revalidating both attempts. Targeted retry uses the existing command worker and confirmation with dependent-job effects disclosed. Artifact export uses the shared verified ZIP exporter and existing ExportJob; content URIs are copied from a fully staged archive using the existing Android document adapter (external provider replacement is not guaranteed atomic). Revision and account scope prevent stale UI exports. No second remote adapter or mutation owner.


0.1.309: the existing GitHub source-page owner reads repository-scoped issue collections, individual issue metadata and issue comments independently of any Git SHA. PRs are excluded from issue lists without inventing pagination totals. Repository and issue/comment identities are checked; the desktop source tab and mobile RemoteViews project the same DTOs and existing read workers. No additional write authority or private cache.

0.1.310: GitHub issue mutations reuse the authenticated GitHub transport and the existing desktop serialized detail worker. The repository-scoped issue detail DTO is the readback; text and state updates compare the observed fields, comments verify the returned comment identity, author and body. No new remote authority or cache. Android write UI remains open.

0.1.311: mobile RemoteViews projects the same verified GitHubSourcePage issue DTO into DetailPage after a CommandJob mutation, using native command forms and existing navigation/revision/account context. Create opens confirmed issue detail with the original list in history; no new API owner or cache.

0.1.312: issue metadata catalog pages use the same repository issue read/command owner and bounded pagination. Targeted add/remove operations preserve unrelated issue labels/assignees; the milestone assignment uses the observed number, not a title. The shared write owner validates the selected catalog row and confirms the specific association before returning fresh issue detail. No additional cache or provider.

0.1.313: repository issue catalogs are independent of issue numbers or commit SHAs. Native desktop and mobile forms reuse the existing issue command owner; catalog POST/PATCH checks repository and observed entry identity, confirms returned ID and fields by GET, and refreshes the bounded list. No new mutation transport.

0.1.314: public Launchpad bug searches use the selected project/archive searchTasks collection with existing page slicing and read workers. Task and bug identities remain separate; detail/comments revalidate the observed task, bug and target links before following the shared bug resource. Both native clients use the same DetailPage/LaunchpadBugRow projection; no new cache or mutation authority.

0.1.315: Launchpad bug reads optionally use the existing authenticated session; desktop and mobile command workers call the same bug mutation owner. Report-level title/description/tags and task-level status/importance/assignee are separate edits. Fresh authenticated readback confirms changes, with no automatic retry. No new persistent private cache.

0.1.316: native project bug creation uses the common authenticated bug owner and explicit visibility; the returned bug is reloaded and its exact project task verified. Project milestone assignment uses the documented project lookup and task field, not a synthesized URL. Both clients navigate to the confirmed detail without duplicating remote mutation logic.

0.1.317: the native startup page is separate from the existing project IDE and does not request project package checks. Provider actions route through the existing detail workers, project tiles through ProjectProfilesPanel. Android prioritizes provider and project entry points, with package tasks explicitly expanded. No new cache, provider, or mutation owner.

0.1.318: desktop and mobile primary navigation exposes direct provider entry independently of local projects. Existing provider/list routes and workers are reused; personal package tasks remain accessible explicitly. No change to persistent profiles or API ownership.

0.1.319: the existing GitHub source-page presenter and commands accept either the original package/project selection or a standalone repository workspace context (account, GitHub actor, observed repository). The native main stack hosts the same source page without a package mapping; source history stays scoped, no new API transport or write authority.

0.1.320: Android repository workspace is an explicit observed-row route, not a package check. Existing GitHub source-page owner provides pinned tree/blob and PR reads; Request carries the confirmed path/head. Native source and PR rows expose only observed navigation targets, existing detail/issue/action workers retained.

0.1.321: native Launchpad landing pages on desktop/mobile route to existing explicit account/PPA/recipe/project operations and preserve the originating navigation entry. No API read is required merely to enter the landing page. Existing workers, account authority and package-management routes remain unchanged.


0.1.323: desktop and Android start routes expose the existing account-scoped repository and archive collections without a tool landing page or implicit package check. Launchpad projects have a separate direct entry; the prior tool landing page is retained as a secondary navigation target. The start owner labels project existing account/actor settings, no new provider reads or mutations. Local projects remain owned by existing project profiles. Subsequent bidirectional mapping must distinguish desired targets from observed import/recipe/publication evidence and reuse the existing mapping and package-refresh owners.


0.1.324: provider list navigation carries the explicit browsed owner independently of the signed-in actor and saved local project/owner context. Desktop owned_projects reads the explicit target or existing account fallback. Mobile exposes the current request owner and list kind and uses the existing public readers or observed membership-scoped organization reader; no new API transport, credential or persistence owner. Launchpad list switch retains the selected owner. Existing read history and worker scope remain authoritative.


0.1.325: exact list refresh reuses the active query and page instead of resolving the default account again. The standalone GitHub workspace explicitly enters the existing repository_recipes read owner with the observed repository and local association; mobile follows its existing revision-scoped child request. Existing recipe/association evidence and back navigation remain authoritative; no additional mapping store or remote writer. Reverse PPA provenance and desired targets remain separate subsequent slices.


0.1.327: repository_links.ppa_repository_links is an explicit bounded read over the selected archive owner's recipe metadata, exact daily_build_archive_link and verified base/import back-reference. The existing per-read base/time bounds apply; no archive-wide package scan, no inferred GitHub name. Local planned_ppa_targets projects the existing account-scoped project PackageExpectation store and never becomes observed evidence. Both desktop and mobile reuse existing detail/read navigation and typed recipe/repository actions. No new cache, provider, persistence or writer. Configured recipe sources do not prove actual publication provenance.


0.1.328: repository_policy_projects and save_repository_expectations project and update only one exact repository's local PackageExpectation rows through the existing project policy owner, preserving all other repository rules. Desktop reuses its project policy editor scoped to the current standalone repository; Android uses the same validated local contract with the existing request revision and account context. No new persistence, provider, credential, remote write or automatic build. A local project membership is required by the existing policy model; the existing project editor is offered with a prefilled repository.


0.1.329: git_discovery._branch_page is the shared bounded branch metadata reader for REST detail and desktop source views. It retains REST pagination and branch identity, optionally obtains exact HEAD commit dates in a single read-only authenticated GraphQL query, normalizes UTC and treats missing dates as unknown. Local sort uses loaded data without extra requests; action targets stay bound to the displayed SHA. Public/GraphQL-failure lists remain available, with explicit missing-date indication. No full-inventory scan or new persistence/transport owner.


0.1.330: PPA recipe mapping navigation delegates the explicitly selected observed recipe and exact archive to the existing team_recipe_status owner, which revalidates recipe/owner/target and uses the established package and source-publication evidence chain. A local policy row or mismatching archive cannot enter this review. No automatic inventory scan, new authority, or remote mutation on opening the view.\n

0.1.331: Android repository overview groups the existing row actions locally into GitHub navigation and Launchpad packaging. Secondary GitHub actions expand through the existing view-scoped row presentation state; no extra request, reader, writer, or persistent setting. Target editor and row actions retain existing observed row/revision scope. The single-row overview does not expose a list filter.


0.1.332: native standalone GitHub source-page navigation groups existing callbacks in explicit GitHub and Launchpad menus without additional reads or changing the existing source table, scope, or project IDE. Android singleton repository overview ignores list filter presentation state; all request identities remain unchanged.


0.1.333: mobile archive list presentation expands existing actions locally. Single-archive dashboard navigation resolves existing child_requests for the exact current archive and revision; the existing readers, planned_ppa_targets projection and navigation history remain authoritative. No new provider or mutation owner.


0.1.334: desktop PPA workspace routes carry the exact owner/archive tuple across dashboard and explicit read-only source, binary and public settings views. The application worker delegates to existing public readers and projects their results to DetailPage; no extra provider, mutation or persisted selection. Existing personal PPA management remains separate.


0.1.335: mobile project navigation delegates existing child_requests from the selected project workspace identity and revision; expansion is presentation-only. Desktop restores the observed project route in its existing repository view and import form default. No new API transport, permission, mutation or persisted owner.


0.1.336: active main-area presentation derives from desktop view mode or mobile page/provider/project scope. The existing navigation history and request owners remain authoritative; active styling adds no data fetch or persisted selection.


0.1.337: associated-recipe rows retain the observed archive link. Shared observed_recipe_target validates the existing recipe/owner/archive DTO for explicit navigation; desktop/mobile route through existing profile PPA/dashboard and team_recipe_status(expected_archive) owners. Recipe and archive owners remain distinct. No implicit reads, new storage or remote mutations.


0.1.338: branch-scoped entry seeds new rows in the existing repository-wide PackageExpectation editor. Selected branch comes from the current observed row, not a guessed default. Existing rules remain visible and unchanged until explicit save; no second store, extra provider reads or mutations.


0.1.339: explicit recipe chain reads project existing local expectations by exact repository membership and reuses recipe_branch for the configured base. Local target comparison is limited to the selected observed recipe and verified import back-reference; configuration agreement is not build provenance. Existing package status remains the evidence owner; no extra network calls or persistent state.


0.1.340: desktop PPA mapping passes existing local policy to the same explicit recipe-chain owner; configured series and historical build series remain independent. No extra reads or persistence.


0.1.341: scoped desktop source page retains SourcePublication in SourceDetailRow; explicit source chain request passes the selected archive owner to the existing publication_chain reader, preserving exact source identity and parent offset. Existing personal source actions remain unchanged.


0.1.343: source-publication binary rows retain the observed producing build reference in the existing DetailRow. Desktop and mobile delegate explicit build detail navigation to the existing reader and preserve source-chain context; no additional automatic read, recipe inference or mutation.


0.1.344: direct PPA binary-publication lists retain the observed producing build reference in the existing DetailRow, with existing filter and pagination semantics. Both native clients delegate explicit navigation to the existing build detail owner; no extra automatic API call or new mutation path.


0.1.345: BinaryPublicationRow retains distinct observed publication and build identities. Desktop selection restoration uses publication identity rather than a potentially shared build, and build command readback leaves publication cells unchanged. No new read or mutation owner.


0.1.346: the existing BuildDetails DTO carries the observed current source publication link and source name/version for binary builds. The publication_chain reader follows that exact link on explicit action, verifies source type/archive/name/version/series and shares existing collection rendering. Desktop route history and mobile Request history retain the originating context; no added automatic read or write authority.


0.1.347: an explicit source-chain action for a binary build with no observed current source uses the documented getLatestSourcePublication method on the revalidated exact build. Inactive publication status is retained, null is displayed as no source reported; both paths share the existing source reader and navigation. No extra automatic read or write authority.


0.1.348: guided repository entry cards delegate to the existing repository links, source browser, local expectation editor and package setup owner; no new writer or persistent workflow engine. Existing template search accepts the explicit target PPA and prioritizes bounded observed public archive dependencies over generic candidates; dependency failures are reported without blocking other sources. Full source packaging adoption will reuse the DSC reconstruction and existing draft/commit owners. Design and all later stages are recorded in WF.6; runtime acceptance pending.


0.1.349: deterministic source-template adoption extends the existing DSC reconstruction reader with bounded packaging collection, then feeds the existing PackagingDraft finalizer and commit/setup owners. Explicit candidate selection, observed current target/dependency versions and user changelog author; no new API transport or write authority. Quilt review supports newly projected Debian directories without treating replay as a build. Desktop entry only; Android adoption UI pending.


0.1.350: explicit version override remains compared to observed versions; adoption draft edits reuse pinned-tree finalization and Quilt review. Mobile template and draft requests delegate to existing core readers, explicit GitHub commit uses shared commit_setup_draft readback with no new mutation owner. Account/revision binding and separate Launchpad confirmation retained. No inferred upstream version or patch removal.


0.1.351: adopted packaging can target an existing separate branch/repository via the existing setup recipe nest-part contract. The draft is pinned to the packaging HEAD; Quilt uses the source HEAD, which is independently checked before commit and after readback. The changelog records the exact donor publication link. Read-only sync comparison uses two DSC-verified donor trees and the pinned local packaging tree with explicit per-file state/diff. No sync writer yet; future application reuses the existing draft owner.


0.1.352: donor sync comparison returns immutable per-file evidence and a bounded latest-publication selection. Explicit incoming/local/edited decisions feed the existing draft finalizer and commit writer; changelog history is merged with local precedence. Sync commit has no independent Launchpad writer; existing recipe and refresh workflow remains the next action. Both clients use shared core; combined Quilt replay for split source trees and runtime acceptance pending.


0.1.353: shared Quilt review reads Debian paths from the pinned packaging tree and other paths from the pinned source tree for split recipes, overlays reviewed edits, and includes retained and new series in synchronization. Overlapping Debian roots remain unverified. Advisory only; no new writer or build claim.


0.1.354: post-sync continuation retains the selected archive, series and version with the committed draft. Explicit bounded recipe review reuses the account recipe index and existing component resolver; confirmed candidates lead into existing editor and package status owners. No independent writer, journal or automatic build.


0.1.355: desktop post-sync recipe navigation includes existing build history and error analysis; explicit recheck clears the former selection. Existing navigation takes precedence over dialog-close refresh. No separate diagnostic or write owner.


0.1.356: sync recipe rows carry immutable observed import identities and exact refs plus a header-only version proposal. Existing recipe editor/form and import details own all explicit changes; stale recipe text never receives an old proposal. No added persistent state or write owner.


0.1.357: guided sync mutations reuse existing recipe text, import and build adapters. Exact current recipe/branch/target verification and the existing import/build receipt cache retain uncertain results; the build receipt identity includes both pinned refs. No independent transport or automatic external mutation.


0.1.358: post-sync review projects existing build receipts, reuses the bounded build detail reader and navigates to existing error analysis for the exact failed build and recipe. No independent repair or automatic retry authority.


0.1.359: explicit sync continuation runs in the existing worker, deduplicates selected import identities, observes only the pinned recipe refs with bounded cancellation-aware backoff, and invokes the existing verified build owner. No persistent authorization or separate scheduler. Timeout is not a failed remote import.


0.1.360: the existing package setup journal and scheduler own the durable sync-build job type. Persist the minimal authorized recipe and pinned import identities, use existing CAS claims and operation receipts, and project the same progress DTO. No extra database, transport or worker. Existing setup jobs remain compatible.


0.1.361: fork PR watch reuses the existing GitHub REST owner and serialized desktop project monitor. Exact repository IDs separate outgoing PRs from unrelated same-owner forks; bounded upstream reaction reads distinguish observed maintainer comments/reviews from own pushes. Account-scoped SQLite observation stores only PR state and reaction identifiers for deduplication. No automatic GitHub writes. Android explicit view shares the reader.


0.1.362: the existing actor-scoped fork-watch cache retains unread event generations, known open identities and last reaction observation. Acknowledgement clears only presented generations. The bounded reader revisits missing known open PRs and rotates review reads. Mobile in-app observation uses the existing serialized workflow timer and command slot, not a second API owner or service.


0.1.363: the fork-watch reader advances one persisted creation-ordered page per destination, alongside the current updated page and bounded known-PR reads. Cursor and evidence commit together in existing SQLite. Mobile PR creation uses the same reviewed relation and authenticated write/readback owner; mobile PR notifications share the Android notification bridge with independent channel/ID and opt-in. No background service or new provider transport.

0.1.364: PackageSetupJob projects the exact recipe link from the existing account/digest-validated sync journal. Desktop setup views and mobile setup jobs reuse the recipe build history read/navigation owner; no new API, storage, timer or write authority. Completed sync requests are labelled as build requested, not publication success.

0.1.365: accepted sync-build journal step projects the exact link and series. Existing read_build owns resource identity; shared scoped reader additionally checks archive and series before existing details/repair UI. No new mutation, persistence or polling owner.

0.1.366: local sync journal projects original ref identities and recipe text already stored. Pure sync_job_repair joins only a unique account-scoped repair-tracking receipt with exact failed recipe build, archive, series, unchanged recipe text and historical single-base or composed refs. Existing repair followup remains sole mutation/publication owner. No duplicate build, storage or timer; no branch-change inference or restored write authorization.

0.1.367: existing repair observation signature optionally carries exact new failure kind/link from the verified followup page. Historical two-field signatures remain readable. Sync repair projection follows a unique observed successor on the preceding corrected component commit, bounded by existing attempt limit. Existing readback and receipts retain dispatch ownership; desktop resume requires fresh observed target and explicit user consent, no persisted write authority.

0.1.369: explicit durable repair-build job in existing package_setup_v1 binds account, GitHub actor and sanitized exact receipt. Fresh repair_followup_page review and CAS step claim precede existing advance_repair_followup. Same scheduler/backoff, readback after uncertain dispatch, publication only from typed existing page; no new API or database. Existing in-memory first repair and recipe-branch update path remain separate legacy entry paths; scheduler avoids concurrent active cycle dispatch in the same client.

0.1.371: same-branch initial desktop repair registers the explicitly confirmed exact commit in the existing journal in the commit worker before returning; verified existing-source actions register without any Launchpad write. Scheduler performs fresh verification. Journal observations are projected into scoped tracking without reconstructing write permission. Recipe branch update remains on the existing explicit path; no second new API or database.

0.1.372: the durable repair job optionally includes a recipe-update step using the existing exact recipe verification and save_recipe_text owner. Read-only old/new observation verifies identity, configuration, import and refs; CAS claim before mutation, unknown result never replayed. Explicitly reviewed branch changes register before any write, then the existing import/build/publication flow runs only after observed recipe change. No new transport or persistent schema; legacy in-memory cycle retained for compatibility tests, no branch-update UI entry dispatches through it.

0.1.373: sync lineage permits an explicitly verified single-base recipe transition only when its previous branch, text and HEAD match the exact failed source identity; subsequent verified failure links use the new recipe text and corrected ref. Ambiguous or changed targets remain unlinked. Committed repair handling never starts an in-memory automatic fallback; existing journal owns confirmed automatic work.

0.1.375: remove legacy RepairCycle, worker dispatch and in-memory UI scheduling on both clients. The persistent account/actor-bound setup scheduler is the sole automatic repair writer; read-only tracking remains for historical/manual receipts. Existing refresh and recipe adapters unchanged. Regression contracts exercise temporary SQLite journals, restart, pause, explicit registration and no repeated mutations. CI/live acceptance pending.

0.1.376: completed sync-commit receipt in existing package_setup_v1 records the minimal account-scoped confirmed commit and pinned split-source/target/version context. It has no claimable step and is excluded from automatic scheduling. Both clients reopen existing recipe review; subsequent writes still require explicit user confirmation and fresh refs. No new schema or transport.

0.1.378: Android retains transient reviewed sync context and local overrides in existing Request history. Per-file editor updates only local comparison rows and existing prepare_sync_draft validates all overrides against pinned refs and Quilt. No persistence of uncommitted text, new writer, or transport.

0.1.379: mobile adoption patch edits use the same revise_adoption owner as desktop, via the existing read worker and transient Request history. No new mutation or patch storage; only existing reviewed commit action can publish the revised draft.

0.1.380: mobile guided repository cards delegate to existing scoped upstream/fork PR requests and the existing packaging target editor. No new provider, persistence, authorization or mutation path.

0.1.381: the mobile template search projects the existing template_summary from the observed result; QML no longer substitutes setup confirmation text for search evidence. No new data source or writer.

0.1.382: mobile associated-recipe view reuses the existing mapping dialog and repository_recipes read owner. Explicit local remember/reset uses repository_preferences with the same account/repository identity; the resolved canonical repository is retained in the current request for pagination and refresh. No provider write or additional transport.

0.1.383: mobile admin_page invokes the existing search_github_templates owner on PackagingTemplateResult using the shared default GitHub sources, in the existing cancellable read worker. Adoption remains restricted to observed Launchpad publication candidates. No new transport, persistence or mutation path.

0.1.384: Android setup and donor synchronization forms share the existing explicit preference resolution against observed archive and series choices. Source and packaging branches remain editable; no new read, persistence or mutation path.

0.1.385: branch-list guided setup delegates to the existing desktop and mobile setup owners. Android carries the observed repository row in its existing Request; explicit branch selection seeds configuration rather than resuming a repository-wide job. No new transport, persistence or writer.

0.1.386: keep explicit branch selection separate from project policy defaults in the shared mobile setup entry. Other explicit project preferences and repository-wide resume behavior remain unchanged.

0.1.387: Android exposes the existing desktop packaging-template QSettings keys; explicit save/reset and per-review immutable source preferences use the existing bounded shared public searches. No additional storage, provider write or AI call.

0.1.388: mobile template result specializes the existing DetailPage with the shared search URL, including empty results. The explicit external action is scoped to the current setup review; no new search owner or mutation.

0.1.389: fork_pull_watch advances per-PR reaction cursors in existing evidence, one page per category per selected PR per pass. A partial chronological review scan retains the previous verdict and temporary reviewer digest/vote until the final page. No new table, timer, request budget or remote writer. Dynamic pagination is observational, not an atomic snapshot.

0.1.390: Android PR action rows carry reviewed PR identity and, for inline comments, observed file/offset/diff. Generic mobile forms and command owner delegate comment/review/merge/inline to existing write_github_pull, with actor/revision binding and confirmed readback projection. No new writer or provider endpoint.

0.1.391: mobile classic Debian editing uses the exact package target, existing DebianEditorSource snapshot, immutable local multi-file edits and the shared prepare_debian_editor worker. Explicit commit uses the existing PackagingRepair writer and follow-up. No second editor validation, no remote write during local edit/review, no AI. Structured Quilt actions remain a follow-up.

0.1.392: mobile Debian editor projects structured series actions from current local text; the desktop quilt_series helpers preserve ordinary flat entries, options and comments. New patch creation updates the selected series in the same local multi-file draft; discarding only a new local patch removes its local series references. Existing shared review/commit is unchanged.

0.1.393: desktop and Android share editor_metadata_facts and editor_local_diff in the existing packaging_draft owner. Android projects declared metadata and dependencies, observed publication separately from local edits, and on-demand bounded local diff preview. No transport, persistence or mutation changes.

0.1.394: publication_chain accepts .tar.lzma in existing source archive selection and DSC reconstruction; bounded LZMA-alone decoder verifies complete stream with no trailing bytes. Native, Quilt and component paths use the same reader and unchanged DSC verification and text packaging projection. No new transport, writer, or extraction to disk. Binary and symlink adoption still unsupported.

0.1.395: shared read_debian_editor enumerates the pinned Debian subtree breadth-first (12 directories, existing 24-blob budget), prioritizes standard packaging metadata, and exposes omitted paths through the existing snapshot. Both UI paths retain the same text editing, review and commit owner; no symlink following or new remote write.

0.1.396: adoption/synchronization use the shared DraftFile with exact bytes or literal internal relative symlink target plus Git mode. Archive validation never follows links, required metadata and Quilt editing remain regular text. Existing commit_packaging_draft creates verified Base64 Git blobs for opaque entries and rereads bytes/modes on the pinned new commit before non-forced ref update. No alternative writer, persistence or transport. Desktop and Android use the same text-merge eligibility predicate.
