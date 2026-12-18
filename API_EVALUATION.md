# Launchpad App – API-Evaluation (LPD.0)

Historischer API-Vertrag ab 2026-12-05. Dokumentierte Anbieteroperationen und damalige begrenzte Laufzeitevidenz bleiben getrennt. Für aktuelle Plattformabnahme siehe Roadmap und Android-Parität; diese Evaluation ersetzt keinen neuen Live-Test.
[Architektur](ARCHITECTURE.md) | [Roadmap](ROADMAP.md).

## Quellen und Versionsentscheidung

- [REST 1.0](https://api.launchpad.net/1.0.html)
- [REST beta](https://api.launchpad.net/beta.html)
- [REST devel](https://api.launchpad.net/devel.html)
- [Offizieller Python-Client](https://ubuntu.com/docs/launchpad/user/how-to/launchpadlib/using-launchpadlib/)
- [Python API Beispiele](https://ubuntu.com/docs/launchpad/user/how-to/launchpadlib/python-api/)
- [launchpadlib 2.2.0](https://pypi.org/project/launchpadlib/2.2.0/)
- [Qt Windows-Pakete](https://pypi.org/project/PySide6/)
- [keyring](https://keyring.readthedocs.io/en/stable/)
- [Archive-Webhooks](https://blog.launchpad.net/general/introducing-webhooks-for-package-uploads-in-ppas)
- [Release Notes](https://ubuntu.com/docs/launchpad/release-notes/)

1.0 dokumentiert viele Kernoperationen, aber nicht alle benötigten
Schreiboperationen; Referenz nennt historischen Lifecycle 2015.
Erreichbare Dokumentation ist nicht gleich produktiver API-Verfügbarkeit.
devel enthält weitere Methoden, kann sich aber ändern. Adapter kapselt
Versionsunterschiede. beta ist historischer Vertrag und kein automatischer
Fallback. Für die unten mit devel markierten Operationen wurde devel
als nachgewiesene Dokumentationsbasis gewählt; beta-Verfügbarkeit nicht
abschließend geprüft. Keine automatische Versionsänderung bei Schreibfehlern.

## Funktionsmatrix

Notationen: GET = Ressource/Collection lesen; GET/POST op = Named
Operation mit ws.op; PATCH = dokumentierte beschreibbare Felder.
Ö = öffentlich, soweit sichtbar; A = authentifiziert für private
Daten oder Änderungen mit serverseitig passender Objektberechtigung.
Jede Zeile ist DOKUMENTIERT, soweit kein offener Punkt genannt wird.
Laufzeitnachweise sind separat unten erfasst; nicht genannte Operationen bleiben NOT_VERIFIED.

| Funktion | Version / Ressource / Methode | Relevante Felder oder Parameter | Zugriff / Readback |
| --- | --- | --- | --- |
| Konto | 1.0 person GET /~name; lp.me bei OAuth | name, display_name, self_link | Ö/A; Identität vergleichen |
| PPAs | 1.0 person GET ppas_collection_link | archive name, displayname, self_link | Ö/A; paginierte Liste |
| PPA-Details | 1.0 archive GET | description, displayname, dependencies_collection_link | Ö/A; Ressource |
| Ubuntu-Serien | 1.0 distribution GET series_collection_link | Serie und self_link | Ö/A; Collection |
| Source-Pakete | 1.0 archive GET op getPublishedSources | source_name, version, distro_series, status | Ö/A; Collection |
| Binary-Pakete | 1.0 archive GET op getPublishedBinaries | binary_name, distro_arch_series, version, status | Ö/A; Collection |
| Binär-Builds | 1.0 archive GET op getBuildRecords | build_state, pocket, source_name; buildstate, datecreated | Ö/A; Collection |
| Build-Detail | 1.0 build GET | self_link, buildstate, can_be_retried, datebuilt | Ö/A; einzelner Build |
| Build-Logs | 1.0 build/recipe_build GET, anschließend Log-URL | build_log_url, upload_log_url (falls vorhanden) | Ö/A; tatsächlicher Download; null = kein Log |
| Rezepte | 1.0 person recipes_collection_link GET; tatsächlichen Link prüfen | name, recipe_text, deb_version_template, daily_build_archive_link | Ö/A; Collection |
| Recipe-Builds | 1.0 source_package_recipe builds_collection_link / pending_builds_collection_link GET | buildstate, last_build_link am Rezept, self_link | Ö/A; Collection |
| Recipe-Build starten | 1.0 recipe POST op requestBuild | archive, distroseries, pocket | A; zurückgegebene Recipe-Build-Ressource und Zustand |
| Daily-Build manuell | 1.0 recipe POST op performDailyBuild | keine zusätzlichen Parameter | A; Rezept und neue Builds nachlesen |
| Rezept bearbeiten | devel recipe PATCH | recipe_text (writeable) | A; Text erneut lesen |
| Daily-Einstellungen | 1.0 recipe PATCH | daily_build_archive_link; weitere beschreibbare Felder einzeln prüfen | A; PATCH-Readback; distroseries in 1.0 read-only, Änderungsweg offen |
| Rezept erstellen | 1.0 person POST op createRecipe | name, description, distroseries, recipe_text; optional build_daily, daily_build_archive | A; 201 Location lesen |
| Binär-Build Retry | 1.0 build POST op retry | keine; can_be_retried als Remote-Fakt | A; erneute Build-Ressource, alte Loghistorie kann verloren gehen |
| Build Cancel | devel build/recipe_build POST op cancel | keine; can_be_cancelled als Remote-Fakt | A; Status Cancelling/Cancelled abgleichen |
| Recipe-Build Retry | Operation pro Ressourcentyp nochmals prüfen | can_be_retried allein beweist keine exportierte Methode | A; OFFEN |
| Git-Import-Details | 1.0 git_repository GET code_import_link; code_import GET | date_last_successful, Importzustand und Quell-URL je Repräsentation | Ö/A; konkrete Ressource |
| Import anstoßen | 1.0 code_import POST op requestImport | keine; dokumentierte Reviewed-/AlreadyRunning-Fehler | A; Importstatus erneut lesen |
| Import erstellen | 1.0 dokumentierte Projekt-/Package-Operation newCodeImport | owner, branch_name, url, rcs_type, target_rcs_type | A; 201 Location; persönlicher Git-Import-Pfad noch offen |
| PPA erstellen | 1.0 person POST op createPPA | name, description, displayname, distribution, private | A; 201 Location |
| Paket kopieren | devel Ziel-archive POST op copyPackage | from_archive, source_name, version, to_pocket; optional from_series, to_series, include_binaries | A; asynchron, getPublishedSources am Ziel; move nicht automatisch verwenden |
| PPA-Abhängigkeit lesen | 1.0 archive dependencies_collection_link GET | dependency-Objekt | Ö/A; Collection |
| PPA-Abhängigkeit hinzufügen | devel archive POST op addArchiveDependency | dependency, pocket, component, pin_priority | A; Collection nachlesen |
| PPA-Einstellungen | 1.0 archive PATCH | description, displayname; andere Felder separat prüfen | A; Ressource nachlesen |
| Paket löschen | devel publishing record POST op requestDeletion | removal_comment | A; Status nachlesen, destruktiver Live-Test nicht genehmigt |
| Weitere PPA-/Recipe-Lösch-, Architektur- und Serienänderungen | OFFEN | konkrete API-Operation vor Implementierung bestimmen | A; kein Web-Scraping-Fallback |

## Querschnittsvertrag

- Collections sind paginiert; entries und next_collection_link
  auswerten, total_size nicht mit lokal geladenen Zeilen verwechseln.
  Listen zunächst seitenweise, Detaildaten nur bei Bedarf. Abgebrochene
  oder fehlerhafte Seitenfolge ist keine vollständige Liste.
- Verweise aus API-Repräsentationen verwenden; keine URL aus Anzeigenamen
  für Mutationen konstruieren. API-Versionen und Linkziele abgleichen.
- Binär-Build, Recipe-Build und Veröffentlichung sind separat.
  Buildzustände nicht auf Erfolg/Fehler reduzieren: auch wartend,
  Abhängigkeit, Upload, Abbruch, superseded und unbekannte Zustände.
  Rohwert erhalten; UI-Übersetzung separat.
- Logs können fehlen oder komprimiert sein; kein automatischer Massendownload.
  Private Logs benötigen tatsächlichen Autorisierungsweg, noch zu testen.
- 401/403 als Auth-/Zugriffsfehler, nicht als leere Liste; 429 und 5xx
  mit zurückhaltendem Refresh behandeln. Bei 400/409 tatsächliche
  API-Fehlermeldung auswerten. Statuscodes sind allgemeine HTTP-
  Behandlung, nicht pauschal versprochene Ergebnisse jeder Operation.
- Änderungen nur nach Nutzeraktion mit vorhandenen Launchpad-Rechten.
  Nicht autorisierte Rechte werden nicht aus UI-Feldern abgeleitet.
  Keine automatische Wiederholung eines POST nach Timeout.
- Webhooks für PPA-Uploads/Binärbuild-Ereignisse sind dokumentiert, benötigen
  einen erreichbaren Empfänger. Direkter SSE-/WebSocket-Feed für die
  native Desktop-App nicht nachgewiesen. Kein eigener Empfänger-Server;
  begrenzte konfigurierbare Hintergrundabfragen für aktive Builds.

## Windows- und OAuth-Evaluation

Python 3.12 x64 als Entwicklungsbaseline; PySide6 und launchpadlib
Versionen gemäß Architektur. Offizielle launchpadlib-Dokumentation
beschreibt anonymous und OAuth desktop login. Ab 2.2 ist der
anwendungsspezifische Consumer und allow_access_levels laut Changelog
korrigiert. keyring unterstützt Windows Credential Locker; konkreter
Backend-, Token-Roundtrip und Logout müssen real getestet werden.
OAuth-Browserautorisierung kann unabhängig vom REST-Lesezugriff an
der beobachteten 403-Webproblematik scheitern; früherer 401-Token-
Austausch ist ebenfalls nicht geklärt. Keine Zugangsdaten in Diagnoseausgaben.

Live-Evidenz: direkter Zugriff auf die JSON-Endpunkte des Benutzerprofils
und der PPAs war aus dem verwendeten Web-Recherchewerkzeug nicht möglich.
Das ist kein nachgewiesener Launchpad-HTTP-Fehler. Windows-Test steht aus.
Keine produktiven Schreiboperationen durchgeführt.

## Windows-Erstbefund (2026-12-05, Maintainer-Ausgabe)

- Windows-PowerShell Invoke-RestMethod GET /1.0/~hotzenplotz5: HTTP 403.
- PPA-Liste wurde deshalb nicht abgefragt; nachfolgender leerer URI ist
  ein Folgefehler, kein separater API-Befund.
- Python 3.14.5 und Git 2.54.0.windows.1 vorhanden.
- launchpadlib ab 2.2 unterstützt laut PyPI-Changelog Python 3.14.
  Zunächst vorhandenes Python isoliert testen, keine zusätzliche
  Python-Installation allein wegen der bisherigen 3.12-Baseline.
- Offizielle aktuelle launchpadlib-Dokumentation empfiehlt devel ohne
  besondere Kompatibilitätsanforderung:
  https://ubuntu.com/docs/launchpad/user/explanation/launchpad-api/launchpadlib/
  Daher beide Versionen lesend vergleichen und Versionsentscheidung anhand
  des realen Ergebnisses treffen, nicht automatisch bei Schreibfehlern wechseln.
- Nächste Diagnose: normaler curl-API-GET und regulärer launchpadlib-
  Anonymous-Login ohne Browserkennung zu imitieren; OAuth erst separat.
  Ursache des 403 und API-Zugriff über launchpadlib bleiben NOT_VERIFIED.
  Kein produktiver Schreibzugriff, kein Windows-/Router-Umbau.

## Windows-Live-Test erfolgreich (2026-12-05, Maintainer-Ausgabe)

- curl GET Profil 1.0 und devel: jeweils HTTP 200; Response-Inhalt
  dabei nicht geprüft. Der PowerShell-403 bleibt als abweichender Befund.
- Python 3.14.5, launchpadlib 2.3.0, lazr.restfulclient 4.1.0,
  httplib2 0.32.1: Installation in Windows-venv erfolgreich.
- Reguläres Launchpad.login_anonymously mit version='devel', timeout=30:
  Profil hotzenplotz5 und zwei öffentliche PPAs erfolgreich gelesen:
  vdr-suite (VDR-Suite – Ubuntu Packages), vdr-suite-daily
  (VDR-Suite Daily Builds). Kein User-Agent-Override erforderlich.
- Entscheidung: launchpadlib 2.3.0 und devel für den ersten produktiven
  Adapter, Python 3.14 als getestete Entwicklungsbaseline. Die Matrix
  dokumentiert weiterhin die dort genannten Versionsverträge; jede
  Operation bei Umsetzung gegen devel prüfen. Keine parallele REST-API.
- WINDOWS-RUNTIME=PASS nur für Python-Installation und Client-Probe;
  LIVE-LAUNCHPAD=PASS nur für öffentliches Profil und PPA-Liste.
  Qt, OAuth, Credential Store, private Archive und sämtliche Mutationen
  bleiben NOT_VERIFIED. Kein Nachweis der Vollständigkeit privater PPAs.

## OAuth-Live-Test (2026-12-05, Maintainer-Ausgabe)

- Offizieller login_with-Aufruf unter Windows mit devel erfolgreich:
  OAUTH=PASS, lp.me.name=hotzenplotz5. Browserautorisierung in Edge
  abgeschlossen, Token-Austausch und authentifizierte Identität bestätigt.
- Autorisierungsseite meldete DESKTOP_INTEGRATION, obwohl der Test
  READ_PUBLIC angefordert hatte. Tatsächlich gewährter Scope ist nicht
  abschließend verifiziert; keine Behauptung eines ausschließlich lesenden
  Tokens. Keine produktiven Schreiboperationen durchgeführt.
- Token oder Autorisierungs-URL werden nicht dokumentiert oder in Git
  gespeichert. Credential-Store-Persistenz, Wiederanmeldung und Logout
  bleiben NOT_VERIFIED. Qt-Version/Startausgabe noch nicht vorgelegt.
- Öffentliche UI kann unabhängig davon umgesetzt werden; produktive
  OAuth-Integration erst mit separatem Credential-Store-Nachweis.

## Erste native Windows-Abnahme und Source-Package-Slice (2026-12-05)

Maintainer-Screenshot: Launchpad Desktop 0.1.0 zeigt beide öffentlichen
PPAs und einen Live-Zeitstempel. Windows-UI-Start und produktiver öffentlicher
PPA-Abruf bestätigt; keine Aussage über Offline-Verhalten oder Token-Reuse.

0.1.1 verwendet die dokumentierten devel-Methoden person.getPPAByName
und archive.getPublishedSources(status=Published). Felder der Source-
Publishing-Ressource: source_package_name, source_package_version,
distro_series_link, pocket, status. lazr.restfulclient Collection-Slicing
für jeweils 50 Einträge plus Lookahead. Die Serie wird aus dem API-Link
abgeleitet, ohne pro Zeile eine zusätzliche Anfrage auszulösen.
Quellen: https://api.launchpad.net/devel.html und
https://documentation.ubuntu.com/launchpad-lazrrestfulclient/collections.html
Unit-/Contract-Tests mit Test-Transport erfolgreich; Windows-Live-Test
für diese neue Operation noch offen. Keine Mutation.

## Rezept-/Build-/Log-Lesevertrag 0.1.2 (2026-12-05)

Gegen die aktuelle offizielle devel-Referenz geprüft:
https://api.launchpad.net/devel.html#person
https://api.launchpad.net/devel.html#archive
https://api.launchpad.net/devel.html#build
https://api.launchpad.net/devel.html#source_package_recipe
https://api.launchpad.net/devel.html#source_package_recipe_build

Person.recipes, Rezept.builds und Archive.getBuildRecords sind getrennte
Collections. Filter source_name und build_state werden nur gesetzt,
wenn der Benutzer sie auswählt. Rezept-Links aus self_link laden, keine
konstruierten URLs. Build-Status, Log- und Upload-Log-Link aus dem
Build-Objekt; vorhandener Build-Log bevorzugt, sonst Upload-Log.
Öffentliche Log-Dateien werden auf Anforderung ohne Token per HTTPS
gelesen (Text/Gzip, begrenzte Vorschau). HTML-Fehlerantwort ist kein Log.
15 lokale Unit-/Contract-Tests PASS, echte neue Live-Daten noch offen.
Keine Aussage, ob vdr-plugin-mp3 tatsächlich auf Launchpad gebaut wurde.

## 0.1.3 – OAuth und Daily-Zielarchiv (2026-12-05)

Dokumentationsgrundlage: launchpadlib 2.3.0 introduction.html und
Canonical Launchpad devel API (source_package_recipe):
- https://documentation.ubuntu.com/launchpadlib/introduction.html
- https://api.launchpad.net/devel.html#source_package_recipe
- https://documentation.ubuntu.com/launchpad-lazrrestfulclient/entries.html
- https://ubuntu.com/docs/launchpad/user/how-to/account-management/application-integration/

devel exportiert daily_build_archive_link als writeable. Die App
setzt nur daily_build_archive mittels Ressourcenobjekt und lp_save(),
prüft Ziel per neuer authentifizierter Session. Außerdem sind in devel
build_daily, distroseries und recipe_text writeable; deren Änderung
gehört nicht zu diesem Slice. Kein automatischer Build nach Speichern
und kein rückwirkender Pakettransfer. OAuth verwendet Credentials und
Windows Credential Locker mit angefordertem WRITE_PUBLIC, Identitäts-
Readback vor Speicherung und jeder Mutation. 27 lokale Tests PASS,
aber neue Scope-Autorisierung, Windows-Keyring, Token-Reuse und echter
PATCH/Readback weiterhin NOT_VERIFIED. Kein produktiver Write ausgeführt.

## 0.1.4 – Paketkopie, Rezepttext und manuelle Builds (2026-12-05)

Aktuell geprüft: https://api.launchpad.net/devel.html#archive und
https://api.launchpad.net/devel.html#source_package_publishing_history,
https://api.launchpad.net/devel.html#source_package_recipe,
https://api.launchpad.net/devel.html#distro_series.
copyPackage akzeptiert from_archive, source_name, version, from_series,
from_pocket, to_series, to_pocket, include_binaries und move. Ausführung
asynchron; Zielstatus über getPublishedSources mit exaktem Namen, Version,
distro_series, Pocket und Published. getPublishedBinaries auf der
Source-Publishing-Ressource liefert die Binärpublikationen, aus denen die
App die veröffentlichten Signaturen vergleicht. Ein leerer Binärsatz ist
kein Nachweis für eine vollständige Binärkopie. Der aktuell sichtbare
Quell-/Binärsatz, nicht der Erfolg eines internen Copy-Jobs, wird belegt.
Rezepttext ist in devel writeable; setRecipeText ist dort nicht exportiert.
requestBuild fordert archive, distroseries und pocket und liefert eine
source_package_recipe_build-Repräsentation. getPendingBuildInfo dient als
zusätzliche lesende Diagnose bei ungewissem Ausgang, nicht als eindeutiger
Nachweis eines eigenen POST. Keine automatische Wiederholung. Scope,
Windows-Tokenablage und produktive Writes weiterhin NOT_VERIFIED.
12 isolierte Tests auf dem exakten neuen Modul und Test-Blob erfolgreich;
kein Gesamt- oder Qt-Test in dieser Umgebung.

## 0.1.5 – Binärpublikation und Entfernung (2026-12-05)

Offizielle devel-Referenz: https://api.launchpad.net/devel.html#archive,
https://api.launchpad.net/devel.html#source_package_publishing_history,
https://api.launchpad.net/devel.html#binary_package_publishing_history,
https://api.launchpad.net/devel.html#distro_arch_series.
Archive.getPublishedBinaries dokumentiert binary_name, exact_match,
status und paginierte Binärpublikationen. DistroArchSeries-Link enthält
Serie und Zielarchitektur. Source.getPublishedBinaries gibt standardmäßig
Published und Pending zurück; Pending ist kein Nachweis einer publizierten
Binärdatei. Vergleich basiert auf beobachteten Quell- und Zielsignaturen.
Source.requestDeletion(removal_comment=...) betrifft Quelle und zugehörige
Binärpakete; exakte self_link/Archiv/Serie/Version/Pocket-Prüfung vor POST,
danach Status und vorgemerkte Entfernung frisch lesen. Keine automatische
Löschung. 8 isolierte Tests erfolgreich; echte neue Windows-/Live-Aufrufe
und Gesamtregression offen. Kein produktiver Write durch Agenten.

## 0.1.6 – Dashboard, Retry/Cancel und Log-Export (2026-12-05)

Aktuell geprüfte devel-Dokumentation:
https://api.launchpad.net/devel.html#archive,
https://api.launchpad.net/devel.html#build und
https://api.launchpad.net/devel.html#source_package_recipe_build.
Archive.getBuildCounters(include_needsbuild=True) dokumentiert total,
pending, failed, succeeded und superseded. Die Gruppen enthalten nicht
notwendig alle Übergangszustände; fehlende Werte werden nicht als 0
interpretiert. getBuildRecords liefert separate paginierte Binär-Builds.
Sowohl build als auch source_package_recipe_build exportieren retry
und cancel sowie can_be_retried/can_be_cancelled. Retry setzt den
Build zurück, dabei kann alte Historie verloren gehen; cancel kann
zunächst Cancelling build ergeben. Frischer Readback bestätigt nur
beobachteten Zustand, nicht einen zukünftigen erfolgreichen Build.
Build-ID und Resource-Typ aus API-Ressource, keine konstruierte URL.
Öffentliche Log-URLs werden ohne OAuth über den vorhandenen HTTPS-
Decoder geladen, Vorschau begrenzt, Export vollständig in Datei.
12 fokussierte Tests mit exakten Git-Blobs PASS; neue produktive
Live-Aufrufe und Qt/Windows-Runtime noch NOT_VERIFIED.

## 0.1.7 – Recipe-Administration und Git-Importe (2026-12-05)

Aktuell geprüft: https://api.launchpad.net/devel.html#person,
#source_package_recipe, #git_repositories, #git_repository, #code_import,
#project. Person.createRecipe und getRecipe, beschreibbare Felder
build_daily, description, distroseries sowie getrennte recipe_text und
daily_build_archive_link. Die devel-Referenz exportiert kein DELETE für
Source-Package-Rezepte. Serien als Referenzliste zusätzlich in älterem
Launchpad-Quellspiegel jugmac00/launchpad geprüft: Interface-Blob
af05f7b4bd8edeff9a972ef3b42aaf06790750a6 und Person-Interface-Blob
51a45c786a069e262668a2f549d89c4c1cd51992; die aktuelle Wire-Serialisierung
ist noch nicht live nachgewiesen. GitRepositories.getRepositories(target)
und getByPath(path), git_repository.code_import_link, review_status,
date_last_successful, url und requestImport. Die API dokumentiert 400
CodeImportAlreadyRunning und CodeImportNotInReviewedState; bereits
vorgemerkte Anfragen können ohne Änderung erfolgreich zurückkehren.
project.newCodeImport(owner, branch_name, url, rcs_type=Git,
target_rcs_type=Git) liefert code_import. Readback über dokumentierten
Repository-Pfad und code_import_link; kein Nachweis erfolgreicher Ausführung.
14 isolierte Tests PASS; Live-Aufrufe, Qt und Gesamtregression offen.

## 0.1.8 – Kontobezogene Git-Projekte und GitHub (2026-12-05)

Launchpad devel: https://api.launchpad.net/devel.html#person und
https://api.launchpad.net/devel.html#git_repositories.
Person.getOwnedProjects() liefert Projekte des Kontos bzw. seiner Teams.
getRepositories(target=person) liefert persönliche Git-Repositories,
getRepositories(target=project) die Repositories des jeweiligen Projekts.
Keine allgemeine owner-weite Repository-API behauptet.
GitHub: https://docs.github.com/en/rest/repos/repos,
https://docs.github.com/en/rest/branches/branches,
https://docs.github.com/en/rest/users/users.
GET /users/{username}/repos (type=owner) öffentlich, GET /user/repos
(affiliation=owner, visibility=all) mit optionalem PAT; GET /user
prüft Identität. GET /repos/{owner}/{repo}/branches liefert Branch-HEAD
und protected. Fine-grained PAT: Metadata Read für Repo-Liste,
Contents Read für Branch-Liste. Zugriff nur auf freigegebene Repositories.
GitHub-Version 2022-11-28; per_page=50, page und Link rel=next. Kein
Token auf öffentliche Abfrage, kein Authorization-Header bei Redirect.
10 fokussierte isolierte Tests PASS; echte Live- und Windows-Abnahme offen.

## 0.1.9 – GitHub Repository-Verwaltung (2026-12-05)

Offizielle REST-Referenz https://docs.github.com/en/rest/repos/repos
und https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens.
PATCH /repos/{owner}/{repo} mit description (Administration write).
POST /user/repos mit name, description, private, auto_init
(Administration write; weitere von GitHub angebotene Berechtigungssets
sind nicht Voraussetzung dieses Clients). Fine-grained PAT muss für
das Ziel die erforderlichen Freigaben haben. GET /user zur Identitäts-
prüfung, GET /repos/{owner}/{repo} zur Prüfung des Ausgangswerts bzw.
sichtbarer Namenskonflikte; PATCH/POST-Antwort als bestätigte Ressource.
Keine automatische Wiederholung bei ungewisser Antwort. Kein GitHub-Write
als Nebeneffekt von Launchpad. 18 fokussierte Tests PASS (8 neu).
Öffentliche GitHub-Liste 0.1.8 auf Windows bestätigt (13 Einträge);
private Repository-Liste und Repository-Erstellung noch NOT_VERIFIED.
2026-12-05: Maintainer bestätigt GitHub-PAT-Anmeldung und die Änderung
von hotzenplotz5/vdr-plugin-image-nex in 0.1.10, anschließend direkt
auf GitHub sichtbar. WINDOWS-RUNTIME=PASS und LIVE-GITHUB=PASS für
diesen konkreten Beschreibungsworkflow; kein Nachweis für andere Writes,
Token-Persistenz nach Neustart oder vollständige Regression.


## 0.1.11 – Lesende Projektkette (2026-12-05)

Offizielle devel-Referenz https://api.launchpad.net/devel/#source_package_recipe,
#git_repository, #git_ref, #code_import und #source_package_recipe_build:
base_git_repository_link, target_link, code_import_link, default_branch,
getRefByPath(path), git_ref.commit_sha1, last_build_link und builds.
Source-Package-Recipe-Build exportiert im dokumentierten Standardobjekt
keinen Commit-SHA; nicht mit CI-/Snap-/Rock-Build-Feldern verwechseln.
GitHub GET /repos/{owner}/{repo} liefert full_name und bei Forks parent;
GET /repos/{owner}/{repo}/branches/{branch} liefert commit.sha.
https://docs.github.com/en/rest/repos/repos?apiVersion=2022-11-28 und
https://docs.github.com/en/rest/branches/branches?apiVersion=2022-11-28.
Nur derselbe Branchname mit zwei vollständigen SHAs wird verglichen;
keine Aussage zum tatsächlich vom Rezept gewählten oder gebauten Ref.
Keine Authentifizierung für öffentliche Abfragen, kein Write. 6 isolierte
Tests PASS; vollständige Regression und Live-Verträge NOT_VERIFIED.


## 0.1.13 – GitHub Actions (2026-12-05)

Offizielle GitHub-REST-Referenzen geprüft:
- https://docs.github.com/en/rest/actions/workflows?apiVersion=2022-11-28
- https://docs.github.com/en/rest/actions/workflow-runs?apiVersion=2022-11-28
- https://docs.github.com/en/rest/actions/workflow-jobs?apiVersion=2022-11-28
GET /repos/{owner}/{repo}/actions/workflows (workflows),
GET .../actions/workflows/{workflow_id}/runs (workflow_runs),
GET .../actions/runs/{run_id}/attempts/{attempt_number}/jobs (jobs).
Paginierte Collections in JSON-Objekten; Link rel=next. Workflow-ID,
Run-ID, run_attempt, status/conclusion, head_sha und steps aus API.
GET .../actions/jobs/{job_id}/logs liefert temporären Download-Redirect;
Bearer nur am ursprünglichen API-Request, begrenzte Textvorschau.
Fine-grained PAT Actions: Read für freigegebene private Repositories.
Keine Annahme eines Launchpad-Build-Commits aus GitHub-Run-HEAD.
6 isolierte Mock-Tests PASS, neue Live-Abfragen nicht bestätigt.
Dispatch, Retry/Cancel und vollständiger Actions-Log-Export offen.


## 0.1.14 – Actions-Befehle (2026-12-05)

Offizielle REST-Dokumentation: https://docs.github.com/en/rest/actions/workflows?apiVersion=2022-11-28
und https://docs.github.com/en/rest/actions/workflow-runs?apiVersion=2022-11-28.
POST .../actions/workflows/{workflow_id}/dispatches mit ref und optionalen
inputs (204 leer, 200 mit Run-Details laut aktueller Referenz). Die App
setzt return_run_details nicht voraus; keine Zuordnung über ähnliche Runs.
POST .../actions/runs/{run_id}/rerun-failed-jobs (201) und /cancel (202).
Actions: Write und bestehende Nutzeridentität; Readback über GET Run.
409/422 sind keine erfolgreiche Mutation. Keine Aussage über Abschluss
nur aufgrund von 2xx. Keine produktive Mutation durch den Agenten.
8 isolierte Befehls-Tests PASS; reale Transport- und Live-Verträge offen.


## 0.1.15 – vollständiger Actions-Job-Log (2026-12-05)

Derselbe dokumentierte GET .../actions/jobs/{job_id}/logs wie 0.1.13,
frische temporäre Download-Weiterleitung, kein Bearer-Header am
weitergeleiteten Request. Vollständiger Byte-Stream statt Vorschau.
Numerische Content-Length muss bei vorhandener Angabe übereinstimmen;
atomare Dateioperation bei erfolgreichem Abschluss. 5 isolierte Tests
mit Mock-HTTP und lokalen Dateien PASS, Live-Export noch NOT_VERIFIED.


## 0.1.16 – Quellpublikation, Builds und Binärpublikationen (2026-12-05)

Offizielle devel-Referenz https://api.launchpad.net/devel.html#source_package_publishing_history,
#binary_package_publishing_history, #source_package_recipe_build, #package_upload.
Source-Publikation: archive_link, source_package_name/version, distro_series_link,
pocket, status; getBuilds liefert Binär-Builds im Publikationskontext;
getPublishedBinaries(active_binaries_only=False) alle zugehörigen Binär-
Publikationen. BinaryPackagePublishingHistory.build_link verweist auf den
produzierenden Build. Kopierte Pakete können aus anderem Build-Archiv stammen.
SourcePackageRecipeBuild exportiert keinen direkten Source-Publikationslink;
auch packageupload_link führt nicht zu einer dokumentierten Recipe-Build-
Referenz. Keine Zuordnung allein aus Version, Paketname oder Zeitstempel.
5 isolierte Tests PASS, neue Live-Abfragen nicht bestätigt.


## 0.1.17 – Repositorybezogene Rezepte (2026-12-05)

Offizielle devel-Referenz: https://api.launchpad.net/devel.html#git_repository,
#git_repositories, #code_import und #source_package_recipe. git_repository
exportiert recipes_collection_link als assoziierte Rezepte; base_git_repository_link
am Rezept ist der Basisnachweis. getByPath(path) löst explizite Repository-Pfade
auf. code_import.git_repository_link, url, review_status und date_last_successful
prüfen den Importbezug; kein dokumentierter globaler Lookup nach Import-URL.
Nur öffentliche Launchpad-Daten, keine GitHub-Tokenweitergabe. 6 isolierte
Tests PASS, neue Live-Abfragen nicht bestätigt.


## 0.1.19 – Projektassistent (2026-12-05)

Keine neue Schreib-API: Wiederverwendung von GitHub-Repository-Erstellung,
Launchpad newCodeImport und createRecipe samt bestehendem Readback.
Status: öffentliche GET /repos/{owner}/{repo}, Launchpad-Projekt,
getByPath(path), code_import-Rückreferenz, getRecipe(name), Basisrepository,
vorhandene PPA-/Serien-Optionen. GitHub-404 ist kein Existenzbeweis.
Editierbare Git-Rezeptvorlage nach offizieller Launchpad-Dokumentation:
https://ubuntu.com/docs/launchpad/user/explanation/packaging/packaging/
und https://ubuntu.com/docs/launchpad/user/how-to/source-package-recipe/.
Format 0.4, deb-version und lp:-Repository-Pfad; kein Nachweis gültiger
Debian-Paketierung. 7 isolierte Tests PASS; keine produktive Mutation.


## 0.1.24 – Öffentliche PPA-Verwaltung

Offizielle devel-Referenz: https://api.launchpad.net/devel.html#person,
#archive und #archive_dependency. person.getPPAByName(name, distribution),
createPPA(name, displayname, description, distribution, private=False).
Archive PATCH für displayname, description, publish, build_debug_symbols,
publish_debug_symbols via lp_save; keine Änderung von Name, Eigentümer,
Sichtbarkeit oder externen OEM-Dependencies. processors und dependencies
sind Collections, dependency_link/pocket/component_name/pin_priority
werden direkt aus den Dependency-Records gelesen. setProcessors(processors)
und addArchiveDependency(dependency, pocket, component, pin_priority)
sind dokumentiert, aber deren Schreibverträge noch nicht implementiert.
Sechs isolierte Adaptertests PASS; keine produktive Mutation.


## 0.1.25 – Architektur und Abhängigkeiten

Offizielle devel-Referenz: https://api.launchpad.net/devel.html#archive,
#archive_dependency, #processor und #processors. processors-Collection
und getByName(name); Archive.setProcessors(processors) ersetzt die
aktive Architekturmenge. getArchiveDependency(dependency),
addArchiveDependency(dependency, pocket, component, pin_priority),
removeArchiveDependency(dependency); archive_dependency.pin_priority
ist schreibbar. Pocket und Komponente sind beim bestehenden Dependency-
Record lesend. Bestätigung über frischen GET; tatsächliche Wire-
Serialisierung und Berechtigungen noch nicht live bestätigt.
Offizielles Beispiel/Pinning-Hinweise:
https://blog.launchpad.net/general/introducing-ppa-dependency-pinning/
Standard 500; betrifft Build-Umgebung, nicht die Rechner der Paketnutzer.
6 neue und 6 bisherige PPA-Adaptertests mit Testdoubles PASS.


## 0.1.26 – PPA-übergreifendes Dashboard

Offizielle devel-Referenz https://api.launchpad.net/devel.html#archive:
getBuildCounters(include_needsbuild=True) und getBuildRecords(build_state)
werden unverändert pro ausgewählter PPA genutzt. Zähler sind nicht auf
Build-Statusfilter oder sichtbare Zeilen beschränkt. Keine neue Remote-
Operation. Fünf Archive pro Seite, je zehn Build-Records plus Lookahead.
Sechs isolierte Adaptertests PASS; keine neue Live-Abnahme.


## 0.1.27 – Paket-Mehrfachauswahl

Keine neue Launchpad-Operation. Die vorhandene Archive.copyPackage-
Operation (move=False), Statusprüfung und lokale Einzelauftragsverfolgung
werden pro ausgewähltem CopyRequest wiederverwendet. Sequenzieller Batch
ist keine serverseitige Transaktion. 6 isolierte Orchestrierungstests PASS;
Qt, Windows und produktive Kopieraufträge nicht neu verifiziert.


## LPD.8.0b – Geführte Projektanlage

Offizielle devel-Referenz: https://api.launchpad.net/devel/#projects,
projects.new_project (POST, 201 Location); Pflichtfelder name, display_name,
title und summary. Explizite öffentliche Registrierung, bestehende Namen
nicht überschreiben; OAuth WRITE_PUBLIC und frischer Readback einschließlich
Registrant. Keine Aussage über Live-Berechtigung ohne realen Test.
newCodeImport exportiert keine GitHub-Token-/Credential-Parameter; private
GitHub-Repositories können separat angelegt und gelesen werden, werden
nicht automatisch veröffentlicht oder mit Tokens an Launchpad übermittelt.
Git-Rezeptvorlage: https://ubuntu.com/docs/launchpad/user/explanation/packaging/packaging/,
optionale Refs, deb-version und nest-part packaging. Daily-Option und
manueller Build verwenden vorhandene createRecipe/requestBuild-Adapter.
Keine produktiven Mutationen im Entwicklungstest.

### Source package recipe build provenance – 2026-12-07

Rechecked official [Launchpad devel REST schema](https://api.launchpad.net/devel/#source_package_recipe_build): the source_package_recipe_build representation documents buildstate, archive_link, distro_series_link, pocket, timestamps, self_link and log URLs. It does not expose a Git commit SHA or an explicit source publication link. The recipe itself exposes base_git_repository_link, recipe_text, completed/pending build collections and is_stale. These are useful independent observations but do not prove which commit produced a published package. Existing publication_chain follows direct source publication relationships to binaries, not a guessed recipe-to-package join. Do not mark a package current solely from import HEAD equality, recipe is_stale, recipe name, version template or timestamps. Exact publication provenance remains NOT_VERIFIED; no new endpoint or production mutation introduced.


### 0.1.73: Tatsächlicher PPA-Quellstand

Die Recipe-Build-API liefert build_log_url, aber keinen expliziten Git-SHA. git-build-recipe schreibt den aufgelösten Commit in debian/git-build-recipe.manifest (https://git.launchpad.net/git-build-recipe/tree/gitbuildrecipe/main.py und https://git.launchpad.net/git-build-recipe/tree/gitbuildrecipe/recipe.py). Der App-Adapter liest die exakte aktive Quellpublikation per getPublishedSources, deren sourceFileUrls und zugehörige getBuilds (https://api.launchpad.net/devel/#source_package_publishing_history). Manifest-Identität und Commit werden geprüft; fehlende oder unlesbare Evidenz bleibt unbekannt. Recipe-Log-Checkout ist getrennte Ersatzevidenz. Live-PPA-Abnahme offen.


## LPD.API – Capability-Inventar, Startstand 2026-12-14

Erweitert den historischen Vertrag; keine pauschale Live-Verifikation. Dokumentationsquellen: [Launchpad devel REST](https://api.launchpad.net/devel.html), [GitHub REST](https://docs.github.com/en/rest), [GitHub Fine-grained PAT permissions](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens), [GitHub GraphQL](https://docs.github.com/en/graphql). Dokumentierter Endpunkt bedeutet nicht Berechtigung oder Laufzeitnachweis. API-Versionen bewusst je bestehendem Adapter, keine automatische Migration.

| Ressource / Capability | Offizieller Ansatz | Produktstand / nächste Prüfung |
| --- | --- | --- |
| Launchpad Quellen/Binärpublikationen | source_package_publishing_history.getPublishedBinaries, sourceFileUrls, getBuilds; binary_package_publishing_history.binaryFileUrls(include_meta=True) | Bestehende publication_chain nutzt exakte Beziehungen und verifiziert Größe/SHA256 bei Binär-Control; lokale DEB-Inspektion vorhanden, direkte vollständige Inspektion noch offen |
| Launchpad Changelog / Änderungen | source publication changelogUrl, changesFileUrl; Diff-Operation separat prüfen | Gezielte veröffentlichte Versions-/Quellansicht, keine Annahme der Git-Provenienz |
| Launchpad Downloads | binary publication getDownloadCount, getDailyDownloadTotals(start_date,end_date), getDownloadCounts | Dokumentiert; PPA-Bezug und Berechtigung/Antwortformat noch live prüfen; keine Downloads = Nutzerzahl behaupten |
| Launchpad Builder / Bugs / Merge Proposals / Teams / Meilensteine | Ressourcen im devel-Schema; konkrete Methoden, Rechte und Pagination je Slice | Inventar offen; vorhandene Konten, Builds und Projektprofile wiederverwenden |
| Launchpad weitere Bereiche / CVE | dokumentierte Ressourcen pro Fachbereich prüfen; Snap/Rock/Charm/Blueprint/Übersetzungsumfang und Rechte nicht voraussetzen | Evaluation, keine Implementierungs- oder Verfügbarkeitsbehauptung |
| GitHub Inhalt / Git / Vergleiche | GET /repos/{owner}/{repo}/contents/{path}, /git/trees/{tree_sha}, /commits, /compare/{basehead} | Gepinnte Git-Objekte und Branches teilweise vorhanden; vollständiger Browser/History/Diff offen |
| GitHub Forks | GET/POST /repos/{owner}/{repo}/forks, merge-upstream Operation nach Rechte-/Vertragsprüfung | Upstream-Divergenz und Sync offen |
| GitHub Pull Requests / Reviews | /repos/{owner}/{repo}/pulls, /pulls/{pull_number}/files, /reviews, /merge | Offen; Merge/Review-Berechtigung und Branch-Regeln serverseitig |
| GitHub Actions / Checks | /actions/runs, /actions/artifacts, /commits/{ref}/check-runs; weitere Operationen gezielt | Runs/Jobs/Logs und Befehle vorhanden, Artefakte/Annotations-/Check-Integration offen |
| GitHub Issues / Releases | /issues, /milestones, /releases, /tags | Workflow-Integration offen; Issue/PR-Doppeldeutigkeit und unverfügbare Releases beachten |
| GitHub Sicherheit / Projects | Dependabot, Code Scanning, Dependency Review, GraphQL Projects nach Feature-/Token-/Planprüfung | Offen; keine Berechtigungen oder bezahlte Features voraussetzen |

Pro Feature vor Umsetzung konkrete Endpunkte und Parameter, API-Version, Token-/Objektrechte, öffentliche/private Daten, Pagination/Limits, Antwortidentität, Readback und Fehlerfälle erfassen. Bereits vorhandene Adapter und Testverträge erweitern; keine parallele Remote-Autorität. Diese Matrix ist ein priorisierter Einstieg, keine vollständige Endpunktzählung und kein Live-Abnahmenachweis.


### 0.1.292 – Direkte Binärinspektion
Launchpad devel binary_package_publishing_history.binaryFileUrls(include_meta=True) und source_package_publishing_history.getPublishedBinaries(active_binaries_only=True) dokumentiert. Die vorhandene Größen-/SHA256-Überprüfung wird nun auch für die vollständige begrenzte DEB-Inspektion verwendet. Ausgewählte Published-Quell- und Binäridentitäten frisch prüfen, Paket-Control mit Name/Version/Architektur abgleichen. Reine Leseoperation, kein Git-SHA-Nachweis. Response-Contract und echte PPA-Artefaktverfügbarkeit sind getrennt; Live-Abnahme offen.


### 0.1.293 – GitHub-Quellbrowser
Offizielle GitHub-REST-Referenz: https://docs.github.com/en/rest/git/trees?apiVersion=2022-11-28 , https://docs.github.com/en/rest/git/blobs?apiVersion=2022-11-28 , https://docs.github.com/en/rest/commits/commits?apiVersion=2022-11-28 . Bestehende API-Version 2022-11-28, öffentliche Reads oder Contents:read für autorisierte private Repositories. Git commits/trees/blobs am gepinnten SHA, GET commits mit sha und Pagination, GET commits/{sha} mit Seiten und tatsächlich gelieferten patch-Feldern. Kein vollständiger Diff bei fehlenden/gekürzten Patches behauptet. Live-Abnahme offen.


### 0.1.294 – GitHub-Refs und gerichteter Vergleich
Offizielle REST-Referenzen https://docs.github.com/en/rest/branches/branches?apiVersion=2022-11-28 und https://docs.github.com/en/rest/repos/repos?apiVersion=2022-11-28 (List repository tags), https://docs.github.com/en/rest/commits/commits?apiVersion=2022-11-28 (Compare two commits). GET branches/tags paginiert mit Contents:read, Vergleich base...head an bestätigten SHAs, Files nur gemäß API-Limit und gelieferten Patches. Live-Abnahme offen.


### 0.1.295 – Fork/Upstream
Offizielle Referenzen: https://docs.github.com/en/rest/repos/repos#get-a-repository (parent/source bei Forks), https://docs.github.com/en/rest/branches/branches#get-a-branch , https://docs.github.com/en/rest/commits/commits#compare-two-commits (Vergleiche von SHAs auch zwischen Repositories desselben Forknetzwerks). Bestehende REST-Version, öffentliche Reads bzw. berechtigtes Metadata/Contents:read. Upstream-ID und Standardbranch frisch bestätigen; keine automatische Sync-Operation. Contract-Tests, Live-Abnahme offen.


### 0.1.296 – Pull Requests, Reviews und Kommentare
Offizielle REST-Referenzen: https://docs.github.com/en/rest/pulls/pulls?apiVersion=2022-11-28 , https://docs.github.com/en/rest/pulls/reviews?apiVersion=2022-11-28 , https://docs.github.com/en/rest/pulls/comments?apiVersion=2022-11-28 , https://docs.github.com/en/rest/issues/comments?apiVersion=2022-11-28 . GET pulls (state=open/closed/all), pulls/{number}, files, reviews, comments; allgemeine PR-Kommentare über issues/{number}/comments. Pagination, öffentliche oder berechtigte private Reads (Pull requests:read, bei Issue-Kommentaren Issues:read oder Pull requests:read). Mergeable kann null sein; keine pauschale Merge-Erlaubnis. POST/PUT-Operationen und Live-Berechtigungen separat evaluieren. Contract-Tests, Live-Abnahme offen.


### 0.1.298 – PR-Schreiboperationen
GitHub REST 2022-11-28: https://docs.github.com/en/rest/pulls/pulls?apiVersion=2022-11-28 (POST pulls, PUT pulls/{number}/merge mit sha und merge_method), https://docs.github.com/en/rest/pulls/reviews?apiVersion=2022-11-28 (POST pulls/{number}/reviews mit event und commit_id), https://docs.github.com/en/rest/issues/comments?apiVersion=2022-11-28 (POST issues/{number}/comments, GET issues/comments/{id}). Pull requests:write für Erstellung/Review, Issues:write oder Pull requests:write für Kommentare, Contents:write für Merge; konkrete Token-/Branch-Regeln werden von GitHub entschieden. Frischer Readback, keine automatische Wiederholung; Cross-Fork-Quellangabe, Live-Berechtigungen und Geräteabnahme noch NOT_VERIFIED.


### 0.1.299 – Ausgehende Upstream-PRs und Inline-Review-Kommentare
Offizielle GitHub-REST-Referenzen: https://docs.github.com/en/rest/pulls/pulls#create-a-pull-request (Cross-Fork head owner:branch, head_repo für gemeinsame Organisation), https://docs.github.com/en/rest/pulls/comments#create-a-review-comment-for-a-pull-request (POST pulls/{number}/comments mit body, commit_id, path, line und side; GET pulls/comments/{id}; Pull requests:write). LEFT für Löschungen, RIGHT für Kontext und Ergänzungen. Nur tatsächlich gelieferte vollständige Diff-Hunks, keine Annahme eines vollständigen PR-Diffs. Einzeiliger Kommentar, kein veralteter position-Parameter. Upstream-Ziel aus frischer parent/source-Metadatenbeziehung; konkrete Token- und Live-Verfügbarkeit NOT_VERIFIED.


### 0.1.304 – Checks und Artefakte
Offizielle Referenzen: https://docs.github.com/en/rest/checks/runs?apiVersion=2022-11-28 (GET commits/{ref}/check-runs mit filter=all, GET check-runs/{id}, GET check-runs/{id}/annotations; Checks:read), https://docs.github.com/en/rest/actions/artifacts (GET actions/runs/{run_id}/artifacts; Actions:read). Paginierte Serverbeobachtungen, keine Vollständigkeitsbehauptung bei API-Grenzen. Artefaktstatus/digest aus API, keine Hashprüfung der Nutzdaten ohne Download; Artefakte runbezogen, nicht garantiert versuchsspezifisch. Live-Token-/Geräteabnahme NOT_VERIFIED.


### 0.1.305 – Artefaktexport
https://docs.github.com/en/rest/actions/artifacts?apiVersion=2022-11-28: GET actions/artifacts/{artifact_id} und GET actions/artifacts/{artifact_id}/zip (302, 410 bei abgelaufenem Artefakt). Actions:read; bestehende HTTPS-Weiterleitung ohne Weitergabe des Bearer-Headers. Digest nur bei vorhandener API-Angabe vergleichbar. ZIP-Export, keine Installationsfreigabe. Live-Download NOT_VERIFIED.


### 0.1.306 – Job-Neustart
https://docs.github.com/en/rest/actions/workflow-runs?apiVersion=2022-11-28: POST actions/jobs/{job_id}/rerun, HTTP 201, Actions:write; GitHub kann abhängige Jobs ebenfalls neu ausführen. GET actions/runs/{run_id}/attempts/{attempt_number}/jobs und GET actions/runs/{run_id} für frische Beobachtung; kein Nachweis abgeschlossener Ausführung allein durch HTTP 201. Live-Mutation NOT_VERIFIED.


### 0.1.307 – Run-/Attempt-Vergleich
https://docs.github.com/en/rest/actions/workflow-runs?apiVersion=2022-11-28 (GET actions/runs/{run_id}/attempts/{attempt_number}) und https://docs.github.com/en/rest/actions/workflow-jobs?apiVersion=2022-11-28 (GET actions/runs/{run_id}/attempts/{attempt_number}/jobs, Actions:read). Job-ID, run_id, head_sha und Status aus API; Dauer nur bei vorhandenen gültigen Start-/Endzeiten abgeschlossener Jobs, Vergleichsschlüssel Jobname nicht als Identitätsbeweis. Live/visuelle Abnahme NOT_VERIFIED.


### 0.1.308 – Mobile Actions-/Checks-Parität
Android verwendet dieselben GitHub REST-Endpunkte und Berechtigungen wie 0.1.304–0.1.307; keine zusätzliche API-Autorität. ZIP-Export über file:/content:-Ziel, Digestvergleich vor Dokumentkopie. Geräte-/Live-Abnahme NOT_VERIFIED; externes Dokument bei Schreibfehler prüfen.


### 0.1.309 – GitHub Issues (read)
Official API 2022-11-28: https://docs.github.com/en/rest/issues/issues?apiVersion=2022-11-28 (GET repos/{owner}/{repo}/issues with state=open/closed/all, sort=updated, direction=desc; GET issues/{issue_number}; PRs share collection and contain pull_request), https://docs.github.com/en/rest/issues/comments?apiVersion=2022-11-28 (GET issues/{issue_number}/comments; issue_url identifies parent). Issues:read for private repositories, public reads where allowed. Labels/assignees/milestone/status reason from observed DTOs. Live access NOT_VERIFIED; no write implemented in this slice.


### 0.1.310 – GitHub Issues (desktop write)
REST API 2022-11-28: https://docs.github.com/en/rest/issues/issues?apiVersion=2022-11-28 (POST repos/{owner}/{repo}/issues, PATCH issues/{issue_number} with title/body/state), https://docs.github.com/en/rest/issues/comments?apiVersion=2022-11-28 (POST issues/{issue_number}/comments and GET issues/comments/{comment_id}). Issues:write for fine-grained tokens, existing repository authorization. Confirm specific mutation by readback; no automatic retry. Android write UI and metadata management not implemented in this slice. Live access NOT_VERIFIED.


### 0.1.311 – GitHub Issues (mobile write)
Android uses exactly the 0.1.310 REST endpoints, authentication and readback. No additional permission or provider. Contract regression added; actual device and live access NOT_VERIFIED.


### 0.1.312 – GitHub Issue metadata associations
REST API 2022-11-28: https://docs.github.com/en/rest/issues/labels?apiVersion=2022-11-28 (GET repository labels, POST issue labels, DELETE named issue label); https://docs.github.com/en/rest/issues/assignees?apiVersion=2022-11-28 (GET repository assignees, POST/DELETE issue assignees); https://docs.github.com/en/rest/issues/milestones?apiVersion=2022-11-28 (GET repository milestones with state=all), PATCH issue milestone number or null. Existing Issues permissions and repository authorization; mutation readback required. Repository-wide catalog CRUD and live evidence remain open.


### 0.1.313 – Repository catalog write
Official GitHub REST API: https://docs.github.com/en/rest/issues/labels?apiVersion=2022-11-28 (GET/POST repository labels, GET/PATCH by name, new_name, color, description); https://docs.github.com/en/rest/issues/milestones?apiVersion=2022-11-28 (GET/POST milestones, GET/PATCH by number, title, description, state, ISO 8601 due_on). Existing API version retained, Issues or Pull requests write permissions as documented, no new authority. Date removal and catalog deletion not implemented; live evidence NOT_VERIFIED.


### 0.1.314 – Launchpad bug reads
Official devel reference https://api.launchpad.net/devel/ documents project/archive searchTasks, bug_task self_link/target_link/bug_link, status, importance, assignee, milestone, bug description/tags/messages and message visibility. PPA bug tracking announced 2026-10-21 https://blog.launchpad.net/general/bug-tracking-for-ppas-is-now-available-in-launchpad/. Use unresolved default or documented explicit states; no per-task fetch on listing. Public data only, live evidence NOT_VERIFIED; authenticated/private reads and writes remain open.


### 0.1.315 – Authenticated Launchpad bug edits
Official devel reference https://api.launchpad.net/devel/ documents writable bug title/description/tags, writable bug_task status/importance/assignee_link and bug.newMessage(content=...). Server authorizes each operation. Existing OAuth session, separate readback. Bug creation and milestone assignment remain open; live evidence NOT_VERIFIED.


### 0.1.316 – Launchpad project bug creation and milestone assignment
Official devel reference https://api.launchpad.net/devel/ documents bugs.createBug(title, description, target, information_type, tags), bug.bug_tasks and project.getMilestone(name=...), bug_task.milestone_link. Project targets implemented; PPA creation via public API not confirmed by the generic createBug description, not offered as supported. Live evidence NOT_VERIFIED.


### Fork-PR-Reaktionspagination (0.1.389)
GitHub REST documents chronological PR reviews and page/per_page (up to 100), with paginated issue and review-comment collections: https://docs.github.com/en/rest/pulls/reviews ; https://docs.github.com/en/rest/issues/comments ; https://docs.github.com/en/rest/pulls/comments . Existing read adapter and Link-next signal reused; per-PR/category cursor advances across checks, resets at end. No atomic snapshot guarantee when lists change, no extra write or polling service. Contract regression added; live verification pending.

### 0.1.394 – LZMA source archives
The dpkg-source 3.0 (quilt) format documents gz, bz2, lzma and xz original tarballs and Debian tarballs: https://manpages.ubuntu.com/manpages/noble/de/man1/dpkg-source.1.html . The existing bounded Launchpad public source-file reader and DSC SHA-256 verification are reused; no endpoint, permission or transport change. Legacy LZMA-alone support uses the same Python lzma dependency as xz; no live provider acceptance claimed.

### 0.1.395 – Nested Debian editor files
Existing GitHub Git Trees and Blobs read contract is reused for bounded non-recursive reads of the pinned Debian subtree. No new endpoint, scope or mutation; each editable blob retains the existing hash, mode and text validation. Unvisited directories are reported.

### 0.1.396 – Literal packaging blobs and symlinks
GitHub Git Data API documents Base64 blob creation (https://docs.github.com/en/rest/git/blobs#create-a-blob) and tree mode 120000 for symbolic-link blobs (https://docs.github.com/en/rest/git/trees#create-a-tree). Existing Git Data writer uses these operations only for explicitly reviewed opaque entries, verifies Git blob SHA-1 and pinned new-tree payload/mode readback before the existing non-forced ref update. No new permission or live mutation test; live evidence NOT_VERIFIED.
