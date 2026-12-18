# Launchpad App – Roadmap

Stand: 2026-12-11 | Repository: hotzenplotz5/launchpad-desktop | Branch: main

## Produktziel

Plattformübergreifende native Anwendung für die tägliche Paketentwicklung auf Windows, Linux und Android: GitHub-Repositories und Actions, Launchpad-Git-Importe, Rezepte, PPAs, Builds, Logs und veröffentlichte Pakete in einem Arbeitsbereich. Eigenständiges Projekt ohne VDR-Suite-Kopplung. Launchpad und GitHub bleiben jeweils Autorität ihrer Ressourcen. Kein eingebettetes Webfrontend, kein Ersatzserver, kein verpflichtendes GitHub-Konto für öffentliche Launchpad-Lesezugriffe.

### Produktprinzip: vollständig ohne KI

Maintainer-Entscheidung 2026-12-11: klassische Paketentwicklungsumgebung mit optionaler KI, nicht umgekehrt. Alle deterministisch lösbaren Kernfunktionen einschließlich Automatisierung, Vorlagensuche und Reparatur bleiben ohne ChatGPT-Konto, Codex CLI oder Modell erreichbar. KI-Erweiterungen in derselben Oberfläche sichtbar lassen; falls nicht eingerichtet/aktiviert, ausdrücklich „KI erforderlich“ (DE) / „AI required“ (EN) anzeigen und den optionalen Einrichtungsweg anbieten. Keine versteckten Menüs, keine zweite App-Variante, kein Pflicht-Login. Standardaktionen sind klassisch; KI-Aktionen gesondert kenntlich machen. Bestehende bestätigte Schreibpfade, Datenschutz und Autoritäten bleiben erhalten. Bestehendes Opt-in, kein API-Key-Fallback oder Zusatzcredits. Android zeigt bei fehlendem Laufzeitvertrag sichtbare Hinweise, keine vorgetäuschte KI-Ausführung.

### Aktuelle Prioritäten

- **Vorrang ab 2026-12-15: LPD.8.0.UX – grundlegende Benutzerführung vor weiterem API-Ausbau.** Maintainer bestätigt getrennten Einstieg GitHub, Launchpad und Projekte; WF.5.5 am vorhandenen Stand fortsetzen, sobald die neue Navigation und Startansicht fachlich tragfähig sind. Keine Entfernung bestehender Funktionen oder Änderung der Backend-Autoritäten.

- Paketverwaltung zuerst: aktueller Stand 0.1.206 (ba67ada7acc142b0f998ea8026159f54fb5ff65a), klassische Reparatur, Rezeptwechsel und optionaler GitHub-Kontext für Codex vorhanden. Regression Windows/Linux und Mobile-Host nachgewiesen; Live-Abnahme und tatsächlicher Codex-Tool-Call offen. Nächster Slice LPD.WF.0: sichtbare Trennung klassischer und optionaler KI-Aktionen, danach LPD.WF.1–8. Historische DND-/Refresh-Abnahmen weiterführen.

- Gemeinsame Produktbezeichnung Launchpad App; sichtbare Namen vereinheitlichen, bestehende Installations-, Paket-, Update- und Credential-Identitäten erhalten. Repository und interne Modulnamen vorerst unverändert. Keine Änderung der AGENTS-Regeln.
- GitHub-zu-Launchpad-Refresh: Inline-Vergleich vorhanden; vollständiger Publikationsnachweis, dauerhafte Fortsetzung und realer Pakettest offen.
- Plattformabnahme: Windows und Linux Buildnachweise, Android ARM64 erneut verifizieren; reale Workflows, Daten-/Einstellungsübernahme und Geräteparität separat nachweisen.
- Distribution: gemeinsame Versionsstände und native Updatewege; stabile öffentliche Veröffentlichung und vertrauenswürdige Windows-Signierung noch offen.
- Bedienbarkeit auf Windows, Linux und Android verbessern: Aufgabenorientierter Einstieg, verständlicher Paketstatus und geführte Paketeinrichtung vor zusätzlicher Funktionsvielfalt (LPD.8.0).
- Neu beauftragt: LPD.8.DND – Dashboard Drag & Drop von GitHub nach Launchpad mit automatischer Rezeptanlage, einem bestätigten Paketierungsplan und fortsetzbarem Ablauf. Bestehenden Paketassistenten erweitern; Windows/Linux zuerst, Android-Parität anschließend. Keine KI-Abhängigkeit.
- Optionale KI-Integration als eigener Roadmap-Bereich LPD.AI: kontextbezogener Projektassistent, Paketierungsberatung, Builddiagnose und bestätigte Aktionen. Die bestehenden manuellen Abläufe bleiben vollständig nutzbar.

Historische LPD-Kennungen und nachfolgende Nachweise bleiben zur Rückverfolgbarkeit unverändert; ältere Zwischenstände werden durch jüngere datierte Evidenz ergänzt, nicht rückwirkend als bestanden gewertet.

Verbindlich: [AGENTS.md](AGENTS.md). Alle Phasen auf main, ohne künstliche
Stopps zwischen genehmigten Arbeitsschritten. Keine zusätzliche CI- oder
Installationssperre durch diese Roadmap.

## Status und Evidenz

| Phase | Ziel | Status |
| --- | --- | --- |
| LPD.0 | Projektgrundlage und API-Evaluation | IN_PROGRESS |
| LPD.1 | Native App, Cache und Konto | IN_PROGRESS |
| LPD.2 | PPAs und Paketübersicht | IN_PROGRESS |
| LPD.3 | Build-Management und Logs | IN_PROGRESS |
| LPD.4 | Rezepte und Git-Importe | IN_PROGRESS |
| LPD.5 | Erweiterte Paket-/PPA-Verwaltung | IN_PROGRESS |
| LPD.6 | GitHub-Integration | IN_PROGRESS |
| LPD.7 | Windows-Integration und Distribution | IN_PROGRESS |
| LPD.8 | Internationalisierung, Linux, Abnahme und Release 1.0 | IN_PROGRESS |
| LPD.AND | Android-Client und Plattformparität | IN_PROGRESS |
| LPD.8.DND | Dashboard Drag & Drop und automatische Paket-/Rezeptanlage | IN_PROGRESS |
| LPD.AI | Optionaler KI-Assistent für Paketentwicklung und Bedienung | IN_PROGRESS |
| LPD.WF | Klassischer Entwicklungsworkflow und optionale KI-Erweiterungen | IN_PROGRESS |
| LPD.6 / LPD.AND | GitHub → Launchpad Paketaktualisierung und Publikationsnachweis | IN_PROGRESS |

Statuswerte: PLANNED, IN_PROGRESS, IMPLEMENTED, ACCEPTED, BLOCKED.
IMPLEMENTED bedeutet nicht automatisch ACCEPTED. Testnachweise separat:
UNIT/CONTRACT, PRODUCTION-INTEGRATION, CI, WINDOWS-RUNTIME, LIVE-LAUNCHPAD.
Die historischen Ausgangsbefunde stehen in den jeweiligen Abschnitten; maßgeblich sind die neueren konkreten Nachweise.

## LPD.0 – Projektgrundlage und technische API-Evaluation

- [x] Privates Repository und main angelegt; Schreibzugriff bestätigt.
- [x] Verbindliche AGENTS.md erstellt.
- [x] Roadmap initial erstellt.
- [x] [ARCHITECTURE.md](ARCHITECTURE.md) mit Modulgrenzen, Datenfluss und Entscheidungen.
- [x] [Offizielle API-Funktionsmatrix](API_EVALUATION.md): Person, Archive/PPA, Publikationen,
  Binary- und Recipe-Builds, Logs, Source-Package-Rezepte, Git-Importe,
  Paketkopien und PPA-Konfiguration. Pro Funktion API-Version, Methode,
  Felder, Berechtigung, Pagination, Fehler und Readback dokumentieren.
- [x] Lesenden Windows-API-Smoke-Test als [api-smoke.ps1](api-smoke.ps1) bereitgestellt.
- [x] Echter lesender Windows-Test: curl 1.0/devel jeweils 200; offizieller
  launchpadlib-Client (devel) lieferte Profil und zwei öffentliche PPAs.
  PowerShell Invoke-RestMethod 403 separat dokumentiert.
- [x] launchpadlib 2.3.0 unter Python 3.14.5 installiert, anonymer Zugriff
  bestätigt. devel als erste produktive API-Version festgelegt.
- [x] OAuth-Browserautorisierung, Token-Austausch und authentifizierte Identität erfolgreich.
- [ ] Sichere Tokenablage, Wiederanmeldung, Scope und Logout separat prüfen.
- [x] OAuth-Anmeldung und Identitäts-Readback (lp.me.name) verifiziert.
  Jüngste beobachtete 403-Webproblematik und 401 bei Token-Austausch
  als offene Diagnosefälle berücksichtigen, nicht als erwiesenen
  allgemeinen API-Defekt behandeln.
- [x] Python-3.14-Baseline, Dependency-Bereiche, Teststruktur und
  Windows-CI-Strategie im Architekturvertrag festgelegt.
- [x] Separaten [launchpadlib-Smoke-Test](launchpadlib_smoke.py) für
  anonyme Abfragen und optionales Read-only OAuth bereitgestellt.
- [ ] Konkrete Dependency-Versionen und Windows-/Credential-Store-Kompatibilität
  nach realem Test bestätigen.

Evidenz: WINDOWS-RUNTIME=PASS für API-Client-Probe, LIVE-LAUNCHPAD=PASS
für öffentliches Profil und PPA-Liste (Maintainer-Ausgabe). OAuth-Identität ebenfalls PASS; Qt-Start und öffentliche PPA-UI 0.1.0 ebenfalls auf Windows nachgewiesen.
Credential Store, Token-Wiederverwendung und weitere API-Funktionen noch NOT_VERIFIED.
Keine produktiven Mutationen.

Abnahme: nachvollziehbare API-Matrix und echte lesende Windows-Abfrage,
authentifizierter Zugriff separat belegt oder konkreter Restblocker
dokumentiert. Nicht unterstützte Schreibfunktionen werden nicht erfunden.

Primärquellen:
- https://api.launchpad.net/1.0.html
- https://api.launchpad.net/beta.html
- https://api.launchpad.net/devel/
- https://documentation.ubuntu.com/launchpadlib/
- https://documentation.ubuntu.com/launchpad/

## LPD.1 – Anwendungsgrundgerüst

- Python/PySide6, Windows 10/11 x64 als Ziel (Kompatibilität verifizieren).
- Native Hauptnavigation: Dashboard, PPAs, Rezepte, Builds, Pakete, Logs,
  Git-Importe, Meldungen, Einstellungen.
- API-Adapter hinter einem klaren Anwendungsvertrag; Qt-Worker für I/O,
  Datenmodelle für Tabellen, SQLite als kontogetrennter lokaler Cache.
- Öffentliche Lesefunktionen ohne OAuth, soweit API-seitig möglich.
  Offizieller OAuth-Ablauf, sichere Tokenablage im Windows Credential Store,
  Abmelden, Kontowechsel und klare Authentifizierungsfehler.
- Konfigurierbarer Account, Deutsch und Englisch vorbereiten, Systemtheme,
  native Tastaturbedienung und skalierbare Schrift.
- Sofortiger Start aus Cache, Hintergrund-Refresh, sichtbarer Datenstand;
  weder Netzwerkwarten im UI-Thread noch Demo-Daten im Produktivmodus.

Abnahme: App startet unter Windows auch bei Netzwerkausfall, reagiert
weiter, zeigt nach erfolgreichem realem Abruf korrekt aktualisierte Daten.

### LPD.1 erster vertikaler Slice – 0.1.0

- Implementiert: native Qt-PPA-Ansicht, Kontoeingabe, ein I/O-Worker,
  vollständige öffentliche PPA-Snapshots in SQLite, Refresh und Fehlererhalt.
- UNIT/CONTRACT=PASS: vier fokussierte Tests unter Python 3.13.5/Linux,
  getestete Dateien per Git-Blob-SHA gegen main f0541126 abgeglichen.
- WINDOWS-RUNTIME=PASS und LIVE-LAUNCHPAD=PASS für den öffentlichen
  PPA-UI-Start 0.1.0 (Maintainer-Screenshot 2026-12-05, beide PPAs,
  Live-Zeitstempel sichtbar). Kein Beleg für Offline-Start, alle UI-Tests
  oder OAuth-Integration. Credential Store und Token-Reuse bleiben offen.
- Separater credential_store_smoke.py prüft einen bedeutungslosen
  Testwert über zwei Prozesse und räumt ausschließlich diesen auf;
  Windows-Ausführung noch NOT_VERIFIED.

## LPD.2 – PPA- und Paketübersicht

- Eigene und bei Bedarf ausgewählte weitere PPAs, Detailansicht mit
  Beschreibung, Veröffentlichungsstatus und Architekturen.
- Source-/Binary-Pakete, Versionen, Ubuntu-Serie, Pocket und Publishing-
  Status. Suche, Filter, Sortierung, Pagination und gezielter Refresh.
- Ubuntu-Serien dynamisch aus Launchpad beziehen, nicht resolute oder
  einzelne Architekturen fest einprogrammieren.
- Relevante VDR-PPAs als echte Benutzerfavoriten, nicht als Systemvorgabe.

Abnahme: reale PPA- und Paketlisten stimmen für ausgewählte Stichproben
mit Launchpad überein; keine vollständige Abfrage aller Paketdetails
beim Öffnen der Übersicht.

### LPD.2 erster Slice – 0.1.1

- Implementiert: Auswahl einer PPA, Beschreibung, veröffentlichte
  Quellpakete mit Name, Version, Ubuntu-Serie, Pocket und Status;
  50 Einträge pro Seite, ein Eintrag Lookahead, bestehender I/O-Worker.
- UNIT/CONTRACT=PASS: sieben fokussierte Tests auf Linux/Python 3.13.5
  (vier bestehende und drei neue), Adapter und Testdateien per Git-Blob
  abgeglichen. WINDOWS-RUNTIME=PASS und LIVE-LAUNCHPAD=PASS für die
  öffentliche Source-Ansicht 0.1.1 (Maintainer-Screenshot 2026-12-05:
  vdr-suite-daily, acht Published-Einträge). Andere Seiten, Binärpakete,
  weitere Filter, Architekturen und Paket-Cache noch NOT_VERIFIED.
  Fehlendes vdr-plugin-mp3 ist in dieser Ansicht kein Nachweis eines
  fehlenden Rezepts oder eines fehlgeschlagenen Builds: Published ist
  absichtlich der aktuelle Filter. Build-/Recipe-Ansichten folgen.
  Keine produktiven Schreiboperationen.

## LPD.3 – Build-Management und Log-Viewer

- Dashboard mit echten Build-Zuständen: wartend, laufend, erfolgreich,
  fehlgeschlagen und weitere tatsächlich dokumentierte Zustände.
- Source-Package-Recipe-Builds und Binary-Builds auseinanderhalten und
  miteinander verknüpfen, soweit API-seitig nachweisbar.
- Build-Liste mit PPA, Paket, Version, Serie, Architektur, Zeit und
  Status; Detailansicht, gezielte Aktualisierung und Copy-Link.
- Build-Logs bedarfsgerecht laden, komprimierte Logs unterstützen,
  große Dateien effizient lesen, Suche und Fehler hervorheben.
  Log-Ausschnitte oder vollständigen Log per Zwischenablage kopieren,
  Export lokal auf Wunsch; keine automatische Übermittlung an Dritte.
- Retry/Cancel und manuelles Request-Build, soweit jeweilige Operation
  und Berechtigung verifiziert. Konkrete Ziele anzeigen, ungewisse
  Mutationen per Readback klären, niemals blind wiederholen.
- Unterstützten Push prüfen; andernfalls begrenzte konfigurierbare
  Aktualisierung aktiver Builds mit Backoff und manueller Alternative.

Abnahme: realer Build und Log nachvollziehbar angezeigt; Fehleranalyse
und Refresh blockieren die UI nicht. Mutierende Live-Tests nur im
konkret genehmigten Umfang und mit Ergebnisnachweis.

### LPD.3/LPD.4 erster lesender Slice – 0.1.2

- Öffentliche Rezepte des Kontos unabhängig vom Published-Paketfilter:
  Name, Daily-Ziel-PPA, Daily-Status, Versionsmuster, Änderungsdatum.
- Ausgewähltes Rezept: Recipe-Build-Historie mit tatsächlichem
  Build-Zustand, Serie, Zielarchiv und Zeitangaben.
- Ausgewählte PPA: Binär-Build-Historie, optional exakter Source-Name
  und serverseitiger Build-Zustandsfilter. Ungefiltert auch fehlgeschlagene,
  laufende und noch nicht veröffentlichte Builds, sofern der API sichtbar.
- Jede Liste seitenweise 50 Zeilen plus Lookahead, vorhandener I/O-Worker.
- Öffentliche Logs auf Anforderung, Text/Gzip, maximal 2 MiB dekodierte
  Vorschau, truncation explizit angezeigt; angezeigten Text oder Link
  kopieren. Keine OAuth-Weitergabe. Keine produktive Mutation.
- UNIT/CONTRACT=PASS: 15/15 Tests unter Python 3.13.5/Linux
  (7 bestehende + 8 neue), sechs getestete Adapter-/Anwendungs-/Cache-/
  Testdateien mit den Git-Blob-SHAs von 4ebeaccb abgeglichen.
  WINDOWS-RUNTIME=PASS für den sichtbaren Start von 0.1.2 und
  LIVE-LAUNCHPAD=PASS für die bestehende Published-Quellpaketansicht
  (Maintainer-Screenshot 2026-12-05: vdr-suite, sechs Einträge,
  darunter vdr-plugin-mp3 für noble und resolute). Neue Rezept-, Build-
  und Log-Abfragen sowie vollständige Qt-Integration noch NOT_VERIFIED.
  Der Maintainer erwartet MP3 im Daily-PPA und erinnert sich an eine
  bereits erfolgte Korrektur des Rezepts. Aktuelle Recipe-Zielzuordnung
  nicht verifiziert. LPD.4: Rezeptziel prüfen/ändern; LPD.5: vorhandene
  Veröffentlichungen separat kopieren und nach bestätigter Zielpublikation
  gegebenenfalls auf ausdrückliche Nutzeraktion entfernen.
- Offen: vollständiger Log-Export, Suche/Fehlerhervorhebung,
  private Logs, Dashboard, automatisches Refresh, Recipe-Editor,
  sichere OAuth-Integration und Schreiboperationen.

### LPD.3 – Dashboard und Build-Befehle (0.1.6)

- Dashboard für ausgewählte öffentliche PPA: echte serverseitige
  getBuildCounters(include_needsbuild=True), Gesamt, wartend/laufend,
  Fehler/Abhängigkeiten, erfolgreich und überholt; fehlende Werte als
  unbekannt, keine Summierung über nicht abgedeckte Zustände. Zähler
  für Binär-Builds, keine Vermischung mit Recipe-Builds. Zeitstempel.
- Sichtbare Build-Listen mit jeweils 50 Zeilen plus Lookahead, manuelle
  und konfigurierbare automatische Aktualisierung (60/120/300 s/aus)
  nur bei freiem gemeinsamem Worker und ohne modalen Dialog; Backoff
  bis Faktor 8. Auswahl bei Refresh anhand kanonischer Build-ID erhalten.
- Build-Details für Binary und Recipe: Ziel, Serie, Architektur, Status,
  Zeiten, Dauer, Web-Link und Remote-Fähigkeiten. Retry/Cancel über
  explizite Benutzeraktion und vorhandenes OAuth, aktuellen Versuch
  sowie can_be_retried/can_be_cancelled erneut prüfen, einmaliger POST
  und frischer Readback. Cancelling ist kein bestätigter Abschluss.
  Ungewisser Ausgang bleibt unbestätigt, kein automatischer Retry.
  Nur betroffene Zeile nach bestätigter Aktion aktualisieren.
- Log-Viewer: Suche und heuristische Fehlerhervorhebung in der
  gekennzeichneten 2-MiB-Vorschau; kompletter öffentlicher Log als
  dekodierte Datei (Text/Gzip), Streaming im vorhandenen Worker,
  atomarer Ersatz erst nach vollständigem Erfolg; bei Fehler/Abbruch
  keine unvollständige Zieldatei. Keine OAuth-Weitergabe.
- UNIT/CONTRACT=PASS: 12/12 neue Tests unter Python 3.13.5/Linux.
  Tatsächliche Produktmodule launchpad.py f7d7947 und build_management.py
  870c4f7 sowie tests/test_build_management.py 81132e8 per Git-Blob-SHA
  exakt abgeglichen. Mock-API, echter lokaler Gzip-/Datei-Export.
  Gesamter Checkout-Regressionstest, Qt-Integration, Windows und Live
  dieser neuen Funktionen NOT_VERIFIED. Keine produktive Build-Mutation.
- Offen: Dashboard über mehrere PPAs, private Logs, produktive Abnahme
  von Build-Zuständen/Retry/Cancel und automatischem Refresh sowie
  vollständiger Windows-Regressionstest. LPD.3 bleibt IN_PROGRESS.

## LPD.4 – Source-Package-Rezepte und Git-Importe

- Rezepte auflisten, Details, Texteditor, Quell- und Packaging-Refs,
  Versionsmuster, Ziel-PPA, Ubuntu-Serien und automatische Builds.
- Erstellen, Bearbeiten und manuelles Anstoßen von Rezepten nach
  bestätigter API-Unterstützung; keine erfundene lokale Rezeptgrammatik.
- Git-Importe und Importstatus anzeigen; unterstützte Importoperationen
  einschließlich Fehlerauswertung und Readback integrieren.
- Änderungen an Rezepten verständlich darstellen und speichern.

Abnahme: vorhandenes reales Rezept und zugehöriger Import werden korrekt
dargestellt; autorisierte Änderung bzw. Build-Anforderung stimmt mit
dem bestätigten Remote-Ergebnis überein.

### LPD.1/LPD.4 – Kontozugang und Daily-Ziel-PPA (0.1.3)

- Implementiert: explizite OAuth-Anmeldung mit anwendungsspezifischem
  Consumer und angefordertem WRITE_PUBLIC-Scope, Windows Credential
  Locker pro Konto, automatische Wiederanmeldung ohne Browser bei
  vorhandener gültiger Credential, lokales Abmelden und Abbruch.
- Öffentliche Ansichten bleiben unabhängig von OAuth nutzbar.
  Authentifizierte Identität vor Speicherung und vor jedem Schreibzugriff
  prüfen. Kein Token in SQLite, QSettings, Git oder Diagnoseausgabe.
- Rezeptdetails zeigen aktuellen Daily-Ziel-Link, Daily-Status,
  Rezepttext (lesend) und die öffentlichen Ziel-PPAs des geladenen
  Kontos. Expliziter Klick speichert nur das ausgewählte Daily-Ziel.
  Geänderte Remote-Zuordnung vor Speicherung erkennen; frische
  Rückabfrage bestätigt Ergebnis. Keine automatische Wiederholung
  ungewisser Schreibvorgänge; nur betroffene UI-Zeile aktualisieren.
- UNIT/CONTRACT=PASS: 27/27 Tests auf Python 3.13.5/Linux
  (15 bestehende + 12 neue). Adapter, Application-Service, Auth-Modul,
  Cache und vier Testdateien per Git-Blob-SHA gegen main abgeglichen.
  WINDOWS-RUNTIME=PASS und LIVE-LAUNCHPAD=PASS für den lesenden
  Rezeptlisten- und Detailworkflow 0.1.3 (Maintainer-Screenshot
  2026-12-05: sechs öffentliche Rezepte; vdr-plugin-mp3-daily mit
  Daily-Ziel vdr-suite-daily, build_daily aktiv, Quellbranch master,
  Änderungszeit 2026-12-05 06:46 UTC). Das zuvor vermutete falsche
  Rezeptziel ist bereits korrigiert; historische Veröffentlichungen
  in vdr-suite sind separat zu betrachten. Kein Rezept-Write nötig.
  Screenshot zeigt Nicht angemeldet; Credential Store, Token-Reuse,
  OAuth in 0.1.3, vollständige Qt-Integration und produktiver Write
  bleiben NOT_VERIFIED.
- Nächste Schritte: Windows-Live-Anmeldung, Wiederanmeldung, Scope,
  lokale Abmeldung und autorisierte Rezeptänderung prüfen. Pakete
  kopieren und entfernen bleiben separate LPD.5-Operationen.

### LPD.4 – Recipe-Administration und Git-Importe (0.1.7)

- Daily-Einstellungen mit Beschreibung, Daily-Schalter, aktuellen
  Ziel-PPA, Versionsmuster und Mehrfachauswahl der Ubuntu-Serien.
  Aktive Serien aus der API; bereits konfigurierte ältere Serien bleiben
  auswählbar. Ziel-PPA und Rezepttext weiterhin separat editierbar.
- Neue Rezepte mit explizitem Namen, Beschreibung, vollständigem
  Rezepttext, Serien und optionalem Daily-Ziel erstellen. Existierende
  Namen nicht überschreiben. Readback über Person.getRecipe, keine
  automatische Wiederholung bei ungewissem POST.
- Git-Importe: projektbezogene paginierte Git-Repositories oder exakter
  Repository-Pfad; Basis-Repository direkt aus Recipe-Einstellungen
  öffnen. Review-Status, Quell-URL, letzter erfolgreicher Import und
  Standardbranch anzeigen. Review-Status ist kein Laufzeitstatus.
- Import anfordern mittels requestImport; 400 AlreadyRunning bzw.
  NotInReviewedState gesondert darstellen. Git-zu-Git-Import für ein
  explizit gewähltes Projekt und Konto erstellen (newCodeImport),
  Remote-Ressource und Quell-URL danach lesen. Importanlage ist kein
  Nachweis erfolgreichen Imports. Keine produktive Mutation durch Agent.
- UNIT/CONTRACT=PASS: 14/14 neue isolierte Tests mit Python 3.13.5/Linux.
  Exakte Git-Blobs recipe_admin.py 893b07d und test_recipe_admin.py
  000d331; lokaler Harness stellt die benötigte Adapter-Schnittstelle
  bereit, Mock-Transport. Gesamtregression, Qt-Integration, Windows und
  echte neue API-Abfragen/Mutationen NOT_VERIFIED.
- Offen: produktive Abnahme einschließlich realer distroseries-
  Serialisierung, vollständige Recipe-Verwaltung (kein exportiertes
  DELETE in devel), konto-/projektübergreifende Importübersicht und
  gegebenenfalls weitere dokumentierte Importzustände. LPD.4 bleibt
  IN_PROGRESS. Keine zusätzliche Freigabesperre.

## LPD.5 – Erweiterte Paket- und PPA-Verwaltung

- Paketversionen zwischen PPAs und Ubuntu-Serien mit Debian-
  Versionssemantik vergleichen.
- Unterstützte Paketkopien inklusive Zielserie und Binary-Option,
  PPA-Abhängigkeiten, Architekturen und PPA-Einstellungen.
- Erstellung und Löschung nur nach API-Evaluation und konkreter
  Nutzeraktion, keine automatischen Änderungen produktiver Archive.
- Asynchrone Publishing-/Copy-Jobs bis zum tatsächlichen Ergebnis verfolgen.
- Paket- und Rezeptoperationen, die nicht offiziell verfügbar sind,
  klar als nicht unterstützt dokumentieren.

Abnahme: korrekte Versionsvergleiche und verifizierte Remote-Operationen
in autorisiertem Umfang; Fehler lassen unabhängige Ansichten nutzbar.

### LPD.1/LPD.4/LPD.5 – Paketkopie und Rezeptbefehle (0.1.4)

- Native Seitennavigation für PPAs/Pakete, Rezepte und Binär-Builds;
  kontextabhängige Aktionen, bestehende PPA-Liste und Worker bleiben.
- Ausgewählte Published-Quellveröffentlichung zwischen eigenen öffentlichen
  PPAs kopieren: exakte Version, Quellserie/-pocket, Zielserie (Release),
  optionale bereits gebaute Binärpakete. Zielserie aus Launchpad;
  standardmäßig identisch, Binärkopie bei anderer Serie abgewählt.
  Kein move, keine Löschung und keine automatischen Mehrfachkopien.
- Asynchroner Auftrag und tatsächliche Veröffentlichung getrennt.
  Ziel-Readback nach Name, Version, Serie, Pocket und Published-Status;
  beim Binärtransfer zusätzlich Vergleich der zum Auftragszeitpunkt
  veröffentlichten Binärpakete (Name, Version, Architektur).
  Manueller Statusabruf in derselben App-Sitzung, pro Konto getrennt.
  Keine Wiederholung eines noch angenommenen/unbestätigten identischen
  Kopierauftrags; bereits publizierte Quelle nicht erneut kopieren.
  Teilweise oder nicht nachweisbare Binärpublikation als solche melden.
- Rezepttext editieren und separat vom Daily-Ziel speichern, Remote-Text
  vor Änderung vergleichen und nach Änderung frisch lesen. Manueller
  Recipe-Build für explizit gewähltes Ziel-PPA und Ubuntu-Serie (Release).
  Kein automatischer Build nach Rezeptänderung.
- UNIT/CONTRACT=PASS für 12 neue isolierte Tests mit Testtransport
  (Python 3.13.5/Linux; operations.py und tests/test_operations.py
  per Git-Blob-SHA abgeglichen, Adapter-Schnittstelle im lokalen
  Test-Harness ersetzt). Erster Testlauf scheiterte an Mock-Signatur,
  danach 12/12 erfolgreich. Gesamttestlauf auf dem kompletten
  Checkout, Qt-Integration, Windows und Live-Schreibzugriff NOT_VERIFIED.
- Offen: produktive Anmeldung und Token-Wiederverwendung, persistent
  gespeicherte Kopieraufträge, automatischer Status-Refresh, Entfernen
  veröffentlichter Pakete, weitere Recipe-Einstellungen/Erstellung.
  MP3-Rezeptziel ist bereits korrekt; eine tatsächliche Kopie der
  historischen Veröffentlichungen erfolgt nur auf Maintainer-Aktion.
- Windows-Live-Evidenz (Maintainer-Screenshot 2026-12-05): App meldet
  „Kopierauftrag angenommen. Veröffentlichung noch nicht bestätigt.“
  Damit ist der authentifizierte Copy-POST im produktiven UI-Workflow
  erfolgreich zurückgekehrt. Authentifizierte Sitzung und Auftragsannahme
  PASS laut UI-Evidenz; genaue Paketversion, Serien, Binary-Option und
  Zielpublikation aus diesem Screenshot nicht belegbar. Wiederanmeldung
  nach Prozessneustart, vollständige Binärpublikation und Gesamtregression
  bleiben NOT_VERIFIED. Keine erneute Kopie oder Löschung durch Agent.
- Weiterer Maintainer-Screenshot 2026-12-05: 0.1.4 zeigt angemeldet
  hotzenplotz5 und vdr-plugin-mp3 in vdr-suite-daily, Serie resolute,
  Pocket Release, Status Published. Ziel-Quellpublikation damit PASS.
  Maintainer berichtet Binärpublikation noch nicht bestätigt; konkrete
  erwartete/fehlende Binärsignaturen nicht sichtbar. Keine Löschung
  empfohlen, bis die tatsächlichen Binärpublikationen verglichen sind.
  Nächster Slice: konkrete Binärstatus und persistente Auftragsübersicht.


### LPD.2/LPD.5 – Binärpublikationen und persistente Kopieraufträge (0.1.5)

- Eigene Binärpaketansicht: Name, Version, Ubuntu-Serie, Zielarchitektur,
  Pocket, tatsächlicher Publikationsstatus; exakter Namensfilter und
  Published/Pending/Superseded/Deleted/Obsolete/alle; 50 Zeilen plus Lookahead.
- Kopierresultate im vorhandenen SQLite-Cache nach Konto, API-Version
  und vollständigem Request-Key speichern. Vor POST unbestätigten
  Intent mit beobachtetem Binärsatz speichern, nach Readback aktualisieren.
  Aufträge werden beim Kontoladen wiederhergestellt. Kein automatischer
  erneuter POST. Speicherung fehlgeschlagen: Fehler anzeigen; keine
  Bestätigung einer dauerhaft gespeicherten Operation vortäuschen.
- Eigene Kopierauftragsansicht mit Quelle/Ziel/Serie/Version, Binärzählung,
  fehlenden und beobachteten Binärsignaturen samt Pending/Published,
  letztem Prüftimestamp. Automatik liest nur einen offenen Auftrag pro
  Intervall, bei angemeldetem Konto und freiem Worker; 60 s voreingestellt,
  120/300 s oder aus wählbar, Fehler-Backoff bis Faktor 8. Kein eigener
  Server und keine neuen Threads. Manuelles Prüfen unabhängig davon.
- Bestehende Veröffentlichungen (auch aus 0.1.4) rein lesend vergleichen.
  Frühere rein flüchtige Copy-Intents sind nicht rekonstruierbar; aktueller
  Quell-Binärsatz ist eine heutige Beobachtung, nicht die ursprüngliche
  Auftragsliste. Nicht ermittelte Binärsignaturen bleiben unbekannt.
- Explizites Entfernen einer ausgewählten Source-Publikation inklusive
  ihrer Binärpakete: PPA, Serie, Pocket, Version und kanonischen
  Publikationslink im Worker abgleichen, requestDeletion mit Begründung,
  frisches Readback, Deleted bzw. Entfernung vorgemerkt unterscheiden.
  Keine automatische Löschung, kein Move, kein Live-Delete-Test.
- UNIT/CONTRACT=PASS: 8/8 neue isolierte Tests auf Python 3.13.5/Linux,
  exakte Git-Blobs operations.py 94a2b31, cache.py 3a43468,
  tests/test_copy_tracking.py 5657f4d. Lokaler Harness stellt die
  Launchpad-Adapter-Schnittstelle bereit; keine echte HTTP-/Qt-Abnahme.
  Gesamtregression, Qt-Navigation, Windows-Persistenz, automatischer
  Refresh und produktiver Lösch-/Binärstatus-Readback NOT_VERIFIED.
  Keine Remote-Mutation durch den Agenten.
- Nächste Abnahme: vorhandene MP3-Veröffentlichung resolute zwischen
  vdr-suite und vdr-suite-daily vergleichen; vdr-plugin-mp3 und
  vdr-plugin-mplayer in der Binärpaketansicht nachprüfen.
  Erst nach bestätigter Zielpublikation über Quell-Entfernung entscheiden.
- WINDOWS-RUNTIME=PASS und LIVE-LAUNCHPAD=PASS für den lesenden
  Publikationsvergleich 0.1.5 (Maintainer-Screenshot 2026-12-05):
  vdr-suite/resolute → vdr-suite-daily/resolute, Source vdr-plugin-mp3,
  Version 0.10.5+snapshot+daily3+202612050554+r411+gff16b3c~ubuntu26.04.1;
  beide beobachteten Binärpakete vdr-plugin-mp3 und vdr-plugin-mplayer
  amd64 stimmen in Name, Version, Architektur und Published-Status
  überein. Zusammen mit 0.1.4-Auftragsannahme und Source-Readback ist
  dieser produktive Kopierworkflow abgenommen. Keine Aussage über
  noble, Persistenz neuer Aufträge, automatischen Refresh oder Löschung.
  MP3-Beispiel abgeschlossen; weitere Entwicklung wieder am allgemeinen
  Produktziel ausrichten, insbesondere LPD.3 Build-Management.


## LPD.6 – GitHub-Integration

- Optionale Repository-Zuordnungen aus Recipe-/Import-Quellen; manuell
  korrigierbar, keine hart codierten VDR-Repositories.
- Verknüpfungen zu Commits, Branches und GitHub Actions; Commit-Provenienz
  eines Builds nur bei nachweisbarer Zuordnung anzeigen.
- Öffentliche GitHub-Daten zunächst lesend; separate offizielle
  Authentifizierung für private Quellen evaluieren, keine Tokenvermischung.
- Keine automatische GitHub-Mutation als Nebeneffekt von Launchpad-Aktionen.

Abnahme: ein reales Rezept lässt sich nachvollziehbar seinem GitHub-
Repository und, soweit nachweisbar, dem Build-Quellstand zuordnen.

### LPD.4/LPD.6 – Kontobezogene Git-Projektübersicht (0.1.8)

Auf ausdrücklichen Maintainer-Wunsch vorgezogen, ohne neue Phase oder Gate.

- Git-Projekte öffnet die sichtbaren eigenen Launchpad-Projekte
  (einschließlich vom API berücksichtigter Teams) ohne Namenseingabe.
  Projekt öffnen zeigt dessen Repositories; separate persönliche
  Repository-Liste und weiterhin exakter Projektname/Repository-Pfad.
  Keine Vollständigkeitsbehauptung für alle Fremdprojekt-Repositories.
- Öffentliche eigene GitHub-Repositories und optional alle für einen
  separaten Fine-grained PAT freigegebenen eigenen Repositories:
  Name, Beschreibung, Standardbranch, Fork, Sichtbarkeit,
  Archivstatus, letzter Push. GitHub-Konto separat konfigurierbar,
  initial Launchpad-Kontoname als Standard, kein hart codierter Nutzer.
- Doppelklick bzw. Branches / Commits zeigt Branch-HEAD-SHA und
  Schutzstatus auf Anforderung. Kein Rückschluss auf Build-Provenienz.
- Seitenweise 50 Zeilen, GitHub-Link-Header für Folgeseite, Suche
  auf aktueller Seite. Keine N+1-Abfragen, bestehender I/O-Worker.
- Öffentliche GitHub-Quelle kann den vorhandenen Launchpad-Importdialog
  mit Repository-Name und Clone-URL vorbelegen; Zielprojekt bleibt
  explizit auswählbar. Kein automatischer Import oder GitHub-Write.
- GitHub verbinden: PAT ausschließlich lokal im maskierten Dialog,
  /user-Identität vor Speicherung prüfen, separater Credential-Locker-
  Service und Kontoschlüssel. Token nicht an Redirects weitergeben.
  Lokal abmelden entfernt GitHub-Eintrag, keine serverseitige Revocation.
  Private Metadaten nicht in SQLite persistieren; öffentliche Abfragen
  unabhängig vom optionalen GitHub-Token. Metadata: Read für Liste,
  Contents: Read für Branch-Abfrage. Sichtbarkeit entsprechend Freigaben.
- UNIT/CONTRACT=PASS: 10/10 fokussierte Tests auf Python 3.13.5/Linux
  mit Mock-Transport/Store; Git-Blobs git_discovery.py e50ed78 und
  tests/test_git_discovery.py a4ae45f exakt lokal abgeglichen.
  Harness stellt die benötigten vorhandenen Adapter-DTOs/_page bereit.
  Gesamtregression, Qt-Integration, Windows-Keyring, LIVE-LAUNCHPAD
  und LIVE-GITHUB für diesen Slice NOT_VERIFIED.
- Offen: vollständige Zuordnung GitHub ↔ Import ↔ Rezept ↔ Build,
  GitHub Actions, anwendungsweite Suche und produktive Abnahme.
  Keine neue Repository- oder Launchpad-Mutation für die Tests.

### LPD.6 – GitHub-Repository-Verwaltung (0.1.9)

- Windows-Live-Evidenz 0.1.8: Maintainer-Screenshot vom 2026-12-05
  zeigt 13 öffentliche GitHub-Repositories des Kontos hotzenplotz5
  einschließlich Fork-/Sichtbarkeits-/Branch-/Push-Metadaten.
  WINDOWS-RUNTIME=PASS und LIVE-GITHUB=PASS für diese öffentliche Liste;
  private Liste, Branchdetails und Tokenablage nicht daraus ableiten.
- Auf ausdrücklichen Maintainer-Wunsch: Beschreibung bearbeiten und
  Repository erstellen in beiden GitHub-Repository-Ansichten.
  Wiederverwendung des bestehenden GitHub-PAT und Credential-Store-Schlüssels;
  /user-Identität vor Schreibzugriff erneut prüfen.
- PATCH ändert ausschließlich description, zuvor aktuelle Beschreibung
  und Zielidentität vergleichen. Bestätigte API-Repräsentation mit
  Repository-ID, Name und Beschreibung prüfen; nur betroffene UI-Zeile
  aktualisieren. Keine Änderung von Sichtbarkeit oder sonstigen Einstellungen.
- POST /user/repos erstellt explizit gewähltes eigenes Repository
  mit Name, Beschreibung, privat/öffentlich (privat voreingestellt)
  und optionalem README. Existierender sichtbarer Name wird nicht
  überschrieben; 404 ist kein Beweis, dass kein verborgenes Repo existiert,
  GitHub bleibt für Konflikte autoritativ. API-Ergebnis mit ID, Name,
  Beschreibung und Sichtbarkeit prüfen; neue Liste manuell aktualisieren.
- Fine-grained PAT: Administration Read and write für beide Operationen,
  ausgewählte Repository-Freigaben beachten; bisheriger Lesemodus bleibt.
  Keine automatische Mutation, keine Löschfunktion oder GitHub-Änderung
  als Nebeneffekt von Launchpad-Aktionen. Keine Wiederholung eines
  ungewissen Schreibaufrufs. Keine produktive Test-Mutation.
- UNIT/CONTRACT=PASS: 18/18 fokussierte Tests (8 neu, 10 Regression)
  Python 3.13.5/Linux, Mock-Transport/Store und Adapter-Harness.
  Exakte Git-Blobs git_discovery.py 55f7971, test_github_admin.py bca55d9
  und test_git_discovery.py a4ae45f lokal abgeglichen.
  Gesamtregression, Qt-Integration, Windows und produktive neue
  GitHub-Schreiboperationen NOT_VERIFIED.
- Offen bleiben private Windows-Anmeldung, Zuordnung Import/Rezept/Build,
  GitHub Actions und allgemeine erweiterte PPA-Verwaltung.

### LPD.6 – GitHub-Speicherrückmeldung (0.1.10)

- Maintainer meldet nicht gespeicherte Beschreibung ohne sichtbare
  Fehlermeldung. Ursache des Remote-Fehlers noch nicht nachgewiesen.
- Beschreibungsdialog mit sichtbarem 350-Zeichen-Zähler und expliziter
  Speicheraktion; Erfolg und Fehler der GitHub-Schreibaktionen als Dialog
  zusätzlich zur Statuszeile. Fehlerhinweise unterscheiden 401/403/404/
  422/429, ohne HTTP-Body oder Token auszugeben.
- Keine Änderung am GitHub-Token oder produktiven Repository-Metadaten.
  WINDOWS-RUNTIME=PASS und LIVE-GITHUB=PASS für den Beschreibungsworkflow
  in 0.1.10 (Maintainer-Abnahme 2026-12-05): GitHub-Token eingerichtet,
  Beschreibung von hotzenplotz5/vdr-plugin-image-nex über die App geändert
  und anschließend direkt auf GitHub sichtbar bestätigt. Keine weitere
  Testmutation. Repository-Erstellung, private Liste, Token-Reuse und
  Gesamtregression bleiben NOT_VERIFIED.

### LPD.6 – Rezeptbezogene Projektkette (0.1.11)

- Lesender Einstieg in der vorhandenen Rezeptliste: Projektkette, gezielter
  Refresh, Rückkehr zur Liste. Kein Konto- oder Repository-Vollscan.
- Exakte base_git_repository_link-, target_link- und code_import_link-
  Referenzen. GitHub-Quelle ausschließlich aus eindeutiger öffentlicher
  Import-URL, Identitätsabgleich mit GitHub-Antwort; kein Namensmatching.
- Fork-Elternrepository, Standardbranches, aktueller Launchpad-Ref und
  GitHub-HEAD desselben Branchnamens, SHA-Vergleich nur bei voller SHA.
  Gleichheit ist kein Nachweis eines historisch gebauten Commits.
- Daily-Ziel, konfigurierte Serien, Versionsmuster, last_build_link und
  bis zu fünf Recipe-Builds einschließlich Status, Serie, Ziel und Zeit.
  Review-Status ist kein Import-Laufstatus. Binär-Builds, Paketversionen
  und gebauter Commit ohne eindeutige Provenienz ausdrücklich offen.
- UNIT/CONTRACT=PASS: 6 isolierte Tests mit Mock-Transport und Adapter-
  Harness, exakte Git-Blobs project_overview.py efee081 und
  test_project_overview.py e64e2e7. Vollständiger Checkout/Regression,
  Qt-/Windows-Runtime, LIVE-LAUNCHPAD und LIVE-GITHUB NOT_VERIFIED.
  Keine produktive Testmutation. Kein neuer Gate oder Branch.
- Offen: repository-zentrierte, projektübergreifende Ansicht, mehrere
  Rezeptquellen, ausgewählter Rezeptref, private GitHub-Daten, manuelle
  Zuordnungen, belastbare Build-/Publishing-Provenienz, GitHub Actions,
  Projektassistent und UI-Modularisierung. LPD.6 bleibt IN_PROGRESS.

### LPD.1/LPD.6 – Direkter Rezepteinstieg (0.1.12)

- Maintainer-Screenshot 0.1.11: sechs öffentliche Rezepte nach vorheriger
  Navigation sichtbar. Direkt nach App-Start bleibt die Rezeptliste laut
  Maintainer dagegen leer; Windows-Ursache noch nicht abschließend belegt.
- Im Code nachgewiesener Lebenszykluskonflikt: Navigation kann den
  initialen PPA-/Credential-Worker abbrechen und seine kontoweiten
  Resultate verwerfen. Konto vor erstem Navigationsevent initialisieren;
  Navigation merkt die letzte Detailabfrage vor und lässt den laufenden
  Bootstrap desselben Kontos abschließen. Keine zusätzlichen Worker.
- Kontoweite Resultate nur bei identischem aktivem Konto und laufendem,
  nicht abgebrochenem Bootstrap übernehmen; keine alte Detailantwort.
  Rezeptansicht erhält expliziten Refresh und Fehlerzustand.
- Drei Qt-Regressionsfälle mit simuliertem Worker (Direkteinstieg,
  Wiederholung nach Fehler, Kontowechsel) ergänzt. Qt-/Windows-Ausführung
  und vollständige Regression NOT_VERIFIED; keine Live-Mutation.
- Maintainer-Abnahme 2026-12-05: direkter Klick auf Rezepte nach dem
  Programmstart in 0.1.12 funktioniert. WINDOWS-RUNTIME=PASS und
  LIVE-LAUNCHPAD=PASS für diesen lesenden Navigationsablauf. Keine
  Aussage über den vollständigen Regressionstest oder Token-Reuse.

### LPD.6 – GitHub Actions, lesender Slice (0.1.13)

- Repository → Workflows → Runs → Jobs des expliziten Run-Versuchs.
  50 Zeilen pro Seite, Link-Pagination, ausgewählte Ressource, Refresh,
  Rücknavigation, Step-Status/Ergebnis und native Job-Log-Vorschau bis
  2 MiB mit Suche/Kopieren; kein vollständiger Log-Export in diesem Slice.
- GitHub-Run-HEAD und Launchpad-Build-Provenienz nicht vermischen.
  Öffentliche und PAT-geschützte Ansichten nutzen bestehenden REST-
  Adapter/Credential Store und gemeinsamen Worker. Actions: Read.
  Token als unredirected header, keine private Log-Persistenz, kein POST.
- UNIT/CONTRACT=PASS: 6 isolierte Mock-Tests mit Adapter-/DTO-Harness,
  exakte Git-Blobs github_actions.py 8d3f16a und test_github_actions.py
  c161e18. Gesamtregression, Qt-/Windows-Runtime und Live-GitHub für
  neue Funktionen NOT_VERIFIED. Kein Produktiv-Workflow ausgelöst.
- Offen: Actions-Dispatch/Retry/Cancel, vollständiger Actions-Log-Export,
  projektrelevante Build-/Publishing-Zuordnung und übrige LPD.6-Punkte.

### LPD.6 – GitHub Actions Befehle (0.1.14)

- Expliziter Workflow-Dispatch mit Branch/Tag und optionalen JSON-Inputs;
  serverseitige Unterstützung von workflow_dispatch und Berechtigungen
  bleiben autoritativ. Run-Aktion für Wiederholung fehlgeschlagener Jobs
  und regulären Abbruch; keine Force-Cancel-Funktion. Ältere Run-Versuche
  explizit auswählbar. Bestehende PAT-Anmeldung mit Actions: Write.
- Identitäts- und Zustandsprüfung vor POST, einmaliger Aufruf, HTTP-
  Annahme vom tatsächlichen Run-Zustand getrennt. Leere Erfolgsantworten
  werden vom bestehenden Transport unterstützt. Readback bei Run-Befehlen,
  ungewisse Ergebnisse nicht wiederholen. Keine produktive Testmutation.
- UNIT/CONTRACT=PASS: 8 isolierte Befehls-Tests mit Mock-Transport und
  Adapter-Harness, Git-Blobs actions_commands.py c5c9340 und
  test_actions_commands.py 11dcd5c. Neue Transportintegration, Qt,
  Gesamtregression und Windows-/Live-Abnahme NOT_VERIFIED.
- Offen: vollständiger Actions-Log-Export, Zuordnung von Launchpad-
  Binär-Builds/Veröffentlichungen, übrige LPD.6-Punkte.

### LPD.6 – Actions-Job-Log-Export (0.1.15)

- Vollständiger Log eines explizit geöffneten Jobs als Datei, gemeinsamer
  autorisierter Downloadpfad für Vorschau und Export. Stream 64 KiB,
  Prüfung der deklarierten Content-Length, atomarer Zielersatz und
  Aufräumen bei Fehler/Abbruch. Kein automatischer privater Log-Cache.
- GitHub-Log-Dialog wird bei Kontowechsel, neuer GitHub-Anmeldung oder
  lokaler GitHub-Abmeldung geschlossen. Exportziel und Job bleiben an
  die ursprüngliche Dialogauswahl gebunden.
- UNIT/CONTRACT=PASS: 5 isolierte Exporttests mit Mock-Transport und
  tatsächlichen lokalen Dateien; Git-Blobs github_actions.py 155dfb4 und
  test_actions_log_export.py e616e64. Befehls-Tests aus 0.1.14 erneut
  8/8 PASS im gleichen Harness. Vollständige Regression, Qt,
  WINDOWS-RUNTIME und LIVE-GITHUB weiterhin NOT_VERIFIED.
- Offen: projektrelevante Binär-Build-/Publishing-Zuordnung, übrige
  LPD.6-Punkte und Abnahme der Actions-Integration.

### LPD.6 – Direkte Paketkette (0.1.16)

- PPAs / Pakete → Quellpublikation → Paketkette mit getrennten,
  paginierten Ansichten der zugehörigen Binär-Builds und Binärpublikationen
  (alle Status). Refresh, Rückkehr zur vorherigen Quellpaketseite,
  vorhandene Build-Details/Logs in der Build-Ansicht.
- Exakte Quellpublikations-ID, Archiv, Version, Serie und Pocket prüfen.
  getBuilds und getPublishedBinaries(active_binaries_only=False) auf der
  ausgewählten Publikation; Build-Archiv und build_link aus API-Daten,
  Kopien nicht mit neu gebauten Paketen verwechseln. Keine Namensheuristik.
- devel SourcePackageRecipeBuild exportiert keinen direkten Link auf
  SourcePackagePublishingHistory oder gebauten Git-Commit. Paketkette
  deshalb separat; automatische Recipe-Build-Zuordnung bleibt offen.
- UNIT/CONTRACT=PASS: 5 isolierte Tests mit Mock-Adapter, exakte Git-Blobs
  publication_chain.py 5391b71 und test_publication_chain.py bf77566.
  Die 13 neuen Tests aus 0.1.14/15 erneut PASS im selben Harness.
  Gesamtregression, Qt und Windows-/Live-Abnahme NOT_VERIFIED.
  Kein produktiver Build oder Paket verändert.
- Offen: durchgehende Recipe-Build-/Commit-Provenienz, weitere
  Repository-zentrierte Integration, Projektassistent und UI.

### LPD.6 – Repositorybezogene Rezepte (0.1.17)

- Direkte git_repository.recipes-Collection mit Basis-/weiterer
  Assoziation, Eigentümer, Daily-Ziel und Versionsmuster. 50 Zeilen
  plus Lookahead, kein Rezept-N+1 und kein globaler Scan.
- GitHub-Auswahl erlaubt expliziten Launchpad-Pfad (getByPath) oder
  kanonischen devel-Link. Import-URL und code_import.git_repository_link
  prüfen, Abweichung kennzeichnen und tatsächliche LP-Rezepte nutzbar
  lassen. Keine Namensheuristik, keine dauerhafte manuelle Zuordnung.
- Rezept-Projektkette mit Rücknavigation in Repository-Rezeptseite,
  Refresh und Rückkehr zur vorherigen Repository-Listenseite.
- UNIT/CONTRACT=PASS: 6 isolierte Mock-Tests Python 3.13.5 mit Adapter-
  Harness, exakte Git-Blobs repository_links.py 46f8265 und
  test_repository_links.py 040bf3f. Gesamtregression, Qt, Windows-
  Runtime und Live-Abfrage NOT_VERIFIED. Keine produktive Mutation.
- Offen: persistente korrigierbare Zuordnungen, Projektassistent,
  vollständige mehrquellige Rezeptprovenienz, weitere PPA-Verwaltung
  und UI-Modernisierung. LPD.6 bleibt IN_PROGRESS.

### LPD.6 – Korrigierbare lokale Zuordnungen (0.1.18)

- GitHub-Repository → Zugehörige Rezepte verwendet gemerkten
  Launchpad-Link. Explizites Zuordnung merken nach öffentlicher API-
  Auflösung; Zuordnung ändern mit vorbelegtem Pfad, erneutes Merken
  ersetzt die Auswahl, leere Eingabe vergisst sie lokal.
- QSettings als vorhandener Präferenzspeicher, kontogetrennter SHA-256-
  Schlüssel (Launchpad-Konto, GitHub-Konto, Repository), Wert ausschließlich
  kanonischer öffentlicher Launchpad-Git-Link. Kein GitHub-Token oder
  gespeicherter API-Befund. Ein Hash ist keine Verschlüsselung.
- Manuelle Auswahl und bestätigte Import-URL bleiben getrennt. Live-
  Zuordnung wird bei jeder Abfrage erneut geprüft. Keine Remote-Mutation.
- UNIT/CONTRACT=PASS: 11 isolierte Tests (6 Regression, 5 neue
  Präferenztests), Python 3.13.5, Adapter-Harness/Settings-Testdouble;
  repository_preferences.py ad7534b, test_repository_preferences.py
  6cdeccd, repository_links.py e2ede86, test_repository_links.py 10065d0.
  Qt-/Windows-Runtime, Gesamtregression und Live-Abnahme NOT_VERIFIED.
- Offen: mehrere gespeicherte Ziele je Repository, Projektassistent,
  weitere PPA-Verwaltung und UI-Modernisierung; LPD.6 IN_PROGRESS.

### LPD.6 – Projektassistent (0.1.19)

- Gemeinsame native Maske: explizite GitHub-Identität, bestehendes
  Launchpad-Projekt, Importname, Rezeptname, Beschreibung, PPA/Serien,
  editierbarer einfacher Rezeptvorschlag. Auswahl aus GitHub-Liste
  vorbelegen. Statusprüfung ohne Mutation, getrennte Befunde je Ressource.
- Drei separate Erstellungsaktionen über vorhandene Adapter/Worker.
  Öffentliches GitHub-Repo mit README ausdrücklich beschriftet; keine
  automatische Sichtbarkeitsänderung. Öffentliche Quellidentität und
  Import-Rückreferenz prüfen. Bestehende Namen nicht überschreiben;
  ungewisse Ergebnisse nicht automatisch wiederholen. Keine Daily-Builds
  oder Build-Anforderung durch den Assistenten. Keine neue PPA und kein
  neues Launchpad-Projekt in diesem Slice.
- UNIT/CONTRACT=PASS: 7 isolierte Tests mit Adapter-Doubles, Python 3.13;
  Git-Blobs project_assistant.py a1a0435, test_project_assistant.py
  b264c21. Neue Dialogdatei Syntax geprüft; Qt, Windows, vollständige
  Regression und Live-Abnahme NOT_VERIFIED. Keine produktive Testmutation.
- Offen: Qt-Abnahme, vollständige mehrquellige Rezeptprovenienz, weitere
  PPA-Verwaltung und UI-Modernisierung; LPD.6 IN_PROGRESS.

### LPD.6 – UI-Modernisierung: Hilfe und kontextsensitive Ansichten (0.1.20)

- Zentrale deutsche Mouseover-Hilfen für Navigation, Hauptaktionen,
  Filter und Projektassistent; AccessibleDescription an Widgets,
  kontextabhängige Texte für dynamische Aktionen. Kurze Angaben zu
  Wirkung, Auswahl, Seitengrenzen und Remote-Mutationen.
- Ansichtsaktionen getrennt von Bearbeitung/Konto/Verwaltung in zwei
  Zeilen; Seiteneinleitung aus Navigationsmetadaten. PPA-Tabelle nur
  in PPA-bezogenen Hauptansichten sichtbar, Auswahl wird nicht gelöscht.
- UNIT=PASS: 3 isolierte Tests ohne Qt, exakte Git-Blobs ui_help.py
  bf13989 und test_ui_help.py 8a85eba. 2 Offscreen-Qt-Tests ergänzt;
  Ausführung, Gesamtregression, Windows/DPI NOT_VERIFIED (PySide6 fehlt).
  Keine API-Änderung, keine produktive Mutation.
- Offen: umfangreichere View-Modularisierung, Dashboard, weitere
  PPA-Verwaltung und Windows-Integration. LPD.6 bleibt IN_PROGRESS.

### LPD.6 – Designauswahl und Build-Dashboard (0.1.21)

- Native Qt-Navigationsicons und lokale Designpräferenz System/Hell/Dunkel
  über QStyleHints.setColorScheme (Qt >= 6.8; tatsächliche Unterstützung
  plattformabhängig), keine neuen Abhängigkeiten.
- Fünf Karten aus derselben bestehenden PPA-getBuildCounters-Abfrage,
  typisierte DashboardMetrics im DetailPage-DTO, unbekannte/ungültige
  Zähler nicht mit null verwechseln, PPA und Zeitstempel sichtbar.
  Refresh-Fehler kennzeichnet alten Stand; Kontextwechsel löscht ihn.
  Keine zusätzlichen API-Aufrufe oder abgeleiteten Gesamtwerte.
- UNIT=PASS: 4 isolierte Tests Python 3.13.5; dashboard_metrics.py
  f962b62, test_dashboard_metrics.py 75f2c02 exakt lokal geprüft.
  ui_appearance.py 30f8321 Syntax geprüft; Adapter- und Offscreen-Tests
  ergänzt/erweitert, vollständige Qt-/Windows-/Live-Abnahme offen.
  Keine produktive Mutation. LPD.6 bleibt IN_PROGRESS.

### LPD.6 – Flexible Fensteraufteilung und Statusindikatoren (0.1.22)

- Zwei native Qt-Splitter, Fenstergeometrie und positive Größenpaare
  in QSettings; ausgeblendete PPA-Fläche überschreibt nicht die letzte
  sichtbare Aufteilung. Keine Änderungen an Konten oder Cache-Daten.
- Statusmarkierungen ausschließlich für bekannte Zustände in expliziten
  Statusspalten: Build, Publikation, Kopierauftrag, GitHub-Run/-Job.
  Originaltext, ergänzende AccessibleDescription und Mouseover bleiben;
  unbekannte Zustände ohne Klassifikation. Keine neue Remote-Abfrage.
- UNIT=PASS: 5 isolierte Tests Python 3.13, exakte Git-Blobs ui_state.py
  2b4096f und test_ui_state.py e3a0f8d. Zwei zusätzliche Offscreen-Tests
  implementiert, Qt-Ausführung mangels PySide6 NOT_VERIFIED. Windows,
  DPI, Gesamtregression und Live-Abnahme weiterhin offen.
- Offen: weitere View-Modularisierung, PPA-Verwaltung und Windows-
  Integration. LPD.6 bleibt IN_PROGRESS; keine produktive Mutation.

### LPD.6 – Tabellendarstellung und Auswahl (0.1.23)

- ResultTable kapselt Rendering, Statusitems, lokale Spaltenbreiten und
  Seitenfilter für Quellen, Detailansichten und Kopieraufträge. Breiten
  je Modus/Spaltenschema, keine Inhaltsdaten in der Präferenz; Reset auf
  automatische Breiten. Keine Sortierung, die DTO-Reihenfolge verändern
  könnte. Auswahl über eindeutige IDs/Links oder CopyRequest statt Index;
  bei fehlender/mehrdeutiger ID oder anderem Run-Versuch keine Auswahl.
  PPA-Aktualisierung erhält die exakte ausgewählte PPA, sofern vorhanden.
- UNIT=PASS: 6 isolierte Tests Python 3.13.5, exakt geprüfte Git-Blobs
  table_state.py 625fa5b und test_table_state.py 3898454. Drei weitere
  Offscreen-Tests implementiert. Qt-/Windows-/DPI-Abnahme und volle
  Regression NOT_VERIFIED (PySide6/launchpadlib fehlen lokal, kein
  direkter Checkout-Netzwerkzugriff). Keine neue API-Operation/Mutation.
- Offen: weitere UI-Modularisierung, erweiterte PPA-Verwaltung und
  Windows-Integration; LPD.6 IN_PROGRESS.

### LPD.5 – Öffentliche PPA-Erstellung und Einstellungen (0.1.24)

- Eigene öffentliche Ubuntu-PPA anlegen via person.createPPA; vorhandene
  Namen nicht überschreiben. PPA-Einstellungen lesend ohne Anmeldung,
  Anzeigename, Beschreibung, publish, build_debug_symbols und
  publish_debug_symbols nach Anmeldung editierbar. Native Dialoge mit
  Mouseover-Hilfe; keine Änderung von Name, Eigentümer, Sichtbarkeit.
- Auswahl über getPPAByName mit Distribution, Eigentümer und Name;
  vor PATCH geprüfter Ausgangszustand, einmaliger Schreibaufruf und
  frische Bestätigung. Kein automatisch ausgelöster Build/Upload.
- Prozessoren und erste 50 Abhängigkeiten mit Pocket, Komponente und
  Pin-Priorität lesend, Lookahead und unbekannte Zustände kennzeichnen.
  setProcessors/addArchiveDependency dokumentiert, Schreib-UI dafür offen.
- UNIT/CONTRACT=PASS: 6 isolierte Tests Python 3.13.5 mit Adapter-Harness;
  erster Lauf Mock-Name-Kollision (4 Fehler), korrigiert 6/6 PASS.
  Exakte Git-Blobs ppa_admin.py 6c0df92 und test_ppa_admin.py 7b959c6.
  Qt-/Windows-/Live-Abnahme und Gesamtregression NOT_VERIFIED.
  Keine produktive Testmutation. LPD.5 bleibt IN_PROGRESS.
- Offen: Architektur-/Abhängigkeitsänderungen, PPA-übergreifende
  Buildübersicht, Mehrfachoperationen, gesonderte Lösch-Evaluation.

### LPD.5 – Architekturen und Build-Abhängigkeiten (0.1.25)

- Eigene PPA-Dialoge für aktive und verfügbare Prozessoren (inklusive
  Hinweis auf eingeschränkte/nicht virtualisierte Optionen) und für
  Abhängigkeiten: öffentliche Ubuntu-PPA hinzufügen (Release/main),
  Pin-Priorität ändern und ausgewählte Abhängigkeit entfernen. Erste 50
  Abhängigkeiten, weitere gekennzeichnet. Keine Änderung von Paketen.
- setProcessors, getArchiveDependency, addArchiveDependency,
  removeArchiveDependency, pin_priority via lp_save. Vorzustand und
  Ziel-/Quellidentität prüfen, einmaliger Schreibaufruf und frisches
  Readback. Keine implizite Wiederholung. Serverberechtigung bleibt
  maßgeblich; Pinning betrifft ausschließlich die Build-Umgebung.
- UNIT/CONTRACT=PASS: 6 neue + 6 Regressionstests im isolierten
  Adapter-Harness (Python 3.13.5), Git-Blobs ppa_build_config.py 141bcdb,
  test_ppa_build_config.py 127150f, unveränderte ppa_admin.py und Tests
  abgeglichen. Mock-Aufrufe sind kein Live-Nachweis der Serialisierung
  von Prozessorreferenzen oder der Schreiboperationen. Qt-/Windows-/
  Live-Abnahme und volle Regression NOT_VERIFIED. Keine produktive
  Mutation; LPD.5 bleibt IN_PROGRESS.
- Offen: PPA-übergreifende Buildübersicht, Mehrfachoperationen,
  weitere PPA-Lösch-Evaluation, vollständige Abhängigkeitsnavigation.

### LPD.5 – PPA-übergreifendes Dashboard (0.1.26)

- Explizite Auswahl öffentlicher PPAs, serverseitiger Build-Statusfilter,
  je Seite bis fünf Archive und zehn Builds je Archiv plus Lookahead.
  Zähler je PPA und aggregierte Karten für die sichtbare Gruppe, nicht
  die gesamte Auswahl. Fehlende Zähler ergeben unbekannte Summen.
- Teilfehler pro Archiv/Zähler/Build-Liste sichtbar; übrige Daten nutzbar.
  Vorhandene Build-/Log-Referenzen, Worker, Statusindikatoren und
  Pagination wiederverwendet. Manuelle Aktualisierung, kein zusätzlicher
  automatischer Polling-Zyklus oder Vollscan der Historie.
- UNIT/CONTRACT=PASS: sechs isolierte Tests Python 3.13.5, mit
  Adapter-Harness und exakten Git-Blobs multi_dashboard.py a9bf85f,
  test_multi_dashboard.py f39884b. Qt, Windows, Live und volle Regression
  NOT_VERIFIED. Keine produktive Mutation. LPD.5 bleibt IN_PROGRESS.
- Offen: Mehrfachoperationen, weitere PPA-Lösch-Evaluation, vollständige
  Abhängigkeitsnavigation und Windows-Abnahme.

### LPD.5 – Paket-Mehrfachauswahl (0.1.27)

- Separater nativer Auswahldialog für die aktuell geladene Quellpaketseite
  (bis 50 Einträge), Ziel-PPA, Serie und optionale Binärkopie. Bestehende
  Einzelauswahl und Einzelaktionen bleiben unverändert.
- CopyRequest je Paket; identische Requests deduplizieren. Bestehende
  offene Aufträge nur prüfen. Gemeinsame Dispatch-Entscheidung für Einzel-
  und Sammelauftrag, vorhandener Worker und persistente Einzelverfolgung.
  Ein Fehler unterbricht unabhängige Einträge nicht; kein atomarer Batch,
  kein move/delete, keine automatische Wiederholung unklarer Aufträge.
- Einzelstatus und Cache-Speicherfehler im Ergebnisdialog; erfolgreiche
  Aufträge bleiben separat in der bestehenden Kopierübersicht erhalten.
- UNIT=PASS: sechs fokussierte Tests Python 3.13.5 mit Adapter-Doubles
  (copy_workflow.py 792c719, test_copy_workflow.py a6c4ae3). Vollständige
  Regression, Qt-/Windows-/Live-Abnahme NOT_VERIFIED. Keine produktive
  Mutation; LPD.5 IN_PROGRESS bis zur funktionalen Abnahme.
- Offen: PPA-Lösch-Evaluation, vollständige Abhängigkeitsnavigation,
  gegebenenfalls zusätzliche Mehrfachoperationen; LPD.7 parallel möglich.

## LPD.7 – Windows-Integration und Distribution

- Native Benachrichtigungen bei Abschluss/Fehler, optionaler System-Tray,
  konfigurierbares Monitoring; kein ungefragter Autostart.
- Installer-Technik anhand echter Windows-Kompatibilität auswählen
  (z.B. PyInstaller plus geeigneter Installer, zunächst Vorschlag).
- Reproduzierbarer Windows-Build, Versionsidentität und nachvollziehbare
  Release-Artefakte. Keine zusätzlichen Schutz-/Installationsgates.
- Benutzerbezogene Installation, Upgrade, Deinstallation; Einstellungen
  und Cache erhalten bzw. nur auf ausdrücklichen Wunsch entfernen.
- Update-Konzept für das private Repository ohne eingebettete Tokens.
  Keine Veröffentlichung ohne Maintainer-Entscheidung.

Abnahme: Installation und Upgrade auf unterstütztem Windows tatsächlich
getestet, inklusive OAuth, Cache, UI und Deinstallation.

### LPD.7 – Infobereich und Build-Benachrichtigungen (0.1.28)

- Native QSystemTrayIcon-Integration; zwei lokale Opt-in-Optionen
  (Schließen in Infobereich, Build-Meldungen), standardmäßig aus.
  Fenster öffnen und explizit beenden, Fallback ohne verfügbaren Tray.
  Bestehender Schreibschutz und Worker-Lifecycle bleiben erhalten.
- BuildNoticeTracker vergleicht bestätigte Build-Referenzen und Zustände
  derselben Ansicht/Seite; nur beobachtete Übergänge aktiv → Erfolg/Fehler,
  eine zusammengefasste Meldung pro Ergebnis. Kein Alarm aus Historie,
  kein zusätzlicher Polling-Zyklus, kein Autostart, keine dauerhafte Historie.
- UNIT=PASS: 6 isolierte Tests Python 3.13.5, exakte Git-Blobs
  build_notices.py e54a51b und test_build_notices.py 9728d2a.
  Offscreen-Test für Tray-Fallback ergänzt; Qt fehlt lokal. Windows-
  Runtime, Benachrichtigungszustellung und Gesamtregression NOT_VERIFIED.
  Keine produktive Mutation. LPD.7 bleibt IN_PROGRESS.
- Offen: reproduzierbarer Windows-Build, Installer, privates Update-Konzept
  und reale Windows-Abnahme. Kein veröffentlichter Installer.

### LPD.7 – Windows-Buildweg (0.1.29)

- PyInstaller 6.22.3, separates Build-venv, Windows-x64-One-Directory-
  Bundle, normaler App-Einstieg, Qt-Hooks und explizite Laufzeitdaten/
  Windows-Keyring-Import. Frisches Ausgabeverzeichnis pro Build; keine
  Löschung vorhandener Builds. Manifest mit App-Version, Git-HEAD,
  Dirty-Flag, Paketversionen und SHA-256-Dateiinventar.
- Optionales Inno Setup (ISCC-Pfad explizit): per-user, keine UAC-
  Anforderung, Startmenüeintrag, kein Autostart oder automatischer App-
  Start; keine Löschanweisung für Cache/Einstellungen/Credentials.
  Upgrade/Deinstallation und tatsächliche Dateibündelung ungetestet.
- UNIT=PASS: 5 fokussierte Helfertests Python 3.13.5, exakte Git-Blobs
  scripts/build_windows.py c805846, tests/test_windows_build.py b9fc9ad.
  WINDOWS-BUILD/INSTALLER/WINDOWS-RUNTIME/REGRESSION NOT_VERIFIED.
  Keine Artefaktveröffentlichung; Drittanbieter-Lizenzhinweise und
  vollständiger Dependency-Lock vor Distribution offen.
- Privates Update zunächst Git pull --ff-only und lokaler Neubau;
  kein eingebetteter Token, kein automatisches Update. LPD.7 bleibt
  IN_PROGRESS bis Windows-Build, Installation, Upgrade, Deinstallation
  und funktionsbezogener Abnahme. Keine bitidentische Reproduktion belegt.

### LPD.7 – Privater Windows-Testinstaller per GitHub Actions

- Windows Server 2025 x64, Python 3.14.5, bestehende gepinnte
  Build-Abhängigkeiten, vorhandenes Inno Setup des Runners. Push auf
  main bei relevanten Eingaben sowie workflow_dispatch; keine
  Branch-Protection oder verpflichtenden CI-Gates.
- Setup-EXE einzeln (upload-artifact v7, archive=false) und Manifest
  separat, 14 Tage Aufbewahrung, privates Repository unverändert.
  Regression und installierter Start getrennt vom Artefakt ausgewiesen.
  Keine produktive Launchpad-/GitHub-Mutation durch App-Tests.
- CI/WINDOWS-BUILD/INSTALLER/WINDOWS-RUNTIME zunächst NOT_VERIFIED;
  den tatsächlichen Run und Artefaktstatus nachprüfen. Windows-Laptop-
  Abnahme, OAuth, Upgrade/Deinstallation und Distribution offen.

### LPD.7 – Erste Installer-Abnahme (0.1.29)

- CI-Run [47620092102](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47620092102),
  Head 471383b23d046fc28de54c12df9940a92336e8b2: Windows-x64-Build,
  Setup-Kompilierung, 205 Regressionstests und installierter Fensterstart
  laut Run/Job-Log erfolgreich. Setup-Artefakt 15974879243, Manifest
  15975690459. Keine öffentliche Veröffentlichung.
- Maintainer am 2026-12-06: Installation auf Laptop ohne Python/Git/
  Entwicklungsumgebung erfolgreich; unsigniertes Setup zunächst von
  Smart App Control blockiert, danach installiert; Smart App Control
  wieder aktiviert, installierte Anwendung läuft weiterhin.
  WINDOWS-BUILD=PASS, INSTALLER=PASS und WINDOWS-RUNTIME=PASS für
  diesen Installations-/Startpfad. Kein Beleg für weitere Schreibaktionen,
  Upgrade/Deinstallation oder andere Windows-Konfigurationen.
- Vertrauenswürdige Codesignierung für die Distribution evaluieren;
  weder Deaktivierung von Sicherheitsfunktionen noch öffentliche
  Freigabe als regulären Installationsweg voraussetzen.

### LPD.7 – Eigenständiges App-Icon (0.1.30)

- Eigene geometrische Paket-/Aufwärtspfeil-Grafik in Blau/Türkis,
  kein Original-Launchpad-Logo oder fremder Icon-Asset. SVG als
  gemeinsame Quelle für Qt-Fenster, Taskleiste, Tray, EXE und Setup.
  ICO mit sieben Größen (16–256 px) aus dem SVG beim Windows-Build.
  Vier fokussierte Tests PASS; unabhängige Dekodierung aller sieben
  ICO-Größen und Transparenz mit Pillow (CairoSVG statt Qt). Qt-Rendering,
  neuer Installer und sichtbares Windows-Icon separat abnehmen.
- Vor öffentlicher Freigabe auch Produktname, Markenhinweise und
  mögliche Verwechslungsgefahr prüfen; keine offizielle Zugehörigkeit
  zu Canonical/Launchpad behaupten.

## LPD.8 – Internationalisierung, Linux, Release 1.0 und Gesamt-Abnahme

Vom Maintainer ausdrücklich beauftragte Erweiterung der Roadmap
(2026-12-06), zusätzlich zur bisherigen Gesamt-Abnahme:

### LPD.8.0 – Aktuelle Bedienungsfehler (Vorrang vor neuen Funktionen)

- [x] 0.1.31: Kontoaufträge unabhängig von Ansichtswechseln vormerken;
  bestätigte OAuth-Ergebnisse für dasselbe aktive Konto direkt anzeigen,
  ohne manuellen Refresh. Expliziter Abbruch und Kontowechsel bleiben
  wirksam. Ursache: vorher konnte Navigation laufende/queued Login-
  Aufträge abbrechen oder deren Ergebnis über die View-Generation
  verwerfen. Maintainer meldete am 2026-12-06 Anmeldung erst nach
  Aktualisieren sichtbar. Diese Fehlerklasse ist im Code belegt;
  exakte Ursache dieses einzelnen Live-Falls noch nicht nachgewiesen.
- [x] Windows-CI 0.1.31: Run 47624239786, Head fbdc2731e37fa014339d3a5a3077276f10d085a0,
  Regression, Setup und installierter Fensterstart erfolgreich.
- [ ] Erneuten realen Browser-OAuth auf dem Laptop abnehmen. Kein neuer
  API-Aufruf oder Token-Speicher; öffentliche Ansichten bleiben erhalten.


- 0.1.52: Nach Abschluss des PPA-Kontostarts lädt die bestehende Auswahl
  automatisch ihre Paketliste, ohne doppelte Cache-/Live-Abfrage oder
  Überschreiben einer vorgemerkten Ansicht. Qt-Regressionen ergänzt;
  CI und Windows-Live-Abnahme offen.

### LPD.8.0a – Verständliche Konten und Bedienoberfläche

- 0.1.35: Maintainer meldet „GitHub verbinden“ trotz Verbindung bei
  Updateprüfung und unübersichtliche Oberfläche. Codebefund:
  Update-Suche nutzte den veränderlichen Repository-Eigentümerfilter.
  Separater gespeicherter bestätigter GitHub-Kontoname, eindeutige
  Migration bekannter Altzuordnungen, globaler Zugangsstatus und
  Statusprüfung im vorhandenen Worker; keine Tokens in QSettings.
  Öffentlicher Eigentümerfilter getrennt; zentrale Verbindung,
  Abmeldung und erneute Prüfung, konkretere Update-Fehler.
  Fünf neue Vertragstests und ein Qt-Test; CI/Live noch offen.
  Exakte Ursache des gemeldeten Live-Falls bleibt zu bestätigen.
- 0.1.36: abgebrochene zentrale Zugangsprüfung nach Navigation erneut
  vormerken, neuere explizite Auswahl hat Vorrang. Manuelle Update-Suche
  wartet bei noch laufender Probe; erneuter initialer Check nach
  Zugangsprüfung, danach tägliches Intervall in laufender Sitzung.
  Ein weiterer Qt-Test ergänzt, CI/Live offen.
- 0.1.37: Maintainer meldet Fenster verschwindet nach rechts und blinkt
  beim Anklicken. Gespeicherte Geometrie erst nach Initialansicht
  wiederherstellen, sichtbaren Bildschirm berücksichtigen, breite
  Toolbar-Inhalte intern scrollen statt native Fensterbreite erzwingen.
  Gezielte Fenster-Wiederherstellung ohne Löschen von Konten/Tokens/Cache,
  drei Qt-Regressionen für Geometrie, Reset und Navigationsklicks.
  CI und exakter Live-Auslöser noch offen; keine behauptete Reproduktion.
- 0.1.37: Maintainer bestätigt Fenster wieder bedienbar, meldet jedoch
  weiterhin chaotische Oberfläche. 0.1.38: tatsächliche Konsolidierung
  des Arbeitsbereichs: einklappbare Konten/Einstellungen, kompakte
  Statuszeile, PPA-Verwaltungsmenü, höchstens zwei Hauptaktionen je
  Kontext und Menü Weitere Aktionen; keine zweite Aktionsleiste.
  Git-Importe nicht auf GitHub-Seiten. UI-Regression ergänzt; reale
  Windows-Sichtprüfung/Feedback noch offen.
- 0.1.38: Windows-CI erfolgreich, Maintainer-Screenshot zeigt jedoch
  weiterhin unübersichtlichen aufgeklappten Kontenbereich, fehlende
  grüne Anmeldehaken und fehlerhafte Lade-/Tabellenanzeige im Dashboard.
  0.1.39: separate Einstellungen mit zwei Tabs, fester globaler Header
  und Statusleiste, explizit gezeichnete Anmelde-Statussymbole (nur
  bestätigt grün), kompakter Dashboard-PPA-Bereich, leere Dashboard-
  Tabelle bei fehlenden Ergebnissen ausblenden und Fehlertitel setzen.
  Zwei neue Qt-Tests, bestehende Tests angepasst; echte visuelle
  Windows-Abnahme und Diagnose der Dashboard-API-Abfrage noch offen.
- 0.1.39: Maintainer-Screenshot bestätigt grüne Haken, zeigt aber
  überhöhten Header und Update-HTTP-403 trotz GitHub-Identitätsnachweis.
  0.1.40: feste vertikale Header-/Status-SizePolicy, Stretch nur für
  Arbeitsbereich, unabhängiger Update-Zugangsindikator und direkte
  Links zu Token-Verwaltung und Builds. Zwei Qt-Regressionen ergänzt.
  Keine Token- oder Repository-Rechte geändert; genaue 403-Ursache
  lokal nicht verifiziert. Windows-Sichtprüfung/CI offen.
- 0.1.40: Maintainer bestätigt per Screenshot kompakte Kopfzeile,
  beide grünen Kontostatus und grünen Update-Zugang; 0.1.40 läuft.
  Nach Ergänzung von Actions-Rechten im vorhandenen Token erkannte
  0.1.39 das Update. In-App-Download/Setup-Pfad nicht explizit bestätigt.
  Öffentliche Launchpad-PPA-Abfrage meldet weiterhin PermissionError,
  letzter SQLite-Snapshot sichtbar. 0.1.41: expliziter app-lokaler
  anonymer launchpadlib-Cache, sichere numerische Fehlerdiagnose,
  zwei Vertragstests. Genaue Fehlerursache und Windows-Live offen.
- 0.1.41: Windows-CI Run 47633725256 erfolgreich (Regression,
  Setup, installierter Start, Ready-Manifest); Live-Fehlerdiagnose offen.
- 0.1.42: PPA-Liste auf tatsächlichen Inhalt (maximal fünf sichtbare
  Zeilen) begrenzt, direkte PPA-Auswahl per Klick; keine zusätzlichen
  Abfragen durch programmgesteuerte Auswahl. Paketansicht zeigt
  Auswahlhinweis, Laden, Fehler oder bestätigte leere Ergebnisse statt
  leerer Tabelle, vorhandene Ergebnisse bei Refresh-Fehler behalten.
  Zwei Qt-Tests ergänzt, Windows-Sichtprüfung/Live offen.
- 0.1.42: Windows-CI Run 47634133069 erfolgreich (Regression, Setup,
  installierter Start, Ready-Manifest). Visuelle Windows-/Live-Abnahme offen.
- 0.1.43: gemeinsame Ergebnistabelle mit kompakten, schriftabhängigen
  Zeilen, alternierenden Farben ohne Raster, linksbündigen Spaltenköpfen,
  Pixel-Scrollen und vollständigen, sicher dargestellten Zell-Tooltips.
  Mehrzeilige Projektübersichten bleiben erhalten; Zeilenhöhe wird beim
  Ansichtswechsel zurückgesetzt. Zwei Qt-Regressionen ergänzt; Ausführung
  und visuelle Windows-Abnahme noch offen.
- 0.1.44: getrennte Hauptnavigation für Launchpad Git und GitHub,
  anbieterspezifische Repository-Auswahl, verknüpfte Rezeptansichten
  behalten den Ursprung. GitHub startet bei bestätigtem Zugang mit
  dessen Repository-Liste, sonst öffentlich. Bestehende Aktionen,
  Worker, Zugänge und Filter bleiben erhalten. Qt-Regression ergänzt,
  Hilfetext- und Navigationstests angepasst; CI/Live offen.
- 0.1.45: acht originale monochrome Navigationsglyphen über vorhandenes
  QtSvg, normaler/selektierter Palettenfarbton, Größen 20–60 Pixel,
  Neuzeichnung bei Paletten-, Schrift- oder Stilwechsel. GitHub-Default
  nur bei tatsächlich bestätigtem Zugang. Qt-Regression ergänzt;
  CI und visuelle Windows-/DPI-Abnahme offen.
- [ ] Weitere UI-Konsolidierung vor Internationalisierung: Konten,
  Einstellungen und Updates als klare zentrale Bereiche; GitHub
  und Launchpad-Projekte fachlich klar trennen; Haupt-/Nebenaktionen
  kontextbezogen gruppieren, kürzere Texte, weniger Toolbars,
  verständliche Status-/Fehlermeldungen, Auswahl und DPI prüfen.
  Keine Entfernung von Funktionen; auf bestehenden Modulen aufbauen.

### LPD.8.0b – „Projekt neu“: geführter, kontextbezogener Projektassistent

Vom Maintainer am 2026-12-06 beauftragt: in den fachlich passenden
Hauptbereichen eine gut sichtbare Neu-Aktion; für die übergreifende
Projektanlage die Bezeichnung „Projekt neu“ (EN: New project).

- [ ] Kontextbezogene Einstiege: GitHub → Projekt neu oder einzelnes
  Repository; Launchpad Git → neuer Import bzw. Projekt neu ab Import;
  Rezepte → neues Rezept bzw. Projekt neu ab vorhandener Quelle;
  PPAs/Pakete → neue PPA. Dashboard kann auf Projekt neu verweisen.
  Keine künstliche Neu-Aktion in reinen Status-/Historienansichten.
  Bestehende Einzelaktionen bleiben direkt erreichbar.
- [ ] GitHub-Einstieg als echter Schritt-für-Schritt-Assistent:
  1. GitHub-Konto, Repository-Name, Beschreibung, Sichtbarkeit,
     vorhandenes Repository verwenden oder neues anlegen.
  2. Launchpad-Projekt auswählen; Neuanlage nur nach Evaluation einer
     offiziell unterstützten API, sonst verständlicher externer Einstieg.
  3. Git-Import konfigurieren bzw. vorhandenen Import übernehmen;
     tatsächlichen Importstatus und Quellbranch prüfen.
  4. Launchpad-Rezept mit editierbarer Vorlage, Quell-/Packaging-Refs,
     Versionsmuster, Ziel-PPA, Ubuntu-Serien und Daily-Option einrichten.
  5. Zusammenfassung der bestätigten Ressourcen mit Links; optional
     explizit einen ersten Build anfordern und Status anzeigen.
- [ ] Navigation Zurück/Weiter, sinnvolle Vorbelegung aus dem aktuellen
  Kontext, sichtbarer Fortschritt, vorhandene Ressourcen überspringen,
  fehlende Voraussetzungen konkret erläutern. Nach Fehler/Abbruch
  vorhandene Remote-Ressourcen erneut prüfen und ab dem passenden
  Schritt fortsetzen; keine automatische Löschung oder Wiederholung
  unbestätigter Schreibvorgänge.
- [ ] „Weiter“ führt die klar beschriftete, konkret gewählte Aktion aus;
  keine redundanten Bestätigungsdialoge. Daily-Builds und erster Build
  nur bei bewusster Auswahl. Private GitHub-Repositories nicht ungefragt
  veröffentlichen; Importfähigkeit anhand offizieller API prüfen,
  bei fehlender Unterstützung den unabhängigen GitHub-Teil nutzbar lassen.
- [ ] Vorhandenen Projektassistenten (LPD.6/0.1.19), Adapter, Worker,
  OAuth, GitHub-Zugang und Übersetzungskatalog weiterverwenden.
  Ein fachlicher Owner, keine parallele Schreibimplementierung.
- [ ] Abnahme: vollständiger geführter GitHub→Launchpad-Rezept-Ablauf
  sowie Einstieg mit bestehendem Repository/Import; Tests für
  Teilerfolg, Abbruch, Wiederaufnahme und API-Fehler, reale Mutationen
  ausschließlich auf ausdrücklich autorisierten Testressourcen.

Priorisierungsvorschlag: nach den aktuellen Bedienungsfehlern im
0.2.x-UI-Zyklus, vor der abschließenden Internationalisierung; keine
zusätzlichen Release-Gates. Status: IN_PROGRESS.

0.1.53: Kontextbezogene Neu-Aktionen und fünfstufiger Assistent mit
vorhandenem Worker, expliziter Ressourcenanlage, Remote-Statusprüfung,
lokalem kontobezogenem Entwurf und optionalem ersten Build implementiert.
Vorhandene passende Ressourcen werden übersprungen; private GitHub-Quellen
werden nicht automatisch öffentlich. Projektanlage: dokumentiertes
projects.new_project. Qt- und Adapter-Tests ergänzt; CI, Live-Mutationen,
visuelle Windows-Abnahme und vollständiger Kontext-Readback offen.

### LPD.8a – Deutsch und Englisch

- 0.1.50: Nutzer-Traceback ModuleNotFoundError launchpad_desktop.i18n.
  Windows-CI 47635516700/47635771528 und Linux-CI 47636026220 zeigen
  SyntaxError i18n.py:26; Regression FAIL (34 Fehler). Grüne Gesamtanzeige
  durch bestehendes continue-on-error ist kein Testnachweis. Syntaxfehler
  korrigiert; vorhandener Windows-Starttest prüft exakten Fenstertitel
  mit Version, kein neues Pflicht-Gate. Neuprüfung und Live-Start offen.

- 0.1.49: PPA-Verwaltungsdialoge, Mehrfachkopie und Projektassistent
  sowie zentrale statische und kontextabhängige Hilfetexte übersetzt.
  Platzhalter für Konto, Name, Anzahl und Ziel getrennt von Remote-Werten.
  Katalogabdeckung und Qt-Test erweitert; weitere Hauptfenster-Dialoge,
  dynamische Status-/Fehlertexte und Live-Abnahme bleiben offen.

- 0.1.46: gespeicherte Sprache System/Deutsch/Englisch (Vorschau),
  Qt-TS-Katalog und QM-Compiler im bestehenden Windows-Build. Erste
  Hauptnavigation, Einstellungen, Aktionsbeschriftungen und Tabellenköpfe
  übersetzt; dynamische Status-/Fehlertexte und Detaildialoge noch offen.
  Keine Übersetzung fachlicher IDs, API-Werte oder Daten. Katalogtest
  und Qt-Ladeprobe ergänzt; CI/Windows-Sichtprüfung offen.

- [ ] UI-Texte, Dialoge, Menüs, Tooltips, Benachrichtigungen und
  Anwenderdokumentation internationalisieren; Qt-Übersetzungskataloge
  und umschaltbare, gespeicherte Sprache. Systemlocale als sinnvoller
  Standard, bestehendes Deutsch erhalten. Remote-Statuswerte,
  Paketnamen und API-Verträge unverändert lassen.
- [ ] Englische und deutsche Texte in allen Kernworkflows, auch bei
  Fehlern, prüfen; Layout, Skalierung und Übersetzungslücken testen.

### LPD.8b – Native Linux-Version

- 0.1.48: Ubuntu-24.04-amd64-Testpaket als .deb über den vorhandenen
  PyInstaller-Einstieg, Qt-Katalog, App-Icon, Desktop-Datei und eigenen
  Paketbuild. Linux-CI erstellt isolierten Build, prüft Manifest,
  installiert nur im Runner, prüft sichtbares X11-Fenster unter Xvfb und
  optionalen Wegwerf-Credential-Store in eigener D-Bus-Sitzung. Keine
  Maintainer-PC-Installation, keine neue Branch-Protection, keine
  Veröffentlichung. Tests/CI ergänzt; Ergebnisse und Live-OAuth offen.

- 0.1.47: Plattformwahl für denselben Launchpad-/GitHub-Credential-Store;
  Windows unverändert WinVault, Linux explizit keyring.backends.SecretService
  mit Verfügbarkeitsprüfung. Kein generischer oder Klartext-Fallback.
  Öffentliche Reads bleiben unabhängig; fehlender Store wird konkret
  diagnostiziert. Bestehender Smoke-Test nutzt beide Plattformen und einen
  Wegwerfeintrag. Quellen: https://keyring.readthedocs.io/en/stable/ und
  https://doc.qt.io/qtforpython-6/overviews/qtdoc-linux-requirements.html.
  Auswahl-/Fehlertests ergänzt; Linux-Laufzeit, OAuth und Paketierung offen.

- [ ] Bestehende Python/PySide6-Anwendung plattformübergreifend
  betreiben, ohne zweite Produktimplementierung. Ubuntu LTS zuerst,
  Linux Credential Store (z.B. Secret Service) und OAuth separat
  evaluieren; kein Klartext-Fallback. Cache, Einstellungen, Pfade,
  Qt-Tray, Benachrichtigungen und Desktop-Integration prüfen.
- [ ] Geeignete Distribution (z.B. .deb und/oder AppImage) evaluieren,
  native Desktop-Datei/Icons, Build und Test auf frischem Linux-System.
  Windows-Verhalten und bestehende Nutzerprofile erhalten.

### LPD.8c – Reale Funktionsabnahme

- [ ] Jede implementierte Launchpad-/GitHub-Schreiboperation einzeln
  praktisch abnehmen: PPA, Abhängigkeit, Architekturen, Paketkopie/
  Mehrfachkopie und Entfernung, Rezepte, Git-Importe, Build-Anforderung,
  Retry/Cancel, GitHub-Repository und Beschreibung, Actions-Befehle
  sowie Projektassistent. Autorisierte konkrete Testressourcen,
  Remote-Readback und Fehlerfälle; keine ungefragten produktiven
  Mutationen. Lesende Funktionen, Offline, Anmeldungen, Windows/Linux
  separat nachweisen; bereits belegte Fälle wiederverwenden.

### LPD.8d – Update-Funktion und Distribution

- 0.1.51: ausdrückliche versionsbezogene Aktion „Jetzt aktualisieren“
  ersetzt Download-/Installationsdialoge. Bestehender Worker und
  Wartezustand für laufende Aufträge; Downloadprüfung bleibt erhalten.
  Windows-Shell mit /SILENT /NORESTART /LPDUPDATE=1, Inno-Start nur
  nach erfolgreichem explizitem Silent-Update. Keine Suppression von
  Windows-Sicherheitsmeldungen, kein Zwangsupdate. Qt-Test ergänzt;
  reale Upgrade-/Neustartabnahme noch offen.

- 0.1.33: CI-Run 47625556714 erfolgreich (Regression, Setup, installierter
  Fensterstart, Ready-Manifest). Live-Update noch offen.
- 0.1.34: sichtbare installierte Versionsnummer im Hauptfenster und im
  Updates-Menü; Versionsabschnitt aus CHANGELOG.md im Build-Manifest,
  auf Wunsch separat SHA-256-geprüft abrufbar. Inno Setup bietet nach
  erfolgreicher interaktiver Installation die vorausgewählte Startoption
  (postinstall/skipifsilent). Keine zusätzlichen Zugangsdaten, kein
  Autostart, keine ungefragte Installation. Vier zusätzliche Tests;
  CI, Live-Notes, Upgrade und tatsächlicher Neustart noch offen.

- 0.1.32: CI-Run 47624812099 erfolgreich (Regression, Setup, installierter
  Start und Ready-Manifest). Privater Live-Check noch offen.
- 0.1.33: expliziter Download im bestehenden Worker; erneute Run-/Artefakt-
  Identitätsprüfung, SHA-256 des Ready-Manifests, exakte Version/HEAD/
  Plattform/Dateiname, SHA-256 der EXE und MZ-Header. Begrenztes Streaming,
  keine freie ZIP-Extraktion, HTTPS-Redirect ohne Bearer-Weitergabe,
  Windows-Zone.Identifier; kein Umgehen von Smart App Control. Separater
  Installationsklick, normaler Windows-Shell-Start, normaler App-Exit,
  manueller Neustart. Browser-Alternative bleibt. Vier neue Vertragstests,
  CI und privater Live-Download/Upgrade noch offen. Signierung, automatischer
  Neustart und Release Notes bleiben offen.

- 0.1.32 (Teil LPD.8d.1): numerischer Versionsvergleich und begrenzte
  Artefaktsuche über bestehende GitHub-REST-/Credential-Integration,
  Actions: Read erforderlich. Nur neuer, nicht abgelaufener Setup-EXE
  mit Ready-Manifest desselben main-Runs, bestätigtem Workflow und
  erfolgreichem Abschluss. Ready-Artefakt nach tatsächlichem Test- und
  Starttest-Erfolg, ohne manuelle Downloads zu sperren. Menü Updates,
  tägliche abschaltbare Prüfung bei freiem Worker, manueller Check,
  dezenter Hinweis und Browser-Download. Fünf neue Vertragstests;
  CI und reale private Versionsprüfung noch offen. Automatischer
  Download, Release Notes, Tray-Hinweise und Installer-Neustart folgen.

- [ ] LPD.8d.1 (vorgezogen): beim Start asynchron und höchstens einmal
  pro Tag nach neuer verfügbarer Version suchen, manuell über
  „Nach Updates suchen“ jederzeit; optional abschaltbar. Nur tatsächlich
  fertig gebaute, plattformpassende Installer melden, nicht bloß Commits.
  Installierte/verfügbare Version und Release Notes anzeigen; dezenter
  Hinweis bzw. optionale Tray-Benachrichtigung einmal pro Version.
  „Jetzt aktualisieren“, „Später“ und manueller Download als Alternative.
  Offline-/403-/Rate-Limit-Fehler dürfen App und Login nicht behindern.
- [ ] LPD.8d.2: privater Update-Kanal über offiziell unterstützten
  authentifizierten GitHub-Zugriff (bestehende Zugangsdaten nur bei
  passender Berechtigung; keine eingebetteten Tokens, keine Änderung der
  Sichtbarkeit). Bis ein dauerhaftes Release-Verfahren gewählt ist,
  Ablaufdatum temporärer CI-Artefakte berücksichtigen. Version und
  Herkunft prüfen; kein Update auf einen älteren oder fehlgeschlagenen
  Build. Update nur auf ausdrücklichen Klick, sicherer Download,
  Prüfsummen/Signatur, vorhandene Schreibaufträge zuerst abschließen,
  regulären App-Exit und Installer-/Neustartpfad nutzen. Kein Zwangsupdate.
  Windows-Upgrade, Cache/Einstellungen/Credentials, Fehlerbehandlung,
  Linux-Paketmanager-Integration separat abnehmen.
- [ ] Drittanbieter-Lizenzen, Marken-/Namensprüfung, signierte
  Windows-Distribution und Linux-Pakete vor öffentlicher Bereitstellung
  klären. Keine Veröffentlichung oder Änderung der Repository-Sichtbarkeit
  ohne Maintainer-Entscheidung.

### LPD.8e – Präsentation und Community

- [ ] Professionelle echte Screenshots (Deutsch/Englisch, Hell/Dunkel,
  Projektkette, Builds, PPAs), kurze Video-Demo der wichtigsten
  Workflows. Private Konten, Logs und Token aus Aufnahmen heraushalten.
- [ ] Englische und deutsche Projektvorstellung, Startanleitung,
  Funktionsübersicht, bekannte Grenzen und Feedback-/Issue-Weg.
  Nach Abnahme und Freigabe Vorstellung in Ubuntu-/Launchpad-Community
  und optional Kontakt zum Launchpad-Team. Keine automatische Publikation.

### Bestehende Release-1.0-Abnahme


- Durchgängige reale Workflows vom Start über PPA/Recipe/Build bis
  Log und Publishing-Status, einschließlich Fehler und Offline-Nutzung.
- Performance messen: Kaltstart, Warmstart, PPA-Ansicht, Build-Liste,
  große Logs, Refresh während Navigation; realistische Daten, keine
  künstlichen Performance-Gates.
- Readme, Benutzeranleitung, Architektur, bekannte API-Einschränkungen,
  Datenschutz-/Tokenablage und reproduzierbare Build-Anleitung.
- Evidenzmatrix und gezielte Regressionen für jede Kernfunktion.
- Lizenz und mögliche öffentliche Freigabe mit Maintainer abstimmen;
  bis dahin privates Repository beibehalten.

Abnahme: keine bekannten Fehler, die den vereinbarten Kernworkflow
verhindern; offene Einschränkungen ausdrücklich dokumentieren.
Release und öffentliche Veröffentlichung sind getrennte Entscheidungen.

## Architekturleitplanken (Detailvertrag folgt in LPD.0)

```text
Qt Views / Models
        |
Application Services
        |---------------------- SQLite Cache
        |
Launchpad Adapter ---- OAuth / Windows Credential Store
        |
Official Launchpad API
```

Alle Remote-Operationen außerhalb des GUI-Threads. UI rendert nur bestätigte
bzw. gekennzeichnete Cache-Daten. Eine fachliche Aktion, ein Owner.
GitHub-Integration optional und separat. Keine eigenen Hintergrundserver,
keine Webview als primäre GUI, keine Pflicht-Cloud oder Telemetrie.

## Bewusst nicht im initialen Umfang

Vollständiger Ersatz aller Launchpad-Funktionen (Bugtracker,
Übersetzungen, Blueprint-Verwaltung), lokaler Debian-Paketbuild,
automatisches Publizieren aus GitHub, automatisches Löschen von Paketen,
eigener Launchpad-Server oder VDR-Integration. Erweiterung nur auf Auftrag.

## Nachweisführung

Phasenstatus bei sinnvollem Meilenstein aktualisieren. Commit-SHA,
Testumfang und echte Live-/Windows-Evidenz getrennt erfassen.
Keine künstlichen Folgecommits zum Erzeugen eines grünen CI-Status.


0.1.54 (LPD.8.0b): Bestätigte Rezeptkonfiguration in der Zusammenfassung und Erhalt expliziter Zielauswahl. Separater, nicht blockierender Windows-Upgrade-Smoke-Test mit bereits vorhandenem älterem Artefakt; Anwenderabnahme des Ein-Klick-Pfads weiterhin separat.

0.1.56 (LPD.8.0b): GitHub → Projektverwaltung löst zwei Standardpfade im aktiven Launchpad-Konto auf und übernimmt nur einen eindeutig durch Import-URL und Rückreferenz bestätigten Treffer. Kein Vollscan; manuelle Zuordnung bei abweichenden Namen, Mehrdeutigkeit oder Fehlern. Adapter-Regressionen ergänzt; Live-Abnahme offen.

0.1.57 (LPD.8.0b): Weiter führt nach lesender Prüfung die konkret beschriftete fehlende Aktion aus. Bestätigte private GitHub-Repositories können ohne öffentliche Importanlage abgeschlossen werden; Einstieg aus Projektverwaltung übernimmt vorhandene Referenzen und prüft sie lesend. Qt-Regressionen ergänzt; CI/Live offen.

Windows-Upgrade-CI: Mehrere Läufe blieben nach erfolgreichem installiertem Start im zusätzlichen Upgrade-Schritt; laufende Joblogs nicht abrufbar, genaue Ursache offen. Testinstallation sauber neu aufsetzen, Baseline-Setup und Schritt zeitlich begrenzen, Diagnose und QSettings-Marker ergänzen. Keine Änderung der Update-Freigabebedingungen oder Produktivinstallation.

### LPD.8.0c–f – Projektorientierter Arbeitsbereich und Repository-Verwaltung

Maintainer-Auftrag: Dashboard-Kacheln mit frei konfigurierbaren Projekten (z. B. VDR-Suite, yaVDR), kontenübergreifenden Ressourcenzuordnungen und Repository-Löschung mit mehrfacher expliziter Bestätigung. 0.1.58: lokale kontobezogene Profile, Logos, direkte Branch-/Actions-, Launchpad-Projekt- und öffentliche PPA-Dashboard-Einstiege; kein automatischer Kontowechsel oder Vollscan. Noch offen: vollständige projektweite Ansichtsfilter, kollaborative GitHub-Liste, Sortierung und Live-Abnahme. Löschung separat evaluieren; keine produktive Testlöschung.

0.1.59 (LPD.8.0f): Repository-Löschung über dokumentierte GitHub DELETE/204 bzw. Launchpad devel git_repository DELETE, canBeDeleted und lp_delete. Vorschau, Namenseingabe, Checkbox, endgültige Bestätigung; Remote-Identität vor Ausführung erneut prüfen. Keine echten Ressourcen gelöscht; Vertragstests/CI, Live-Abnahme offen. Archivierung separat offen.

0.1.57 Windows Run 47641547018, Head 5a1934eb6a231f4e220e73766b2d5c52865f55c8: 284 Tests OK, Install/Start PASS, Upgrade FAIL trotz grünem Gesamtstatus. Verifizierter Download 0.1.53 PASS, Test-Uninstall PASS, Timeout unmittelbar nach Beginn des älteren Setup. Hypothese: interaktiver Windows-Sicherheitsdialog bei Mark of the Web; nicht bewiesen. 0.1.60: CI-only Unblock-File nach erfolgreicher Hashprüfung, keine Änderung des Produktionspfads. Launchpad-Löschung zusätzlich ID- und Readback-Vertragstests. Live-Mutation nicht ausgeführt.

0.1.61 (LPD.8.0c–e): Projektprofil owner/* öffnet öffentliche Eigentümerliste, angemeldeter Scope berücksichtigt owner/collaborator/organization_member ohne Vollscan. Actions und Beschreibungsänderungen nutzen verbundenen Benutzer; GitHub bleibt Berechtigungsautorität. Vertragstests und UI-Regression ergänzt. Live-Teamabnahme offen.

0.1.62: Direkte Projektketten aus Projektprofilen und Build-Details/Logs für ausdrücklich ausgewählte Fremd-PPAs. UI-Regressionen für alle Löschbestätigungen und Abbruch, keine produktive Mutation. Projektweite Filter und Sortierung weiter offen.

0.1.62 CI: 300 Tests, 1 Fehler auf beiden Plattformen (PySide6 QDialog.exec-Mock bindet self trotz autospec nicht). Installer und Start PASS; Windows-Upgrade 0.1.61 → 0.1.62 mit Neustart und QSettings-Marker PASS; Update-Ready wegen Regression nicht veröffentlicht. 0.1.63 ersetzt ausschließlich fehlerhafte Testbindung durch echte Python-Methodenbindung.

0.1.64 (LPD.8.0c/d): dauerhaft gespeicherte aktive Projektkachel, Sortierung und global erreichbarer Kontextwechsler, Rückkehr zur Ressourcenübersicht ohne Kontowechsel. Kein automatischer globaler Filter oder impliziter Schreibzielwechsel. Regressionen ergänzt.

0.1.65 (LPD.8.0f): GitHub-Archivierung und Reaktivierung über dokumentiertes PATCH archived=true/false, getrennt von Löschung. Verbundener Actor, vorherigen Zustand prüfen, Antwort-ID und Zustand bestätigen. Vertrags- und Dialogtests; keine produktive Mutation. Launchpad-Archivierung nicht behauptet.

0.1.66 (LPD.8.0c/e): global erreichbares Projektressourcen-Menü, eindeutige Projektziele für Dashboard, Launchpad Git und GitHub über bestehende Navigation. Mehrere Ziele werden nicht automatisch entschieden; Paket-/Rezeptlisten werden nicht als vollständig projektgefiltert behauptet. Tests ergänzt.

## LPD.AND – Launchpad Mobile (Android)

Maintainer-Auftrag 2026-12-06: eigenständige native QML-App im selben
Repository/main, gemeinsamer Python-Core, direkter GitHub-/Launchpad-Zugriff
ohne Server. Desktop Windows/Ubuntu und bestehende CI bleiben erhalten.

| Phase | Ziel | Status |
| --- | --- | --- |
| LPD.AND.0 | Technische Evaluation, Android-Probe, Abhängigkeiten | DONE (lesender technischer Nachweis) |
| LPD.AND.1 | Gemeinsamer Core und Plattformgrenzen | IN_PROGRESS |
| LPD.AND.2 | ARM64-Test-APK, Emulator-Start, lesende Live-API | DONE (CI, Hardware offen) |
| LPD.AND.3 | Projektkacheln, responsive QML, Bottom-Navigation | IN_PROGRESS |
| LPD.AND.4 | GitHub, Launchpad OAuth, Keystore, Login-Persistenz | IN_PROGRESS |
| LPD.AND.5 | PPA/Pakete/Rezepte/Builds/Git/Actions/Assistent/Repository-Verwaltung | IMPLEMENTED (Geräteabnahme offen) |
| LPD.AND.6 | Benachrichtigungen, Hintergrundarbeit, Updates | IN_PROGRESS |
| LPD.AND.7 | Signierung, F-Droid/Play-Evaluation, Dokumentation | IN_PROGRESS |

[Technische Evaluation und getrennte Evidenz](ANDROID_EVALUATION.md).
DE/EN, hell/dunkel, Suche/Filter, Touch-Listen, Logs, Pull-to-refresh,
Smartphone/Tablet, Android-Zurück-Navigation. Repository-Löschung mit
bestehenden mehrfachen Bestätigungen; keine produktiven Testmutationen.
Keine neue Freigabesperre. Der diagnostische APK-Build ist keine
Produktabnahme; Android-Python 3.11 separat vom Desktop evaluieren.

2026-12-06: Run 47658354577, Head f22f4072642709894d1fcc1eb94318b3b0578b21: alle vier Jobs PASS,
nativer x86_64-Emulatorstart, gemeinsamer Core, SQLite und echte öffentliche
GitHub-/Launchpad-Reads (8 Repositories, 2 PPAs); ARM64-APK gebaut,
Hardwaretest nicht erfolgt. Zehn Host-Regressionen PASS. Authentifizierung,
Keystore, produktive mobile UI und Release bleiben eigene offene Phasen.

Erster mobiler Produkt-Composition-Root unter android/mobile: lokaler
kontobezogener Workspace, Projektkacheln, explizite Ressourcenübersicht,
Anlage und Wiederherstellung lokaler Projekte, responsive Spalten und
DE/EN-Umschaltung. Host-CI und mobile APK-Abnahme noch offen; keine Remote-
Anmeldung, Schreiboperation, Projektbearbeitung oder vollständige Navigation.

Mobile Workspace Host-CI 47660202183 PASS (acec418). Nächster Slice:
explizite öffentliche Ressourcenansichten für GitHub-Eigentümer, Branches,
Workflows, Launchpad-Projekt-Git und PPA-Pakete/Builds über unveränderte
Adapter. Eine paginierte Anfrage gleichzeitig, Abbruch/Verwerfen bei
Kontextwechsel, Filter nur auf geladener Seite; keine Anmeldung oder Mutation.
Host-CI und mobile Produkt-APK dieses Slice offen.

Host-CI 47660537288 (e71b2a8): gemeinsame Profile, mobile Tests und
QML-Start PASS. Erster Produkt-Debug-APK-Workflow für beide ABIs mit
separater Paketidentität LaunchpadMobile, wiederverwendeter Toolchain und
verifiziertem TLS-Setup. Emulator prüft echten Produkt-Start; keine
automatischen Live-Reads, keine Testkonten oder Remote-Mutationen.
Produkt-APK/Android-UI-Abnahme noch offen.

Mobile Actions-Kette: Repository → Workflows → Runs (inkl. Attempt) → Jobs
mit Step-Status → begrenzte Logvorschau. PPA-Buildlog aus vorhandener
DTO-Referenz, öffentliche Zugriffe ohne Token; Zurück-Navigation mit
expliziter vorheriger Seite. Keine Mutation, keine private Log-Freigabe.
Vier weitere Vertragstests; Android- und Live-Detailabnahme offen.

LPD.AND.4 erster Anmeldeslice: explizite Plattform-Store-Anbindung und
Systembrowser-Callback im gemeinsamen Auth-Core; Mobile-Kontenansicht,
GitHub-PAT mit Identitätsprüfung, eigene/freigegebene Repositories und
GitHub-Drilldown mit bestätigtem Akteur. Launchpad-OAuth nutzt denselben
Core und Qt-Systembrowser. Anmeldedaten nur im flüchtigen Sitzungsspeicher,
keine Login-Persistenz, keine produktiven Mutationen. Android Keystore bleibt
offen: der Python-3.11-p4a-Pin liegt vor dem Qt/PyJNIus-Linkerfix
https://github.com/kivy/python-for-android/pull/3308; JNI-Runtime separat
verifizieren, bestehende APK-Basis nicht durch einen unbewiesenen Pinwechsel
ersetzen. UNIT/CONTRACT und Android-Live-Anmeldung noch NOT_VERIFIED.

LPD.AND.3: Lokale Projektprofile bearbeiten, Reihenfolge ändern und nach
expliziter Bestätigung lokal entfernen. Identität, vorhandenes Logo und
Auswahl beim Editieren erhalten; keine Remote-Löschung. Konto-/Profilgrenzen
und Persistenz mit zusätzlichen Vertragstests abgedeckt, CI noch offen.

LPD.AND.4: Android-CredentialStore-Kandidat mit nicht exportierbaren
AndroidKeyStore-AES-256-Schlüsseln, GCM/zufälliger IV, atomarer Ciphertext-
Datei pro Dienst/Konto im privaten App-Verzeichnis. Gespeicherte Identitäten
werden beim Start im Worker erneut verifiziert; Kontowechsel trennt die
sichtbaren Modelle, expliziter Logout entfernt Schlüssel und Ciphertext.
Keine Klartextablage; Host verwendet weiterhin nur den SessionStore.
Produkt-APK erhält PyJNIus über isolierten Backport am bisherigen 3.11-Pin
(Upstream #3308/#3403), Probe und Desktop bleiben unverändert. Host-Tests
prüfen Dateivertrag/Isolation, der vorhandene Emulator-Smoke prüft zusätzlich
das echte Öffnen des Keystore-Providers; AES-Roundtrip und Live-OAuth noch
NOT_VERIFIED. Kein neues Release- oder Freigabegate.

### Mobile parity inventory

See [ANDROID_PARITY.md](ANDROID_PARITY.md) for implemented paths and outstanding parity work. Account-level Launchpad navigation, PPA dashboard and details, source publication relationships, recipe and Git import details use the existing core read adapters. Android interaction acceptance remains pending.

Mobile commands: reviewed Launchpad build retry/cancel and GitHub workflow dispatch, run cancel and failed-job rerun use the existing core with explicit target confirmation, identity checks and no automatic resend. CI tests route only mocked requests; real mutations are not part of acceptance.

Mobile repository administration: GitHub creation, description, archive/restore and GitHub/Launchpad deletion preview and execution through existing core. Deletion retains consequence checkbox, exact full-name entry, second explicit confirmation, immutable ID check and readback. Only mocked regression tests, no live destructive test.

Mobile native administration forms reuse reviewed PPA, architecture, dependency, recipe and Git import DTOs. Public PPA creation/edit, architecture/dependency changes, recipe create/edit/daily target/build request and public Git import create/request are implemented; form routing is tested without production mutations. Device validation remains open.

Mobile package operations: selected published source identity, target PPA and Ubuntu series, explicit binary inclusion, public comparison and authenticated copy/removal. Existing SQLite copy history and submit_copy retain uncertain intent and check instead of resending. Batch selection and detailed binary status UI remain outstanding. Mocked tests only.

Mobile project assistant: native plan fields, public/credential-aware shared inspection, and separately confirmed repository, project, import, recipe and build steps. Uses the existing project_assistant adapter and editable generated recipe template. No automatic multi-write execution; full device workflow remains unverified.

Mobile UX: persistent German/English and system/light/dark settings, project logo selection with bounded app-local PNG copy and pull-to-refresh gesture. Host CI 47665854007 passed; device validation pending. Opt-in selected-PPA build observation uses the shared transition tracker and a lifecycle-aware foreground timer; suspended-app scheduling, OS notifications and signed updates remain outstanding.

LPD.AND.3 UI/UX redesign: maintainer hardware feedback 2026-12-06 confirmed native ARM64 start, public PPA retrieval and subsequently successful Launchpad sign-in. Global workspace editor moved to Accounts; native overview with local project counts and explicitly scoped observed build transitions, compact project/resource/PPA cards and action grids, real structured Launchpad build counters, consistent light/dark tokens and icon navigation. Existing command identity/confirmation routes preserved. New UI host/emulator/device checks pending; GitHub authentication and real credential restoration still unverified.

LPD.AND.7: private test signing path added after device installation rejection. Existing debug build remains available without credentials; configured maintainer key re-signs both ABIs in a separate CI step, no release. Maintainer-provided key and real in-place update still pending.

2026-12-06: Maintainer requested zero new hosted CI runs pending explicit authorization due to the Actions minute budget. All four existing workflows now dispatch manually; mobile workflow offers host-only, ARM64 (default), or full (both ABIs + emulator). Tests and signing steps retained. Development commits carry [skip ci] during the pause. No automatic dispatch, no reruns, no release. Runtime validation is deferred until the maintainer authorizes a run.

2026-12-07: maintainer reopened the repository and lifted the CI pause. Mobile push validation on main restored for code/toolchain changes; manual host-only/ARM64/full scopes retained. Desktop/package and diagnostic workflows remain manual to avoid unrelated builds. Mobile PPA build and binary publication filters use the same bounded server adapters as desktop; exact name, API state, preserved filter across paging/back/refresh, explicit reset to first page. Direct PPA binary-build navigation added. CI/device acceptance pending.

2026-12-07: mobile batch copy reuses desktop batch_requests/copy_batch and local copy-intent cache. Reviewed published source identities come only from the loaded page; explicit multi-select and target series/PPA, separate per-item results, no automatic resend of uncertain intents. Copy comparison and history expose exact expected/missing/observed binary tuples. Mocked regression cases added; no productive copy submitted. Device acceptance pending.

2026-12-07: mobile multi-PPA dashboard uses the existing desktop multi_dashboard adapter, explicit same-account PPA selection from loaded page, bounded grouped pagination and server build-state filter. The group scope and partial failures remain visible; no account-wide totals are inferred. Exact build/log references preserved. Device acceptance pending.

2026-12-07: mobile log preview supports exact text search with wrap-around, explicit clipboard copy and public Launchpad log URL copy. Full log export through Android document provider still pending. Explicit retry of stored GitHub identity/Keystore and bounded stage diagnostics added without changing credential format or API. No new authorization requirements. CI/device validation pending.

2026-12-07: mobile full log export candidate uses the shared Launchpad/GitHub streaming exporters in a worker. Native SaveFile dialog selects a destination; Android content URI is written after a complete private temporary download, cleaned on completion/failure. Provider replacement is not guaranteed atomic; write errors are explicit. Focused tests added; host CI and Android document-provider interaction NOT_VERIFIED.

2026-12-07: LPD.AND.6 native notification candidate uses existing foreground transition tracker and an optional Android notification channel. Explicit opt-in; Android 13+ permission requested by a user action, denial leaves in-app monitoring intact. Aggregate counts only, no account/package names in notifications. No background service or additional polling. Host regression added; APK/runtime permission and delivery NOT_VERIFIED. Background scheduling remains open.

2026-12-07: run 47760751674 host and both ABIs PASS, emulator Keystore persistence FAIL with concrete JNI ArrayStoreException during fixture-encrypt. Scalar varargs correction for Java KeyGenParameterSpec.Builder and focused contract regression; unchanged credential format and smoke assertions. New native CI evidence pending.

2026-12-07: mobile project assistant recipe editor exposes the existing shared template generator for source branch/ref, version pattern and optional packaging repository/ref. Explicit replacement only; resulting recipe text remains editable and is the only recipe text submitted. No new remote action or validation policy. Contract regression added; device interaction and CI pending.

2026-12-07: mobile presentation localizes common core field labels and exact build/publication/workflow status labels in both languages, including server filter captions. Raw provider values, names, descriptions, DTOs and filter requests stay unchanged. Free-form shared summaries and command diagnostics are not yet fully translated. Host regression added; full localization and device acceptance remain open.

2026-12-07: run 47784426662 host and both APKs PASS; emulator encrypt still FAIL (TypeError rather than previous ART abort). Move typed KeyStore/Cipher operations into isolated Android Java helper; Python keeps file/identity ownership, uses scalar strings at JNI boundary, no plaintext disk writes, no migration. Existing native smoke retained. Do not start a hosted run per development commit per maintainer request.

2026-12-07: LPD.AND.6 Android in-app update candidate uses existing GitHub credential/artifact transport and identity checks. Mobile CI run number provides monotonic package versionCode (100000 + run number; existing APK filename and package identity retained). Verify selected successful main workflow/ABI, exact signed-test archive member, archive digest and Android package/version/signer before explicit OS installer handoff. No silent install, no release, no CI gates changed. Daily automatic foreground check configurable. Native update and settings preservation NOT_VERIFIED.

2026-12-07: checked pinned p4a common Gradle template, which overrides manifest versionCode. Set args.numeric_version before both templates render; existing aapt output now reports actual versionCode match/mismatch. Maintainer requests grouped development commits without a hosted CI run for each commit. This batch is published with [skip ci]; no workflow changes or manual dispatch. Verification deferred until the accumulated parity work is ready.

2026-12-07: LPD.AND.6 Android background monitoring candidate uses optional periodic JobScheduler (minimum 15 minutes, network required, OS-controlled deferral, no boot persistence or wake lock) and an isolated headless Python process. Foreground and job use the same public reader/BuildNoticeTracker and bounded app-private journal with generation/foreground lease, atomic writes and file locking. No duplicate provider client, credentials, background mutations or extra service when disabled. Host journal contract tests added. Native process startup, delivery and lifecycle NOT_VERIFIED. No CI dispatched during development batch.

2026-12-07: remote result cards moved from an eager Repeater to a reusable virtualized ListView with one common scrolling viewport. Headers, dialogs, server pagination, immutable row/revision actions, local page filter and log viewer retained. Synthetic 50-row filter/navigation regression added; Qt runtime and device performance NOT_VERIFIED. Background scheduler uses Android's required normal ACCESS_NETWORK_STATE permission for network constraints, isolated bootstrap failure exits the job process only. Grouped development batch published with [skip ci], no manual dispatch.

2026-12-07: mobile translation extended to application-generated titles, summaries, project evidence, assistant statuses and command diagnostics. Raw provider descriptions, names, recipe text and logs retain identity; dynamic row names are not treated as labels. Focused offline contract tests added. Exhaustive translation review and actual QML runtime NOT_VERIFIED; no CI started for this grouped development commit.

2026-12-07: final mobile localization pass adds localized form-choice labels, dialog confirmation labels, copy result states and actionable HTTP/account/operation diagnostics; raw option values, repository identifiers, logs and recipe text remain unchanged. Contract regressions extended. Maintainer explicitly requests a grouped Android build for installation. Normal push-triggered host + both APKs + emulator workflow is used once for this final batch; no public release. Full native and language acceptance remain NOT_VERIFIED until evidence is available.

2026-12-07: run 47791895768 host regression: 79/80 passed, all translation tests passed; QML navigation failed because RemoteViews.follow() synchronously clears the page, destroying the virtualized delegate before its search/scroll update (ReferenceError at Main.qml:1266). Move the complete navigation transaction into the persistent ApplicationWindow function; preserve row/revision validation and strengthen the actual filtered-row/back regression with an immediate search-reset assertion and explicit check for the observed QML error. Corrected grouped APK build and native acceptance pending; no test disabled.

2026-12-07: run 47793374402 host and both APKs PASS; native emulator FAIL at Keystore open (JavaException). Maintainer screenshots confirm b480453 on ARM64, German main tabs render and AndroidKeyStore is unavailable; theme glyph missing. Candidate fix: app-classloader resolution in pinned mobile Qt/PyJNIus bridge using the JNI_OnLoad context, scoped to app/bridge packages; separate bridge lookup/open diagnostics with allowlisted exception categories. No credential format or key policy change. Font-independent Canvas theme control with host regression. Native acceptance remains pending.

2026-12-07: run 47800841154 all four jobs PASS, including native Keystore write/restart/restore/delete. Signed ARM64 versionCode 100034 and previous maintainer certificate verified. Device report: update-check button ineffective in installed APK (revision not confirmed). Existing button was disabled without verified GitHub identity and controller silently returned in the same case. Keep explicit check clickable and report missing login/Keystore, unsupported identity or GitHub Actions access; retain credential requirements and verified artifact selection. Exercise actual QML click without login and with fixture identity/no newer version; no live provider mutations or token exposure. Grouped build provides a real newer update candidate.

2026-12-07: device screenshot shows b480453 build label after reported update, with failed sign-in. Exact installed package version and current Java error not yet confirmed. Run 47804002374 host/both APKs PASS; x86 emulator SIGSEGV in Qt main loop before Python readiness, unlike prior green run. Add native installed version vs extracted payload identity check, invalidate only existing p4a extraction marker on mismatch, do not mark failed extraction current, show actual build label and native package version, surface provider-specific errors in their own panels. Retain Keystore format and existing data directories. Native retest and actual update/login evidence pending.

2026-12-07: extend the existing Android emulator smoke with an in-place installation using a prior successful signed x86_64 artifact if available. Synthetic Keystore write before update, actual target package and extracted build identity after update, restoration/deletion, and repeat target-only write/restore remain required for this scenario. Missing baseline explicitly NOT_VERIFIED, normal native smoke retained. Diagnostic capture now includes actual native backtrace frames; old payload is not started by a scheduled background job. One grouped CI build for these corrections.


2026-12-07: Android stabilization (LPD.AND.6): actual build logs show
different Qt native load orders, including Core last on the failing x86_64
run 47804002374 and ARM64 run 47810456694. PySide6 6.11.3 unordered
module set and QtCore JavaVM initialization verified in upstream source.
Deterministic Core-first deployment patch and exhaustive current-module
permutation regression; no Qt binary or signing changes. Run 47810456694
emulator logs confirm two installs/four credential phases, so the existing
in-place upgrade scenario was not skipped. Add extracted QML digest and
both p4a marker checks, emulator payload-repair regression, and reuse
the verified Android TLS context for the separate artifact downloader.
Existing data and credential format retained. Host, new APK/runtime,
Android 17 real device, actual provider logins and in-app installation
acceptance remain NOT_VERIFIED. No new feature or separate CI gate.


2026-12-07: [Run 47855734855 (#37)](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47855734855), head 5ae49dc686ecc228d9d38cce60bacfb0946b3c88: all four jobs PASS. Six shared profile tests, 86 mobile tests and host QML start passed. Both ABI build logs contain Core,Gui,Network,OpenGL,Qml,Quick,QuickControls2 in the actual --qt-libs arguments, matching payload SHA and versionCode 100037, and the same maintainer signer. Native API-35 x86_64 emulator ran two successful APK installs (100036 -> 100037), all four synthetic credential phases and the target extracted Main.qml corruption/recovery scenario. No native SIGSEGV/SIGABRT observed in the retrieved log. ARM64 artifact 16076806070 is a signed private device-test candidate, not an accepted production release. Actual Android 17 startup, provider login/restore, QSettings/profile preservation on device and authenticated in-app download/installer remain NOT_VERIFIED. The host smoke emitted null-context QML errors after the successful start marker; the next grouped development change explicitly destroys the QML engine before its Python context objects and adds a real host entry-point regression. This follow-up has not been runtime-tested; no new CI gate and no extra full APK build for this change alone.


2026-12-07 maintainer device screenshot: signed #37 starts on Xiaomi Android 17 and shows exact build 5ae49dc686ec / 100037. Launchpad reports gaierror; GitHub login, restart restoration, actual workspace/settings preservation and in-app update remain unverified. A DNS resolution error is not proof of a Keystore failure, and the failing network host/stage or cause is not established by this screenshot. Maintainer reports the account-entry and authorization separation is confusing. The combined Launchpad account panel places explicit sign-in directly beside account entry, with a separate local-only workspace action, current identity and inline error. Explicit login changes the workspace without triggering a competing automatic restore; local-only selection retains existing noninteractive restoration behavior. Shared OAuth reports fixed diagnostic stages to the mobile caller, and DNS errors receive localized feedback, without logging URLs, account names, credentials or changing resolver/TLS policies. Focused controller and QML regressions added; new build and live DNS diagnosis pending.


2026-12-07: device acceptance evidence for #38 (e5d5f4b742a85b86e6d1a285133d81628adf8a63, versionCode 100038). Mobile run [47876002888](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47876002888) all four jobs PASS, 6 shared and 90 mobile tests PASS, API-35 x86_64 in-place upgrade 100037 -> 100038, synthetic Keystore persistence and payload repair PASS. Direct APK workflow [47883770947](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47883770947) PASS, artifact 16088886313, verified original signed ARM64 SHA-256 33e87896822bf022075b6e83c9e759ba15a58a95f4f920b41aab03f05ec41e0b. Maintainer reports direct APK installation succeeded on second attempt; cause of first rejection unknown. Screenshot shows #38 native UI on Xiaomi, new combined Launchpad account panel, verified signed-in Launchpad identity and Keystore ready text. Real Android startup, direct manual installation and current Launchpad identity PASS by maintainer evidence; exact OAuth browser exchange versus restored credential, real credential survival across restart, GitHub login, full profile/settings preservation and authenticated in-app update remain NOT_VERIFIED. Earlier DNS error not present in this screenshot; root cause remains unknown. No production mutation or public release.


2026-12-07: subsequent maintainer screenshot on the same signed #38 (e5d5f4b742a8 / 100038) shows simultaneous verified Launchpad and GitHub identities for the maintainer account and the Android Keystore ready text. Real-device GitHub connection and concurrent provider identity display PASS by maintainer screenshot evidence. Process restart, restoration of both real credentials, actual access to private repository/Actions artifacts, profile/settings preservation and in-app update remain NOT_VERIFIED. No token captured or production mutation performed.


2026-12-07: maintainer reports closing and reopening signed Android build #38 and supplies screenshot showing both Launchpad and GitHub identities still signed in and Android Keystore ready. Reopen persistence PASS by maintainer observation; a separately instrumented process death or device reboot was not established. Next acceptance: actual authenticated in-app download/installation of a newer signed main build and preservation of both identities and workspace/settings. Existing manual mobile-workspace workflow (full scope) is sufficient to produce the newer candidate; no artificial source commit, new CI gate or public release needed.


### GitHub → Launchpad package refresh (2026-12-07)

IN_PROGRESS: Maintainer approved shared repository-level update workflow. First core slice: confirmed import/recipe association, actual simple recipe branch, public GitHub ref/compare, imported ref, recipe stale and pending states, explicit own PPA/series, existing authenticated import/build adapters. Bounded import observation; longer import requires explicit continuation. No false package-current claim; exact publication provenance, durable continuation and cross-platform UI still to complete. Unknown/pinned/multi-input recipes not auto-built. Offline contracts added; runtime not yet verified. No production mutation or new CI gate.


### Coordinated multi-platform builds (0.1.67, 2026-12-07)

Maintainer explicitly requests that all platform versions be updated together. At each coordinated product update, increment the shared desktop version in `src/launchpad_desktop/__init__.py`, add the matching CHANGELOG section, and build Windows x64, Linux amd64 and Android from the same main commit. Existing Windows/Linux workflows now also trigger on changes to that version file on main; Android already triggers on it, with its independent monotonically increasing versionCode. Manual workflows and Android path-triggered CI remain available. No extra required gate, no public release, no change to updater eligibility, signing, credentials or installation contracts. Documentation-only and unversioned intermediate changes do not trigger desktop builds. This supersedes earlier manual-only desktop build policy. 0.1.67 includes the initial package refresh slice, which remains IN_PROGRESS; Android #39 (47889846435 / 277c9f01a8120c121522ae54c971d01d550757c6) passed 101 host tests and all four jobs including the x86_64 in-place upgrade 100038 -> 100039 and synthetic credential/payload repair. New coordinated build and live platform/update acceptance NOT_VERIFIED.


2026-12-07: maintainer confirms actual in-app update from signed Android #38 (100038) to #39 (277c9f01a812 / 100039) on Xiaomi Android 17. Post-update screenshot shows running target identity, signed-in GitHub account, Android Keystore ready text, Launchpad sign-out control and enabled automatic update preference. Actual authenticated in-app download/installation and retained GitHub identity PASS by maintainer report and screenshot. Launchpad identity after upgrade is not directly visible in the cropped screenshot; full project/profile/settings preservation remains NOT_VERIFIED. Maintainer also reports Windows received an update; exact installed Windows version and installation path not independently confirmed. Coordinated 0.1.67 commit 16dab9d77d7b38c1e5f713940001cbc7a694a007: Windows #53 (47894109669) and Linux #34 (47894109816) CI PASS, Android #40 (47894109796) still in progress at verification. No extra build needed for this evidence entry; package refresh feature remains IN_PROGRESS.


2026-12-07 – Inline repository comparison (0.1.68): explicit comparison for a single repository in its list; no full-account scan. Desktop inline table column, Android inline card button, reviewed action target retained in memory only, reset on reload/account changes, green actionable, neutral import-current with explicit package provenance caveat, multiple targets selected separately, manual Launchpad repository path when mapping missing. One exact recipe-name fallback still verifies import URL/back-reference, never trusts name alone. Added shared and mobile contracts. Exact published package provenance and durable queued import continuation remain open; CI and runtime NOT_VERIFIED. Coordinated 0.1.68 version bump triggers existing desktop and mobile workflows; no new gates or provider mutations.

### Verifizierter Buildstand 0.1.68 (2026-12-07)

Quellstand `d0f89bd12e0953a30dbceb9b77dcfc3fe825faa6`. Windows [#54](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897317924) und Linux [#35](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897317947) PASS. Android [#41](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897318096) FAIL: Host und x86_64 PASS, ARM64 Gradle-Abhängigkeitsauflösung von Maven Central mit HTTP 429; Emulator übersprungen. Kein Nachweis einer Code-Regression aus diesem Fehler. Live-Abnahme der neuen Repository-Aktion weiterhin NOT_VERIFIED.

### Produktname und Dokumentation (0.1.69, 2026-12-07)

IMPLEMENTED: sichtbarer Name Launchpad App im Desktop-Fenster, Einstellungen, Tray, Windows-Setup/Startmenü, Linux-Desktopdatei, Android-QML und Android-Launcher-Ressource. Technische App-/Paket-/Installationsidentitäten, QSettings-Namensräume und Update-Verträge unverändert. Root-Dokumentation neu strukturiert; AGENTS.md unverändert. Fokussierte Installer-/DEB-/QML-Regressionsprüfungen ergänzt, tatsächliche CI und Upgrade-/Geräteabnahme NOT_VERIFIED. Keine Änderung der offenen Paketrefresh-Ziele.

0.1.70: Bestehende Windows-/Linux-Installations-Smokeprüfungen an den neuen Fenstertitel angepasst. Windows-Baseline vor 0.1.69 erwartet den alten Titel, spätere den neuen. QSettings-Nachweis unverändert; CI und Upgrade-Abnahme NOT_VERIFIED.

### Automatische Rezeptzuordnung (0.1.71, 2026-12-07)

IMPLEMENTED, CI/LIVE NOT_VERIFIED: Maintainer screenshot 0.1.68 zeigt fehlende bestätigte Zuordnung für vdr-plugin-mp3 und vdr-plugin-suiteosd. Wenn die bisherigen Standardpfade kein eigenes Basisrezept liefern, folgt die ausdrücklich angeforderte Vergleichsaktion der öffentlichen Kontorezept-Collection, eindeutigen base_git_repository_link-Referenzen und CodeImport-URLs/Rückreferenzen. Bis 200 Rezepte pro Prüfung, seitenweise, ein Basis-/Importabruf pro eindeutiger Basis im erfolgreichen Durchlauf, vollständiges Resultat 120 Sekunden kontobezogen im Speicher wiederverwenden. Keine automatische Vollsuche im Hintergrund. Mehrere Treffer als explizite Auswahl, Teilprüfung nicht als fehlende Zuordnung, bestätigte Repository-Zuordnung ohne konfiguriertes Ziel als unbekannter Paketstatus. Launchpad-Shortcuts aus git_identity/git_https_url in einfachen Rezepten berücksichtigen. Vor Aktualisierung weiterhin frische Ziel-/Importprüfung; kein neuer Schreibpfad, keine Provider-Mutation. Manuelle persistente Zuordnung bleibt verfügbar; automatische Treffer werden nicht dauerhaft gepinnt. Reale Daten beider betroffener Repositories und Paketpublikationsnachweis bleiben offen.

### Dauerhafte Importfortsetzung (LPD.6 / LPD.AND, 2026-12-07)

IMPLEMENTED, fokussierte UNIT/CONTRACT PASS: Auf ausdrücklichen Maintainer-Auftrag ohne Actions weiterentwickelt. Vor dem Import-POST wird im bestehenden lokalen SQLite-Cache ein unbestätigter Beleg gespeichert, danach das bekannte Ergebnis (accepted/running/rejected). Nach Neustart oder ungewissem POST erscheint beim erneuten Repositoryvergleich „Import erneut prüfen“ für dieselbe Kontoreferenz, Importquelle, Branch und GitHub-HEAD. Kein automatischer erneuter POST; explizite separate Importverwaltung bleibt möglich. Neue HEADs und andere Konten sind getrennt. Sobald der tatsächliche Launchpad-Ref übereinstimmt, wird der Beleg als beobachtet abgeschlossen und bei bestätigtem veraltetem Rezept die vorhandene explizite Build-Aktion angeboten. Cachefehler sind sichtbar, verhindern die vorhandene Remote-Prüfung nicht. Keine automatische Mutation beim Neustart, keine Tokens oder Rezepttexte im Beleg. Desktop und Mobile nutzen den gemeinsamen Ablauf. Testdatei und Produktmodule bytegenau anhand der Git-Blobs 5139a0d10392cea4245a50b9580bdf087d15fa7f, 6dbe78e8cd62976cba134d25cdacf0ae5a4769c8 und 21946cdb9bf80650e653d448b8b4645ea68c4f72 verifiziert; isolierter Python-Unittest-Lauf mit Test-Doubles für nicht bereitgestellte Provider-/Adapterabhängigkeiten und realem SQLite: 15/15 PASS. Vollständiger Checkout/Integrationssuite wegen DNS/fehlender Laufzeitabhängigkeiten nicht möglich; CI, Windows/Linux/Android-Runtime und LIVE-LAUNCHPAD NOT_VERIFIED. Keine Actions angefordert, alle Zwischencommits [skip ci], Versionsstand 0.1.71 bis zum nächsten koordinierten Build unverändert. Publikationsnachweis weiter offen: öffentliche devel-API dokumentiert Recipe-Build-Status und Ziel, aber keine Commit-ID oder direkte Quellpublikationsreferenz für source_package_recipe_build (https://api.launchpad.net/devel/#source_package_recipe_build). Nicht durch Rezeptname, Zeitstempel oder Import-HEAD ersetzen.

### LPD.6 / LPD.AND – GitHub-Quellstand gegen letzten Paketbau (Maintainer-Klarstellung, 2026-12-07)

Ziel: In der GitHub-Repository-Liste Vergleich auslösen; bei neueren Sourcen grüner Button „Aktualisieren“, andernfalls neutral/grau „Aktuell“. Klick verwendet den vorhandenen Launchpad-Import und stößt den Recipe-Build im konfigurierten PPA/Ubuntu-Ziel an, ohne das Rezept zu ändern. IMPLEMENTED, LIVE/CI NOT_VERIFIED: pro Ziel den letzten erfolgreichen Recipe-Build aus der dokumentiert absteigend sortierten completed_builds-Collection lesen (maximal 50, Lookahead); GitHub-HEAD/Committerdatum, importierten Ref, Recipe-Stale und Buildstart auswerten. Auch wenn der Import bereits identisch und is_stale=false ist, neuerer Commit als letzter erfolgreicher Buildstart => Build anbieten. Fehlende/mehrdeutige Daten separat anzeigen. „Aktuell“ ist hier ein ausdrücklich gekennzeichneter Zeit-/Recipe-Vergleich, kein exakter historischer SHA- oder Binärpublikationsnachweis. Rezepte mit zusätzlicher Packaging-Nest/Merge-Anweisung nutzen weiterhin ihr unverändertes vollständiges Rezept. Bei noch ausstehendem Import nach bestehender begrenzter Beobachtung erneute Prüfung nötig. Windows/Linux und Android verwenden den gemeinsamen Entscheidungskern. 17/17 isolierte lokal ausgeführte Fälle anhand übertragener Vergleichs-/Parserfunktionen PASS; neue vollständige Provider-Doubles-Regression im Repository ergänzt, nicht ausgeführt (Git-Checkout DNS nicht verfügbar). Keine Actions, Versionsstand 0.1.71 unverändert. Nächste Abnahme: reale Zuordnung und Vergleich vdr-plugin-mp3/vdr-plugin-suiteosd, grün/grau und tatsächlicher aktueller Recipe-Build; keine weiteren Nebenfunktionen priorisieren.


### 0.1.73 – Paketvergleich korrigieren (2026-12-07)

0.1.72 LIVE-ANDROID FAIL: Maintainer meldet knapp zwei Minuten für vdr-plugin-mp3 und einen falschen grauen Status „Aktuell“; Screenshot zeigt explizit Datum/Rezeptstatus. GitHub master über Branch-API bestätigt: abcb481af20d4c488c8663f84558c5fab0fe5919. Tatsächlicher PPA-Quellcommit noch nicht live verifiziert. Ursache der falschen Sicherheit: aktueller Import und zeitlich späterer Recipe-Build beweisen nicht den gebauten Commit. Korrektur: veröffentlichtes Quellpaket im exakten Ziel-PPA/Serie lesen, generiertes debian/git-build-recipe.manifest auf kanonische Basis-URL und vollständige Commit-ID prüfen; bei identischem HEAD zugehörige Binär-Builds auswerten. Recipe-Checkout aus Build-Log als getrennte Ersatzevidenz, kein grauer Status nur aus Datum/Rezeptstatus oder Log. Bei älterem belegtem Commit GitHub-Ancestry prüfen. Ziel-Rezeptsuche priorisiert passende Basisreferenzen und prüft tatsächliche Import-URL, Vollscan nur als Fallback; zeitlich begrenzter Cache. Android-Startseite bietet „Pakete aktualisieren“, Vergleich zeigt SHA und PPA-Version. Keine produktive Launchpad-Mutation. Neue Regressionen hinzugefügt; CI, Laufzeit und reales PPA-Ergebnis für 0.1.73 noch offen. Keine gemessene Beschleunigung behauptet.

0.1.72 Build-Evidenz: Windows #56 (47913094882) 328 Regressionstests PASS, native Fenstertitel-Smoke/Upgrade FAIL; Updater-Marker übersprungen. Titelfix eae946993e614e00d1cb9b0f9b5202241f6ea9e0 noch nicht runtime-verifiziert. Linux #36 (47913094927) 328 Tests und Startup PASS. Android #42 (47913094915) Host 107 Tests und Emulator PASS, direktes APK #5 (47915604235) PASS. Diese CI-Ergebnisse ersetzen die fehlgeschlagene reale Paketvergleichsabnahme nicht.

### LPD.8.0b – Vorhandenes GitHub-Repository als Paket einrichten

Maintainer-Beispiel vdr-plugin-suiteosd (0.1.73): keine bestätigte Rezeptzuordnung, vorhandenes öffentliches GitHub-Repository mit debian/-Packaging. Desktop zeigt bei unbestätigter Zuordnung bzw. bestätigtem Import ohne Rezeptziel den direkten Einstieg „Paket einrichten“; dies ist kein Nachweis, dass kein Paket existiert. Vorhandenes Repository aus exakt angeklickter Zeile übernehmen, automatisch lesend prüfen, GitHub-Erstellung in diesem Modus ausschließen. Bestehenden Launchpad-Projektnamen eingeben oder neue Projektanlage ausdrücklich bestätigen; Git-Import, Rezept mit Ziel/Serien und erster Build jeweils einzeln bestätigen. Vorhandene Ressourcen werden übersprungen; Entwurf pro Konto und Repository getrennt, Cache nach bestätigter Import-/Rezeptanlage invalidiert, Rückkehr zur Repository-Prüfung. Bestehende Adapter und manueller Zuordnungsweg bleiben erhalten. Vier fokussierte Regressionen ergänzt; lokale Qt-/Launchpadlib-Abhängigkeiten fehlen, Git-DNS nicht verfügbar. CI, Windows-/Linux-Runtime und LIVE-LAUNCHPAD NOT_VERIFIED. Keine produktive Launchpad-Änderung. KI-Unterstützung als optionale Planungsidee, nicht implementiert.

## LPD.8.DND – Dashboard Drag & Drop: GitHub → Launchpad (beauftragt 2026-12-09)

Status: IN_PROGRESS. Ziel: vorhandenes GitHub-Repository auswählen, auf Launchpad bzw. direkt auf eine konkrete PPA ziehen, Einstellungen wählen und einmal den konkreten Paketierungsplan bestätigen. Die App erstellt fehlende Imports und das Build-Rezept automatisch in Launchpad; kein obligatorischer Rezepteditor und keine manuelle Rezeptsyntax. Bestehende manuelle Einzelaktionen bleiben erhalten. Eigenständige Launchpad App, kein VDR-Suite-spezifischer Sonderpfad.

### LPD.8.DND.0 – Bestandsaufnahme und fachlicher Vertrag
- [ ] Aktuellen Stand von Dashboard/PackageHome, Projektprofilen, GitHub-Repository-Auswahl, project_assistant.py, project_assistant_dialog.py, recipe_admin.py und vorhandenen Worker-/Cache-/Readback-Verträgen prüfen. Offizielle GitHub-/Launchpad-API und git-build-recipe-Syntax für Import, Status, Rezept, Ziel-PPA, Serien, Daily und Buildanforderung verifizieren; unterstützte Projektanlage und asynchronen Importabschluss konkret nachweisen.
- [ ] Ziel: genau ein gemeinsamer produktiver Paketierungsablauf. Bestehenden Assistenten und Adapter erweitern, nicht parallel implementieren. Kein KI-Zwang, kein neuer Server, keine zusätzliche CI- oder Berechtigungssperre.

Zwischenstand 2026-12-09: devel-API und Rezeptformat dokumentiert; gemeinsame lesende Packaging- und Import-Ref-Prüfung in project_assistant ergänzt. Tests hinzugefügt, Ausführung NOT_VERIFIED. Gemeinsamer bestätigter Plan und kontogetrenntes Journal in bestehendem Cache ergänzt; tatsächliche Adapteraufrufe und ungewisse Ergebnisse werden pro Schritt behandelt. Desktop-Einstieg über Projekt-Dashboard (Drag-and-drop und Button), kompakter Plan-Dialog und Worker-Anbindung ergänzt; kontogetrennte Auftragsliste und Desktop-Scheduler mit persistiertem Backoff ergänzt; Android-/Tablet-Buttonpfad, gemeinsamer Plan und Auftragsfortsetzung ergänzt; Separate Packaging-Branches/Repositories mit expliziter Zuordnung und nest-part-Rezept sowie Prüfung beider importierten Refs ergänzt; Atomare, kontogetrennte Schreibreservierung auch über verschiedene bestätigte Pläne hinweg; Touch-Drag und Live-Abnahme offen. CI für 0.1.144 am unten dokumentierten Head PASS; zusätzliche Regressionen separat nachweisen. Keine produktive Launchpad-Mutation.

### LPD.8.DND.1 – Dashboard und Konfiguration (Windows/Linux)
- [ ] Zwei verständliche Bereiche für GitHub-Quellen und Launchpad-Ziele im bestehenden Dashboard; reale Repository-Auswahl aus verbundenem Konto/Projekt, keine Mockdaten. Repository mit exakter Owner-/Repo-Identität und gewähltem Branch ziehen; Drop auf allgemeine Launchpad-Fläche oder konkrete PPA. PPA-Drop übernimmt das tatsächlich gewählte Ziel. Gleichwertige Aktion „Zu Launchpad hinzufügen“ ohne Drag & Drop.
- [ ] Kompakter Dialog mit Quelle/Branch, Launchpad-Konto/Projekt, Ziel-PPA, auswählbaren Ubuntu-Serien (z. B. Noble/Resolute, tatsächliche Optionen vom Ziel), Daily-Builds, optional erstem Build pro ausgewählter Serie, Rezeptname und sinnvoller Versionsvorlage. Aus bestätigten Projektvorgaben/ähnlichen Paketen vorbefüllen, nie auf Verdacht übernehmen. Erweiterte Rezept-/Packaging-Optionen optional einblendbar.
- [ ] Drop und lesende Vorprüfung allein verändern nichts remote. Vor dem Start konkreten vollständigen Plan samt vorgesehenen Projekt-/Import-/Rezept-/Build-Aktionen anzeigen. Eine bewusste Bestätigung autorisiert genau diesen Plan; neue oder geänderte Ziele erfordern eine neue konkrete Entscheidung. Kein redundanter Dialog pro bereits bestätigtem Teilschritt.

### LPD.8.DND.2 – Automatische Rezeptgenerierung und Paketierungsanalyse
- [ ] Gewählte Git-Ref und relevante Debian-Dateien (debian/control, debian/changelog, debian/rules sowie erkannte Packaging-Struktur) gezielt lesend analysieren; Paketname, Branch, Versionsschema und erforderliche Komponenten ableiten. Vorhandenes öffentliches Repository mit debian/ im Quellbranch als erster durchgängiger Slice.
- [ ] Vorhandenen recipe_template-Generator erweitern/wiederverwenden, gültige Rezeptsyntax und tatsächliche Import-Refs überprüfen; Rezept automatisch generieren UND über bestehende autorisierte Launchpad-Operation anlegen, Ziel-PPA/Serien/Daily konfigurieren. Rezeptvorschau optional, kein obligatorischer Editor.
- [ ] Getrennter Packaging-Branch bzw. separates Packaging-Repository als weitere Slices nach verifizierter Zuordnung/Refs und unterstützter merge-/nest-Syntax. Bei fehlender oder mehrdeutiger Paketierung verständliche Diagnose und geführte Korrektur; keine erfundene Buildfähigkeit oder ungefragte GitHub-Änderung. Private Quellen nur bei offiziell unterstütztem, nachgewiesenem Zugriff; sonst konkrete Einschränkung anzeigen.

### LPD.8.DND.3 – Fortsetzbare automatische Ausführung
- [ ] Bestätigten Plan über den vorhandenen gemeinsamen Assistenten/Worker ausführen: vorhandenes Projekt/Import/Rezept anhand tatsächlicher Identitäten prüfen und wiederverwenden; fehlende Ressourcen im bestätigten Umfang anlegen. Konflikte mit vorhandenen abweichenden Ressourcen anzeigen, nicht still überschreiben.
- [ ] Asynchronen Importabschluss anhand realer Launchpad-Status-/Ref-Daten erkennen und anschließend Rezeptanlage automatisch fortsetzen. Keine künstliche Wartezeit und kein Blockieren der GUI. Unterstützte Events bevorzugen, sonst begrenztes Readback mit Backoff und manueller Aktualisierung im bestehenden Worker; keine Abfrageflut.
- [ ] Fortschritt und bestätigte Remote-Links pro Schritt anzeigen. Lokalen Auftragsbeleg kontogetrennt im vorhandenen Persistenzmechanismus halten; nach Neustart/Netzfehler tatsächlichen Zustand erneut prüfen und bestätigten unveränderten Plan sicher fortsetzen. Ungewisse Mutationen zuerst lesend klären; keine doppelten Importe/Rezepte/Buildaufträge, keine automatische Löschung. Konto-/Zielwechsel, Abbruch, fehlende Berechtigung und Teilfehler berücksichtigen.
- [ ] Optional erste Builds für tatsächlich gewählte und unterstützte Serien anfordern, bereits laufende durch Daily ausgelöste Builds berücksichtigen. Angenommene Aufträge, Buildstatus, Veröffentlichung und Fehler getrennt darstellen; gezielten Dashboard-Readback ohne Vollscan nutzen.

### LPD.8.DND.4 – Android-/Tablet-Parität
- [ ] Native Qt-Quick/QML-Auswahl mit Touch-Drag (wo sinnvoll) und gleichwertigem „Zu Launchpad hinzufügen“-Einstieg. Gleicher fachlicher Plan, gleiche Bestätigung, gleiche gemeinsamen Adapter und Status-/Fortsetzungsverträge; kein paralleler mobiler Schreibpfad.

### LPD.8.DND.5 – Regressionen und Abnahme
- [ ] UI-Regression: Auswahl → Drop/Button → korrekter Quelle-/Ziel-Dialog; PPA-Vorbelegung, Mehrfachserien, Daily/erster Build, Abbruch ohne Mutation, Kontowechsel und bestehende manuelle Navigation.
- [ ] Contract-/Integrationstests: vorhandene Ressourcen, neue Import-/Rezeptanlage, asynchroner Import, korrekte Rezepttexte/Refs, Fortsetzung, Mehrfachserien, bereits ausgelöste Builds, ungewisse Ergebnisse, Konflikte, fehlende Paketierung/private Quelle, 401/403/429/5xx und Offline. Tests ohne produktive Remote-Mutation; reale Tests nur im konkret autorisierten Umfang.
- [ ] Windows/Linux/Android-Builds und Geräteabnahme getrennt nachweisen. Referenz: vom Maintainer ausgewähltes bereits Debian-paketiertes GitHub-Repository; nach einer Planbestätigung automatischer Import/Recipe-Readback und optionaler Buildstatus. Keine produktive Test-PPA oder Buildanforderung ohne konkrete Freigabe. Status erst nach belegter Abnahme entsprechend aktualisieren.

## LPD.AI – Optionaler KI-Assistent (beauftragt 2026-12-08)

Status: IN_PROGRESS. Ziel ist kein isolierter Chatbot, sondern eine kontextbezogene Hilfe für die tägliche Paketentwicklung auf Windows, Linux und Android. Die KI ergänzt den vorhandenen Projektassistenten, Paketvergleich und Build-Log-Viewer; sie ersetzt keine bestätigten GitHub-/Launchpad-Daten. Bedienbarkeit und Abnahme der manuellen Kernabläufe bleiben vorrangig.

### LPD.AI.0 – Anbieter und technische Evaluation
- [ ] Anbieterneutrale, optionale Schnittstelle evaluieren: OpenAI API, lokaler oder im eigenen Netz erreichbarer Ollama-Dienst sowie kompatible Anbieter. Kein verbindlicher Anbieter ausgewählt.
- [ ] Unterstützte Modelle, strukturierte Ausgaben, Kontextgrenzen, Abbruch, Timeouts, Kosten und plattformübergreifende Erreichbarkeit anhand offizieller Dokumentation und Tests prüfen. Keine Pflicht-Cloud, kein eigener zwingender Backend-Dienst.
- [ ] Konfiguration mit Verbindungstest und sicherer Ablage über vorhandene Credential-Mechanismen. Sichtbare Information, welche Daten an den gewählten Anbieter gesendet werden; keine Provider-Aufrufe ohne aktivierte Funktion. Nutzungs-/Kostenhinweise soweit verfügbar.

### LPD.AI.AND – Native optionale ChatGPT-/Codex-Anbindung für Android (beauftragt 2026-12-12)

Status: PLANNED. Gerätefeedback 0.1.242: Unter „Konten“ fehlt die KI-Kontoverbindung vollständig; mobile KI-Aktionen verweisen bislang auf Desktop bzw. fehlende Laufzeit. Ziel ist funktionale Parität der optionalen KI-Werkzeuge, ohne Desktop-PC oder zusätzlichen Pflichtserver vorauszusetzen. Umsetzung nach Stabilisierung der aktuellen Android-CI und manuellen Kernabläufe; WF.3 bleibt zurückgestellt.

- [ ] **LPD.AI.AND.0 – Technische Evaluation:** Bestehenden Desktop-Codex-Owner und den offiziell unterstützten ChatGPT-Konto-/Codex-Anmeldeweg sowie Android ARM64/x86_64, native Laufzeit, Login-Callback und Kontowechsel prüfen. Bevorzugt vorhandenes ChatGPT-Abonnement ohne zusätzlichen API-Key nutzen; tatsächliche Unterstützung, Nutzungsgrenzen und Kosten separat belegen. Keine privaten/undokumentierten Auth-Endpunkte, kein Token-Kopieren vom Desktop, kein stiller kostenpflichtiger API-Fallback. Falls der gewünschte Weg nicht offiziell unterstützt wird, Alternativen mit Auswirkungen dem Maintainer vorlegen.
- [ ] **LPD.AI.AND.1 – Konten und Einstellungen:** Nativer DE/EN-Bereich „ChatGPT · Codex“ unter Konten zwischen GitHub und Team-Einstellungen; verbinden, Verbindung/Kontostatus prüfen, abmelden und KI optional aktivieren. Vorhandene Android-Credential-/Keystore-Grenzen nutzen, keine Tokens in Logs, Cache oder UI. Klassische Vorlagen und manuelle Funktionen bleiben unabhängig.
- [ ] **LPD.AI.AND.2 – Funktionale Parität:** Bestehende fachliche Owner für KI-Fehleranalyse am Buildlog, Reparaturvorschläge mit prüfbarem Diff, vorlagenbasierte KI-Paketierung und kontextbezogene Erklärungen/Zusammenfassungen wiederverwenden. Mobile native UI, abbrechbare asynchrone Aufträge, verständlicher Fortschritt, Timeouts und konkrete Fehler. Keine parallele Paketierungslogik, keine autonome Remote-Mutation; bestätigte Aktionen und Readback über die vorhandenen GitHub-/Launchpad-Owner.
- [ ] **LPD.AI.AND.3 – Abnahme:** Konto verbinden, Neustart, Kontowechsel/Abmeldung, deaktivierte KI, Offline/Timeout, Providerfehler, Datenschutz und expliziter Kontextversand, echte Analyse eines ausgewählten Buildlogs, überprüfbarer Reparaturvorschlag und Paketierungsentwurf. Host-/QML-Tests, ARM64/x86_64-APK, Emulator und tatsächliches Smartphone getrennt nachweisen. Klassische Abläufe ohne KI-Aufruf erneut prüfen. Keine zusätzliche CI-Pflichtsperre; keine produktive Mutation ohne konkreten bestätigten Auftrag.

### LPD.AI.1 – Kontextbezogener Paketierungs- und Projektassistent
- [ ] Direkter Einstieg aus ausgewähltem GitHub-Repository und bestehendem „Paket einrichten“-Assistenten. Vorhandenes Repository, Branch, Debian-Packaging (debian/control, changelog, rules, ggf. separate Packaging-Quelle), Projekt, Import, Rezept und PPA-Ziele lesend prüfen.
- [ ] Fehlende Schritte in einfacher Sprache erklären; passende Projektzuordnung, Rezepttext, Versionsmuster, Ziel-PPA und Ubuntu-Serien mit nachvollziehbarer Begründung vorschlagen. Unsicherheit und fehlende Voraussetzungen anzeigen; vorhandene Ressourcen übernehmen statt duplizieren.
- [ ] Vorschläge editierbar in die vorhandenen Formulare übernehmen. Jeden Schreibschritt separat mit konkretem Ziel bestätigen und über den bestehenden Application-Service/Adapter ausführen; anschließend tatsächlichen Remote-Zustand prüfen.
- [ ] Referenzabnahme: hotzenplotz5/vdr-plugin-suiteosd, vorhandenes GitHub-Repository mit Debian-Packaging; passende Launchpad-Ressourcen prüfen, fehlende Schritte führen, erster Paketbau nach Bestätigung. Kein produktiver Build allein durch einen KI-Vorschlag.

### LPD.AI.1a – Vorlagen zuerst: KI-Paketierung aus GitHub (beauftragt 2026-12-10)

- [ ] Bestehenden Paketassistenten/Drag-and-Drop um automatische Vorlagensuche vor der KI-Erstellung erweitern. Upstream-Identität, bekannte Quell-/Binärpaketnamen, Repository-Metadaten, vorhandenes debian/ und Zielserie ermitteln.
- [ ] Launchpad-weit nach passenden öffentlichen PPA-Kandidaten (nicht nur eigene/team PPAs) sowie im offiziellen Ubuntu-Archiv suchen. Technische Evaluation der globalen öffentlichen PPA-Suchoberfläche bzw. tatsächlich verfügbaren offiziellen Suchschnittstelle; devel getPublishedSources ist archivbezogen und searchSourcePackages kein bestätigter globaler PPA-Index. Keine unbeschränkten PPA-Vollscans, keine stillen Scraping-Fallbacks. Abdeckung, Pagination, Fehler und nicht erreichbare Quellen kenntlich machen; kein Treffer ist kein globaler Negativbeweis.
- [ ] Konfigurierbare bevorzugte öffentliche PPA-Owner und GitHub-Owner. Für den VDR-Anwendungsfall initial seahawk1986-hotmail (Launchpad) und seahawk1986 (GitHub), zusätzlich yaVDR als Kandidat. PPAs des Owners dynamisch über person.ppas ermitteln, nicht auf eine feste VDR-Version beschränken; bevorzugt passende Zielserie und erfolgreiche Builds, keine automatische Übernahme von Abhängigkeiten oder fremden Quellen. Referenzen: https://www.vdr-portal.de/forum/thread/137504-yavdr-und-hinzuf%C3%BCgen-der-ppas/ und https://api.launchpad.net/devel/ .
- [ ] Treffer über exakte Quellpublikation, Quell-/Binärpaketnamen, Upstream-URL/Projektidentität, Version, Zielserie, Status und vorhandene Buildbelege verifizieren; Namensgleichheit allein reicht nicht. Auch ältere erfolgreiche Quellpakete als Vorlage berücksichtigen. Nach Übereinstimmung, Ubuntu-Kompatibilität, Aktualität und nachvollziehbarem Build priorisieren.
- [ ] Vorhandene Debian-Paketierung, Recipe und tatsächliche Quellarchive mit vorhandenen Launchpad-Lese- und publication_chain-Funktionen untersuchen. Lizenz, Copyright, Changelog/Urheberschaft und Drittanbieter-Patches erhalten; keine ungeprüfte Übernahme fremder Dateien, Fremd-PPA-Abhängigkeiten oder Binärpakete.
- [ ] Codex erhält die relevanten, verifizierten und lizenzgerechten Vorlagen zusammen mit dem ausgewählten GitHub-Quellstand. Vorhandene geeignete Paketierung bevorzugt anpassen statt neu generieren. Falls keine geeignete Vorlage gefunden wurde, Paketierung aus dem Buildsystem ableiten; Suchlücken offen angeben, manuelle Alternative erhalten.
- [ ] Bedienung ohne zusätzlichen Pflichtdialog: Repository auswählen/ziehen, Paket bauen, automatisch nach Vorlagen suchen, kurz beste Vorlage mit Herkunft und vorgeschlagener Paketierung zeigen, bestätigen. Bestehende GitHub-/Launchpad-Schreibowner und Remote-Readback wiederverwenden. Vorlagen- und Suchschritte bleiben rein lesend.
- [ ] Abnahme: externes öffentliches PPA mit passendem Paket außerhalb des angemeldeten Kontos, offizielles Ubuntu-Paket, anders benanntes Quellpaket, gleichnamiges fremdes Projekt, ältere Version, Suchausfall und kein geeigneter Treffer. Keine produktive Mutation ohne konkreten bestätigten Plan. Windows/Linux/Android-Parität getrennt belegen.

### LPD.AI.2 – Buildfehler und Paketierungsdiagnose
- [ ] Kontextaktion „Mit KI analysieren“ am fehlgeschlagenen Build und Log-Viewer; relevante Logausschnitte, Paketversion, Ubuntu-Serie, Architektur und Rezeptkontext zusammenführen.
- [ ] Fehlerursache, relevante Logstellen, fehlende Abhängigkeiten oder Versionskonflikte und konkrete Lösungsvorschläge getrennt darstellen. Keine erfundenen Logbefunde; Unsicherheiten kenntlich machen.
- [ ] Quellcode-/Packaging-Korrekturen als prüfbare Diffs vorbereiten. Kein automatischer Commit, Push, erneuter Build oder Löschen; vorhandene explizit bestätigte Aktionen wiederverwenden.

### LPD.AI.3 – Aufgabenorientierte Bedienhilfe und Updates
- [ ] Natürliche Sprache als optionaler Einstieg zu vorhandenen Ansichten und Aktionen (z. B. „Welche Pakete brauchen ein Update?“, „Warum ist dieser Build fehlgeschlagen?“).
- [ ] GitHub-Änderungen seit nachweisbarem Paketstand zusammenfassen. Aktualisierbarkeit bleibt Entscheidung des deterministischen Paketvergleichs, nicht des Sprachmodells.
- [ ] Kontextbezogene Hilfestellung und Navigation statt zusätzlicher komplexer Menüs; identische fachliche Abläufe auf Desktop und Android.

### LPD.AI.4 – Sicherheit, Datenschutz, Tests und Abnahme
- [ ] Repository-Inhalte, Build-Logs und Modellantworten als nicht vertrauenswürdige Daten behandeln. Keine Zugangsdaten, OAuth-Tokens, privaten Inhalte ohne bewusste Freigabe oder ungefilterte Geheimnisse an Modellanbieter übertragen.
- [ ] Strukturierte, validierte Aktionsvorschläge auf vorhandene erlaubte App-Funktionen abbilden. KI erhält keine direkten GitHub-/Launchpad-Schreibcredentials und keine autonome Shell. Bestätigung und Remote-Readback bleiben beim vorhandenen produktiven Owner.
- [ ] Provider-Ausfall, fehlender API-Key, Offline-Betrieb, Abbruch, fehlerhafte Modellantworten und irreführende Anweisungen in Logs/Quellen testen. Alle manuellen Funktionen bleiben unabhängig nutzbar.
- [ ] UNIT/CONTRACT, Provider-Integration, CI, Windows/Linux/Android-Runtime und konkrete LIVE-LAUNCHPAD-Abnahme getrennt belegen. Keine KI-Implementierung, kein Anbieterzugang und keine Live-Abnahme im Planungsstand behaupten.

### 0.1.74 – Aufgabenorientierter Einstieg und Paketassistent (LPD.8.0 / LPD.8.0b / LPD.AND)

IMPLEMENTED, Abnahme ausstehend: Desktop (Windows/Linux) zeigt dauerhaft direkte Aktionen „Pakete aktualisieren / einrichten“ und „Builds überwachen“, unabhängig vom lokalen Projektfilter. Android-Startseite bietet Paketaufgaben, Projekt neu und Build-/PPA-Auswahl. Nach nicht bestätigter Zuordnung bzw. vorhandenem Import ohne Rezeptziel öffnet „Paket einrichten“ auf beiden Clients den bestehenden Assistenten für exakt die angeklickte GitHub-Quelle. Vorhandenes Repository wird nicht neu erstellt; Launchpad-Projekt/Import/Rezept-Namen können angepasst und lesend erneut geprüft werden. Jeder Schreibschritt bleibt einzeln bestätigt, bestehende manuelle Zuordnung bleibt erreichbar. Keine neue Remote-API, keine KI-Implementierung, kein produktiver Launchpad-Auftrag. Neue Desktop-, Mobile- und QML-Regressionen ergänzt; lokale PySide6/launchpadlib fehlen. Gemeinsamer Testbuild 0.1.74, CI und konkrete Geräte-/Live-Abnahme noch nicht bestätigt. Weiter offen: umfassende visuelle Navigation/Bedienabnahme und vollständiger SuiteOSD-Ablauf, realer Paketvergleich sowie LPD.AI.

### 0.1.75 – Navigationskorrektur Paketassistent (LPD.8.0 / LPD.AND)

0.1.74 CI-Evidenz, Head 2ff53855f81330eb74c9249288e1ef4966e6f3f7: Windows #58 (47994379402) 338 Regressionen, Installationsstart, Upgrade 0.1.73 -> 0.1.74 und Neustart PASS; Linux #38 (47994379380) 338 Regressionen und installierter Start PASS. Android #44 (47994379381) beide APK-Architekturen und Emulator PASS, Host-Regression 111/112 PASS, Gesamtworkflow FAIL: QML-Delegate nach Paketassistent-Aufruf synchron zerstört (root is not defined) und veraltete erwartete Requestfolge. Korrektur dbe9b54a1d2dd0dd7f60cb87a723b492af1dcc66 verlagert Paket-Zielnavigation in den persistenten Window-Kontext; Regression fd6e8466a913c60f545b0618b0a974e87442ec3c prüft die vollständige Abfragefolge einschließlich Vergleich, Assistent und Suchreset. Kein neuer API-Aufruf oder Schreibpfad. Lokaler Checkout DNS blockiert, PySide6 und launchpadlib fehlen (tatsächlich geprüft); korrigierter Stand noch nicht getestet. Koordinierter 0.1.75-Testbuild; CI und Geräte-/Live-Abnahme offen. Weiterhin kein KI-Code.

### 0.1.76 – Einheitliche Versionsanzeige (LPD.8 / LPD.AND)

Android zeigt die gemeinsame Produktversion aus launchpad_desktop.__version__ im Fenstertitel, in der Kopfzeile und in der installierten Versionsanzeige. Commit und Android-versionCode bleiben in der Diagnose bzw. Updateansicht erhalten; kein Eingriff in APK-Identität, Signatur oder Updateauswahl. QML-Regression ergänzt. 0.1.75: Mobile-Workflow 48019787834 erfolgreich; Windows 48019787997 und Linux 48019787593 erfolgreich (Workflowstatus). Neue Anzeige in 0.1.76 noch nicht runtime-verifiziert. Lokale Qt-/Launchpadlib-Abhängigkeiten fehlen, Git-DNS blockiert.

### LPD.8.0e / LPD.AND – GitHub- und Projektauswahl (0.1.77)

Android-Paketliste startet mit eigenen Repositories (GitHub affiliation=owner, einschließlich eigener Forks). Auswahl direkt über der Liste: eigene, alle freigegebenen oder gespeichertes lokales Projekt mit hinterlegten GitHub-Repositories. Projektmitgliedschaft wird anhand exakter Repository-Namen bzw. owner/* innerhalb der bestehenden paginierten zugänglichen Liste gefiltert; weitere Seiten können weitere Treffer enthalten. Kein unbeschränkter Scan, keine Änderung des globalen Projektkontexts, der PPA-Ziele oder Schreibrechte. Kürzerer Listentitel, Seitensuchfilter und Paketaktionen erhalten. Adapter- und QML-Regressionen ergänzt; lokale PySide6/launchpadlib fehlen und GitHub-DNS blockiert. CI/Runtime noch offen.

### LPD.8.0 / LPD.6 / LPD.AND – Langsamer Paketvergleich (2026-12-08)

Maintainer-Screenshot zeigt 0.1.75 (bf6d4dd, Android 100045): Repository-Liste sichtbar, Leseauftrag läuft, genaue Live-Ursache nicht nachgewiesen. Codebefund: bei fehlendem Namenshinweis kann die automatische Rezeptzuordnung bis zu 200 Rezeptmetadaten und zahlreiche einzelne Import-Referenzen lesen; einzelne öffentliche API-Requests haben eigene Timeouts. Begrenze automatische Zuordnung auf acht eindeutige Basisrepository-Prüfungen und 12 Sekunden Suchbudget zwischen Requests, ohne unvollständiges Ergebnis als fehlendes Paket oder bestätigten Stand auszugeben. Laufende Requests bleiben durch bestehende Transport-Timeouts begrenzt, kein garantierter 12-Sekunden-Gesamtvergleich. Unvollständige Suche bietet manuelle Importzuordnung. Mobile zeigt laufenden Repository-Vergleich und bietet expliziten Leseabbruch; verspätete Ergebnisse werden verworfen, laufende Schreibaufträge bleiben unverändert. Drei Regressionen ergänzt; lokale PySide6/launchpadlib fehlen und git ls-remote scheitert an DNS (aktuell geprüft). CI/Runtime/LIVE-LAUNCHPAD NOT_VERIFIED. 0.1.77 Android Host-Regression erfolgreich, APK-Builds bei Dokumentation noch aktiv; keine neue Versionsanhebung während laufendem Build, um erneute Abbrüche zu vermeiden. Änderung für nächsten koordinierten Testbuild vorgesehen.

### 0.1.78 – Inkrementeller Paketvergleich (LPD.6 / LPD.8.0 / LPD.AND)

Maintainer fordert sofortige Anzeige jedes fertig geprüften Pakets. Desktop und Android bieten explizit „Sichtbare Repositories vergleichen“ für die aktuell gefilterte Provider-Seite (maximal PAGE_SIZE); sequenzielle lesende Vergleiche nutzen den bestehenden gemeinsamen compare_repository-Owner. Jedes Ergebnis wird unmittelbar an die UI geliefert, Fehler betreffen nur die einzelne Zeile; Teilresultate bleiben beim Abbruch sichtbar. Android zeigt geprüft/gesamt, wartende und laufende Zeilen. Desktop aktualisiert einzelne Tabellenbuttons und Fortschrittsstatus. Bestätigte fertige Ziele sind während weiterer Prüfungen auswählbar; eine Zielaktion ersetzt bzw. bricht den restlichen Leseauftrag ab, bestehende Bestätigung und Remote-Neuprüfung bleiben. Kein automatischer Vollscan oder unbegrenzte Parallelität. Ergebnisse bleiben in der aktuellen Ansicht, dauerhafter Vergleichsstatus-Cache über Neustarts ist offen. Regressionen für erste Ausgabe vor zweitem Read, Fehlerisolation, Abbruch, Desktop-Publish und tatsächliches QML mit blockiertem zweitem Read ergänzt. Lokaler Checkout DNS blockiert und Qt/launchpadlib fehlen (geprüft); neue Tests noch nicht ausgeführt. Vorherige Version 0.1.77 Windows 48033911928, Linux 48033911975, Android 48033911938: Workflowstatus success. 0.1.78 enthält auch die vorherige Begrenzung der automatischen Zuordnung und Leseabbruch. CI, Geräte-/LIVE-LAUNCHPAD-Abnahme offen.


### Bedienabnahme 0.1.78 (2026-12-08)

FAIL laut Maintainer: Bedienung nicht akzeptabel, zugesagte Verbesserungen praktisch nicht erkennbar. CI-Erfolg ist keine Bedienabnahme. Erster Korrekturschritt: kompakte Android-Paketkarten mit primärer Paketaktion; technische Felder und allgemeine Repository-Aktionen erst nach Aufklappen. Regression der tatsächlichen QML-Ansicht ergänzt; Ausführung und Geräteabnahme offen. Dauerhafter Statuscache, gezielte Aktualisierung und vollständige Desktop/Mobile-Projektauswahl bleiben offen.


### Dashboard – persönliche Ressourcen und Mitgliedschaften (Maintainer-Klarstellung 2026-12-08)

VDR-Suite ist persönlicher Arbeitsbereich; yaVDR ein Mitgliedschaftsbereich, nicht bloß ein lokales Namensprofil. Ziel auf allen Plattformen: dauerhaft gewählter Eigentümer-/Teamkontext für GitHub, Launchpad-Repositories, Rezepte und PPAs. Keine fest verdrahteten Namen; GitHub-Organisation und Launchpad-Team sind unabhängige Provideridentitäten und dürfen nicht nur anhand Namensgleichheit gekoppelt werden. Erster Android-Leseslice: Dashboard trennt persönliche Ressourcen und Organisationen/Teams; GitHub /user/orgs und /orgs/{org}/repos mit vorhandenem Accounttoken, Launchpad öffentlich sichtbare super_teams und vorhandene teambezogene Repository-/PPA-/Recipe-Adapter. GitHub-Organisation wird exakt gefiltert, nicht mit persönlichen Repositories vermischt. Teambezogene Paketupdates erfordern separate Prüfung von OAuth-Akteur und Ressourceneigentümer; bisheriger Paketvergleich ist auf eigene Launchpad-Ziele ausgelegt. Noch offen: gemeinsamer persistenter Workspace-Wechsel, Zuordnung der Provider-Identitäten, Desktop-Parität, teambezogene Paketaktionen, Cache, vollständige Geräteabnahme. CI und Live NOT_VERIFIED. Quellen: https://api.launchpad.net/devel/#person und https://docs.github.com/en/rest/orgs/orgs .


### 0.1.79 – Bedienkorrektur und persistenter Paketstatus

Koordinierter Testbuild Windows, Linux und Android nach negativem Maintainer-Feedback. Enthält kompakte Android-Repository-Karten und getrennte persönliche/Team-Einstiege (dd58a59, 7c437c7) sowie öffentlichen kontobezogenen SQLite-Paketstatuscache (e6beb19). Cache liest beim Laden der bestehenden GitHub-Liste Status und UTC-Prüfzeit; Sammelprüfung überspringt frische Beobachtungen, geänderte GitHub-Push-Metadaten oder mindestens 15 Minuten alte Beobachtungen sind erneut prüfbar. Private Daten und geprüfte Schreibziele werden nicht gespeichert; Einzelprüfung bleibt möglich. Repository-Liste selbst benötigt weiterhin Netzwerk. Android IncompleteRead wird verständlich diagnostiziert, Ursache des Netzwerkausfalls nicht nachgewiesen. Regressionen ergänzt. Lokaler git ls-remote DNS FAIL; PySide6 und launchpadlib fehlen (erneut geprüft). CI/Runtime/LIVE-LAUNCHPAD NOT_VERIFIED. Offene Abnahme: Gerätebedienbarkeit, echte OAuth-Verbindung, persistenter gemeinsamer persönlicher/Teamkontext mit Desktop-Parität und Team-Paketaktionen, Offline-Repository-Liste, SuiteOSD-End-to-End. Kein KI-Code.


### 0.1.80 – Persistenter persönlicher/Teamkontext

Gemeinsamer kontobezogener OwnerWorkspace speichert unabhängige GitHub- und Launchpad-Teamidentitäten und die Auswahl persönlich/Team. Android: Dashboard-Umschaltung, direkte Kontextabfragen für GitHub, Launchpad-Repositories, Rezepte und PPAs. Desktop: Arbeitsbereichsschalter und eigene Leseansichten für Teamressourcen, Team-PPAs per Doppelklick. Keine automatische Kopplung aufgrund gleichlautender Namen. Offen: durchgängige Team-Schreibpfade, automatische Auswahl aus Mitgliedschaftslisten, mehrere Teamprofile, vollständige Geräteabnahme. CI/Runtime dieses Standes NOT_VERIFIED.


### 0.1.81 – Automatische Mitgliedschaftserkennung Android

Nach bestätigter GitHub-/Launchpad-Identität lädt RemoteViews automatisch je eine begrenzte Mitgliedschaftsseite in unabhängigen ReadJobs; Auth- und normale Navigation bleiben getrennt. Launchpad nutzt den vorhandenen authenticated_session-Weg für super_teams (öffentliche manuelle Liste bleibt); GitHub /user/orgs mit dokumentiertem öffentlichem Fallback bei leerer Liste/403, Kennzeichnung der Token-Einschränkung. Auswahl erkannter Eigentümer direkt im Dashboard, bestehende unabhängige Provider-Verknüpfung über Auswahlfelder; keine automatische Gleichnamigkeitsverknüpfung. Keine Persistenz der erkannten Mitgliedschaftsliste, nur bewusst gewählter Arbeitsbereich; Kontowechsel verwirft alte Ergebnisse. Launchpad-Tab benennt aktiven Kontext, ungenutzte Null-Zähler und doppelte Team-Einstiege reduziert. QML-Regression für automatische Erkennung und tatsächlichen Team-PPA-Request mit persönlichem Actor, Adapter-Regression für GitHub-Fallback. Erste Seite automatisch; weitere Seiten via bestehender Navigation. Desktop automatische Mitgliedschaftsauswahl und Team-Paketaktionen weiterhin offen. 0.1.80 CI Windows 48066278341, Linux 48066278419, Android 48066278676 success; 0.1.81 CI/Runtime/LIVE NOT_VERIFIED. Quellen https://docs.github.com/en/rest/orgs/orgs und https://api.launchpad.net/devel/#person.


### 0.1.82 – Korrektur des fachlichen Ziels: getrennte Paketverwaltung

Maintainer stellt klar: keine zusätzliche Mitgliedschaftsverwaltung als Hauptzweck. Eigene GitHub-Pakete und Launchpad-Teampakete (yaVDR) getrennt bearbeiten. Android: direkte Teampaket-Einstiege aus erkannten Launchpad-Teams, primäre Aktion im Teamkontext öffnet Teamrezepte ohne GitHub-Organisationszuordnung. Teamrezept-Paketprüfung verwendet den exakten Recipe-Owner und den tatsächlichen GitHub-Import; unsupported Quellen bleiben als Rezepte/Builds zugänglich. Expliziter Paketbau trennt persönliche OAuth-Identität von Team-PPA-Owner und prüft die exakte Zielarchive-Referenz erneut; keine produktive Mutation während Entwicklung. Regressionen für Owner/Actor und Request-Routing. Offen: kompakte Team-Paketstatusliste mit Sammelprüfung statt Einzel-Rezeptprüfung, Desktop-Parität, Nicht-GitHub-Quellen, vollständige Team-Verwaltungsfunktionen, Geräte-/LIVE-Abnahme. 0.1.81 Build #52 CI PASS, Bedienabnahme FAIL laut Maintainer; 0.1.82 CI NOT_VERIFIED.


### 0.1.83 – Team-Paketstatus und inkrementelle Prüfung

Android: Teamrezepte als kompakte Paketliste, direkter Einzelvergleich und expliziter Sammelvergleich der sichtbaren Seite. Vorhandener ReadJob/iter_repository_comparisons liefert jede abgeschlossene Prüfung sofort; Rezeptlink statt GitHub-Name als Ergebnisidentität verhindert Vermischung verschiedener Rezepte derselben Quelle. Vorhandene Bestätigung und getrennte OAuth-Akteur-/Team-Eigentümer-Logik für Einzelaktualisierungen. Keine automatische Vollprüfung oder Sammelmutation. Quellen ohne bestätigten GitHub-Import bleiben unbekannt, nicht unzugeordnet. Desktop: direkter Einstieg in Teamrezepte, ausgewähltes Rezept prüfen und bestätigtes Ziel einzeln aktualisieren. Fehler im 0.1.82-Buildpfad (series.rstrip mit ungültiger Signatur) korrigiert. Regressionen für Routing, Identität, QML und Team-Build-Aufruf ergänzt; CI/Runtime/LIVE NOT_VERIFIED. Offen: Desktop-Sammelprüfung, dauerhafter Teamstatuscache, tatsächliche Sammelaktualisierung, Nicht-GitHub-Quellen, vollständige Team-Verwaltung und reale Abnahme. Nächste Priorität 0.1.84: gezielte Sammelaktualisierung und Cache.


### 0.1.84 – Teamstatuscache, Desktop-Sammelprüfung und Sammelaktualisierung

Öffentliche Team-Rezeptstatus-Beobachtungen werden im bestehenden SQLite-Statuscache mit getrenntem recipe:-Namensraum, Team-Eigentümer und Prüfzeit persistiert. Keine Rezepttexte oder ausführbaren Ziele im Statuscache. Team-Freshness verwendet die bestehende Zeit-/Statusheuristik, keine GitHub-Push-Abfrage für jede Listenzeile; erneute Einzelprüfung bleibt möglich. Android und Desktop laden gespeicherte Stände nach der paginierten öffentlichen Rezeptliste. Desktop nutzt den bestehenden inkrementellen Vergleich und Inline-Statusbuttons auch für Teamrezepte. Beide Oberflächen bieten Auswahl konkreter frisch geprüfter Rezept-/PPA-/Serienziele und explizite Sammelaktualisierung von bis zu PAGE_SIZE Zielen; der gemeinsame refresh_package_batch führt bestehendes advance_refresh je Ziel separat aus, meldet unbestätigte/fehlgeschlagene Aufträge und wiederholt keine Schreiboperation automatisch. Kein Live-Schreibtest. 0.1.83 CI: Windows 48091060318 und Linux 48091060255 success; Android 48091060452 failure, beide ABI-Builds und Emulator success, Host-Regression AttributeError im SimpleNamespace-Fixture test_package_setup_selects_exact_row_and_rejects_stale_revision (Job 147564715694). Fixture an erweiterte Paketlistenmethoden angepasst. Neue Cache-, Zielauswahl- und Batch-Regressionen ergänzt; 0.1.84 UNIT/CI/Runtime/LIVE NOT_VERIFIED. Offen: praktische Abnahme, Nicht-GitHub-Quellen, vollständige Team-Verwaltung, Offline-Listenstart und Bedienkomfort. Nächster Slice 0.1.85 Dashboard/Bedienkomfort.

### 0.1.85 – Paketorientierte Einstiege und lokale Filter (IN_PROGRESS)

0.1.84 Windows 48100966741: Installer/Upgrade 0.1.79 -> 0.1.84, Neustart und Profilmarker PASS laut Joblog 147599869481; Android 48100967194 Host 7+128 Tests PASS (147599871642), ARM64 APK 100055 PASS (147599870843). Linux und Android x86_64/Emulator waren bei erster Prüfung noch nicht vollständig abgeschlossen. Desktop und Android: direkte persönliche/Team-Einstiege, lokale Namens- und Statusfilter auf der geladenen Seite, geprüfte Ziele/Versionen/Prüfzeit. Desktop persönliche GitHub-Repositories verwenden Owner-Scope; freigegebene Repositories separat erreichbar. Filter ändern weder Provider-Anfragen noch überprüfte Schreibziele; unbekannte bzw. nicht nachgewiesene Publikationen bleiben getrennt von aktuellen Paketen. Regressionen ergänzt; 0.1.85 CI, Geräte-/LIVE-Abnahme, vollständige Teamressourcen, Sortierung, direkte Buildlog-Wege und Offline-Listenstart noch offen. Keine produktive Mutation.


### 2026-12-08 – Dashboard-Korrektur 0.1.86

- 0.1.84 Windows 48100966741: Installer/Upgrade PASS, Regression FAIL (351 Tests, 2 Fixture-Fehler); Android 48100967194: Host, beide ABI und Emulator inklusive Keystore-Upgrade PASS.
- 0.1.85 Windows 48104304862: Installer/Upgrade PASS, Regression FAIL (352 Tests, dieselben 2 Fixture-Fehler); neuer Paketfiltertest PASS. Workflow-Erfolg allein ist kein Regressionserfolg.
- 0.1.86: Fixture-Korrektur, verständliche Zielnamen und direkter Rezept-Build-Drilldown auf Desktop/Mobile. Version synchron erhöht für koordinierte Builds. Paketassistent-Abnahme, vollständiges Dashboard, Sortierung, Offline-Listen und Live-/Geräteabnahme bleiben offen. Keine produktive Mutation.


### 2026-12-08 – Dashboard 0.1.87

0.1.85 Android 48104305225 Host FAIL (129 Tests, 1 Navigationstest nach absichtlicher GitHub-Abmeldung), ABI/Emulator durch Folgecommit abgebrochen. 0.1.87 prüft Abmeldung und erneute Verbindung getrennt, ergänzt lokale Namenssortierung, Status-Direkteinstiege und Filterbezug der mobilen Sammelauswahl. Geräte-/Live-Abnahme und vollständiger Offline-Listenstart offen. Keine produktive Mutation.


### 0.1.88 – Sichtbarkeit eigener Ressourcen

Maintainer-Gerätebericht 0.1.84: eigene Suite-Pakete und GitHub-Repositories fehlen im Team-Dashboard. Direkte persönliche Ressourcen und öffentliche GitHub-Liste, exakter Repository-Abruf unabhängig von Pagination, Teamverwaltung unter Konten. Keine hartkodierten Repositorynamen oder Teamzuordnungen. 0.1.87 Windows 48107032271 und Linux 48107032424 je 354 Tests PASS; Android 48107032320 Host FAIL (QML-Modell bereits list), x86_64 PASS, ARM64 FAIL (Maven Central HTTP 429), Emulator SKIP. Aktuelle CI und echte Konten-/Geräteabnahme offen.


### 0.1.89 – Persönliche Ressourcen sichtbar

0.1.88 Android Host 147660447737: 130 Regressionstests PASS und QML-Smoke PASS. Android-Start zeigt jetzt echte öffentliche, nach Push sortierte eigene GitHub-Repositories und eigene Launchpad-Rezeptnamen (je maximal vier sichtbare Einträge) unabhängig vom ausgewählten Team; zwei begrenzte Lesevorgänge nach verifizierter Identität, erneuter Abruf nur explizit oder bei Identitätswechsel. Keine Paketstatusberechnung. Desktop besitzt dieselben expliziten Listen und exakten Abruf; automatische Startseitenvorschau dort noch offen. Reale Geräteabnahme und vollständiges Dashboard weiterhin offen.


### 0.1.90 – Freigegebene Mockup-Umsetzung (IN_PROGRESS)

Maintainer-Entscheidung: Desktop Bild 1, Android Smartphone/Tablet Bild 2. Native Startseite mit echten, klar bezeichneten Auszügen und Statuskacheln; mobile kompakte Repository-/Rezeptzeilen statt großer Buttons, getrennte Teams, weitere Verwaltung eingeklappt. Desktop separate Startseite mit Tabellen und direkter Navigation. Gemeinsame Präsentationsklassifikation; veraltete/ungeprüfte Stände nicht als aktuell zählen. Filterwechsel setzt Status zurück, Prüfung bleibt unabhängig vom sichtbaren Filter; Schreibbestätigung unverändert. Rest: exakte optische Abnahme inklusive Tablet-Navigationsleiste, vollständige Team-/Paketstatusübersichten, aktuelle CI und Geräte-/Live-Abnahme. Keine produktive Mutation.


### 0.1.91 – Tablet und eindeutige Arbeitsbereiche

0.1.90 Linux Job 147715478876: 358 Tests PASS, Credential Store PASS; Android Host 147715479862: 7+130 Tests PASS, inklusive QML-Navigation und Filterfalle. 0.1.91 native adaptive Tablet-Seitenleiste, lokale Vektoricons, eindeutige persönliche und Team-PPA-/Prüfaktionen; neue Layout- und Teamrouting-Regressionen. Vollständige optische und Geräteabnahme bleibt offen. Keine externen Icon-Downloads.


### 0.1.92 – Direkte Arbeitsabläufe und Teamauszug

0.1.91 Android Host 147720205915 PASS; Team-Rezeptvorschau aus beobachteten öffentlichen Rezeptseiten, isoliert nach Launchpad-Akteur und Team; kein vollständiger Team-Scan. Vorhandene Prüfergebnisse werden im Vorschauausschnitt wiederverwendet. Direkte persönliche Aktualisierungsroute bleibt eine Auswahl mit bestehenden Bestätigungen. Desktop-Einzelprüfung öffnet exaktes Repository und startet vorhandenen Vergleich. Vollständiger optischer Vergleich und Geräte-/Live-Abnahme bleiben offen.


### 0.1.93 – Eigene private Repositories und Teamvorschau

0.1.92 Windows 48135577817 / Job 147723034541: 358 Tests und Upgrade 0.1.91 → 0.1.92 PASS; Linux 48135577812 / Job 147723034201: 358 Tests und Credential Store PASS; Android 48135577759 Host 147723236328: 7+130 Tests PASS, beide ABI-Jobs erfolgreich, Emulator bei Prüfung laufend. Persönliche Dashboard-Vorschau nutzt verifizierte GitHub-Identität und genau eine nach Push sortierte eigene Seite, private Daten nur im Arbeitsspeicher. Expliziter Team-Auszug mit Fehler-/Wiederholungsweg. Geräteabnahme, vollständige Bestandssicht und optischer Mockup-Abgleich offen.


### 0.1.94 – Eigene Paketverwaltung als eigener Arbeitsablauf

0.1.92 Android 48135577759 / Emulator 147730713655: APK-Upgrade 100060 → 100063, Keystore-Wiederherstellung und native Startprobe PASS. 0.1.93 Host 147733152611 erfolgreich; übrige Builds bei Prüfung laufend. 0.1.94 persönliche Launchpad-Rezept-Paketliste auf Desktop und Mobile, Vergleich und Aktualisierung ohne GitHub-Umweg. Rezept-Auszug statt gemischter Repository-/Rezept-Zähler; bestehende Rohrezept-/GitHub-Navigation bleibt erreichbar. Regression für Rückkehr vom Team zum eigenen Bestand. CI und optischer Gerätevergleich offen.


### 0.1.95 – Mobile Paketvergleichs-Bedienkorrektur

Maintainer meldet Scrollsprung und fehlende erkennbare Aktualisierungsaktion in 0.1.94. Android hält die bestehenden ListView-Zeilen anhand Revision/Originalindex stabil und ändert nur betroffene Präsentationsdaten. Einzelvergleich zeigt laufende Prüfung; bestätigte Aktualisierung und erforderliche Rezept-/Zielprüfung werden getrennt beschriftet. Keine Änderung des gemeinsamen Vergleichs- oder Schreibpfads. QML-Regression für erhaltene Kartenzustände bei inkrementellem Vergleich ergänzt. Lokaler Git-Zugriff scheitert an DNS, PySide6 fehlt; neue CI, Scroll-/Geräteabnahme und LIVE-LAUNCHPAD NOT_VERIFIED. 0.1.94 Workflows Windows 48139127937, Linux 48139127983, Android 48139127837 status success (Einzeljobnachweise separat). Vollständiger Mockup-Abgleich und Bestandszähler bleiben offen.


### 0.1.96 – Filterregression und Rezeptbestandszähler

0.1.95 Windows 48143916250 und Linux 48143916155 Workflow success; Android Host 147752602593: 130 Tests, 1 FAIL (clearPackageFilter-Sichtbarkeit nach Filterwechsel). Leerzustand an sichtbare DTOs statt ListView.count gebunden, Test wartet auf sichtbares Element. QML-Test für verfügbares eigenes Rezept und exakten Bestätigungsdialog ergänzt (kein Live-Schreibtest). Laufenden Einzelauftrag inline markiert. Dashboard zählt alle geladenen Rezeptzeilen, nicht nur vier Vorschaukarten; weitere Providerseiten ausdrücklich gekennzeichnet. Kein automatischer Vollscan. Lokale PySide6/launchpadlib fehlen und git ls-remote DNS FAIL bestätigt. CI und Geräte-/Live-Abnahme offen. Vollständige kontenweite Zähler bei mehreren Seiten und echte Publikationsabnahme weiterhin offen.


### 0.1.97 – Virtuelle Ergebnisliste und expliziter Rezeptbestand

0.1.96 Windows 48145683256 und Linux 48145683041 Workflow success; Android 48145683059 beide ABI und Emulator success, Host 147758933951 FAIL (130 Tests, 1 UI-Regression: erste Paketkarte nach Sammelvergleich nicht gefunden, Controller-Ergebnisse korrekt). Numerisches ListView-Modell und separat reaktive Zeilendaten ersetzen fehlerverdächtiges JSON/ListModel; virtuelle Karten im Test explizit in den Sichtbereich gebracht. Kein Geräte-Nachweis. Desktop und Mobile: expliziter Rezeptbestandsabruf bis zu 20 Seiten (Abbruch zwischen Requests, Teilbestand bei weiterem Inhalt), Duplikate über Rezeptidentität entfernt, vorhandener Statuscache ohne Einzelvergleiche. Neue Regression für Pagination. CI und Geräte-/Live-Abnahme NOT_VERIFIED; Qt und launchpadlib fehlen lokal, git ls-remote DNS FAIL geprüft. Kein produktiver Schreibtest. Status-Readback nach Aktualisierung, vollständige visuelle Abnahme und Bestand jenseits der begrenzten Abfrage offen.


### 0.1.98 – Direkter persönlicher GitHub-Einstieg

Maintainer fordert ausdrücklich einen Button „GitHub-Repositories · hotzenplotz5“, der beim Antippen den tatsächlichen Repository-Bestand dieses GitHub-Eigentümers öffnet, nicht Launchpad-Teamrezepte oder eine Vorschau. Android-Startseite verwendet nun den bestehenden öffentlichen Owner-Reader mit Pagination und neutralem Filter; verifizierter bzw. gespeicherter GitHub-Kontoname hat Vorrang, ohne gespeicherten Namen dient der persönliche Arbeitsbereich als öffentliches Suchziel. Private, freigegebene Repositories bleiben über die authentifizierte Bereichsauswahl erreichbar. Kein produktiv fest codierter Maintainer-Account. Regression für Teamwechsel, öffentlichen Zugriff ohne Token und Button-Beschriftung angepasst; 0.1.97 Android-Host scheiterte zuletzt an QJSValue-Zugriff im Test (toVariant korrigiert). 0.1.98 CI/Geräteabnahme offen. GitHub-Connector bestätigt hotzenplotz5/vdr-suite als öffentlich; kein Nachweis der Anzeige auf realem Gerät.


### 0.1.99 – Sichtbare Paketstände und persönlicher Rezeptbereich

Gerätescreenshots 0.1.98 bestätigen GitHub-Owner-Navigation, jedoch fehlende Statuszeilen, leeren persönlichen Paketbereich und irreführende Team-Ladeanzeigen. CI 0.1.98 Android 48153927820 (alle vier Jobs), Linux 48153926502 und Windows 48153926478 success; keine funktionale Geräteabnahme. Android Statuszeile unabhängig vom Aktionsbutton, konkrete Vergleichsfehler inline, persönliche öffentliche Rezepte über Workspace-Account unabhängig vom OAuth-Status. Expliziter Prüf-/Reload-Einstieg vor Teams. Keine automatischen Vollscans, keine produktiven Schreibtests. Neue CI/Live- und Mockup-Abnahme offen. AGENTS.md unverändert (3360b3ceb081b5d41baea858e7211017d14bf9bd).


### 0.1.100 – Android-Payload und kompaktere Paketdarstellung

0.1.99 Gerätefeedback: leere Dashboard-Zeilen, HTTP 504 beim Vergleich, zu große Karten. Konkrete Ursache für fehlende Dashboard-Bindings: android/build_apk.sh kopierte package_overview.py nicht in das APK-Staging, obwohl remote_views.py es verwendete. Datei ergänzt, statischer Import und diagnostischer Nachweis im finalen APK. 0.1.99 alle Workflows success (Android 48232616281, Linux 48232616314, Windows 48232616271). Wiedergefundene originale Mockups: kompakte Einstiegskacheln, vier Statuszeilen, kleine Repositoryzeilen mit Icon und Zustand; erste Layoutkorrektur, keine vollständige optische Abnahme. Live-LP aus Entwicklungsumgebung nicht erreichbar, HTTP-504-Ursache ungeklärt; keine produktive Mutation. CI und Geräteabnahme offen.


### 0.1.101 – Ergebnisbindung statt Statusverlust

Einzel-/Sammelvergleich übernimmt bestätigte Beobachtungen in die geladene Seite; bei Fehlschlag bleibt vorheriger Stand als stale erhalten, alte Schreib-DTOs werden verworfen. Konkrete Fehler inline. Bereits verifizierte Recipe-IDs aus GitHub-Vergleich aktualisieren eigene Rezeptvorschau und öffentlichen Rezeptstatuscache; keine Zusatzabfragen. Neue Regressionen für HTTP-504-Statusverlust und isolierte Recipe-Statusübernahme. Keine Live-API-Evidenz, CI und Geräteabnahme offen. 0.1.100 Android 48236133195 bei Prüfung laufend.


### 0.1.102 – API-Phasen und kompakte Paketfilter

0.1.101 Linux 48236466902, Windows 48236467048 success, Android Host 148072833338 success, APK-Jobs bei Prüfung laufend. 0.1.100 Android durch neueren Stand abgebrochen. Paketlesephasen mit gezielter HTTP-Diagnose und einmaligem, abbrechbarem Gateway-Retry (502/503/504); keine Wiederholung von Schreiboperationen. Android Suchfeld vor Verwaltungsoptionen, Seitenfilter mit geladenen Anzahlen, Detailaktion in derselben Zeile. Live-Aufrufe des Launchpad-Kontos/PPA/Recipe-Liste aus der Entwicklungsumgebung nicht erreichbar; Ursache des Geräte-504 nicht live identifiziert. Kein produktiver Schreibtest. Neue CI, APK-Inhaltsnachweis, exakter Mockup-Abgleich und reale Paketabnahme offen.


### 0.1.103 – Kompakte Navigation und native Paketdiagnose

0.1.102 Linux 48237432726 und Windows 48237433004 success; Android 48237432984 beide ABI-Builds success, Host 148075930335: 133 Tests, 1 FAIL (Test erwartete sichtbaren Repository-Selektor trotz eingeklappter Optionen). ARM64-Payload-Check meldete ValueError/NOT_VERIFIED; Diagnose unterscheidet jetzt .py und .pyc, gibt Fehlerdetail aus, nativer Start meldet explizit importiertes Übersichtsmodul. Statische Importprüfung aller 28 gestagten Kernmodule und 11 Android-Python-Dateien: keine weitere fehlende direkte/relative Kernmodulabhängigkeit gefunden; dynamische Imports und Laufzeit weiterhin separat nachzuweisen. Test betätigt tatsächlichen Optionsbutton und Schnellfilter. Aktiver GitHub-Bereich und beobachtete Rezeptzahl sichtbar; normaler Preview-Refresh erhält größeren Bestand bei unveränderter erster Seite. CI, Live-Paketprüfung und visuelle Geräteabnahme offen. AGENTS.md unverändert (3360b3ceb081b5d41baea858e7211017d14bf9bd).


### 0.1.104 – Gezielter Paket-Readback nach Auftrag

0.1.103 Android Host 148081247952 und Linux 48239034800 success; APK/Windows bei Erstprüfung noch laufend. Android Einzel-/Sammelauftrag löscht den letzten beobachteten Paketstatus nicht mehr. Markiert betroffene Zeilen und Dashboard-Beobachtungen stale, erhält konkrete Auftragmeldung am Paket und plant genau eine lesende Vergleichsrunde der betroffenen Zeilen nach Freigabe des Workers. Scope/Revision/Identität geprüft, keine Mutation im Readback, kein Vollreload. Regression für Status-/Zeilenerhalt und gezielte einmalige Abfrage ergänzt. Live-LP-Web-/API-Aufruf zu persönlicher PPA erneut versucht, nicht zugänglich. Kein produktiver Schreibtest, neue CI und Geräteabnahme offen.


### 0.1.105 – Sichtbare PPA-Quellversion unabhängig vom Importzustand

0.1.104 Windows 48239612097, Linux 48239612098 und Android Host 148083277288 success; ABI-Builds bei Prüfung laufend. Gemeinsame Paketprüfung liest auch bei abweichendem Import oder laufendem Auftrag die veröffentlichte Quellversion des konkreten Ziel-PPA/der Ubuntu-Serie. Metadatenmodus ohne Manifest-/Build-Folgeabrufe, nicht bestätigte Herkunft explizit als Zuordnung offen; kein daraus abgeleiteter Aktualitäts-/Schreibnachweis. Beobachtete Version und Manifest bleiben bei nachgelagertem HTTP-Fehler erhalten. Regressionen für Metadata-only und 504 nach Manifest, sowie zwei Zielserien. Öffentliche Launchpad-Seite und API unter ~hotzenplotz5/+archive/ubuntu/vdr-suite beim Web-Abruf nicht zugänglich; keine reale Version bestätigt, kein produktiver Schreibtest. Neue CI und Geräte-/Mockup-Abnahme offen. AGENTS.md unverändert (3360b3ceb081b5d41baea858e7211017d14bf9bd).


### 0.1.106 – Begrenzte automatische Einstiegsprüfung (Android)

0.1.105 alle Workflows success (Windows 48240476605, Linux 48240476607, Android 48240476767 inkl. Host/ABI/Emulator); Emulator protokolliert tatsächlichen QML-Stand 5b718b7e37f6363ce170f3f408b7cace0d897d4d match. Android öffnet persönliche und Team-Paketlisten mit höchstens drei prüfbedürftigen Zeilen der ersten Seite im bestehenden abbrechbaren Worker. Opt-out in weiteren Optionen, 15 Minuten Sperrfrist nur für automatische Wiederholung desselben Bereichs, kein Timer/Vollscan, manuelle Prüfung uneingeschränkt im bestehenden Umfang. UI-Regression Dashboard -> automatischer Vergleich und erneutes Öffnen ohne Vergleich; Unit-Test Begrenzung/Cacheauswahl/Revision. Live-Webabruf der PPA und des PPA-Index nicht zugänglich. Keine produktive Mutation. Desktop automatische Einstiegsprüfung, vollständige visuelle Mockup-/Geräteabnahme und Live-Nachweis offen.


### 0.1.107 – Persönliche GitHub-Auswahl und getrennte Import-/Paketnachweise

Gerätefeedback 0.1.105: sechs eigene Launchpad-Rezepte sichtbar, aber ungeprüft; Nutzer fordert zusätzlich direkt auswählbare eigene GitHub-Repositories auf Dashboard. Android verwendet vorhandene authentifizierte Recent-Own-Liste, zeigt private freigegebene Repositories mit Kennzeichnung, erweitert geladene Vorschau lokal und bietet direkten exakten Einstieg sowie gesamte eigene Sammlung. Keine Speicherung privater Repo-Daten neu eingeführt. Paketliste trennt Importgleichheit und PPA-Paketstatus, zeigt je Ziel konkrete Commits. 0.1.106 Windows 48245071454, Linux 48245071566, Android Host und ABI success, Emulator bei Prüfung laufend. Neue Tests für Importrelation und echte QML-Dashboard-Aktionen. Keine Live-Abnahme, keine produktiven Schreiboperationen; Multi-Rezept-Zuordnung und realer Paketstatus weiterhin offen.


### 0.1.108 – Rezeptreferenzen zuerst und Teilergebnisse bei Gatewayfehlern

0.1.107 Android Host 148106700527 success. 0.1.106 alle CI inkl. Emulator success. Gemeinsame Paketprüfung beginnt mit tatsächlich beobachteten Rezeptreferenzen; positive eindeutige Basiszuordnungen überspringen Standardpfade. Bis zu drei Rezepte derselben Basis werden separat geprüft, verschiedene Basen/mehr Treffer/Teilprüfung bleiben auswählbar. Bei HTTP-Fehler nach bestätigtem Import werden die beobachteten SHAs und Fehlerphase als nicht schreibfähiges Teilergebnis erhalten. Android direkte Dashboard-Aktion läuft im persistenten Root-Kontext und zeigt Teilfehler pro Ziel. Neue fokussierte Regressionen; API-Aufruf api.launchpad.net/devel/~hotzenplotz5 und öffentliche PPA-Seite via Web nicht zugänglich. Kein realer Paketstatus oder produktiver Schreibtest bestätigt. Neue CI und Geräteabnahme offen.


### Projektzentrierte Bedienung (0.1.109–0.1.110, IN_PROGRESS)

Maintainer-Auftrag: Projekte als primärer Einstieg, frei ausgewählte GitHub-Repositories, bestätigte Launchpad-Zuordnung und direkt bedienbare Status-/Update-Aktionen. Bestehende Profile und Paketprüfung bleiben die fachlichen Owner. Die explizite Projektliste liest ausgewählte Mitglieder (statt eines Filters auf nur einer Kontoseite); Projektkacheln und Mehrfachauswahl im Editor sind integriert. Der explizite Picker-Inventarabruf ist paginiert und begrenzt, ohne Paketprüfungen für ungewählte Repositories. Bestätigte öffentliche Importreferenzen werden lokal wiederverwendet. Offen: vollständige projektweite PPA-/Rezeptzielauswahl und Statusaggregate, Live-Provenienz und praktische Abnahme aller Plattformen. Keine produktive Remote-Mutation oder Abnahmebehauptung.


### 0.1.112 – Explizite Projektrezepte

Projektprofil um optionales, rückwärtskompatibles recipe-Link-Feld erweitert. Eigene Rezepte direkt im Projekt öffnen; echte Referenzen statt Namensvergleich. PPA-Ressourcen per Auswahl speichern, getrennt von GitHub-Übersicht. Desktop-Sammelprüfung für reine Rezeptzeilen korrigiert (kein leerer GitHub-Schlüssel). 0.1.111 Windows 48249420545 und Linux 48249420507 success, Android bei Prüfung laufend. API/Web nicht zugänglich, Container-DNS-Auflösung fehlgeschlagen. Keine realen Paketstände behauptet. Zielserienfilter, Mockup- und Geräteabnahme offen.


### 0.1.113 – Exakte PPA-Eingrenzung

Ausgewählte Projektarchive filtern eigene explizite Rezepte anhand vollständiger kanonischer Archivlinks; Abweichungen sind sichtbar. Kein alter kontoweiter Cache als Projekt-Aktualitätsnachweis. Lesende Projektvergleiche halten das beobachtete Archiv bis zum Review fest; beim Schreibauftrag bleibt die vorhandene Identitätsprüfung maßgeblich. Android Projektwechsel und scrollbarerer Editor, Desktop PPA-Einstieg. Einzelne Serien bleiben per vorhandener Zielansicht auswählbar. Live-/Mockup-/Geräteabnahme offen.


### 0.1.114 – Unabhängige Live-Diagnose und Android-Regression

0.1.111 und 0.1.112 Linux-Regressionsschritte success; mobile Host-Regression jeweils FAIL in test_failed_comparison_preserves_readonly_last_observation (SimpleNamespace ohne _is_repository_list). Testfixture an tatsächlichen Kontextvertrag angepasst, zusätzliche Ziel-Weitergabe geprüft. Live-LP aus Chat-Umgebung nicht erreichbar (Web-Abrufe nicht zugänglich, Container-DNS-Auflösung fehlgeschlagen). Separater, begrenzter öffentlicher Read-only-Paketdiagnose-Workflow, nur bei Änderung seiner eigenen Dateien oder manueller Ausführung; kein Release-/CI-Pflichtgate. Keine Zugangsdaten, privaten Repos oder produktiven Schreiboperationen. Ergebnis aus dem konkreten Run noch offen.

### Live-Paketnachweis 2026-12-09 / 0.1.114–115

- [Diagnose 48251838537](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48251838537) erfolgreich: 6 eigene Rezepte, 14 Ziele; GitHub- und Import-SHA stimmen bei allen Zielen überein. 6 Paketziele vollständig aktuell, 5 neuer Paketbau erforderlich, 1 Binär-Buildfehler, 2 Quellmanifest-Timeouts. Image-Nex und MP3 aktuell, Suite Daily und Experimental aktualisierbar, HbbTV Noble aktualisierbar und Resolute fehlgeschlagen, Web Daily auf beiden Serien nicht vollständig nachweisbar. Keine produktive Änderung. Die Diagnose ist kein Beweis der gerätegebundenen UI-Abnahme.
- 0.1.115 macht gemischte Zielzustände einzeln sichtbar und aktualisiert die Mockup-Annäherung. Vollständiger visueller Vergleich auf installierten Geräten und persistente Zielserien-Auswahl noch offen.

### 0.1.116 – Lesbarkeit vor weiteren UI-Funktionen

Maintainer-Screenshot 0.1.108: schwarze Überschriften auf dunklem Grund, weiße Tabellen mit kaum sichtbaren Aktionen. Zentraler vollständiger Qt-Palettenvertrag mit Fusion statt alleiniger Plattform-Farbschema-Anforderung, Dashboard-Farben einschließlich Status- und Icon-Wechsel aus derselben Palette. Keine Änderung der gespeicherten Designpräferenz oder Paketdaten. Regression prüft beide Themes, erneuten Wechsel, Kontrast, vorhandene Tabellenzeilen und Widget-Rendering. 0.1.115 Windows 48253163528 und Linux 48253163518 success; Android Host 148128298336 FAIL wegen Main.qml:1159 unexpected semicolon; gezielt korrigiert. Aktuelle CI und echte Windows-/Android-Geräteabnahme offen.

### 0.1.117 – Windows-Update-Erkennung / Projektregression

0.1.116 Windows 48255430199 (8ad3ba2), Job 148135850915: Workflow success, aber tatsächliche Regression FAIL (373/375); test_project_context_and_sort_order_persist erwartet alten Dashboard-Einstieg statt neuer Startseite, test_project_resources_menu_works_in_other_views zeigt verschobene Altaktionen. Start und Upgrade 0.1.108 -> 0.1.116 mit Einstellungen PASS. Ready-Marker fehlt, daher korrekte Nicht-Erkennung durch integrierten Updater. Ressourcenaktionen wieder zuerst, Wildcard-Owner-Navigation wieder erreichbar, Regression für beauftragte Home-Rückkehr angepasst. Keine Änderung der vorhandenen Update-Freigabe. 0.1.117 CI und Geräteabnahme offen.

### 0.1.118 – Desktop-Einstieg nach Gerätefeedback

Screenshot 0.1.117: leere Projektfläche, unnötige Ressourcenleiste, Vierer-Vorschau, keine automatische Paketprüfung im Home. Kompakter Projektbereich, vollständige geladene erste Seiten, leere Teamkarte ausgeblendet. Bounded read-only Home-Vergleich (8 eigene Rezepte pro Einstieg, einmal je Sitzung/Kontext; bestehender Adapter und Worker, inkrementelle Ergebnisse). Kein zusätzlicher Provider- oder Schreibpfad. Weitere Seiten über vorhandene Listen. Tests für Auswahl/Ergebnismerge ergänzt; CI und Windows-Geräteabnahme offen. Projektweite Statusaggregate, persistente Zielserien und Mockup-Abgleich noch offen.

### 0.1.119 – Handschriftlicher Dashboard-Vertrag

Maintainer-Skizze: Projektkacheln (VDR-Suite, yaVDR, KI-Trading nur Beispiele), Name-only-Projekt, GitHub-Checkboxliste aus tatsächlich verbundenem Benutzer, Hinzufügen, automatische Paketzuordnung und anklickbare individuelle Zustände. Desktop-Einstieg umgestellt; bestehender Projektprofil-Store bleibt, keine manuelle Recipe-/PPA-Eingabe im primären Pfad. Geprüfte Recipe-Zuordnungen werden einzeln verglichen, Teilnachweise und fehlende Zuordnung sichtbar, keine automatische Schreiboperation. Mobile Anpassung, Live-End-to-End-/Geräteabnahme und CI offen. AGENTS.md unverändert (3360b3ceb081b5d41baea858e7211017d14bf9bd).

0.1.120: Projekt-Worker-Auftrag mit vollständiger Auswahl statt alleiniger Projekt-ID verglichen, Wiederöffnung und expliziter Abbruch getrennt. Home-Schreib-Readback und Fehler von alten Detailkontexten isoliert. Unvollständiger Rezeptindex bleibt unbestätigt. Legacy-Wildcard ist kein einzelner Paketkandidat. 0.1.119 Android Host 148169441715 success; Desktop-Installer und Regression vollständig noch nicht abgenommen. Keine Remote-Schreibtests.

### 0.1.121 – Kontrollzentrum für die Paketierungskette

Maintainer-Gerätefeedback: 0.1.120 Windows-Projektworkflow funktioniert, 9/9 GitHub-Quellen geprüft, 6 Ziele aktuell; weitere Rezepte teilweise unbekannt. PPA-Gruppierung nach kanonischem Archiv, beobachtete Rezeptidentität auch bei Lesefehlern, Zähler tatsächlich gefundener Ziele, Basis-/Zielprüfung getrennt vom Buildstatus, fehlende/fehlgeschlagene Builds differenziert. Volle begrenzte Rezeptindex-Suche statt Abbruch nach Namenshinweisen. 0.1.120 Windows 48265856817: 381 Tests und Update-Marker PASS; Linux PASS; Android ARM64/Host PASS, x86-64 Maven HTTP 429. Keine Aussage über die gewünschte Soll-Konfiguration oder bewusst paketfreie Repositories ohne Nutzerfestlegung. 0.1.121 CI/Live-Gerät offen; Android-Anpassung weiterhin offen.

### 0.1.122 – Soll-Ist-Konfiguration

Optionale projekt-/kontobezogene lokale Erwartungen im vorhandenen QSettings, ohne bestehende Projektprofile zu ändern. Name, kanonisches PPA owner/name, Serie und optional Basisbranch bzw. nur GitHub. Explizite Übernahme bestätigter Ist-Ziele als Vorlage. UI meldet Soll-Abweichungen getrennt vom Buildstatus, unvollständiger Index/Lesefehler bleiben offen. Keine Remote-Mutation oder neue Freigabesperre. AGENTS unverändert, Desktop-CI/Geräteabnahme und Android-Parität offen. Zusätzliche Rezeptquellen und vollständige syntaktische Rezeptvalidierung nicht Bestandteil dieses Slices.

### 0.1.123 – Projektprüfung bleibt bei 2/9 stehen (Gerätefeedback 0.1.121)

Screenshot zeigt 2/9 Quellen, dritte Quelle Image-Nex noch nicht geprüft. Codebeleg: 0.1.121 aktiviert vollständige begrenzte Kontosuche pro Repository, Teilinventare werden nicht global gecacht, zusätzlicher Fallback kann erneut suchen. Projektauftrag verwendet nun einen einzigen gemeinsamen Index auch bei Teilergebnis, mit Priorisierung aller ausgewählten Namen; kein Fallback-Vollscan pro Quelle. Nur vollständige Suche kann fehlendes eigenes Basisrezept belegen. Fortschrittsanzeige nennt Quelle/Rezept. Bestehende PPA-/Soll-Ist-Funktionen erhalten. Einzelne Provider-Aufrufe bleiben den vorhandenen Timeouts unterworfen; genaue Ursache der konkreten Wartezeit und Windows-Live-Abnahme noch nicht verifiziert. Regressionstests für Teilindex, einmalige Worker-Suche, Fehlerfortsetzung. AGENTS unverändert.

### 0.1.124 – Konkrete Rezeptdiagnose bei unvollständiger Paketprüfung

Basis-Ref, GitHub-Ref, Import-Ref und Zielprüfung werden unabhängig vom Buildstatus unterschieden. Bekannte Rezept-/Ubuntu-Ziele bleiben bei einem fehlgeschlagenen Ref-Abruf erhalten; Transportfehler benennen die betroffene API-Phase. Identitätsabweichungen konkret melden. Keine zusätzlichen Abfragen, kein neues Dashboard, kein neuer Schreibpfad. Regressionen ergänzt; CI und Geräteabnahme noch offen. Weitere Rezeptquellen und vollständige syntaktische Rezeptvalidierung bleiben offen.

### 0.1.125 – Dashboard als geführtes Kontroll- und Korrekturzentrum

Maintainer-Ziel: Alle ausgewählten Projektquellen und deren Paketierungsziele korrekt zuordnen und aktuell halten; konkrete Ursachen und gezielte Korrekturen direkt vom Projekt-Dashboard erreichen. Buildfehler per Klick einsehbar. Das bestätigte projektorientierte Bedienkonzept bleibt erhalten.

- [x] Implementiert: beobachtete Fehlerreferenzen je Ziel getrennt vom letzten erfolgreichen Build; direkter Einstieg in vorhandenen Log-Viewer, Auswahl bei mehreren fehlgeschlagenen Builds, Build-Details bei fehlendem Log, Rezept-Historie bei nicht bestätigtem Fehlerlink. Keine zusätzlichen Abfragen bei der Projektprüfung.
- [ ] Praktische Abnahme: Klick auf konkreten fehlgeschlagenen Build der richtigen Serie, Log sichtbar; mehrere Architekturen und fehlende Logs prüfen.
- [ ] Geführter Korrekturpfad aus fehlender/falscher Zuordnung, Rezept-/Importfehler, Ziel-/Branch-Abweichung, Buildfehler oder veraltetem Paket; bestehende Assistenten/Editoren/Retry-/Update-Aktionen gezielt vorbefüllen, danach betroffene Zeile erneut prüfen.
- [ ] Zusätzliche Rezeptquellen und vollständige syntaktische Rezeptvalidierung; Android-Parität und Geräteabnahme.

0.1.125 CI und Live-Abnahme offen. Keine automatische produktive Mutation.


### 0.1.126 – Direkte Korrektureinstiege (IMPLEMENTED)

Bestätigte Zuordnungslücke → bestehender Paketassistent mit exakter Dashboard-Quelle; Teilprüfung → erneute Prüfung; beobachteter Rezeptfehler/Soll-Abweichung → bestehender Rezepteditor. Build-Log-Einstieg bleibt erhalten. Nach Schreibversuch gezielter erneuter Vergleich der betroffenen GitHub-Quelle; Kontoinventar wird weiterhin einmal gelesen. Keine neuen Remote-Schreibpfade. Regression für Aktionsauswahl ergänzt; CI/Windows-Runtime/Live-Abnahme offen. Weitere Rezeptbestandteile, gezieltere Inventarvermeidung, Sammelaktualisierung und Android-Parität offen.


### 0.1.127 – Projekt-Sammelaktualisierung und gezielter Readback (IMPLEMENTED)

Sammelaktion aus vorhandenen bestätigten Zielständen mit bestehender Mehrfachauswahl/Batch-Owner; nach Einzel- oder Sammelschreibversuch bekannte Rezeptidentitäten gezielt erneut lesen, bei Neueinrichtung weiter Kontoinventar verwenden. Teilinventar bewahrt vorherige Rezeptziele explizit veraltet ohne alte Schreibfreigabe. Regressionen für Known-Index und Veraltet-Merge ergänzt. Windows/Linux/Android CI und Live-Abnahme offen. 0.1.124 Android ARM64 Job 148197166303: Maven Central HTTP 429 bei Gradle-Abhängigkeiten; x86-64/Host erfolgreich. Keine neue CI-Sperre und keine ungeprüfte Mirror-Umstellung.


### 0.1.128 – Kontextbezogene Buildfehler-Korrektur (IMPLEMENTED)

Tatsächlicher Fehlerlog → Kontext (Quelle, PPA, Serie, Architektur), Fehlerstellen-Suche, vorhandene Build-Details/Retry, Rezepteditor, GitHub- und PPA-Navigation. Falls Log nicht abrufbar, einmaliger lesender Fallback auf den beobachteten Build. Expliziter Retry/Abbruch bleibt im bestehenden Change-Build-Owner; nach Versuch gezielter Rezept-Readback. Keine behauptete Ursachenklassifizierung. Regression für exakte Build-Identität und Projektkontext ergänzt. Weitere Rezeptbestandteile, Soll-Prefill, dauerhafter Publikationsverlauf und Android-Projektparität offen. CI und Live-Abnahme offen. 0.1.126 Linux 48278926224: 393 Regressionstests PASS, Paketbau und installierter Fenster-Smoke PASS.

### 0.1.129 – Soll-Prefill und Ubuntu-Zielkorrektur (IMPLEMENTED)

Eindeutige explizite Soll-Vorgaben als Assistentenvorschlag; PPA und Serien nur aus geladenen Optionen. Beobachtete Soll-Abweichung am Rezept auch bei abweichendem Ziel anklickbar. Daily-/Serieneditor aus Rezepteditor; gezielter Readback nach Änderungen. Setup-Versuch invalidiert vorhandenen Discovery-Cache. Mehrdeutige Soll-Rezepte, zusätzliche Rezept-Refs, dauerhafter Publikationsverlauf und Android-Parität bleiben offen. CI und Live-Abnahme offen.

### 0.1.130 – Begrenzter Rezeptkomponentencheck (IMPLEMENTED)

Gezielt beim Laden des vorhandenen Rezepteditors Format-/Versionskopf und zusätzliche Launchpad-Git-Refs für merge/nest/nest-part prüfen. Keine Ausführung, keine externen Requests, keine neue Prüfung in jedem Dashboard-Scan. Komplexe Revisionen und Netzwerkfehler bleiben offen; vollständige Versionsauswertung und tatsächliche Build-Provenienz nicht behauptet. CI/Live-Abnahme offen.

### 0.1.131 – Paketkette und persistenter Build-Auftragsbeleg (IMPLEMENTED)

Pro Ziel getrennte Nachweise für GitHub, Import, beobachteten Recipe-Build, Basiscommit, Quellpublikation und Binär-Build. Lokaler Buildbeleg im bestehenden SQLite-Cache pro exakter Identität; kein Erfolgsnachweis und keine erneute automatische Mutation. Paketketten-Dialog bietet gezielte Prüfung und bestehende Detailansichten einschließlich exakt beobachteter Binärpublikationen im eigenen PPA. Automatische gezielte Beobachtung, vollständiger Binärpublikationsnachweis und Android-Parität offen. CI/Live-Abnahme offen. 0.1.130 Windows 48281535956/Linux 48281536204 erfolgreich; Android 48281535663 ARM64 fehlgeschlagen, x86-64/Host erfolgreich.

### 0.1.132 – Optionale gezielte Paketverfolgung (IMPLEMENTED)

Projekt-Dashboard bietet aus/60/120/300 s, standardmäßig aus. Je Tick eine bekannte GitHub-Quelle mit laufendem Import/Build bzw. offenem lokalem Buildbeleg, fair rotierend; vorhandener Worker/Recipe-Index, keine erneute Kontoinventarsuche und keine Mutation. Unvollständige Prüfung erhöht Intervall, UI-/Account-Wechsel und laufende Aufträge respektiert. Regression der Kandidatenauswahl ergänzt. Persistente lokale Belege sind kein Beweis des Remote-Erfolgs. Vollständiger Binärpublikationsnachweis, weitere tatsächliche Fehlerdiagnose und Android-Projektparität offen. CI und Live-Abnahme offen.

### 0.1.133 – Binärpublikation getrennt vom Build (IMPLEMENTED)

Nach manifestbestätigtem aktuellem Quellpaket und erfolgreichen Binär-Builds begrenzte Abfrage der tatsächlichen verwandten Binärpublikationen. Dokumentierte devel API: https://api.launchpad.net/devel/ (source_package_publishing_history.getPublishedBinaries, binary_package_publishing_history). Exakte Ziel-/Quell-/Buildbeziehung prüfen, bei fehlender Publikation oder Pending weiterhin beobachten; Fehler und Limit bleiben unbestätigt. Kein vollständiger Nachweis aller erwarteten Binärpakete/Architekturen; bestehende paginierte Publikationsliste bleibt erreichbar. Keine Remote-Mutation. CI/Live-Abnahme offen.

### 0.1.134 – Exakter Build-Auftrag und Readback (IMPLEMENTED)

Lokaler angenommener Build-Beleg wird anhand der exakten Linkidentität mit beobachteter Recipe-Historie verbunden, sonst gezielt im vorhandenen read_build-Adapter gelesen (Archiv/Serie prüfen). Aktueller Remote-Stand und ursprünglicher Auftrag bleiben getrennt. Paketkette öffnet den angeforderten Build. Ältere Fehler beenden nicht fälschlich die Beobachtung neuer Aufträge. CI/Live-Abnahme offen; keine automatische Mutation. 0.1.131 Windows/Linux PASS, 0.1.132 Linux PASS. 0.1.130 Android ARM64 erneut Maven Central HTTP 429; Host/x86-64 PASS.

### 0.1.135 – Sichtbarer Prüfverlauf (IMPLEMENTED)

Gerätefeedback 0.1.134: neun Zeilen wirken während der initialen Rezeptinventur inaktiv. Tatsächliche Leseschritte bereits in der Inventur und anschließend pro Quelle/Rezept/Ziel über bestehenden Worker-Signalpfad ausgeben. Fortschrittsbalken zählt vollständig bearbeitete Quellen; aktive und wartende Zeilen sichtbar. Keine zusätzliche Netzabfrage, kein Parallelscan, keine Remote-Mutation. Regression für Reihenfolge und scoped Phase-Events. Konkrete Wartezeit und Windows-Live-Abnahme offen.

### 0.1.136 – Messbarer Prüfverlauf und vermiedene Doppelabrufe (IMPLEMENTED)

Lokale Laufzeit des Schritts und Gesamtauftrags einschließlich Worker-Wartezeit sichtbar; keine Schätzung. Vorhandener bestätigter Basisbezug der Projekt-Inventur führt direkt zu refresh_page/review_recipe ohne doppelten team_recipe_status-Vorlauf; eigentliche Identitätsprüfung bleibt erhalten. Regressionen ergänzt. Live-Laufzeit und CI offen.

### 0.1.137 – GitHub-Lesekonto, HTTP-Diagnose und Importstatus (IMPLEMENTED)

Gerätebefund: direkte Launchpad-Konto-/Rezept-/Import-/Build-API und GitHub-Vergleich erfolgreich; vdr-suite-daily main GitHub 128 Commits voraus, Noble/Resolute bestätigt. Projektworker verwendet vorhandene bestätigte GitHub-Anmeldung für Paket-GitHub-Reads, keine Token-Persistenz, öffentlicher Zugriff weiterhin möglich. HTTP-Limit/Auth-/Timeout-Diagnose sichtbar. Historischer Buildfehler verdeckt bestätigte Importaktualisierung nicht mehr. Kein Nachweis, dass ein Rate-Limit die Geräteprobleme ausgelöst hat. CI und Live-Abnahme offen.

### 0.1.138 – Windows-Update-Freigabe: Regression korrigiert (IMPLEMENTED)

Maintainer meldet fehlendes Windows-Update. Runs 48288192699 (0.1.135), 48288596332 (0.1.136), 48291583551 (0.1.137) jeweils Installer vorhanden, Regression FAIL (zwei veraltete Desktop-Failure-Navigation-Fixtures), Start/Upgrade PASS, Ready-Marker übersprungen. 0.1.137 413 Tests. Fixtures bilden tatsächlichen Projekt-/Rezept-/Archiv-/Serien-/Build-Kontext ab; prüfen exakte Weitergabe und Verwerfung bei Projektwechsel. Keine Änderung der bestehenden Freigabebedingung. CI und Geräteupdate offen.

### 0.1.139 – Wiederholte Vollprüfung und Prüfprotokoll (IMPLEMENTED)

Gerätefeedback: nach etwa 200 Sekunden Prüfung erneuter Start. Nachgelagerte GitHub-Probe kann bislang home_pending setzen und die Projektidentität ändern. Anonyme Beobachtungen bleiben bei späterer Bestätigung erhalten; Wechsel bestätigter Konten bleiben isoliert. Wiederöffnung eines bereits beobachteten Projekts ohne Vollscan, Startprobe vor Projektauftrag sofern Worker frei. Sichtbares kopierbares begrenztes Sitzungsprotokoll mit gemessenen Phasen, API-Fehlern und Zielergebnissen. Keine zusätzlichen API-Aufrufe, keine Remote-Mutation. CI/Live-Abnahme offen.

### 0.1.140 – Projektstart ohne vollständiges PPA-Inventar (IMPLEMENTED)

Gerätefeedback: lange Wartezeit auf freien Worker. Produktstart mit ausgewählten Projektquellen trennt nichtinteraktives Launchpad-Resume von der kontoweiten PPA-Liste; PPA-Liste erst bei Bedarf oder explizitem Refresh. GitHub-Identität weiterhin prüfen, Auftrag beim tatsächlichen Dispatch mit bestätigtem Actor versehen. Warteschritt konkret benennen und protokollieren, wartenden Auftrag abbrechbar. Bestehender Einzelworker/Adapter, keine parallelen Abfragen oder Remote-Mutation. CI und reale Laufzeit offen.

### 0.1.141 – Windows-Update-Erkennung und korrekter CI-Status (IMPLEMENTED)

Windows 0.1.140, Run 48294929854, Head 054f4ce: 416/417 Regressionen; Start/Upgrade/Neustart und Profilerhalt PASS. Test der Projektquellen-Auswahl erwartete den alten Aufruf ohne resume_wait=False; Fixture an tatsächlichen Vertrag angepasst. Bestehende getrennte Paketierung und Smoke-Tests laufen weiterhin, der abschließende Bericht meldet einen echten Regressionstestfehler als Workflow-Fehler. Keine Änderung der Ready-Marker-Bedingung oder Installer-Verifikation. Neue CI und Geräteupdate offen.

### 0.1.142 – Windows-Workflow-Parserfehler (IMPLEMENTED)

Windows 0.1.141 Run 48302347102, Head 416fc33: 417/417 Regressionen, Installation, Upgrade 0.1.139 → 0.1.141, Neustart und Profilerhalt PASS; Ready-Marker 16283727605 vorhanden. Abschließender Bericht FAIL durch PowerShell-Parserfehler (==). Updater verlangt weiterhin erfolgreichen Workflow-Abschluss. Fehlerbedingung jetzt als nativer Actions-if eines separaten Abschlussschritts, kein Shell-Vergleich; Bericht und Freigabe unverändert. Neue CI und Geräteupdate offen.

### 0.1.143 – Bedarfsgesteuerte PPA-Liste bei Ansichtswechsel (IMPLEMENTED)

0.1.142 Windows 48305892722, Linux 48305892987, Android 48305892784 PASS; Windows-Ready-Artefakt 16286585564 vorhanden, Geräteupdate nicht bestätigt. Bei Navigation während des Start-Resume kann ein vorgemerkter PPA-Abruf durch einen Detailauftrag ersetzt werden; der Deferred-Marker wird erst beim tatsächlichen Dispatch verbraucht. Gleicher vorgemerkter oder laufender Abruf wird wiederverwendet, letzter PPA-Ansichtswunsch berücksichtigt. Zwei fokussierte Qt-Navigationsregressionen ergänzt; keine neue API oder Parallelabfrage. Neue CI und reale Laufzeit offen.

### 0.1.144 – LPD.8.DND erster plattformübergreifender Testbuild (IN_PROGRESS)

Desktop Drag & Drop und Button, gemeinsame exakte Paketierungsplanprüfung, direkte und explizit getrennte Packaging-Quellen, persistente automatische Fortsetzung und Android-/Tablet-Buttonpfad implementiert. Vorhandene manuelle Assistenten bleiben erhalten. Neue Regressionen hinzugefügt. Touch-Drag, vollständige visuelle/Live-Abnahme, Testausführung und CI für 0.1.144 noch NOT_VERIFIED; kein produktiver Launchpad-Schreibvorgang. Version koordiniert angehoben, bestehende Build-/Update-Regeln unverändert. Keine DONE-Markierung.


### 0.1.144 – CI-Evidenz und nächste Abnahme (2026-12-09)

Testkandidat unverändert: `664d237b02b55733c903f1bf4102ddfe91f68bc8`.

| Nachweis | Ergebnis |
| --- | --- |
| Windows #128, [48365338901](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48365338901) | PASS: Regression, Installer, installierter Start, Upgrade/Neustart; Ready-Artefakt 16314193646 |
| Linux #108, [48365339007](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48365339007) | PASS: Regression, DEB, installierter Start, Secret Service |
| Android #122, [48365338919](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48365338919) | PASS: Host-Regression, QML-Start, ARM64/x86_64 APK und Emulator-Job |
| Android-Direktdownload [48367988301](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48367988301) | PASS: unverändertes signiertes Test-APK, Artefakt 16315761878 |

LPD.8.DND.0–3: IMPLEMENTED, CI am genannten Head PASS; echte End-to-End- und Bedienabnahme noch offen. LPD.8.DND.4: Button-Pfad IMPLEMENTED, Touch-Drag (wo sinnvoll, insbesondere Tablet) offen. LPD.8.DND.5: IN_PROGRESS. Nachfolgende vier fokussierte Contract-Regressionen für erste Builds pro Serie, vorhandene Daily-Builds, ungewisse Buildanforderung, geänderten Branch und HTTP-/Offline-Wiederaufnahme sind ergänzt; ihre Ausführung ist separat NOT_VERIFIED (lokaler Git-DNS-Fehler, PySide6/launchpadlib fehlen). Sie ändern keinen Produktcode; kein neuer Installer oder Versionssprung allein hierfür.

**Nächste praktische Abnahme (Maintainer frühestens 2026-12-10):** zunächst vorhandenes öffentliches Debian-paketiertes Repository auf dem Dashboard auswählen und auf eine konkrete PPA ziehen; Ziel, Branch, Serien, Daily und optional erste Builds kontrollieren; Planprüfung ohne Mutation und Abbruch prüfen. Anschließend nur bei konkret gewolltem Testziel bestätigen, Importfortschritt und exakte Ref-/Rezept-Links beobachten; bei wartendem Import App schließen und neu öffnen. Build-Annahme, tatsächliches Ergebnis und Veröffentlichung getrennt prüfen. Android/Tablet: derselbe Ablauf über Button, einschließlich Auftragsliste. Keine produktive Testmutation durch den Agenten.

**Weitere Reihenfolge:** (1) fehlende Contract-/UI-Fälle und Touch-Bedienung ergänzen, tatsächliche Fehler aus der Geräteabnahme beheben; (2) LPD.8.DND abschließen und bestehende paketbezogene Refresh-/Publikationsnachweise und Laufzeit/Bedienkomfort vervollständigen; (3) LPD.8c allgemeine Funktionsabnahme und LPD.8d Distribution/Signierung weiterführen; (4) LPD.AI.0 Anbieter-/Schnittstellenevaluation vor optionalem KI-Assistenten, ohne Abhängigkeit der manuellen Kernabläufe. LPD.AI bleibt PLANNED. Release 1.0 setzt nachgewiesene Kernabläufe und Geräteabnahme voraus, kein erfundenes Datum.

### 0.1.145 – Android-Dashboard: Gerätefeedback 0.1.144 (2026-12-09)

Bedienabnahme 0.1.144 FAIL laut Maintainer: Startseite entspricht nicht der freigegebenen Gestaltung; verschachtelte lange Karten, doppelte Aktionen, abgeschnittener Update-Button und wiederholte technische Detailtexte. Erste gezielte Korrektur: kompaktere Projekte, direkt bedienbare Statuskacheln, reduzierte Vorschauen, Team-Details aufklappbar, doppelten Prüf-Einstieg entfernt, Paket-Commit/Version/Diagnose hinter Details, eine primäre Paket-Einrichtung mit automatischem Plan und manuelle Alternative in Details; vorhandene Paketziele zeigen zusätzliche Einrichtung nur in Details. Keine Änderung der Remote-Adapter. Original freigegebenes Mockup in diesem Kontext nicht verfügbar; exakte Designparität und Geräteabnahme bleiben OFFEN. QML-Regression ergänzt; CI/Runtime NOT_VERIFIED. LPD.8.0 hat Vorrang vor neuen Funktionen.

### 0.1.146 – Android-Startseite anhand wiedergefundener Designreferenz (2026-12-09)

0.1.145 Head 50b6683: Windows 48414267774 und Linux 48414268358 PASS. Android 48414268109: ARM64/x86_64 APK und Emulator PASS, Host 147/148 Regressionen; QML-Navigation erwartet alten Request inspect statt setup_options (Job 148697918503). Erwartung an tatsächliche automatische Einrichtung korrigiert, keine Tests entfernt. Wiedergefundene generierte Vorlagen „Launchpad App Projektübersicht.png“ (mobile Einzelansicht) und „Launchpad App: UI-Konzeptübersicht.png“ (Varianten). Erstere als aktuelle Arbeitsreferenz: Hero, zwei farblich getrennte Provider-Kacheln, drei kompakte Statuschips, gemeinsame Vorschau mit maximal zwei echten Einträgen je Provider, eine primäre Prüfaktion; lokale Projektverwaltung auf Ressourcen-Seite, Team- und PPA-Optionen aufklappbar, vorhandene Navigation erhalten. Keine Mockdaten oder neue Remote-Operation. Ungeprüfte und unvollständige Bestände bleiben gekennzeichnet; Prüfaktion bezieht sich auf eigene Rezepte, nicht auf ungetestete globale Vollinventur. Exakte Zuordnung zur historischen Auswahl und visuelle Geräteabnahme noch offen. 0.1.146 CI NOT_VERIFIED.

### 0.1.147 – Kompakte mobile Paketliste

0.1.146 Android Host 148/148 Regressionen und QML-Start PASS (48424234394, Job 148733409013); Linux 48424234413 PASS; übrige Jobs zum Zeitpunkt der Änderung noch laufend. Paketliste nach Designreferenz A2: mehrere beobachtete Ziele werden in genau einer kompakten PPA-/Zielzeile zusammengefasst, alle einzelnen Zielzustände, Versionen, Commits und Diagnosen bleiben nach Aufklappen sichtbar. Kein Zusammenführen von Providerzuständen oder Änderung der Schreiblogik. Einzelziel zeigt weiterhin Importrelation und optional beobachtete PPA-Version; Projektstatistik und zusätzliche Projektaktionen hinter bestehende Optionen verschoben. QML-Regressionsfall mit vier Zielkombinationen und Auf-/Zuklappen ergänzt. Neue CI/Geräteabnahme NOT_VERIFIED; exakte Mockup-Parität bleibt offen.

### 0.1.148 – Sichtbare Paketierungsfortschritte (2026-12-10)

Maintainer-Gerätefeedback 0.1.147: schneller Paketierungsablauf positiv, Statusmeldungen zu unscheinbar; Screenshot zeigt bestätigte Projektanlage, unbestätigte Importanlage, weitere Schritte ausstehend. Android stellt Journalzustände und einzelne Schritte strukturiert mit Fortschrittsbalken, Farben, Text und technischen Links auf Wunsch dar. Buildannahme nicht mit Bauerfolg verwechselt; kein zweiter POST. Keine Live-Provider-Mutation durch Agenten. Neue Regression, CI und Geräteabnahme offen. Importanlage des konkreten Auftrags nicht durch Screenshot bestätigt.

### 0.1.149 – Quell-/PPA-zentrierte mobile Paketkarten

Maintainer-Korrektur: GitHub-Quellname als Titel, tatsächliche Launchpad-Ziel-PPA (z.B. vdr-suite-daily), nicht Rezeptname, als Ziel. Bestehende geprüfte Rezept-/GitHub-Zuordnung verwenden; vor Prüfung Quelle ausdrücklich unbestätigt und Rezept als identifizierender Fallback. Kein zusätzliches Inventar/HTTP; interne Rezeptidentität und Mutationen unverändert. QML-Regression ergänzt; CI/Gerät NOT_VERIFIED. Bestätigte Quellzuordnung ist in diesem Slice auf die laufende Paketprüfung begrenzt; keine neue persistente Zuordnung.

### 0.1.150 – Buildlog direkt erreichbar

Maintainer-Gerätefeedback: Builddetails müssen einen sofort sichtbaren Buildlog-Zugang und Kopierfunktion bieten. Bestehende Navigation, öffentlicher Logreader und Clipboard wiederverwendet; direkter Header-Button nur bei tatsächlich beobachteter Log-URL. Logtext kopieren prominent, bei 2-MiB-Grenze ausdrücklich Vorschau, vollständiger Export/Link erhalten. Contract- und QML-Regressionsfall mit Zwischenablage ergänzt. CI und Geräteabnahme NOT_VERIFIED.

### 0.1.151 – Scrollposition bei Updateprüfung

Maintainer-Gerätefeedback: Scrollsprünge beim Start und Ergebnis einer Updateprüfung in Konten. Kontenformular aus leerem, dynamisch höhenveränderlichem ListView-Header in eigenständigen Flickable verlagert; nur Navigation setzt Position zurück, Statusänderungen nicht. Bestehende Update-/Auth-Adapter und Sicherheitsregeln unverändert. QML-Regression prüft Position während laufender Prüfung sowie bei current/available (bei kleinerem Inhalt begrenzt auf Scrollbereich). Andere Seiten behalten vorhandene Navigation; geräteweite Scrollsprünge separat prüfen. Ursache aus Struktur abgeleitet, Geräte-Reproduktion und CI NOT_VERIFIED.

### 0.1.152 – Android-Start stabilisieren

0.1.147 letzter vollständig erfolgreicher Android-Run 48425009148; 0.1.148–150 abgebrochen, 0.1.151 Run 48476338049 FAIL. Host-Job 148912827664: 148/150 Tests, QML-Parserfehler (Unexpected token version number), beide APK-Jobs PASS, Emulator-Job 148916180516 zusätzlich JNI_OnLoad-Fehler. Reservierten import-Schlüssel im Setup-Schritt-Label durch String-Switch ersetzt; Parserkorrektur noch nicht durch neue CI verifiziert. Emulatorfehler separat offen. Windows/Linux 0.1.151 PASS. Keine abgeschwächte Freigabe und keine weiteren Features bis stabiler Testkandidat. Danach Geräteabnahme der Status-/Quell-/PPA-/Log-/Scroll-Fixes und vollständige Paketierung mit Importreadback, Rezept und Build. 

### 0.1.153 – Phase A: klare Symbole, Builddetails, ruhige Readbacks

Maintainer-Freigabe Phase A. 0.1.152 Head 2c5be5c: Windows 48479935669, Linux 48479935581 und Android Host-Job 148924754269 PASS; APK/Emulator separat nachweisen. Phase A ergänzt vorhandene Canvas-Glyphen für Refresh/Check/Clock/Alert (kein Fremdicon, keine Font-Abhängigkeit), kompakte Builddetail-Zusammenfassung aus bereits vorhandenen Detailfeldern, technische Details optional, direkte Log-/Kopierpfade unverändert. Automatische Setup-Polls zeigen keinen globalen Beschäftigungsbalken; Auftrags-Details an persistente Job-ID statt Revision binden. Bestehende Command-Slot-Synchronisierung bleibt; keine zusätzliche API-Abfrage. QML-Regression für Glyph und Builddetails ergänzt; neue CI/Gerät NOT_VERIFIED. Weitere Scrollsprünge in Paketlisten, persistente Quellzuordnung und vollständige Geräteabnahme bleiben offen.

### 0.1.154 – Phase A: stabile Detailidentität und lokale Statusmeldung

Bei gezielter Aktualisierung derselben Ansicht bleibt die fachliche Identität einer Paketkarte bzw. eines Setup-Auftrags erhalten; echte Navigation bekommt neue View-Epoch. Aktionsrevision bleibt Sicherheits-/Frischevertrag, unverändert. Setup-Poll-Lesefehler werden auf der Auftragsseite statt als allgemeine Kommandofehler angezeigt. Ausgeblendete Builddetails lösen keine falsche Leerlistenmeldung aus. Regressionen ergänzt; CI und Geräteabnahme offen. Keine vollständige Scrollstabilität aller Ansichten behauptet. Nächster Abnahmepunkt: vollständig grüner Android-Build einschließlich Emulator und Direktdownload; anschließend Gerätefeedback für 0.1.148–154 gemeinsam. Keine neuen Gates.

#### 0.1.154 – CI-Nachweis und Testfixture-Korrektur

Head 334114d: Windows [48481142742](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48481142742) PASS, Linux [48481142680](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48481142680) PASS, Android [48481142594](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48481142594): ARM64/x86_64 APK und Emulator PASS, Host 149/150 FAIL. Host-Log 148928888571: unvollständiges SimpleNamespace im Builddetail-Test ohne can_retry/can_cancel führt zu AttributeError beim Lesen der QML-Zeilen. Beide Buildlog-Testfixtures auf den produktiven BuildDetails-Datentyp umgestellt. Keine Produktänderung, kein Versionssprung, keine abgeschwächten Tests oder Freigaben. Neue CI separat NOT_VERIFIED; Geräteabnahme bleibt offen. Der frühere Emulatorfehler wurde in diesem Run nicht reproduziert.

#### 0.1.155 – Phase A: Detailzustand unabhängig vom ListView-Delegate

0.1.154, Head `23b9d6799b6ba9a15bdf07d2ba9aa8632e96b39a`: [Android #133 / 48487062874](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48487062874), alle vier Jobs PASS (12 gemeinsame Tests, 150 Mobile-Regressionen, QML-Start, ARM64/x86_64 APK und Emulator). Direktdownload-Freigabe und Geräteabnahme separat offen.

0.1.155: Der bisherige Detailzustand lag im wiederverwendeten Delegate und ging beim Filtern oder Recyceln verloren. Aufklappzustand jetzt im QML-Ansichtskontext anhand vorhandener exakter Paket-/Auftragsidentität und viewEpoch; beim Navigations-/Seitenwechsel verwerfen. Build-Technikdetails bei neuer viewEpoch zurücksetzen. Aktionsrevisionen und Schreibberechtigungen unverändert. QML-Regression für Filterwechsel, Wiedererscheinen und Isolation zwischen Paketen/Kontexten erweitert. Lokaler Qt-Test nicht ausführbar (PySide6 fehlt); CI und Geräteabnahme NOT_VERIFIED. Scrollstabilität bei dynamischen Headern, dauerhafte belegte Quellzuordnungen und übrige Phase-A-Geräteabnahme weiterhin offen.

#### 0.1.156 – Phase A: Update-Scrollposition und beobachteter Paketstatus

Gerätefeedback: Scrollsprung bei „Nach Updates suchen“ weiterhin vorhanden; bisherige 0.1.151-Regression löste den Button nur programmatisch aus und wiederholte die Prüfung nicht mit vorhandenem Kandidaten. Update-Ansicht verankert die Position am tatsächlichen Button über Status- und Layoutänderungen, manuelles Scrollen und Navigation lösen die Verankerung. QML-Regression mit echtem Mausereignis, Wiederholungsprüfung und Kandidatenentfernung. Exakte Ursache des Android-Gerätefehlers weiterhin nicht nachgewiesen. Paketkarten zeigen beobachteten Recipe-Buildstatus, getrennten Binär-Build-/Publikationsstand und direkten Einstieg in vorhandene Builddetails samt Log (wenn verfügbar); exakte beobachtete Recipe-/fehlgeschlagene Binär-Buildreferenzen mit aktueller Revision geprüft. Keine Veröffentlichung aus Build-Erfolg ableiten; kompakte Mehrziel-Zusammenfassung und Build-Historie bleiben. 0.1.155 Windows/Linux PASS, Android Host/x86_64 PASS, ARM64 FAIL (Maven Central HTTP 429, Job 148954162110), Emulator SKIP. 0.1.154 Direkt-APK Run 48488633868 PASS. Neue CI und Geräteabnahme NOT_VERIFIED; kein neuer API- oder Schreibpfad.

#### 0.1.157 – Phase A: Einrichtung ohne manuelle Pfade

Gerätefeedback 0.1.156: kein bestätigter Import; manuelle Launchpad-Zuordnung statt intuitiver Wiederaufnahme. Ursache im UI: konkurrierende manuelle und automatische Wege, unbekannter Status ohne Repository-Link nicht als einrichtbar behandelt. Normale Paketkarte bietet „Paket einrichten / fortsetzen“; technische Pfade und manueller Assistent nur in Repository-Werkzeugen. Unvollständige Prüfung ohne Ziel darf einen lesenden Einrichtungsplan öffnen, nie unbestätigt schreiben. Im vorhandenen Worker exakt passende nicht abgeschlossene Journalaufträge zuerst anzeigen und vorhandene Fortsetzungs-/Readback-Logik nutzen, andere Pakete ausblenden; bei Konflikt/Abbruch kann ein neuer Plan geprüft werden. Keine Änderung der Autorisierung oder der einmaligen POST-/Readback-Verträge. Tatsächlicher Remote-Fehler des gezeigten Auftrags nicht belegt; Geräteabnahme offen. 0.1.156 Android 48494835638 alle vier Jobs PASS nach Maven-429-Wiederholung, Windows/Linux PASS, Direkt-APK 48503999784 PASS (Artefakt 16382076065). 0.1.157 neue CI NOT_VERIFIED.

0.1.157 CI 48505876713: Windows/Linux und beide Android-APKs PASS; Host 150/151 FAIL (Job 149011502133). QML-Szenario hatte Repository-Werkzeuge zur Scope-Auswahl explizit geöffnet und anschließend normale Sichtbarkeit bei weiterhin geöffneten Werkzeugen erwartet. Test schließt Werkzeuge vor normaler Paketkartenprüfung und prüft nach erneutem Öffnen auch die erweiterte Sichtbarkeit; Produkt unverändert, keine Tests entfernt oder abgeschwächt. Neue CI NOT_VERIFIED, Geräteabnahme offen.

#### 0.1.158 – Phase A: nachvollziehbare Paketprüfung

Gerätefeedback 0.1.157: Paketliste zeigt nur „Wartet“/„Wird geprüft“ und anschließend Fehler. Android ReadJob war nicht an vorhandenen package_read_progress-Callback angebunden; nun echte Lesephasen per Signal an aktuellen Paket-/Revisionskontext. Kompakte ortsfeste Fortschrittsanzeige außerhalb der Liste mit Anzahl, aktuellem Paket, Phase und Abbruch; Karte zeigt letzten beobachteten Stand getrennt von laufender/ausstehender Prüfung, unvollständige Prüfung mit belegter Diagnose. Akzeptiertes Kartenlayout beibehalten. Keine weiteren Providerabfragen, keine veränderte Schreiblogik. Regression für Worker-Signal und QML-Anzeige ergänzt. Ursache der gemeldeten Geräte-Abfragefehler weiterhin NOT_VERIFIED; neue CI offen. 0.1.157 Testkorrektur Android Run 48507379230 PASS.

#### 0.1.159 – Phase A: Windows-Projektübersicht entlasten

Gerätefeedback: Windows-Einrichtung für vdr-plugin-suiteosd zeigt bestätigtes Projekt, Import, Branch und Rezept im PPA vdr-suite-daily (noble/resolute), keine Build-/Publikationsabnahme. Android-Einrichtung laut Maintainer nicht erfolgreich, zuvor ServerNotFoundError bei Paketabfragen; genaue Ursache offen. Keine Gleichsetzung lokaler Einrichtungsjournale mit Remote-Zustand. Windows-Übersicht trennt Pakettabelle (Standard), Einrichtung und Aufträge in drei Reiter; Repository-Auswahl ersetzt vorübergehend die Reiter, statt die Tabelle zusammenzudrücken. Auftragsanzahl sichtbar, bestehende Funktionen und Polling unverändert. Offscreen-Regression für sichtbare Bereiche und Navigation ergänzt. CI und Geräteabnahme NOT_VERIFIED. Kein Android-Fix behauptet.

#### 0.1.160 – Phase A: erste Builds standardmäßig beauftragen

Maintainer musste nach bestätigter Windows-Einrichtung vdr-plugin-suiteosd manuell Request build auf Launchpad auslösen. Beide Clients hatten first_build=False als Formularvorgabe. Windows/Linux und Android setzen „Erste Builds anfordern“ jetzt vorausgewählt, weiterhin abwählbar und Bestandteil des explizit bestätigten Plans. Vorhandener Core prüft je Ziel-PPA/Serie bereits beobachtete Builds und verhindert Wiederholung ungewisser POSTs; keine Änderung an Journalen, Autorisierung oder Build-Adapter. Neue Formularregressionen prüfen Standard und Opt-out. Bestehende Aufträge nicht rückwirkend mutieren. Android-Gerätefehler weiterhin offen. 0.1.159 Windows/Linux/Host/x86_64 PASS, ARM64 Maven Central HTTP 429 (149049083699), Emulator SKIP. Neue CI NOT_VERIFIED.

#### 0.1.161 – Phase A: GitHub-Ladezustand und Werkzeugleiste

Windows-Gerätefeedback: GitHub zeigt während Laden leere Quellpaket-Tabelle mit fachfremden Spalten. ResultTable.clear löscht auch Schema-Spalten; GitHub-Listen haben eigenen Lade-/Leer-/Fehlerzustand im Inhaltsbereich, gleiches Query behält vorhandene Daten bei Aktualisierungsfehlern. Seltene Repository-Auswahlaktionen in bestehendes Menüprinzip verschoben. Keine Änderung der Providerabfrage, kein Nachweis eines Netzwerkfehlers aus Screenshot. Offscreen-Regression ergänzt. 0.1.160 Windows/Linux/Host/ARM64 PASS, x86_64 Maven HTTP 429 (149057834153), Emulator SKIP. Neue CI NOT_VERIFIED, Android-Einrichtung weiterhin offen.

#### 0.1.162 – Phase A: Desktop-Tabellenbreite und Lesbarkeit

Gerätefeedback 0.1.159: Launchpad Git und Binärpakete belegen nur einen Teil der Fensterbreite; Versionen trotz freiem Raum abgeschnitten. Gemeinsamer ResultTable verteilt freien Viewport auf fachliche Textspalten, zunächst bis gemessener Inhaltsbreite, danach flexibel. Kleine Statusspalten bleiben kompakt, bevorzugte manuelle Breiten bleiben separat gespeichert; automatisches Layout überschreibt sie nicht. Größere Mindestzeilenhöhe und Schriftuntergrenze. Keine Daten- oder API-Änderung. Offscreen-Regression ergänzt. 0.1.161 Windows/Linux/Host PASS, Android APKs zuletzt laufend; neue CI und native Abnahme offen. Android-Einrichtung weiterhin offen.

#### 0.1.163 – Phase A: Windows-Tabellenregression beheben

0.1.162 Windows Run 48522930512, Job 149070100159: 436/437 Tests PASS, FAIL test_saved_columns_are_per_mode_and_resettable (350 erwartet, 638 erhalten); zusätzlich Qt-Viewport-EventFilter-Fehler bei Objektzerstörung. Linux 48522930473 und Android 48522930505 (Host, beide APKs, Emulator) PASS. Korrektur: explizit geänderte Spalten exakt fixieren, übrige Textspalten weiter flexibel; ältere gespeicherte Breitenvektoren vollständig respektieren, Zurücksetzen stellt Automatik wieder her. EventFilter greift nicht mehr auf zerstörte Tabelle zu; Timer und Fit prüfen Objektlebensdauer. Bestehenden fehlgeschlagenen Test unverändert beibehalten, Regressionen für Legacy-Einstellungen, flexible Restbreite und Teardown ergänzt. Neue CI NOT_VERIFIED; keine Änderung der Gates oder Netzwerklogik.

#### 0.1.164 – Phase A: direkter Buildlog in Desktop-Buildlisten

Gerätefeedback 0.1.163: Dashboard zeigt Failed to build ohne direkten Logzugang. Vorhandene DetailRow.log_url und build_link werden in Dashboard, PPA-Dashboard, Binär-/Rezept-Builds und Quellpaket-Buildkette als eigene Buildlog-Spalte angeboten. Klick öffnet den exakten vorhandenen Log im bestehenden Viewer; ohne URL werden Builddetails neu gelesen, fehlender Log ausdrücklich angezeigt. Account, Query, Ansicht und beobachtete Zeile geprüft; keine URL geraten, kein Retry/Schreibvorgang. Regression auf echtem Desktop-Widget mit zwei Buildversuchen, unabhängiger Zeilenauswahl und veraltetem Kontext ergänzt. 0.1.163 Windows 439/439 PASS, Linux/Android alle Jobs PASS, Direkt-APK 48528078190 PASS. Neue CI und Geräteabnahme NOT_VERIFIED.

#### 0.1.165 – Phase A: Desktop-Dashboard und kontextbezogene Bedienung

Maintainer genehmigt Entfernung der fünf globalen Schnellbuttons und klarere Dashboard-Struktur. Persönlich/Team über vorhandene Arbeitsbereichsauswahl; Paketprüfung/Sammelupdate in Paketansichten, Aktualisierbar/Buildfehler über vorhandenen Paketfilter. Dashboard mit kompakter PPA-Auswahl (bestehende Tabelle bleibt Auswahl-Owner), Projektverwaltung in Übersicht, separater Buildübersicht und Filtern Alle/Wartend-laufend/Fehler-Abhängigkeiten/Erfolgreich. Filter nur auf geladener Seite, Gesamtzähler unverändert vom Server; keine neuen Netzwerkanfragen durch Filter. Direkte Buildlog-Spalte bleibt. Offscreen-Regression für Filter, Zeilenauswahl, PPA-Wechsel und Sichtbarkeit ergänzt. 0.1.164 Windows/Linux/Host PASS, Android APKs zuletzt laufend; 0.1.165 CI/Windows-Runtime NOT_VERIFIED. Phase A offen, Android-Einrichtung weiterhin offen.

#### 0.1.166 – Phase A: Dashboard-Regressionskorrektur

0.1.165 Windows Run 48536069516, Job 149115644280: 440/441 PASS; alter Test test_project_profile_opens_explicit_foreign_ppa_without_account_switch erwartete eingebettete Projektverwaltung sichtbar im Dashboard. Genehmigtes Layout bleibt: Test betätigt sichtbaren Projektressourcen-Menüeintrag für fremde PPA und prüft unverändertes aktives Konto sowie Projektpanel in Übersicht. Zusätzlich korrigiert: set_view desselben Dashboards hebt Filter während Aktualisierung nicht mehr vorübergehend auf; Statusfarben auch in profile_ppa. Regression für Filterstabilität und Status ergänzt. Linux 48536069750 PASS, Android Host PASS, APK-Jobs zuletzt laufend. Neue CI NOT_VERIFIED, Geräteabnahme offen. Keine API-/CI-/Autorisierungsänderung.


#### 0.1.167 – Phase A: kompakte PPA-Auswahl und Build-Filter

Desktop Binär-Builds/Binärpakete verwenden die vorhandene kompakte PPA-Auswahl mit der PPA-Tabelle als einzigem Auswahl-Owner. Wechsel öffnet die aktuelle Ansicht mit ihren bestehenden Filtern; PPA-Verwaltung nur in PPAs / Pakete. Eine Aktualisierungsaktion bei den Filtern statt doppelter Build-Aktion. Rezept-Build-Refresh und direkte Buildlogs unverändert. Offscreen-Regression für Filter, PPA-Wechsel, Rückkehr zur Tabelle und kontextbezogene Aktionen ergänzt. CI und Geräteabnahme NOT_VERIFIED; Phase A bleibt offen. Keine API-, Auth- oder Gate-Änderung.

#### 0.1.168 – LPD.3: Buildlog-Diagnose fehlender Packaging-Dateien

Der bestehende öffentliche Logreader erkennt im geladenen Log explizite dh_install-Dateiwarnungen zusammen mit dem fatalen dh_install-Abbruch (Regression: Launchpad-Build 33860092). Desktop und Android zeigen Anzahl und konkrete Pfade vor dem Logtext, zusätzlich direkter Original-Link. Keine Diagnose aus Warnungen allein, keine zusätzlichen Hintergrundabfragen, keine Schreiboperation. Weitere Fehlerklassen, vollständige Diagnose bei abgeschnittener Vorschau sowie CI-/Geräteabnahme offen.


#### 0.1.169 – Phase A: Quellpakete und Rezepte

0.1.167 Windows 48539497511 und Linux 48539497393 PASS, Android Host PASS, APK-Jobs zuletzt laufend. 0.1.169 nutzt die bestehende lokale Seitensuche auch für Quellpakete und Rezepte; gleicher Query behält Filter beim Refresh, neue Query setzt zurück. Ausgeblendete Auswahl wird verworfen; Zeilenidentität, Pagination und Gesamtzahl der geladenen Seite unverändert. Sammelkopie bleibt explizit auf die gesamte geladene Seite bezogen. Refresh neben Suche, PPA-Erstellung über + PPA statt doppeltem Menüeintrag, bestehende PPA-Verwaltung bleibt. Offscreen-Regressionen ergänzt; neue CI und Geräteabnahme NOT_VERIFIED. Phase A offen, keine API-/Gate-Änderung.

LPD.3 Nachweis 2026-12-10: 0.1.168 Head 43f8a45b302611f63b58685fdfec63d0840d1556: Windows [48540098711](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48540098711) und Linux [48540098607](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/48540098607) Build-/Regressions-/Installations-Smoke PASS. Android 48540098535 cancelled; 0.1.169 Host-Regressionsjob 149131680634 PASS, APK und Geräteabnahme offen. Original öffentliches Buildlog 33860092 mit kopierter Parserfunktion separat lokal geprüft (sechs Fälle PASS); kein lokaler Repository-Checkout, kein Qt verfügbar. Direkte Desktop-/QML-UI-Regression für Anzeige, Pfade, Link und unveränderten Log ergänzt, Ausführung NOT_VERIFIED. Keine Produktänderung oder künstlicher Versionsbump.

#### 0.1.170 – LPD.3: zusätzliche regelbasierte Buildlog-Diagnosen

Bestehende dh_install-Erkennung bleibt erhalten. Der gemeinsame Logreader klassifiziert zusätzlich konkrete Build-Depends-, Compiler-, Linker-, Quilt/patch-, VDR-ABI-, APT-, Test-, Chroot- und Upload-Meldungen. Pro Kategorie bis zu drei unterschiedliche Belegzeilen in Logreihenfolge; keine sichere Ursachenbehauptung aus generischen Exit-Codes, keine KI, kein automatisches Retry. Desktop und Android zeigen die Belege DE/EN, keine zusätzliche Anfrage. Fokus- und UI-Regressionen ergänzt; CI/Windows-/Android-Geräteabnahme NOT_VERIFIED. Die Vorschau bleibt auf 2 MiB begrenzt; außerhalb liegende Ursachen werden nicht diagnostiziert.

0.1.171: Linker-Warnungen/bloße Zitate ohne Werkzeugkontext ausgeschlossen; GNU-Objekt-/Textsektionsbelege, APT-Paketpräfix und pytest-Collection-Fehler ergänzt. Lokal kopierte Parserfunktion: zwölf Positiv- und vierzehn Negativbeispiele, Reihenfolge/Deduplizierung/Beleglimit/DE-EN geprüft; Original-Buildlog 33860092 liefert keine zusätzliche Fehlerklasse. Kein lokaler vollständiger Checkout (DNS), kein PySide6; CI und UI-Abnahme NOT_VERIFIED. Produktfix löst koordinierte Builds aus.

#### 0.1.172 – LPD.3: kontextbezogene Reparaturhinweise

Für alle zehn beobachteten Fehlerklassen werden konkrete Prüfhinweise DE/EN angeboten: Packaging-/Source-Abgleich, Build-Depends, Compiler-/Linker-Konfiguration, Quilt-Patches, VDR-ABI, APT, Tests, Chroot und Upload. Ein aufklappbarer Bereich hält die Logansicht kompakt; direkter Sprung zur erkannten Textstelle nutzt die vorhandene Suche. Vorhandene projektgebundene Build-/Rezept-/GitHub-/PPA-Aktionen bleiben erhalten. Exakte GitHub-Dateilinks erfordern verifizierten Build-Quellstand und Pfad und bleiben hier offen; keine URL-Vermutung, zusätzliche Providerabfrage, Mutation oder automatische Reparatur. Fokussierte Kern-/Desktop-/QML-Regressionen ergänzt; CI- und Geräteabnahme NOT_VERIFIED.

#### 0.1.173 – LPD.3: lesende Paketierungsanalyse

Aus dem ausgewählten fehlgeschlagenen Buildlog explizit startbar, auf Desktop und Android über den bestehenden Worker. Build und Log-URL erneut prüfen; aktuelle PPA-Architekturen/Abhängigkeiten und begrenzte exakte Paketveröffentlichungen als heutige, nicht historische Beobachtung. Recipe-Basischeckout über vorhandene Log-Provenienz; bei eindeutig zugeordneten Binär-Builds exakte Quellversion, Buildzugehörigkeit und Source-Manifest über den bestehenden Manifestreader prüfen. GitHub-Dateien nur an bestätigtem SHA lesen (maximal sechs kleine Textdateien); Beleglinks zum Commit/Datei. Ohne Provenienz keine GitHub-Dateianalyse. Recipe-Nests/Quilt-Ergebnis und APT-Solver nicht nachgebildet. Keine automatische Mutation, keine Diff-Erzeugung oder Übernahme; diese Schritte sowie Geräte-/CI-Abnahme bleiben offen. Fokussierte Tests für Namensextraktion, stale Log und commitgepinnten Dateizugriff ergänzt; Ausführung NOT_VERIFIED. API-Verträge: https://api.launchpad.net/devel/ und https://docs.github.com/en/rest/repos/contents.

#### 0.1.174 – LPD.3: konkrete Reparaturvorbereitung / Diff-Vorschau

0.1.173 Windows Run 48550780904 Job 149166891023: 454/455 Tests, Regression durch neu übergebenen Buildkontext im alten Navigationstest; Installer/Start/Upgrade-Smokes PASS, Update-Markierung nicht erfolgt. Erwartung auf exakte Buildidentität korrigiert, nicht die Produktfunktion zurückgebaut. Linux 48550780952 PASS; Android Host und x86_64 PASS, arm64 Job 149166890920 FAIL wegen Maven Central HTTP 429; Emulator skipped. Keine CI-Änderung. 0.1.174 bietet auf Basis der bestehenden Analyse einen rein lesenden, kopierbaren Unified Diff für drei explizite Header/Paket-Kandidaten (vdr/plugin.h → vdr-dev, openssl/ssl.h → libssl-dev, sqlite3.h → libsqlite3-dev; Ubuntu-Dateilisten als Referenz). Nur nach tatsächlichem Lesen von debian/control am bestätigten Basis-SHA, vorhandenes einfaches Build-Depends-Feld, unveränderte restliche Datei/Constraints. Keine Duplikate, keine Änderung an komplexen Feldern und keine Ableitung aus bloß unerfülltem Build-Depends. Kandidat, kein Nachweis einer Lösung oder der Verfügbarkeit. Lokale Kopie der Funktion: acht Fälle PASS, git apply --check und Anwendung im temporären Testrepo PASS. Repository-/UI-Regressionen ergänzt; CI/Live-/Geräteabnahme NOT_VERIFIED. Automatisches Anwenden, Branch-/HEAD-Abgleich, Changelog/Build und weitere Reparaturklassen offen; keine Fremdprojekt-Mutation.

#### 0.1.175 – LPD.3: überprüfter Reparaturcommit

0.1.174 Windows 48552905894 und Linux 48552905629 PASS. Für einen konkreten Kandidaten aus einem eindeutig zugeordneten Recipe-Build mit einfachem aktuellem Basis-Recipe: aktuelles GitHub-Repository und exakten Branch/HEAD lesend auflösen, debian/control muss exakt den analysierten Ausgangsbytes entsprechen. Immutable PackagingRepairRow mit Ziel, Basis, HEAD und Diff; Desktop/Android explizite Bestätigung über bestehenden Worker/Command. GitHub-Transport/Token unverändert; createCommitOnBranch mit expectedHeadOid verhindert Überschreiben eines inzwischen geänderten Branchstands, anschließend Branch und Inhalt erneut lesen. Nur debian/control, kein Force, kein automatischer Retry, kein Import/Build. GitHub Contents-Schreibberechtigung und Branch-Regeln gelten unverändert. Binär-Builds und zusammengesetzte Recipe-Quellen bleiben kopierbare Vorschläge; fehlender Herkunftsbeleg oder abweichende Datei ergeben keine automatische Übernahme. Fokussierte Tests für Branchdrift, genau einen Schreibaufruf, Readback, ungewisse Antwort und Mobile-Command-Zuordnung ergänzt. CI, Live-GitHub-Schreibabnahme, Geräteabnahme NOT_VERIFIED; kein realer Fremdprojekt-Commit ausgeführt. API-Vertrag: https://docs.github.com/en/graphql/reference/commits#createcommitonbranch und https://docs.github.com/en/graphql/reference/git#committablebranch. Import-/Build-Kette und Erfolgskontrolle weiterhin offen.

#### 0.1.176 – LPD.3: Reparaturkreislauf bis Publikationsnachweis

0.1.175 Windows Run 48554567745 und Linux 48554568043 PASS; Android Run 48554567692: Host 149180222377, ARM64 149180221448 und x86_64 149180222293 PASS, Emulator zum Prüfzeitpunkt in Arbeit. 0.1.176 hält nach bestätigtem GitHub-Commit einen in-memory RepairReceipt mit beobachtetem ursprünglichem Recipe-/Import-/PPA-/Serienziel. Explizite Statusprüfung verwendet vorhandenes refresh_page, prüft exakten reparierten SHA, unveränderten Recipe-Text und Zielidentität. Desktop-Dialog und Android-Befehlsweg verwenden nach konkreter Freigabe den bestehenden advance_refresh-Owner mit getrenntem Launchpad-Akteur und Recipe-Owner. Vorhandene Import-/Buildbelege, keine automatische Wiederholung; bei asynchronem Import nach bestehender begrenzter Prüfung Status erneut prüfen. Launchpad-Buildrequest selbst pinnt keinen Git-Commit; Publikationsnachweis verlangt reparierten SHA im Source-Manifest, importierten Ref, erfolgreiche Binär-Builds und beobachtete Binärpublikation. Geänderte Quelle/Zuordnung bleibt erkennbar, erneute Logdiagnose über beobachtete Buildreferenzen. Kein neuer API-Endpunkt, Pollingdienst, Cache-Schema oder automatischer Live-Schreibtest. Fokussierte Core-/Desktop-/Android-Regressionen ergänzt; CI/Live-Schreibabnahme/Hardware NOT_VERIFIED. Vorgang in der aktuellen Ansicht, kein eigener persistenter Reparaturjournal. Bestehende Paketstatus-/Auftragsbelege bleiben verfügbar.

0.1.177: statischer Nachcheck von 0.1.176: lokaler Import von package_github_reads im Android-Analysezweig überschattete den gleichnamigen Modulimport für repair_followup. Korrektur nutzt den vorhandenen Modulimport; der bereits ergänzte Dispatch-Test deckt den Pfad ab. CI-Ausführung noch nicht bestätigt.

#### 0.1.178 – LPD.3: VDR-Paketierungsbefunde und Linker-Reparaturkandidaten

0.1.177 HEAD 373f6a83b9107a87542947f0af6afc3cc6fc814f: Windows 48557842457, Linux 48557842423, Android Host 149192001015, ARM64 149192001623, x86_64 149192001669 und Emulator 149197863349 PASS. 0.1.178 erweitert den bestehenden gemeinsamen Analyse-Owner: zusätzliche VDR-Header und zlib; explizite ld/lld-Meldung über nicht auffindbare -lssl/-lcrypto/-lsqlite3/-lz ergibt denselben überprüfbaren debian/control-Kandidaten, sofern nicht bereits deklariert. Undefinierte Symbole und unbekannte Bibliotheken bleiben Hinweise. Fatale dh_install-Meldungen: expliziten Paketnamen und sicheren Literalpfad erfassen, benannte .install-Datei und generisches Manifest vergleichen, exakte Verweiszeilen und Zustand des Basis-Checkouts getrennt anzeigen. HTTP 404 ist nicht nachgewiesene Abwesenheit; keine Löschung. VDR-ABI: tatsächliche Control-Deklarationen, bei beobachtetem vdr-abi-Namen begrenzte vdr/vdr-dev-Publikationssuche (kein Provides-/ABI-Nachweis). Benannte Quilt-Patches mit series-Verweisen, Basis-Changelog und beobachtete Binär-Quellversion, aktuelle Recipe-Komposition als getrennte Belege. Keine automatische Patchentfernung, ABI- oder Versionsänderung, kein zusammengesetzter Source-Rekonstruktions-/Schreibpfad. Vorhandene sechs Dateilesungen und Worker/UI/Schreibpfad bleiben bestehen. Tests für genaue Linker-Kandidaten, Literalpfade, ABI/Quilt/Changelog und komponierte Recipe-Fälle ergänzt. Original-Log 33860092 erneut als Diagnosebeleg gelesen (drei fehlende Skripte nach erfolgreicher Plugin-Installation); historisches Source-Paket und echte Reparaturkette nicht live abgenommen. CI für 0.1.178 NOT_VERIFIED.

#### 0.1.179 – LPD.3: tatsächliche Quellpaketdateien (erster Rekonstruktionsschritt)

0.1.178 HEAD 8c3a4653f344afdaec85b41fed788dd62b16d8ae: Windows 48560753584, Linux 48560753489, Android 48560753505 (Host, ARM64, x86_64, Emulator) PASS. Für einen fehlgeschlagenen Binär-Build wird genau eine passende Quellpublikation mit exakter Build-Zugehörigkeit verlangt, unabhängig von aktueller Recipe-Zuordnung. Bestehenden begrenzten Debian-/Native-Archivleser für ausgewählte historische Paketdateien und Recipe-Manifest wiederverwenden; keine Extraktion auf Platte. Install-/Quilt-series-Belege und Textvergleich mit bestätigter GitHub-Basis getrennt anzeigen. Kein Nachweis der tatsächlichen Patch-Anwendung, Orig-Archive, generierten Dateien oder Prüfsummen; keine automatische Reparatur. Fokussierte Archiv- und Analyse-Regressionen ergänzt; CI/Live/Geräteabnahme NOT_VERIFIED. Vollständige Quellrekonstruktion und fehlgeschlagene Recipe-Builds ohne veröffentlichtes Quellpaket bleiben offen.

#### 0.1.180 – LPD.3: DSC-Integrität und Quellarchiv-Overlay

0.1.179 HEAD ca50a45cf571440610ef67a723ceae89722c077e: Windows 48575194129, Linux 48575194078, Android 48575194060 (Host, ARM64, x86_64, Emulator) PASS. Explizite Analyse nutzt sourceFileUrls(include_meta=True), prüft exakte Source/Version der DSC und die SHA-256/Größen der zugehörigen Dateien. Unterstützt 3.0 native und quilt mit Orig-Komponenten, logischer Archivbaum vor Patch-Anwendung, Debian-Overlay und Ersetzung der Komponenten/alten debian-Verzeichnisse. Keine Symlink-Auflösung oder Plattenextraktion, begrenzte Archive und ausgewählte Textpfade. Bei fehlender/nicht rekonstruierbarer DSC bisherige unbestätigte Archivdiagnose getrennt verfügbar; widersprechende Identität/Prüfsummen nicht als Quelle verwenden. Signaturen nur als deklarierte Dateien geprüft, OpenPGP nicht verifiziert. Quilt-Anwendung, ältere Formate, tatsächlicher Buildzustand und Live-/Geräteabnahme offen. Regressionen ergänzt; CI NOT_VERIFIED. Verträge: https://api.launchpad.net/devel/ und https://manpages.debian.org/bookworm/dpkg-dev/dpkg-source.1.en.html.

#### 0.1.181 – LPD.3: exakte Quilt-Textrekonstruktion

0.1.180 CI Windows 48579891889, Linux 48579891829, Android 48579892100 bei Prüfung laufend. Geprüftes Debian-Archiv zuerst lesend nach tatsächlicher (zielbezogener) series und Patchtexten durchsuchen, betroffene Preimages gezielt aus den bereits identifizierten Archiven lesen; Overlay-Reihenfolge unverändert, kein erneuter Download. Gemeinsamer reiner Textparser für begrenzte Unified-Diffs mit -p1, exakter Zeilenposition und Kontext, Erzeugung/Löschung, Reihenfolge und No-newline-Marker. Atomare logische Projektion: bei fehlendem/mehrdeutigem Text, nicht unterstützter Operation oder abweichendem Hunk nur Vor-Patch-Belege; keine Teilrekonstruktion als Erfolg. Keine Fuzz-/Offset-Emulation, Binärpatches, Linkauflösung, Datei-Modi, dpkg-source oder Build-Skripte. Keine automatische Übernahme zusammengesetzter Quellen. Tests für Vendor-series, Archiv-Overlay, exakte Anwendung, Kontextabweichung, ungültige Pfade, Add/Delete und atomaren Fehler ergänzt. CI/LIVE/Geräteabnahme NOT_VERIFIED. Offene Schritte: erweiterte dpkg-Kompatibilität, Reparaturziel-Herkunft für zusammengesetzte Quellen und reale Buildabnahme.

#### 0.1.182 – LPD.3: direkter Reparatureinstieg im Desktop-Buildlog

Nutzerfeedback Windows: nur Buildlog sichtbar. Reparaturbutton oben im Launchpad-Log unabhängig von Logparser-Treffern; vorhandene Buildidentität und Analyse-/Bestätigungsabläufe bleiben unverändert. Ohne Buildidentität sichtbar, aber nicht ausführbar. Ohne automatisch übernehmbaren Vorschlag kurze Ergebnisanzeige. Qt-Regression ergänzt; CI/Windows-Runtime NOT_VERIFIED.

#### 0.1.183 – LPD.3: direkter Reparatureinstieg aus beiden Dashboards

Windows-Nutzerfeedback: Paketkette zeigt nur Status, Reparatur zu weit entfernt. Fehlerstatus und Fehlerdetails im Projekt öffnen unmittelbar die vorhandene Reparaturanalyse; Buildliste bietet Reparieren für konkret identifizierte fehlgeschlagene Builds, auch ohne Log-URL in der Liste. Bestehender Analyse-Owner liest bei explizitem Einstieg den erneut bestätigten fehlgeschlagenen Build und dessen Log; konkrete Fehlermeldungen, fehlende Dateien und nicht verfügbare Logs werden im Ergebnis gezeigt. Keine automatische Mutation, keine neue Schnittstelle. Ohne bestätigte Buildreferenz gezielte Historie, kein erfolgreicher Altbuild. Regressionen ergänzt; CI/Live/Windows-Runtime NOT_VERIFIED.

#### 0.1.184 – LPD.AI.0/2: ChatGPT-Plan und erster Codex-Reparaturvorschlag

Maintainer-Entscheidung: ChatGPT-Plan über offizielle Sign in with ChatGPT / Codex App Server, keine zusätzliche API-Key-Abrechnung. Dokumentation: https://developers.openai.com/siwc/token-sharing-open-source/sign-in und https://developers.openai.com/siwc/token-sharing-open-source/codex-app-server sowie https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions. Dynamische OSS-OAuth-Registrierung mit PKCE/Nonce/ID-Token-Signatur, hostbezogene Registrierung, OS-Credential-Store, erneuerbare Sitzung, getrennte Konten; Desktop-Einstellungen und freiwillige Nutzung im bestehenden Reparaturbutton. ChatGPT-Nutzungseinstellungen verlinkt; Zusatzcredits müssen dort deaktiviert werden, kein App-Kauf oder API-Key-Fallback. Offizieller Codex CLI als externe Voraussetzung. App-Server in temporärer Umgebung, ChatGPT OAuth Provider, kein produktiver Schreibzugriff; strukturierte Vorschläge auf ausgewählten, begrenzten und gefilterten Diagnosebelegen. KI-Diff ungeprüft kopierbar, keine automatische Übernahme; bestehender regelbasierter Commitpfad bleibt. Android-KI, quellgenauer AI-Commit, weitere Dateilesungen, reale OAuth-/Codex-Abnahme und Credits-Kontrollnachweis offen. 0.1.183 Windows 48595168003 FAIL (zwei veraltete SimpleNamespace-Tests mit fehlendem repair_build), Linux 48595168185 und Android 48595168075 PASS. Fixtures an produktiven Reparatureinstieg angepasst. Neue Regressionen; CI/Live/Runtime NOT_VERIFIED.

#### 0.1.185 – LPD.AI.1a: erste öffentliche Vorlagensuche

Bei nicht vollständiger direkter Debian-Paketierung sucht der vorhandene Paketassistent gezielt nach dem Quellpaketnamen im Ubuntu-Hauptarchiv und bei VDR in dynamisch ermittelten öffentlichen PPAs von seahawk1986-hotmail/yaVDR. Suchbudget, exakte Publikationsidentität, Zielserie und bevorzugte Owner berücksichtigen; Ausgabe als Kandidaten, keine bestätigte Upstream-Übereinstimmung. Keine automatische Vorlagenübernahme, keine KI-Generierung, keine Launchpad-weite Vollsuche, keine Mutation. Konfigurierbare Owner, historische Treffer, Quellarchiv-/Lizenzprüfung und KI-Anpassung offen. API: https://api.launchpad.net/devel/ . Regressionen ergänzt; CI/Live/Runtime NOT_VERIFIED.

0.1.184: Linux 48599185935 und Android 48599185897 PASS; Windows 48599186549 FAIL wegen alter Erwartung von zwei statt drei Settings-Tabs (483/484 Tests). Regression an den hinzugekommenen KI-Reiter angepasst und dessen Existenz geprüft. Keine Produktänderung; neue CI noch nicht abgenommen.

#### 0.1.186 – LPD.AI.1a: konfigurierbare Vorlagenquellen und Archivbelege

Main-first Fortsetzung der bereits vorhandenen 0.1.185-Suche, kein paralleler Adapter. Root AGENTS.md unverändert, Basis 62a83071144eac4a296a9ab5a0f1746f43c86ca9. Desktop bevorzugte Launchpad-Konten/PPAs in KI-Einstellungen änderbar (Seahawk/yaVDR als Startwert), historische Superseded-Publikationen bei fehlender aktueller Publikation, ausgewählte Build- und Debian-Archivbelege über publication_chain, Upstream-Hinweis aus Homepage/Source. Ergebnisansicht im vorhandenen Paketassistenten, kein zusätzlicher Pflichtdialog. Offizielle globale PPA-Websuche verlinkt, API weiterhin archivbezogen; keine HTML-Auswertung und keine globale Abdeckung behauptet. Keine automatische Übernahme, Lizenz-/Prüfsummenbestätigung oder KI-Generierung. Konfigurierbare GitHub-Vorlagen, alternative Paketnamen, globale automatische Discovery, vollständige KI-Paketierung und Geräte-/Live-Abnahme offen. Regressionen ergänzt; CI NOT_VERIFIED.

#### 0.1.187 – LPD.AI.1a: GitHub-Vorlagen und erster KI-Paketierungsentwurf

Bestehender packaging_templates-Owner: konfigurierbare öffentliche GitHub-Owner/exakte Repositories, Seahawk/yaVDR als Startwert, begrenzte Abfrage gleichnamiger Standardbranches, exakte Commit-Identität, Debian-Dateien und Herkunftshinweise. Bei optional aktivierter ChatGPT-Integration gezielter öffentlicher Quellkontext (Buildsystem/README/Lizenz und vorhandene Paketierung, exakter Quell-SHA) plus Vorlagen in bestehender Codex-Transportstrecke; strukturierter, ungeprüfter Entwurf in bestehender Assistentenansicht, keine automatische Übernahme, keine zusätzlichen Provider oder API-Key-Abrechnung. Keine nachgewiesene vollständige globale PPA- oder GitHub-Suche, Lizenzfreigabe, vollständige Paketdatei-Rekonstruktion, produktive KI-Schreibmutation oder Build. Nächster Schritt: validierbarer Multi-Datei-Paketierungsplan und bestätigte Übernahme in vorhandenen Import/Recipe/Build-Ablauf. Android-KI/Windows-/Provider-/Live-Abnahme offen. Regressionen ergänzt; CI NOT_VERIFIED.

#### 0.1.188 – LPD.AI.1a: automatische öffentliche PPA-Websuche

0.1.187 mit konfigurierbaren Launchpad-/GitHub-Vorlagen und Codex-Entwurf unverändert übernommen. Explizite öffentliche PPA-Suchseite https://launchpad.net/ubuntu/+ppas?name_filter= als begrenzte Kandidatenquelle; offizielle REST-API dokumentiert keine globale PPA-Paketsuche (https://api.launchpad.net/devel/). HTML nur für öffentliche PPA-Links, exakte Publikationsbestätigung per API; Teilsuche/Fehler gekennzeichnet, keine Vollständigkeit. Keine automatische Vollinventur. Regressionen für externe Archive und getrennten Fehlerpfad. Live-PPA-Suchseite (Abruf hier blockiert), OAuth/Codex und CI/Runtime nicht verifiziert. Direkte bestätigte Übernahme von KI-Dateien bleibt offen.

#### 0.1.189 – LPD.AI.1a: bestätigte Übernahme von KI-Paketdateien

Vorhandener Assistent prüft KI-Diff rein lesend gegen den bestätigten GitHub-Commit (Git-Baum, reguläre Textblobs, SHA-1, exakte Hunks); nur neue/geänderte debian/-Dateien, keine Löschungen/Umbenennungen, keine Linkauflösung. Gemeinsame Debian-Identitätsprüfung und vorhandene Launchpad-Planprüfung mit projizierten Dateien; Vorschau zeigt exakte Änderungen, Modi und Ziel. Expliziter GitHub-Commit über bestehenden GitHub-Adapter (Git Data API, Dateimodus 100755 für rules, Baum/Commit-Readback, erneute HEAD-Prüfung, nicht erzwungenes Ref-Update; kein atomarer compare-and-swap bei externem Branch-Rücksetzen). Danach bestätigten Commit und normalen Launchpad-Plan neu lesen; bestehender Build-/Import-Auftrag erst nach Planbestätigung, keine neuen Provider. Keine produktive Testmutation. Lizenz-/Buildprüfung bleibt getrennt. CI/Provider/Windows/Live NOT_VERIFIED; Regressionen ergänzt. 0.1.188 Linux 48605093969 PASS, Windows 48605093707 und Android 48605093646 bei Prüfung laufend.

#### 0.1.190 – LPD.AI.2: KI-Reparatur mit exaktem Mehrdateien-Commit (IN_PROGRESS)

Vorhandener package_refresh-Owner liefert bei einem eindeutig belegten einfachen Recipe tatsächliche Dateivorlagen für Codex; Binary-Builds benötigen DSC-geprüfte Rekonstruktion, eindeutigen Basis-Manifest-Commit und identische Vor-/Nach-Quilt-Datei. Geprüfte bestehende Debian- und Quelltextdateien über prepare_files und commit_packaging_draft in den vorhandenen PackagingRepair-/RepairReceipt-Ablauf übernommen. Keine neue Schreibschnittstelle, kein kostenpflichtiger Provider. Expliziter Commit und bestehende manuelle Import-/Build-Fortsetzung; Folgefehler direkt erneut reparierbar. Automatische begrenzte Beobachtung/Fortsetzung, zusammengesetzte Recipes, neu anzulegende Quilt-Dateien sowie Provider-/CI-/Live-/Windows-Abnahme offen. Regressionen ergänzt; nicht lokal ausgeführt. Keine produktive Testmutation.

#### 0.1.191 – LPD.AI.2: begrenzte automatische Reparaturfortsetzung (IN_PROGRESS)

Nach konkreter gemeinsamer Bestätigung der KI-Korrektur und des exakten Launchpad-Ziels nutzt der Desktop-Reparaturdialog den vorhandenen Worker, repair_followup_page und advance_refresh. Separate Import-/Build-Schritte mit bestehendem persistentem Intent vor POST, kein automatisches Wiederholen, maximal 30 Readbacks/20 Minuten je Versuch, maximal drei bestätigte Korrekturen. Nur Fehler des bestätigten Source-Manifest-Commits bzw. exakt angeforderten Recipe-Builds führen zum nächsten Vorschlag. Erfolg erst nach beobachteter Binärpublikation. Abbruch stoppt weitere Schritte, nicht bereits gesendete Remote-Aufträge. Kein neuer Cache/Provider/API-Owner. Zusammengesetzte Recipes, neue Quilt-Patches, Android-KI, CI/Provider-/Windows-/Live-Abnahme offen. Offline-Regressionsfälle ergänzt, lokal nicht ausgeführt.

#### 0.1.192 – LPD.AI.2: nachgewiesene separate Packaging-Komponente (IN_PROGRESS)

Binary-Builds mit exakt einem `nest-part NAME SOURCE debian debian BRANCH`: historischer Manifest-Basis- und Packaging-Commit, fehlendes debian-Verzeichnis im Basisbaum, exakte GitHub-/Launchpad-Importzuordnung und DSC-/Quilt-Dateibelege erforderlich. Nur bestehende debian-Dateien der Komponente zur Übernahme. Follow-up über vorhandenen Refresh-Owner mit eingefrorenem Basiscommit, eigenem Packaging-Importbeleg und Manifest-Nachweis beider SHAs. Keine automatische Übernahme für komplexere Recipes oder fehlenden Manifestnachweis; Quelländerungen außerhalb debian bei zusammengesetztem Recipe offen. CI und Live-Abnahme offen. Dialog-Abbruch setzt zusätzlich das laufende Reparatur-Worker-Abbruchsignal.

#### 0.1.193 – LPD.AI.2: Binary-Build-Direkteinstieg und nächste Fehleranalyse (IN_PROGRESS)

Bei fehlendem Recipe-Kontext darf nur aus einem DSC-verifizierten Quellmanifest der tatsächliche Launchpad-Basisimport aufgelöst werden. Bestehende assoziierte Recipe-Liste, eindeutige Basis/PPA/Serie und Manifest-Komposition erforderlich; keine Namensheuristik. Bei genau einem bestätigten neuen Fehler startet der Desktop-Folgezyklus automatisch die nächste KI-Analyse; bei mehreren bleibt die konkrete Auswahl erforderlich. Keine automatische Commit-Freigabe. Versuchslimit auch im manuellen Folgefenster; Wechsel des Launchpad-Kontos vor Bestätigung stoppt. CI/Live-Abnahme offen.

#### 0.1.194 – LPD.AI.2: reale Desktop-Fehlermeldung ohne Buildlog (IN_PROGRESS)

Nutzerbeleg 0.1.193, Binary-Build 34097789: kein Log und vorzeitiger Analyseabbruch. Fehlendes/nicht lesbares Log lässt Quellen- und Konfigurationsprüfung weiterlaufen. Ein anderer fehlgeschlagener Build derselben exakten Quellpublikation liefert optional klar getrennte KI-Hinweise, keine übernehmbare Korrektur. Reparaturdialog bietet die vorhandenen Builddetails und expliziten Retry, soweit Launchpad ihn zulässt. API erlaubt fehlende Logs; konkreter Live-Abruf hier nicht verfügbar. Regressionen ergänzt; CI/Live/Windows-Runtime NOT_VERIFIED.

#### 0.1.195 – LPD.3: aktuelle Builds vor historischer Fehlerliste (IN_PROGRESS)

Maintainer-Anforderung: ältere Fehler nach erfolgreichem Neubau nicht standardmäßig anzeigen. Desktop Einzel-/Fremd-/Multi-PPA-Dashboard gruppiert eine unfiltrierte, begrenzte Buildkollektion (250 je PPA) vor dem Statusfilter nach exaktem Quellpaket, PPA, Serie und Architektur. Debian Policy 5.6.12 (Epoch, Upstream, Debian-Revision, Tilde, numerische Segmente); bei gleichen Versionen nur vergleichbares Erstelldatum, unklare Zuordnung bleibt sichtbar. Keine globale Vollsuche, bei Budgetüberschreitung oder Mehrdeutigkeit explizite Teilansicht und unbekannte aktuelle Gesamtzähler. Vollständige paginierte Buildhistorie mit bisherigen Serverzählern separat auswählbar. Kein automatischer Reparaturauftrag oder produktiver Schreibvorgang. Android-UI-Parität und Live-/Runtime-/CI-Abnahme offen. Regressionen ergänzt.

0.1.196: Nachprüfung der aktuellen Buildprojektion: Vergleich der Erstelldaten erst nach Auswahl sämtlicher maximaler Debian-Versionen; unbekannte Daten bleiben sichtbar, keine scheinbar eindeutige Aggregation. Multi-PPA-Auswahldialog behält aktuellen Modus beim Statusfilter, bestehender History-Modus bleibt explizit erhalten. Regression ergänzt, CI/Live/Runtime offen.

#### 0.1.197 – LPD.AI.2: reale Codex-Analyse und SourceFileUrls-Vertragskorrektur (IN_PROGRESS)

Maintainer-Screenshot 0.1.196, Build 33860092: tatsächliche deutsche Codex-Analyse der drei fehlenden HbbTV-Skripte, ChatGPT-Plan und lokaler Codex erreichbar; keine bestätigte Änderung. Quellrekonstruktion TypeError. Launchpad-Modell sourceFileUrls(include_meta=True) liefert dict(url, size, sha256) statt URL-Strings; bisherige Tests simulierten nur Strings. URL-Normalisierung im bestehenden publication_chain-Owner, unveränderte DSC-Größen-/SHA-256-Prüfung und Quilt-Replay. Zwei bestehende Rekonstruktionsfixtures mit realem API-Datensatzformat, zusätzlicher Fehlerfall. Öffentlicher API-Vertrag https://api.launchpad.net/devel/#source_package_publishing_history, Implementierung im Launchpad-Spiegel facsimiles/launchpad lib/lp/soyuz/model/publishing.py. Live-Quellabruf dieses Builds hier nicht möglich; vollständiger Reparatur-/Commit-/Build-Nachweis und CI offen. Keine Mutation an VDR-Suite oder Launchpad.

#### 0.1.198 – LPD.AI.2: fehlende Installationsdateien und bestehende Referenzquelle (IN_PROGRESS)

Nutzerbeleg Build 33860092 nach 0.1.197: native Quellrekonstruktion und KI-Analyse zeigen drei tatsächlich fehlende HbbTV-Skripte, kein belegbarer Patch. Lesende GitHub-Prüfung hotzenplotz5/vdr-plugin-web: 34ded5090fbad021338c491355566dbdb4d98f9d enthält die drei Pfade nicht, main f3f4412d750fdc62319e95fcc4886b7218e8f5ad enthält sie; Zuordnung des aktuellen PPA-Rezepts nicht live bestätigt. Anwendung trennt historische Manifest-/Importidentität von aktueller Recipe-Zuordnung und sucht bis zu drei im rekonstruierten Archiv nachweislich fehlende Installationspfade im gepinnten öffentlichen Default-Branch. Verifizierte Textblobs als separate Referenz für Codex, keine Zielvorlage, keine automatische Dateiübernahme oder Mutation. Falls Manifest fehlt, keine Repository-Heuristik. Aktueller Rezeptbranch kann abweichen; konkrete Abnahme und neue Dateianlage/Quilt-Reparatur offen. Regressionen ergänzt; CI/Live/Runtime offen.

#### 0.1.199 – LPD.AI.2: anwendbare Wiederherstellung oder vorhandener neuer Quellstand (IN_PROGRESS)

Single-base Binary-Reparatur: alle expliziten dh_install-Fehlpfade (bis drei) im DSC-verifizierten Archiv vor/nach Quilt fehlend, Installationsmanifest identisch zum gepinnten historischen Git-Tree, Pfade im historischen Git-Tree nachweislich nicht vorhanden. Ist der konkrete Recipe-Branch unverändert, können vollständige Originaltextblobs desselben öffentlichen Repositories, mit verifiziertem Git-Modus, über prepare_files und bestehenden Mehrdatei-Commit-Owner wiederhergestellt werden. Ist der konkrete Recipe-Branch bestätigter Nachfolger und enthält alle fehlenden Dateien/Installationsdeklarationen, eigener bestätigbarer Button für vorhandenen Quellstand, bestehender RepairCycle ohne GitHub-Schreibvorgang. Kein konkurrierender ungeprüfter Modellpatch bei geprüftem Originalvorschlag. Nicht eindeutige oder zusammengesetzte Quellen bleiben diagnostisch; weitere Quilt-/Dateierzeugung und echte End-to-End-Abnahme offen. Regressionen ergänzt; CI/Live/Runtime NOT_VERIFIED. 0.1.198 Windows 48637289120 und Linux 48637289156 success, Android zuletzt laufend.

0.1.200: Wiederherstellungsentwurf kann auf einen nachweislichen Nachfolger des historischen Recipe-Commits aufgesetzt werden, wenn die belegten Installationsmanifeste unverändert sind. Nur weiterhin fehlende Originaldateien werden angelegt, vorhandene Dateien nicht überschrieben; Draft-HEAD ist der tatsächlich geprüfte aktuelle Branch-HEAD. Bei allen vorhandenen Dateien bleibt der Neubau ohne Commit vorrangig. Regression für vorgerückten Branch und geänderte Installationsregeln ergänzt. Live-/CI-/Windows-Abnahme offen. Konkreter Build 33860092 bleibt ohne Live-Recipe-/Manifestzuordnung nicht als anwendbarer Reparaturfall bestätigt; historischer SHA 34ded50 enthält kein debian-Verzeichnis, also mögliche Komposition. Keine externe Mutation.

0.1.201: Nutzerbeleg Build 33860092 nennt Manifest-SHA 4d6371681eaae7fa00fd82434edc9564fcafd6fe und Recipe vdr-plugin-web-hbbtv. GitHub-Lesebeleg: Repo hotzenplotz5/vdr-plugin-web Default master (0f1c9f7) enthält die drei Pfade nicht; Manifest-Commit enthält debian/install und keine drei Skripte; main f3f4412d750fdc62319e95fcc4886b7218e8f5ad ist bestätigter Nachfolger (28 Commits ahead) mit allen drei Originalblobs. Referenzsuche ergänzt um bis drei tatsächlich gelistete Nachfolger, ein vollständiger Checkout nötig. Historische volle SHA über Git-Data-Endpunkt (live GitHub-Read für 4d637168 erfolgreich), konkrete Fehlerdiagnose statt allgemeiner Abruffehler. Aktueller Launchpad-Recipe-Branch und konkreter Abruffehler nicht live bestätigt. Keine produktive externe Mutation. 0.1.200 Windows 48639600441, Linux 48639600650 und Android 48639600349 success; neue CI/Live offen.

0.1.202: Windows-Nutzerbeleg 0.1.201: erstmals übernehmbarer Originaldatei-Entwurf für Build 33860092, Ziel hotzenplotz5/vdr-plugin-web work/launchpad-debian-quilt-20261017 @ 4d6371681eaae7fa00fd82434edc9564fcafd6fe; Bestätigungs-QMessageBox mit vollständigem Diff ragt über Bildschirm hinaus, keine Scrollmöglichkeit. Ersetzt durch begrenzten, skalierbaren QDialog mit read-only scrollbarem vollständigem Diff und festem Buttonbereich, Ziel vor dem Diff, Abbruch standardmäßig. Bestehende Commit-/Import-/Build-Owner unverändert, Konto nach Dialog erneut prüfen. Offscreen-Regression für 650 lange Zeilen, Scrollbarkeit, sichtbare Buttons und beide Entscheidungen ergänzt. CI und echte Windows-/Live-Bestätigung offen. Kein externer Commit oder Build ausgeführt.


#### 0.1.203 – LPD.AI.2: vorhandene Lösungen zuerst (IN_PROGRESS)

Stufen A/B: exakte Binärzielprüfung über die vorhandene aktuelle Buildprojektion vor Log-/Quellpaket-/KI-Analyse; nur höherer Debian-Stand mit eindeutig erfolgreichem aktuellem Build, keine Publikationsbehauptung. Vorhandener neuer Rezept-HEAD oder verifizierte Originaldateien ohne zusätzlichen Codex-Aufruf. Desktop priorisiert vorhandenen Quellstand. Regressionen ergänzt; lokale Ausführung/CI/Windows/Live NOT_VERIFIED. Stufe C (bestätigte Rezeptumstellung), komplexere Fixbelege und Android-Präsentation weiter offen.


#### 0.1.204 – LPD.AI.2: vorhandener Fix auf anderem Branch (IN_PROGRESS)

Stufe C für belegte dh_install-Dateifehler: tatsächlicher Rezeptzweig zuerst; danach verifizierte Referenzen und begrenzte main/master/Branch-Kandidaten, nur Vorwärtsnachfolger des aktuellen Rezept-HEADs mit allen fehlenden Dateien und identischem vollständigem debian/-Git-Baum (inkl. Control, Rules, Changelog, Install, Source-Format und Quilt). Expliziter einfacher Recipe-Ref, kein GitHub-Commit; unveränderter übriger Rezepttext und alle Zielserien im scrollbaren Review. Bestehender save_recipe_text-Owner mit zusätzlicher aktueller Kontextprüfung und Readback, danach RepairCycle/advance_refresh. Bestätigt fehlender Import-Ref nur in dieser expliziten Folge als Importkandidat. Nur ausgewählte Serie explizit bauen, Daily-Verhalten bleibt bestehen. Alternative deterministische Wiederherstellung bleibt verfügbar. Realer GitHub-Lesebeleg vdr-plugin-web historisch 4d637168 → f3f4412 (28 Commits, identischer debian/-Tree feadd7b5939f7abc40c88a116357c996c5ffc1fd). Regressionen ergänzt; CI/Live-Schreibabnahme/Windows/Android NOT_VERIFIED. Geänderte Packaging-Bäume, komplexe Recipes und allgemeine Fehlerklassen zunächst weiterhin beratend, Android-Oberfläche und weitere Usability offen. Keine produktive Rezeptmutation durch Agent.


#### 0.1.205 – LPD.AI.2: vorhandene Build-Depends-Korrekturen (IN_PROGRESS)

Der gemeinsame bestehende Control-Kandidatenparser dient auch als exakter Vergleich für vorhandene bekannte Compiler-/Linker-Abhängigkeitsänderungen. Aktueller Rezept-HEAD vor Alternativen; Branchwechsel nur bei identischem restlichem Debian-Baum und exakt hergeleiteter Control-Datei mit unverändertem Modus. Keine Behauptung zur tatsächlichen APT-Lösbarkeit oder Buildkompatibilität. Zusammengesetzte Rezepte und beliebige geänderte Paketierung bleiben beratend. Zwei zusätzliche Regressionen; CI/Live/Windows/Android für 0.1.205 NOT_VERIFIED. 0.1.204 Linux-Regression (Run 48725501487, Job 149781908144) PASS; Android-Host (Run 48725501109, Job 149782038513) PASS. Weitere Plattform-/Installer-Abnahme separat.


#### 0.1.206 – LPD.AI.2 / AI.1a: gezielter GitHub-Kontext während Codex-Analyse (IN_PROGRESS)

Offizielles experimentelles App-Server-Protokoll (dynamicTools, item/tool/call, contentItems; https://github.com/openai/codex/tree/main/codex-rs/app-server-protocol). Im bestehenden isolierten ChatGPT-OAuth-Thread ausschließlich lesende Tools für belegtes öffentliches Zielrepository: Branchliste/exakter Branch, Verzeichnis, gepinnte Textdatei, erreichbare Historie und Vergleich beobachteter SHAs. Bestehender GitHub-Adapter und PinnedTree, begrenzte Abfragen/Ergebnisgröße, Wiederverwendung je Analyse, Abbruch, redigierte Texte. Keine Modellzugangsdaten, Shell, fremde Repositories oder Mutation. Vorhandene deterministische Reparatur hat weiterhin Vorrang; neue Referenzbelege sind keine automatisch übernehmbaren Preimages. Abfrageübersicht in bestehender Ergebnisdarstellung; auch KI-Paketierungsentwurf nutzt den Broker. Offline-Vertragsregressionen ergänzt; CI/realer Windows-Codex-Dynamic-Tool-Call/LIVE NOT_VERIFIED. Android-KI bleibt offen.


## LPD.WF – Entwicklungsworkflow und Funktionsausbau (beauftragt 2026-12-11)

Reihenfolge und Abnahmevertrag; bestehende LPD-Owner erweitern statt neu implementieren. Jede Phase hat eine klassische Basis, KI nur bei fachlichem Zusatznutzen. Keine zusätzlichen Pflicht-Gates. Abnahme Windows/Linux, Android-Parität und Live-Belege jeweils getrennt.

### LPD.WF.0 – Sichtbare optionale KI (IN_PROGRESS)
- Inventar der Desktop-/Android-Einstiege (Buildliste, Log, Projektassistent, DND, Einstellungen, zukünftiger Projekt-KI-Reiter). Klassische Aktion standardmäßig; separate, sichtbare KI-Aktion mit „KI erforderlich“ bei fehlender Aktivierung/Konto; direkte optionale Einrichtung, keine Verdeckung klassischer Werkzeuge.
- Vorlagensuche, vorhandene Fixes, regelbasierte Reparatur und manuelle Vorschläge ohne Modell, auch bei aktiviertem KI-Konto. Automatisierte Folgeanalyse bleibt klassisch, sofern kein gesonderter KI-Aufruf erfolgt.
- Einstellungen für klassische Paketvorlagen getrennt vom KI-Konto. DE/EN, native Oberfläche, Android sichtbare Funktionskennzeichnung auch ohne unterstützte Codex-Laufzeit. Providerfehler lassen klassische Ergebnisse erhalten.
- Native Android-Kontoverbindung und KI-Funktionsparität sind separat unter LPD.AI.AND geplant; technische Machbarkeit des offiziellen Konto-Anmeldewegs vor Umsetzung nachweisen.
- Abnahme: frisches Profil ohne Konto, deaktivierte KI, verbundenes/aktiviertes Konto, abgemeldetes Konto, fehlende CLI, Netzwerkfehler; klassische Aktion erzeugt keinen Provider-Aufruf; optionale Aktion bleibt sichtbar. Keine automatische Mutation.

### LPD.WF.1 – Projekt-Cockpit und Aufgabenliste (IN_PROGRESS)
- Vorhandene Projektprofile, Dashboard und aktuelle Buildprojektion erweitern (LPD.8.0c–f). Projektbezogene Pakete, Repositories, Rezepte und PPAs; bestätigte Zuordnung statt Namensheuristik, Filter und direkt ausführbare nächste Aktion.
- Kompatibilitätsmatrix je Ubuntu-Serie/Architektur und aktuellem Paketstand; Pending, Fehler, veröffentlicht und unbekannt unterscheiden; alte überholte Fehler nicht als aktuelle Aufgaben zählen. Belege und Zeitstempel öffnen.
- Fehlergruppen mit gleicher normalisierter Signatur, Quellidentität und relevantem Kontext; kein Übertragen eines ungeprüften Fixes auf andere Builds. Klassischer Logvergleich; optional KI-Zusammenfassung.
- Abnahme: mehrere PPAs/Serien, alte fehlgeschlagene Builds, unvollständige Abdeckung, Konto-/Projektwechsel und direkte Kontextnavigation.

### LPD.WF.2 – Preflight und Paketabhängigkeitsgraph (IN_PROGRESS)
- Read-only Preflight aus bestehender Rezept-/Quellrekonstruktion und GitHub-Vergleich: Versionsschema, debian/control, rules, install, Quilt, Build-Depends/Alternativen, verfügbare Zielserie/Architektur. Ungeklärte APT-Auflösung, virtuelle Pakete und Profilmarker kennzeichnen, keine Build-Garantie.
- Projektinterne Paketkanten anhand tatsächlicher Quell-/Binärnamen, Versionen und Ziel-PPA; Zyklen, Alternativen, fehlende/mehrdeutige Kanten sichtbar. Vorgeschlagene Reihenfolge ohne zwingende Sperre für manuelle Builds. Optionale KI-Erklärung komplexer Befunde.
- Abnahme: fehlende Dateien, divergente Refs, Multi-Series, alternative/virtuelle Abhängigkeiten, Versionskonflikt, Zyklus und unvollständige Daten.

### LPD.WF.3 – Fortsetzbare Paketketten (IN_PROGRESS)
- Bestehende Refresh-, Setup-, RepairCycle- und Importbelege verwenden; Projektplan mit Ziel/Quell-SHA/PPA/Serie, bestätigte Schritte, Pausieren/Fortsetzen und nach Neustart Statusprüfung. Keine automatische Mutation allein durch Neustart.
- Abhängiges Paket erst nach bestätigter relevanter Veröffentlichung vorschlagen bzw. innerhalb eines konkret bestätigten Plans anfordern; keine Duplikate bei Timeout, Parallelbuild oder bereits importiertem SHA. Abbruch, Teilfehler und manuelle Fortsetzung.
- Abnahme: Neustart, Verbindungsabbruch nach POST, geändertes Rezept, paralleler Build, ausstehende/fehlgeschlagene Publikation, Konto-/Zielwechsel.

### LPD.WF.4 – Reparaturwissen und klassische Paketierungswerkzeuge (PLANNED)
- Lokale kontobezogene Reparaturbelege über bestehende Persistenz nach Evaluation: Fehlersignatur, Ziel, Fix-Provenienz und bestätigter Build-/Publikationsausgang. Keine Modelltrainingsbehauptung, keine Tokens, keine unbestätigten Vorschläge als Erfolg. Erneute Verifikation vor Wiederverwendung; lokale Historie einsehbar.
- Native Debian-Dateiansicht/-editor, Diff, manuelle Mehrdatei-Korrektur, Quilt-Patch-Verwaltung und DEB-Inspektion über bestehende Draft-/Commit-/Quell-Leseowner; Lizenz und Metadaten erhalten. Regelbasierte Vorlagen zuerst. KI-Patch, Review und Paketierungsentwurf separat optional.
- Abnahme: Wiedererkennung, veralteter Fix, abweichende Serie, Patchkonflikt, Abbruch, Readback und reproduzierbare Dateiinhalte.

### LPD.WF.5 – Upstream, Forks und CI (PLANNED)
- Klassische Branch-/Tag-/Release-Vergleiche, Fork-Divergenz, verlinkte Issues/PRs/Actions und relevante Änderungen seit gebautem SHA. Gezielte Abfragen, kein Vollscan. Übernahme nur als überprüfter Vorschlag über bestehende Schreibowner.
- Optionaler KI-Kontext für Upstream-Recherche, API-Kompatibilität, CI-Fehler, Changelog und projektübergreifende Ursachen. Öffentliche verifizierte Referenzen zuerst, expliziter Kontext; keine freien GitHub-Schreibtools.
- Abnahme: Fork ahead/behind/diverged, bereits upstream gelöst, fremder PR, Rate-Limit, nicht verfügbare Logs.

### LPD.WF.6 – Release- und Versionsmanagement (PLANNED)
- Projektweiter Releaseplan, Versions-/Tag-Übersicht, Daily/Stable-Promotion und Publikationsprüfung auf vorhandenen PPA-Copy-/Build-Ownern. Rollback-Plan nur für tatsächlich noch verfügbare Versionen bzw. reproduzierbare Quellstände, Debian-Versionsordnung beachten. Keine implizite Löschung oder Downgrade.
- Abnahme: mehrere Pakete/Serien/Architekturen, unvollständige Veröffentlichung, Kopierkonflikt, Version nicht mehr verfügbar, Bestätigung und Readback.

### LPD.WF.7 – Lokale Builds und Benachrichtigungen (PLANNED)
- Optionale lokale Buildumgebung (Linux sbuild, Windows WSL2 nach technischer Evaluation), explizit konfigurierte Umgebung, Logs, Abbruch, keine ungefragte Installation. Kein Host-/Launchpad-Buildversprechen bei fehlender Umgebung.
- Aufgabenbezogene Benachrichtigungen für Buildfehler, Publikation, laufende Aufträge und Upstream-Änderungen; vorhandene Statusbeobachtung wiederverwenden, begrenzte Abfragen, keine doppelte Warteschlange.
- Abnahme: fehlende lokale Tools, fehlgeschlagene Builds, Abbruch, Offline und veraltete Beobachtung.

### LPD.WF.8 – Optionaler Projekt-KI-Assistent und Community-Abnahme (PLANNED)
- Sichtbarer Projekt-KI-Einstieg mit Fragen zu Paketstatus, Buildreihenfolge, Versionskompatibilität, Upstream und Code-Review; nur bestätigter ausgewählter Kontext über bestehende Read-Adapter, deterministische Daten bleiben maßgeblich. Keine KI-Pflicht für dieselben klassischen Ansichten.
- Optional Sicherheitsmeldungen/Abhängigkeitsrisiken aus verifizierbaren Quellen, Team-Zuständigkeiten über bestehende Projektprofile nach Evaluation; keine eigene Cloud-Infrastruktur ohne Freigabe.
- Zusammenführung mit LPD.AI.3/4, LPD.AND und Release-1.0-Abnahme: vollständiger manueller Workflow ohne KI auf allen unterstützten Plattformen, optionaler KI-Workflow separat, Dokumentation und Community-Präsentation.

#### 0.1.207 – LPD.WF.0 erster Desktop-Slice (IN_PROGRESS)

Klassische Buildanalyse auch bei aktiviertem Codex standardmäßig ohne Provider-Aufruf; zusätzliche sichtbare KI-Aktion im Log und Ergebnis, bei nicht eingerichteter KI mit Hinweis und direktem Einstellungsweg. Paketassistent: getrennte klassische Plan-/Vorlagensuche und optionaler KI-Entwurf, einschließlich erneuter Aktion nach Vorlagensuche. Bestehender Worker und Schreibowner unverändert. Separate Settings-Gruppe für klassische Vorlagen. DE/EN-Kennzeichnung der neuen KI-Aktionen. Regressionen ergänzt; CI/Live/Windows-Runtime und Android-Kennzeichnung/Parität noch offen. Keine externen Mutationen.


#### 0.1.208 – LPD.WF.0 Sichtbarkeit und Plattformhinweise (IN_PROGRESS)

Klassische Paketvorlagen erhalten eigenen Einstellungsreiter (vor KI), unveränderte gespeicherte Präferenzen. Optionale KI-Aktionen DE/EN; Android-Log und Paketassistent zeigen sichtbaren Hinweis „KI erforderlich · derzeit nur am Desktop verfügbar“, ohne vorgetäuschten Provider-Aufruf und ohne Einschränkung klassischer Funktionen. Desktop-UI- und QML-Regressionen ergänzt. Vollständige Android-KI-Ausführung, tatsächliche Konto-/CLI-Abnahme und CI bleiben separat offen. Kein neuer Remote-Auftrag.


#### 0.1.209 – LPD.WF.1 Projektaufgaben und lokale Filter (IN_PROGRESS)

Vorhandene Projektbeobachtungen (project_package_rows) als einzige Datenbasis; Kategorien Fehler/Rezeptprobleme, Update/Erstbau, laufende Vorgänge, bestätigte Veröffentlichung, unbestätigt/nicht geprüft und bestätigtes GitHub-only. Filter nach Kategorie, exakter PPA-Identität, Ubuntu-Serie und Suchtext ohne weitere API-Anfragen; sichtbare Anzahl beobachteter Ziele/Quellen, vorhandene Aktionen unverändert, letzter Prüfversuch je Quelle (UTC), Filterreset bei Kontextwechsel. Veraltete Ziele und nicht belegte Publikation nicht als bestätigt zählen. Architekturmatrix und Fehlergruppierung sowie Android-Parität offen. 0.1.208: Linux CI success (48731321575); Windows 48731321625 Job 149801092062: zwei Regressionen (veraltete Tab-Anzahl, fehlendes ppa-Attribut im Testkontext); beide in 0.1.209 korrigiert, erneute Abnahme offen. Android 48731321645: Host success, beide APK-Builds fail bei Netzwerkzugriff der Buildumgebung (Errno 101 im x86_64-Log), kein belegter QML-Codefehler. Neue fokussierte Filtertests; CI/Live für 0.1.209 offen. Keine externe Mutation.


#### 0.1.210 – LPD.WF.1 Architekturmatrix und Publikationsstatus (IN_PROGRESS)

Vorhandene exakte PublishedSourceEvidence.getBuilds-Beziehung transportiert begrenzte beobachtete Architektur-/Status-/Buildreferenzen über RefreshTarget; keine weitere Provider-Abfrage. Desktop-Matrix für aktuell gefilterte Projektziele, getrennte PPA/Serie, nur beobachtete Architekturspalten, unbekannte Zellen und mehrere Versuche sichtbar; Doppelklick auf belegte Zelle öffnet vorhandene Builddetails (Auswahl bei mehreren Versuchen). Kein Rückschluss auf nicht beobachtete Architekturen oder vollständige Binärpaketabdeckung. Korrektur des 0.1.209-Statusvergleichs: bestehender Publikationswert observed, nicht published; ältere Rezeptfehler überschreiben nicht den exakten erfolgreichen Binärstand. Regressionen ergänzt; CI/Live/Windows/Android-Abnahme offen. Fehlergruppierung und Android-Matrix folgen separat.


#### 0.1.211 – LPD.WF.1 klassische Fehlergruppen und mobile Architekturbelege (IN_PROGRESS)

Explizite Aktion Fehler vergleichen im Desktop-Projektfilter: maximal 12 Logvorschauen zu beobachteten aktuellen Binärfehlern des exakten publizierten Quellcommits. Gruppierung nur bei gleicher Quellpublikation, Rezept, PPA, Serie, SHA und normalisierten konkreten Logmeldungen; abgeschnittene, unbekannte oder nicht lesbare Logs separat, nicht geprüfte Anzahl sichtbar. Bestehende Log-Reader und Worker, keine KI, keine automatische Reparatur oder Modellaufrufe. Einzelne Builddetails bleiben direkt erreichbar. Android nutzt vorhandene Paketkarten und Buildnavigation nun auch für beobachtete erfolgreiche/laufende Architekturen; fehlende Abdeckung explizit unbestätigt. Vollständige mobile Projektfilter/Matrix und Geräteabnahme bleiben offen. 0.1.210 Linux CI success (48734432231), weitere CI zum Zeitpunkt der Umsetzung laufend. Regressionen ergänzt; 0.1.211 CI/Runtime/Live offen.


#### 0.1.212 – LPD.WF.1 mobile Kompatibilitätsansicht (IN_PROGRESS)

Android: native QML-Matrix als schmale, scrollbare Zielkarten aus bereits beobachteten Paketdaten der sichtbaren Seite; genaue PPA-/Serien-/Aufgabenfilter, Anzahl der beobachteten Ziele, unbekannte Architekturwerte, separate Publikationshinweise und bestehende revision-gebundene Buildnavigation. Keine zusätzlichen Provideraufrufe und keine KI. Ungeprüfte Quellen bleiben sichtbar; kein Gesamtinventar behauptet. Gemeinsames Architektur-DTO unterscheidet historische Buildlinks von exakten aktuellen Architekturbelegen. QML- und Domain-Regressionen ergänzt; Android-Fehlergruppen und Geräteabnahme bleiben offen. 0.1.210 Windows 48734432195 und Linux 48734432231 success, 0.1.212 CI offen.


#### 0.1.213 – LPD.WF.2 statischer Build-Preflight (IN_PROGRESS)

Explizite Desktop-Aktion für einzelnes oder bis zu acht sichtbare beobachtete Paketziele. Bestehender GitHub-Adapter und PinnedTree prüfen Branch-HEAD, gebundene Debian-Textblobs und Modi; Rezept-/Import-/PPA-/Serienstand aus beobachtetem Ziel, keine erneute Rezeptbestätigung behauptet. Control-/Changelog-Identität, Debian-Version, rules-Modus, deklarierte Binärnamen/Build-Depends, Source-Format, bis acht Install-Manifeste und Quilt-Pfade. Zusammengesetzte Rezepte, generierte Install-Dateien, Quilt-Ausführung, APT-/Architekturauflösung bleiben unbestätigt. Keine Build-Sperre, Mutation, KI oder automatische Vollprüfung. Tests für Branchwechsel, fehlende Dateien, ungültige Control-Stanzas und Lesefehler ergänzt. Graph und Android folgen. 0.1.212 Linux 48735572898 und Windows 48735572866 success; neue CI offen.


#### 0.1.214 – LPD.WF.2 projektinterner Abhängigkeitsgraph (IN_PROGRESS)

Aus denselben Preflight-Reports ohne zusätzliche API-Aufrufe: eindeutige direkte deklarierte Binärnamen im identischen beobachteten PPA-/Serienkontext bilden mögliche Anbieter→Verbraucher-Kanten. Alternativen, Architektur-/Profilmarker, virtuelle/externe/unbekannte Namen, Mehrdeutigkeiten und Versionsbedingungen bleiben separat offen; Changelog-Versionsvergleich liefert höchstens einen Hinweis, keine ausgewertete Rezeptversion/APT-Auflösung. Topologische Schichten, echte Zyklen und davon abhängige Ziele getrennt. Native zweite Registerkarte im Preflight-Dialog, kein automatischer Build. Erfolgreiche GitHub-Lesebelege innerhalb eines expliziten Prüflaufs wiederverwendet. Android-QML-Hostfehler 0.1.212 (Array.flatMap nicht unterstützt, Run 48735572905 Job 149815203061) korrigiert, beide APK-Builds 0.1.212 erfolgreich, Emulator abgebrochen; erneute Abnahme offen. Graph-Regressionen ergänzt; CI/Live/Runtime 0.1.214 offen. Vollständige APT-Auflösung, komponierte Quellen und Android-Preflight bleiben offen.


### 0.1.215 – LPD.WF.2 – Öffentliche Binärpublikationsbelege

IMPLEMENTED / NOT_VERIFIED: explizite Vorabprüfung erweitert um exakte Published-Binärnamen pro Ubuntu-Serie in Ziel-PPA, Ubuntu-Hauptarchiv und bis zu zwei konfigurierten Abhängigkeitsarchiven; Versionsrelationen und Alternativen, Architektur-/Pocket-Belege, begrenzte und memoized Reads. Virtuelle Provides, Multi-Arch/Profile, Pinning und APT-Installierbarkeit bleiben unbestätigt. Android-Matrix verwendet numerisches Modell wie die Paketliste; Regression behält vier Ziele bei. 0.1.214: Windows 48736930706 und Linux 48736930751 erfolgreich, Android-Host 48736930831 (Job 149819679636) FAIL bei Matrixanzahl. Ursache des Laufzeitfehlers nicht abschließend verifiziert; neue CI ausstehend. Graphische Ansicht, komponierte Rezepte, Android-Preflight und WF.3 weiter offen. Keine Mutation.


### LPD.WF.2 – 0.1.216
- Publikationsbelege pro konfigurierter Architektur, einfache positive/negative Architekturlisten und Alternativen; begrenzte bestehende Reads. Fehlender Treffer bleibt unbekannt, keine APT- oder Buildgarantie. Virtuelle Provides aus gepinntem Control werden nur als deklarierte Kandidaten mit Versionshinweisen dargestellt. Wildcards, Profile, Multi-Arch und tatsächliche virtuelle Publikationen bleiben offen.
- Android 0.1.215: APK x86_64/arm64 und Emulator erfolgreich, Host-QML-Test 180/181 (Popup-Suche im Seitenbaum, AttributeError). Regression sucht im Popup-Content-Item, Filterprüfungen bleiben erhalten. Neue CI/Laufzeitabnahme ausstehend.
- Weiter offen: zusammengesetzte Rezepte, native Graphvisualisierung und Navigation, Android-Preflight; WF.3 erst auf belastbaren Publikationsbelegen.


### LPD.WF.2 – 0.1.217 (IN_PROGRESS)
Explizites single nest-part debian/debian (auch separates GitHub-Repository): vorhandenen _resolve_packaging_component-Owner und PinnedTree wiederverwenden. Frischer Rezept-/Basis-/Zielabgleich, Basis-HEAD ohne debian/, exakter Packaging-HEAD und beobachteter Import-Ref, Debian-Metadaten aus der gepinnten Komponente. Abweichender Packaging-Import sichtbar; keine ausgeführte Rezept-Komposition, generierten Dateien, APT-Lösung oder Buildgarantie. Andere Kompositionen bleiben unbekannt. Tests für separaten Import, geändertes Rezept und kollidierendes Basisverzeichnis ergänzt; 0.1.216 Windows Run 48741594484 FAIL (550/551 Tests, falsche positionsabhängige virtuelle-Provider-Assertion); Test auf exakten Verbraucher/Term korrigiert. Android Host 149834913684 PASS; Linux Workflow 48741594408 success (Einzeltestnachweise separat). Neue CI/Laufzeitabnahme offen. Graphdarstellung, Navigation und Android-Preflight folgen. Keine externe Mutation.


### LPD.WF.2 – 0.1.218 (IN_PROGRESS)
Native Qt-GraphicsView im bestehenden Desktop-Preflight-Dialog, pure DependencyGraph-Projektion: Schichten, gerichtete Kanten, Zyklen, davon abhängige und unbestätigte Ziele. Unveränderte Textbelege separat. Exakte Knotenauswahl öffnet bestehende Paketketten-, Rezeptdetail- und Recipe-Build-Historie-Owner; Kontext und aktueller Zielbestand vor Navigation erneut prüfen. Keine API beim Zeichnen, keine Buildanforderung, kein neuer Gate. Zwei Offscreen-Regressionen ergänzt; CI/Runtime NOT_VERIFIED. Android-Preflight, mobile Graphansicht, komplexere Recipe-Kompositionen und echte APT-/Provides-Abdeckung bleiben offen.


### LPD.WF.2 – 0.1.219 (IN_PROGRESS)
0.1.218 Head 3628c75d12d7625f77ade674800f597be0cf55ec: Windows 48742753558, Linux 48742753739, Android 48742753901 alle success; Android-Wiederholung nach Maven Central HTTP 429 ohne Codeänderung. Geräte-/LIVE-Abnahme separat offen.
Android verwendet den gemeinsamen run_preflight-Owner im vorhandenen abbrechbaren ReadJob; aktuelle geprüfte RefreshTarget-DTOs der sichtbaren Seite, maximal acht, ausgelassene Ziele sichtbar. Native QML-Schichten/Kanten, Zyklen, blockierte/ungeklärte Ziele und vollständige Publikationsbelege; unveränderte Quellansicht bei Schließen, bestehende exakte Rezept-/Paket-/Build-Historie-Navigation nur bei gültiger Revision und aktuellem Ziel. Kein Provider-Read durch Darstellung, keine Mutation/KI. APK-Staging um preflight und seine benötigten Module ergänzt. Dispatch- und QML-Regression ergänzt; lokale Git-DNS/PySide6/launchpadlib fehlen, CI/Runtime/LIVE NOT_VERIFIED. Komplexere Rezeptkompositionen, tatsächliche virtuelle Provides, erweiterte APT-Semantik und WF.0/1-Restpunkte offen. WF.3 bleibt PLANNED.


### LPD.WF.2 – 0.1.220 (IN_PROGRESS)
Mobile nativer QML-Canvas mit gerichteten Kanten und nummerierten Schichten, identische Knoten-/Belegprojektion; konkrete beobachtete Architektur-/Buildlinks über bestehende Navigation, unpassende Revision/Ziel abgewiesen. Dialog-eigener Datenname vermeidet Kollision mit Qt result. Gemeinsame Architekturwildcards (any, linux-any, any-CPU für bekannte Ubuntu-Prozessoren; unbekannte komplexe Tupel explizit offen); Debian-Profilformel AND/OR und Multi-Arch-Qualifikatoren geparst. Ohne tatsächliche aktive Profile/Multi-Arch-Metadaten nur bedingte Kandidaten, keine Solver- oder Publikationsbehauptung aus Deklarationen. Quellen https://www.debian.org/doc/debian-policy/ch-relationships.html und https://manpages.debian.org/unstable/dpkg-dev/deb-src-control.5.en.html ; CPU/OS-Tabelle mit lokalem dpkg-architecture abgeglichen. Zusätzliche Regressionen ergänzt, CI/Runtime/LIVE NOT_VERIFIED. Verifizierte virtuelle Binär-Metadaten, weitere Kompositionen, umfassende APT-Auflösung und WF.0/1-Restpunkte bleiben offen. WF.3 PLANNED.


### LPD.WF.2 – 0.1.221 (IN_PROGRESS)
0.1.219 Windows 48755105775 und Linux 48755110063 erfolgreich; Android-Host 149880419089 FAIL (QML Dialog.result FINAL); Fix in 0.1.220, Android-Host 149883015472 PASS, vollständige APK/Emulator-Abnahme noch nicht bestätigt.
Virtuelle Provides: öffentliche exakte Binärpublikationsbelege über dokumentiertes binaryFileUrls(include_meta=True), Größen-/SHA256-Prüfung mit vorhandenem publication_chain-Download, begrenztes ar/Control-Tar-Lesen ohne Ausführung/Extraktion. Nur explizit deklarierte Provider im selben Zielarchiv/Serie (max. drei pro Beziehung), maximal vier Binärmetadaten-Leseversuche je Preflight, je 2 MiB innerhalb des bestehenden Zeitbudgets. Exakter Name/Version/Architektur; tatsächlich bereitgestellte Version und Multi-Arch: allowed separat geprüft. gzip/xz/uncompressed auf unterstützten Runtimes, zstd nur wenn vorhandenes Python compression.zstd verfügbar (Android 3.11 ohne Modul bleibt hier unknown). Keine globale Provides-Suche/Index- oder APT-Vollauflösung, kein neuer Provider oder Writer. Quellen https://api.launchpad.net/devel/#binary_package_publishing_history ; https://manpages.debian.org/trixie/dpkg-dev/deb.5.en.html ; https://docs.python.org/3.14/library/compression.zstd.html. Regressionen ergänzt; CI/Live für 0.1.221 offen. Weitergehende Rezeptkompositionen, vollständige Multi-Arch-/Profil-/APT-Kontexte, WF.0/1-Restpunkte offen. WF.3 PLANNED.

### LPD.WF.2 – 0.1.222 (IN_PROGRESS)
Flache, disjunkte Rezeptkomponenten (bis zu drei explizite nest/nest-part-Ziele im Wurzelverzeichnis) prüfen nun gemeinsame Git-Import-Identität, Branch/HEAD, Import-Ref, Quellverzeichnis und Zielkollisionen. Derselbe Resolver bleibt Owner für bisherigen Packaging-Workflow; bestehende Debian-Komponente unterstützt. Wiederholte Komponenten-Refs werden innerhalb eines Reports wiederverwendet. Merge/run, verschachtelte Direktiven, Tags/Commit-Pins, Überschneidungen, erzeugte Dateien und tatsächliche Assembly bleiben unbekannt; keine Mutation. Regressionen ergänzt; CI/Live für neuen HEAD offen. WF.3 PLANNED.

### LPD.WF.0/1 – 0.1.223 (IN_PROGRESS)
Mobiler Fehlervergleich nutzt project_package_rows, project_failure_candidates und group_project_failures im bestehenden abbrechbaren ReadJob. Maximal zwölf aktuelle, exakte Binärlogs der sichtbaren Auswahl; Gruppen, unbestätigte Fälle, ausgelassene Logs und Quell-/Zielbelege; Buildnavigation nur aus weiterhin aktuellen Kandidaten. Keine Reparaturfreigabe. Optionale KI-Zusammenfassung und KI-Erklärung im mobilen Preflight sichtbar als KI erforderlich / Laufzeit nicht verfügbar, keine vorgetäuschte KI. Klassische Matrix, Aufgabenfilter und Paketstatus bleiben erhalten. CI/Runtime/Live für neuen HEAD offen; tatsächliche optionale KI-Erklärung/Zusammenfassung sowie umfassende Konto-/Geräte-/Live-Abnahme bleiben offen. WF.3 PLANNED.

### LPD.WF.0/1/2 – 0.1.224 (IN_PROGRESS)
0.1.223 Mobile-Host 149888547276 PASS (APK/Emulator separat). Desktop-Dialoge bieten separat sichtbare optionale KI-Erklärung des Preflights bzw. KI-Zusammenfassung des klassischen Fehlervergleichs über CodexControls/AIActionButton und bestehenden Detailworker/ChatGPT-Plan-Transport. Nur expliziter Klick, begrenzte bereinigte vorhandene Evidenz, keine erneute klassische Abfrage, keine GitHub-Tools, Patch wird verworfen. Unverifizierte Modellantwort und klassische Daten bleiben getrennt; KI-Fehler erhält die klassischen Daten. Fehlende Einrichtung führt zur optionalen KI-Einstellung. Android weiterhin klassische Funktionen mit sichtbarem Hinweis auf fehlende Laufzeit. Regression für explizite Anfrage/Redaktion/keine Patchübernahme/Providerfehler ergänzt. CI und echte OAuth-/Modell-/Geräte-/Launchpad-Abnahme separat offen. WF.3 PLANNED.

### LPD.WF.2 – 0.1.225 (IN_PROGRESS)
0.1.224, HEAD 89c9c95e2bac7fabf0c61b2159364216dca2ed8c: Windows 48757902037, Linux 48757902102, Android 48757901950 vollständig erfolgreich (Host, beide APKs, Emulator). Geräte-/OAuth-/LIVE-Abnahme separat offen.
Erhalt der sechs Build-Depends-/Build-Conflicts-Felder im gemeinsamen PreflightReport; deduplizierte bestehende Publikationsreads, getrennte Konflikthinweise ohne Behauptung installierter Pakete oder Konfliktfreiheit. Arch-/Indep-spezifische Beziehungen ohne bestätigten Build-Zielmodus bleiben als bedingte Graphhinweise statt allgemeiner Reihenfolge erhalten. Nachrangige Alternativen und fehlende Zielarchitektur ausdrücklich kennzeichnen; tatsächliche Launchpad-Resolver-Auswahl nicht behaupten. Konkrete beobachtete Binärpublikationslinks auch für direkte Beziehungen. Debian Policy §7.7 https://www.debian.org/doc/debian-policy/ch-relationships.html ; Launchpad API https://api.launchpad.net/devel/#binary_package_publishing_history. Tests ergänzt; CI/Live für neuen HEAD offen. WF.3 PLANNED.

### LPD.WF.2 – 0.1.226 (IN_PROGRESS)
Multi-Arch: foreign bei fehlendem direkten Architekturtreffer über dieselben verifizierten Binär-Control-Metadaten als bedingten Kandidaten aus bereits beobachteter konfigurierter Architektur zeigen; kein Nachweis installierter Fremdarchitekturen. Architekturunabhängige Datei von konkreter Arch-Publikation unterscheiden. Bestehender rein lesender Public package diagnostic um optionale begrenzte Probes erweitert: echtes Ubuntu Noble debconf/amd64 Release-Archivobjekt, SHA256-geprüfter Control mit Provides debconf-2.0; bis zwei bestätigte öffentliche Recipe-Ziele im vorhandenen run_preflight. Status getrennt als LIVE_BINARY_CONTROL und LIVE_PREFLIGHT; keine neue verpflichtende Sperre und keine Launchpad-Mutation. Quellen https://www.debian.org/doc/debian-policy/ch-controlfields.html ; https://packages.ubuntu.com/noble/debconf-2.0 ; https://api.launchpad.net/devel/#archive. Tatsächlicher Probelauf und CI offen, Android zstd-Laufzeit weiter unbestätigt. WF.3 PLANNED.

### LPD.WF.2 – 0.1.227 (IN_PROGRESS)
0.1.226 öffentlicher Diagnose-Run 48818647474, Job 150101140068: LIVE_BINARY_CONTROL PASS (Ubuntu Noble amd64 debconf 1.5.86ubuntu1, Binärarchitektur all, Provides debconf-2.0, Multi-Arch foreign, SHA256 bb390da466a7461bfc87aa3e6b7cd145dae84af3e26bf437f2c0c218ba226294, +binarypub/208332985); Inventar 7 Rezepte, 16 beobachtete Ziele. LIVE_PREFLIGHT NOT_VERIFIED (GitHub HTTP 403; späterer Branch-Befund desselben Runs bestätigt Anfragelimit). Diagnose führt Preflight jetzt direkt beim ersten bestätigten Rezept aus, bevor übrige Inventar-Reads das öffentliche Limit verbrauchen; explizite 403/429-Rate-Limit-Kennzeichnung bei entsprechendem Header, kein Token-Fallback. Mobile explizite Auswahl bis acht exakte aktuelle Targets zusätzlich zur bisherigen Direktaktion; Snapshot/Revisionsprüfung, keine Netzabfrage für Auswahl. Paketstatus aus Graph erhält stabilen exakten Quell-/Rezept-/Branch-/Archiv-/Serienkontext, vorhandener Reader filtert auch bei Refresh; geändertes/mehrdeutiges Ziel nicht stillschweigend ersetzt. Host/Dispatch-Regressionen ergänzt; CI/Live für neuen HEAD offen. WF.3 PLANNED.

### LPD.WF.1/2 – 0.1.228 (IN_PROGRESS)
Gerätefeedback 0.1.224: dreifache Rohtextdarstellung des Paketstatus verwirrend. Native Android-Zielkarten projizieren bestehende RefreshTarget-Daten zu kurzer Statusaussage, Ubuntu-Serie, PPA, beobachteter Quellversion und konkreter nächster Aktion. Technische Felder und globale Diagnose separat aufklappbar, ohne zusätzliche Reads. Fehlende Schreibaktion bei aktualisierbarem Ziel verständlich erläutert; vorhandene autorisierte Bestätigung und Mutation unverändert. Kein Publikationserfolg aus bloßer Quellversion. Host-/DTO-Regressionen ergänzt; Geräte-Nachtest und neue CI offen. 0.1.227 Desktop-CI Linux 48819601301, Windows 48819601261 success, Android-Host 150104721158 success; Live 48819601317 erneut Binär-Control PASS, Recipe-Preflight NOT_VERIFIED (GitHub-Limit 403). WF.3 PLANNED.

### LPD.WF.1/2 – 0.1.229 (IN_PROGRESS)
0.1.228 HEAD a585b89d73b2dd5cdd40e7d440ab6899c6ec3d87: Windows 48820785484, Linux 48820785298, Android 48820785297 vollständig success. Desktop-Paketstatus zeigt kompakte Ziel-/Versions-/Zustandsspalten und zielbezogene nächste Aktion; vollständige rohe Belege über separate Details. Projekt-Paketketten-Dialog verwendet dieselbe kompakte Projektion wie Android; kein bestätigter aktueller Zustand bei abweichendem Publikations-SHA. Preflight Desktop startet mit nativer Befundübersicht; Graph, KI und technische Prüfbelege separat. Mobile zählt Hinweise/offene Punkte aus derselben Projektion, verbirgt lange Kanten-/Unklarheitstexte bis zum Aufklappen. Keine weiteren Reads/Writer. Unit-/Contract-Tests ergänzt, neue CI/Geräteabnahme offen. WF.3 PLANNED.

### LPD.WF.2 – 0.1.230 (IN_PROGRESS)
Reale Diagnose 48819601317 zeigte kanonisches PPA self_link https://api.launchpad.net/devel/~hotzenplotz5/+archive/ubuntu/vdr-suite-daily. Vorherige Preflight-Regex und Fixtures verwendeten vertauschte +archive/ubuntu-Reihenfolge, wodurch tatsächliche PPA-Konfiguration nicht gelesen wurde. Regex und Publikationsfixtures auf echte Form korrigiert; Identitätsgleichheit weiterhin erforderlich. Bestätigte Architekturen als beobachteter Beleg statt offene Warnung. Vorhandener CI-Live-Workflow nutzt seinen unverändert contents:read beschränkten Token ausschließlich für den expliziten öffentlichen Preflight-Getter, über denselben produktiven GitHub-HTTP-Owner, nur nach öffentlicher Repository-Metadatenbestätigung; kein Token in App/Settings/Logs, keine Writes. Laufzeit-/CI-/LIVE-Abnahme für neuen HEAD offen; WF.3 PLANNED.

### LPD.WF.2 – 0.1.231 (IN_PROGRESS)
0.1.230 HEAD 40477945576e91d0fc8f5c2ad52a74806db7f35c: Windows 48824646126 und Linux 48824646154 jeweils 566 Regressionstests mit einem Fehler (Mock nach Getter-Erzeugung, echter HTTP 401) und einem Fehlschlag (veraltete globale observed-Assertion). Linux-Paketierung und Runtime-Smokes erfolgreich, Workflow success trotz Regression failure. Beide Testursachen gezielt korrigiert: Mock vor Getter-Erzeugung und Token-Weitergabe geprüft; bestätigte Architektur bleibt observed, alle drei Beziehungen bei falscher Control-Version ausdrücklich unknown. Android 48824646165 Host und arm64 success, x86_64 fail (Maven Central HTTP 429), Emulator skipped. Öffentliche Diagnose 48824647394 Job 150122450721: LIVE_BINARY_CONTROL PASS (Noble debconf 1.5.86ubuntu1, amd64-Publikation, all, Provides debconf-2.0, Multi-Arch foreign, SHA256 bb390da466a7461bfc87aa3e6b7cd145dae84af3e26bf437f2c0c218ba226294); LIVE_PREFLIGHT PASS für vdr-plugin-web-daily-main Noble und Resolute, beide gepinnten Control-Dateien verifiziert, 14 offene Graphterme, keine Kanten. Kein APT-/Buildnachweis. Neue CI, Geräteabnahme und optionale KI/OAuth offen; WF.3 PLANNED. Keine Remote-Mutation auf Launchpad.

### LPD.WF.1/2 – 0.1.232 (IN_PROGRESS)
Gerätefeedback: „Kompatibilitätsmatrix“ und „Upload fehlgeschlagen“ ohne verständlichen Kontext. Android zeigt Buildstatus nach Ubuntu-Version, kurze eindeutige PPA-Filter, beobachteten Zielstatus, getrennte Publikation und zusammengefasste nicht bestätigte Architekturen. Bei beobachtetem Quellpaket-Uploadfehler eigener Einstieg zum exakten Rezept-Build; bei Binär-Uploadfehler konkrete Architektur und Ursachenaktion. Gemeinsamer Launchpad-Log-Owner bevorzugt bei Failed to upload das tatsächliche upload_log_url in Listen, Details und Fehlerbelegen; ohne Upload-Log bleibt vorhandenes Build-Log als Fallback. Keine Ursache aus Status geraten, keine zusätzlichen Reads bei Darstellung oder Writes. Regressionen ergänzt; CI/Runtime/Geräteabnahme offen. WF.3 PLANNED.

### LPD.WF.1/2 – 0.1.233 (IN_PROGRESS)
Gerätefeedback 0.1.228: Paketliste durch Projektwerkzeuge verdrängt, unverständliche Meldung „Upload fehlgeschlagen“. Normalansicht priorisiert Paketkarte und nächste Aktion; optionale Projektwerkzeuge standardmäßig verborgen, Sammelaktion erst bei mehreren Paketidentitäten oder explizit geöffneten Werkzeugen; keine deaktivierte Sammelprüfung bei vollständig geprüfter Seite. Beobachteten letzten Quellpaket-Uploadfehler separat je Ubuntu-Ziel zeigen, auch wenn aggregierter Paketstatus aktualisierbar ist; nicht als bestätigten aktuellen Buildstand ausgeben. Vorhandenes exakt zugeordnetes Ablehnungslog direkt öffnen, bei fehlendem Beleg bestehende Builddetails. Buildverlauf zeigt Ziel und Status, technische Felder bleiben aufklappbar. Expliziter Launchpad-Konflikt gleicher Dateiname/abweichender Inhalt wird klassisch erklärt, mit Hinweis auf eindeutige Paketversion/Recipe-Versionsmuster, keine automatische Mutation. Regressionen ergänzt; CI/Runtime/Geräteabnahme NOT_VERIFIED. WF.3 PLANNED.

### LPD.WF.1/2 – 0.1.234 (IN_PROGRESS)
Maintainer priorisiert aufgabenorientierte Benutzerführung vor WF.3. Fehlerzähler und Updatezustand dürfen sich nicht gegenseitig ausschließen: gemeinsame Beobachtung eines konkreten letzten Quellpaket-Uploadfehlers (nicht stale, tatsächlicher Attempt-Link) zählt unabhängig von der Updateklassifikation als Problem. Desktop-Projektfilter und Android-Schnellfilter verwenden denselben Beleg; letzte Ablehnung wird ausdrücklich nicht als Fehlbau des aktuellen GitHub-Commits behauptet. Desktop-Projektwerkzeuge standardmäßig verborgen, Fehleraktion delegiert an vorhandene exakte Builddiagnose; Android zeigt PPA/Serie und verständliche Ursachenaktion. Regressionen für gleichzeitiges Update und Problem, stale/fehlende Identität, erfolgreiche Folgebeobachtung und QML-Filter ohne zusätzliche Requests ergänzt. Keine neue Remote-Mutation, kein Gate. Vollständige Geräte-/Runtime-/CI-Abnahme offen. WF.3 PLANNED.

### LPD.WF.1/2 – 0.1.235 (IN_PROGRESS)
0.1.233 Windows 48880531911 und Linux 48880532161 inklusive Regressionen success. Android 48880531985: beide APKs gebaut, Host 150320579067 fail wegen statisch abgelaufenem Prüfzeitpunkt der Testfixture; Emulator 150324780465 fail beim Upgrade/Keystore-Restore nach bestätigter QML-/Paketidentität und Transportmarker, Ursache nicht abschließend belegt. 0.1.234 Host 150330831975 erreicht neue Problem-/Updatefilter-Assertions, scheitert an derselben Zeitfixture. Frischen echten Testzeitpunkt verwenden, bisherige Sichtbarkeitsassertion erhalten und packageNeedsCheck explizit prüfen. Eindeutige Dateinamenskollision aus beobachtetem Ablehnungslog als kurze klassische Problembeschreibung mit nächstem Schritt, Desktop und Android technische Details standardmäßig verborgen. Orig-Tarball-Sonderfall unterscheidet geänderten Upstream von Wiederverwendung des identischen Archivs. Kein automatischer Retry oder Versionswrite. Neue CI und Geräteabnahme offen, Emulator-Restore weiter separat NOT_VERIFIED. WF.3 PLANNED.

### LPD.WF.1/2 – 0.1.236 (IN_PROGRESS)
0.1.234 Windows 48883459364 und Linux 48883459306 success; Android-Host wie dokumentiert FAIL, APK-Läufe durch Folgeversion abgebrochen. 0.1.235 Host 150333288429 kommt über die Frischeprüfung hinaus, scheitert an widersprüchlicher Mehrziel-Testfixture (erster Status nun import_available, später building erwartet). Ablehnungsfixture auf anderes Ubuntu-Ziel verschoben, bisherige Assertions bleiben bestehen. Android: explizite erkannte Dateinamenskollision und beobachtete Recipe-Identität öffnen über vorhandenen read-only recipe_details-Pfad das zugehörige Rezept; kein Wechsel auf vermutetes Rezept. Desktop: exakter beobachteter Uploadfehler mit Log öffnet vorhandenen Log-Dialog mit Projektkontext und Aktion Rezeptversion prüfen, statt zuerst technische Analyse anzustoßen. Tests für Revision, fehlendes Rezept, Binär-Build und exakten Kontext ergänzt; keine Remote-Mutation. Neue CI/Emulator/Geräteabnahme offen. WF.3 PLANNED.

### LPD.WF.1 – 0.1.237 (IN_PROGRESS)
Aufgabenorientierter Einstieg als nächster UI-Slice: Android zeigt Problem-, Update-, laufende, ungeprüfte und aktuelle Paketstände vor GitHub-/Launchpad-Ressourcen; Prüfen und Laden weiterer Rezepte unmittelbar erreichbar. Bestehende Statusfilter und Read-Owner unverändert. Persönliche Startzähler beschreiben den geladenen Rezeptbestand und gespeicherte Beobachtungen, keine vollständige Fehlerprüfung; Cache enthält noch keine unabhängige Uploadproblem-Klassifikation für sämtliche Rezepte. Leere Ergebnisfilter erklären unvollständige Prüfung. Desktop-Projektübersicht bietet direkt anklickbare Aufgabenfilter auf vorhandenen project_task_counts/project_task_rows, inkl. gleichzeitiger Probleme und Updates; keine zusätzlichen API-Abfragen. Regressionen für Anordnung und Filterinteraktion ergänzt. 0.1.236 Windows 48884796542, Linux 48884796478 und Android-Host 150335774378 success; x86_64 150335774505 success, ARM64 150335774905 FAIL beim apt-Update (Microsoft-Paketquelle HTTP 403, Exit 100), Emulator skipped. Neue CI, Runtime und Geräteabnahme NOT_VERIFIED. WF.3 PLANNED.

### LPD.WF.1/2 – 0.1.238 (IN_PROGRESS)
Gemeinsame Aufgabenprojektion der bereits erkannten Buildlog-Findings: kompakte nächste Prüfschritte DE/EN für alle vorhandenen Fehlerklassen, konkrete fehlende Installationsdateien, begrenzte Hinweise und Vorschaukennzeichnung. Desktop und Android zeigen diese Zusammenfassung vor aufklappbaren technischen Belegen; Rohlog, Suche, Export und vorhandene klassische Analyse bleiben erreichbar. Keine Ursache aus bloßem Exitcode geraten; unbekannte Logs behalten die Rohansicht. Exakte Rezeptversionsnavigation weiterhin nur bei bestätigter Dateinamenskollision. Kein zusätzlicher Provider, keine Mutation/KI-Pflicht. 0.1.237 Android-Host 150344750916 success; weitere CI zum Zeitpunkt dieses Commits nicht abgeschlossen. Neue Unit-/QML-Regressionen ergänzt; CI/Runtime/Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.239 (IN_PROGRESS)
0.1.238 HEAD fe5fae50ddbef0aada6aad59c537726a6561f406: Windows 48887997822, Linux 48887997971 und Android 48887998613 vollständig erfolgreich, einschließlich beider APKs und Emulator. Geräteabnahme bleibt offen. Letzte beobachtete Quellpaket-Ablehnung als unabhängige öffentliche Beobachtung im bestehenden kontogetrennten Statuscache erhalten; Startseitenzähler, Teilbestand und mobile Aufgabenfilter berücksichtigen sie neben Updatezustand. Ohne exakte aktuelle Buildbelege nur letzter bekannter Fehler und explizite erneute Prüfung, kein vorgetäuschter aktueller Fehler, keine Mutation. Neue Regressionen; CI/Runtime/Geräteabnahme für 0.1.239 offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.240 (IN_PROGRESS)
Unabhängige Uploadproblem-Beobachtung auch bei teilweise lesbarer Buildhistorie, unbekanntem Status und laufendem Versuch erhalten. Nur konkrete gegenteilige abgeschlossene Buildbelege für alle beobachteten Zielserien entfernen den Hinweis; eine neue Updateklassifikation genügt nicht. SQLite- und UI-Merge verwenden denselben dreistufigen Beleg; bestehende explizite Mutationsinvalidierung bleibt. Regressionen für Teilprüfung, laufenden Versuch und gemischte Zielserien ergänzt. 0.1.239 Linux 48955498892 und Mobile-Host 150572403089 erfolgreich, weitere CI beim Commit offen. Neue CI/Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.241 (IN_PROGRESS)
Laufender Recipe-Build und letzter abgeschlossener Uploadfehler desselben Ziels unabhängig aus bereits gelesenen Buildbelegen projizieren; auch ohne vorherigen Cache beide sichtbar. Android erhält exakte Fehlerreferenz neben aktivem Build, Desktop nutzt vorhandenen Fehlerpfad. Regression für laufenden Build, stale und Binärfehler sowie erfolgreiche Folgebeobachtung. Keine neuen Provider-Reads oder Writes. 0.1.240 Windows 48956071988 und Linux 48956072010 success, Android beim letzten Abruf noch laufend. Neue CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.242 (IN_PROGRESS)
0.1.240 Android 48956071977: x86_64 success; Mobile-Host 150574340907 FAIL wegen fehlendem _is_team_package_list im SimpleNamespace der bestehenden Repository-Regression, Fixture ergänzt und Cache-Erhalt bei Teilprüfung/HTTP 504 zusätzlich geprüft. ARM64 150574340995 FAIL durch Maven Central HTTP 429 bei Gradle-Classpath (u.a. kotlin-stdlib 2.1.20), keine unbelegte Änderung der Build-Abhängigkeiten; Emulator skipped. Neue CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.243 (IN_PROGRESS)
0.1.242 HEAD 7821e731640caf400fee02e2ffa89624db875987: Windows 48957461425, Linux 48957461390 und Android 48957461402 vollständig success (Host, ARM64, x86_64, Emulator). Gemeinsame package_task_categories für Übersichtszähler und mobile Paketfilter: stale verfügbare/aktuelle Stände zählen als erneut zu prüfen; zuletzt bekannte Buildfehler und laufende Builds bleiben parallel auffindbar. Uploadproblem weiterhin unabhängig. Unit- und QML-Regression ergänzt; keine Änderung an Remote-Reads, Schreibowner oder Abnahme-Gates. Neue CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.244 (IN_PROGRESS)
Android persönliche Aufgaben-Kacheln öffnen den bereits geladenen kontoeigenen Rezeptbestand ohne erneuten Providerabruf; Filter erreichen auch spätere geladene Seiten. Unvollständigkeit sichtbar, normale Seitennavigation separat erreichbar, expliziter Refresh nutzt vorhandenen begrenzten Inventarreader. Keine Cache-Schreibautorität; normale Inline-Prüfung bleibt. Desktop behält bei Abruffehler zuletzt bekannte Fehler-/Buildzähler auch jenseits der Vorschau, kennzeichnet veralteten Stand und Uploadablehnung. Unit-/QML-Regression ergänzt. 0.1.243 Linux 48977364749 success, andere CI beim letzten Abruf offen. Neue CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.245 (IN_PROGRESS)
Eindeutiger beobachteter Fehler in der Android-Paketliste öffnet das vorhandene exakte Fehlerlog mit bestehendem Analysepfad; bei mehreren Fehlern bleibt Zielauswahl. Desktop nutzt verständliche Logdiagnose auch bei anderen tatsächlichen Buildfehlern, nicht nur Upload. Fehlende Logs behalten bisherige Diagnose/Builddetails. Aufgabenansicht prüft nur sichtbare Zeilen im bestehenden begrenzten Inline-Batch; Rückkehr verwendet kontogetrennten geladenen Bestand und Aufgabenfilter. Unit-/QML-Regressionsnachweise ergänzt, keine neuen Provider oder Writes. 0.1.244 Mobile-Host 150643943096 success, übrige CI bei Prüfung offen. Neue CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.246 (IN_PROGRESS)
Gemeinsame kurze DE/EN-Projektion der vier Paketphasen in Android-Zieldetails sowie Desktop-Zielauswahl und Projekt-Paketstatusdialog, vor technischen Belegen. Binärstand/Publikation nur bei bestätigter aktueller Quellidentität; letzte Rezeptbeobachtung und stale ausdrücklich gekennzeichnet. Keine zusätzliche Provider-Abfrage oder Mutation. Regression für alte Quellversion, fehlenden Attempt, ausstehende/observed Publikation und stale. 0.1.245 Mobile-Host 150645321024 success; weitere CI beim Abruf offen. Neue CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.247 (IN_PROGRESS)
Gerätefeedback 0.1.242: Prüfaktivität verdrängt bekannte Aufgabenfilter, redundanter Wartet-Button vergrößert Karten, Aktivität zeigt Verwaltungsmenü, Projektvorschau mischt Ressourcen. Erste Korrektur: Aufgabenklassifikation während checking/queued aus letztem beobachteten Status, stale Updates separat erläutert, kompakte Aktivitätszeile statt deaktiviertem Button, Detaildisclosure bleibt. Android 0.1.246 Host 150646157432 FAIL wegen erweitertem DTO stagesDe/stagesEn; bestehende Assertion gezielt erweitert. ARM64 150646157166 FAIL Maven Central HTTP 429; keine spekulativen Dependency-Änderungen. Windows/Linux 0.1.246 success. Offen: tatsächliche Laufzeitmessung, Wiederverwendung des vorhandenen Rezeptinventars in Batchprüfung, unabhängige Navigation, Aktivitätsansicht und eindeutige Projekt-/Ressourcendarstellung. Neue CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.248 (IN_PROGRESS)
Gerätefeedback: Aktivität statt Verwaltungsraster mit bestehendem PPA-Dashboard-Einstieg, vorhandener kontobezogener Buildüberwachung (nur beobachtete Änderungen, keine Gesamtzahlen), Paketierungsaufträgen und aufklappbarer Launchpad-Verwaltung. Startseite zeigt tatsächliche lokale Projekte mit Repository-/Recipe-/PPA-Anzahl und trennt zuletzt geladene Ressourcen; keine neue Zuordnungsheuristik oder automatische Projektanlage. QML-Regression für sichtbare Aktivitätsnavigation und vorhandenen Dashboardpfad. Laufende Builds über vorhandenen PPA-Dashboardpfad, noch kein neuer globaler Aktivitätsfeed. Neue CI und Geräteabnahme offen; Performance-Messung/Wiederverwendung und unabhängige Bedienung offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.249 (IN_PROGRESS)
Gerätefeedback 0.1.248: mehrere Paketvergleiche scheitern mit ServerNotFoundError beim Launchpad-Verbindungsaufbau. Codebefund: team_recipe_status öffnete eine zweite Sitzung und lud Rezept, Basisrepository, Konto und Import erneut im review_recipe. Dieselben im laufenden Worker beobachteten Ressourcen werden jetzt weitergereicht, alle Identitäts-/Zielprüfungen bleiben aktiv. Eine anonyme Sitzung pro sequenzieller Vergleichscharge; DNS-Fehler beim Sitzungsstart einmal abbrechbar wiederholen, nach erneutem DNS-Fehler keine weiteren Sitzungsstarts in dieser Charge. Einzelne andere Lesefehler bleiben isoliert, neuer Vergleich startet frisch. Android zeigt bei fehlender Quellbestätigung den Rezeptnamen als Titel und kennzeichnet die unbestätigte GitHub-Quelle. Regressionsfälle für Ressourcenwiederverwendung, begrenzten DNS-Fehler und QML ergänzt. Ursache der realen Android-Namensauflösung bleibt unbestätigt; lokaler Git-DNS-Fehler und fehlende PySide6/launchpadlib, CI und Geräteabnahme offen. Keine Mutation, keine Änderung an DNS/TLS/Proxy, kein neues Gate. Performance-Messung mit realen Daten und WF.3 weiter offen.


### LPD.AND.6 – 0.1.250 (IN_PROGRESS)
Maintainer meldet fehlendes 0.1.249-Update trotz erfolgreicher ARM64-APK. Ursache im bestehenden mobile_updates: ausschließlich erfolgreicher Gesamtworkflow zulässig; x86_64 scheiterte mit Maven Central HTTP 429. Wiederholung des bestehenden Runs 49078891563 (Head a99b712d6d28924bffeb45362b43bf3875b86716) jetzt vollständig success inklusive Host, beide ABIs und Emulator; Windows 49078891540 und Linux 49078891587 ebenfalls success. Neue enge ARM64-Ausnahme für abgeschlossenen fehlgeschlagenen Gesamtworkflow: exakte vier aktuelle Jobs aus bestehender Workflow-API, identischer Run und Commit, Host und ARM64 success, x86_64 failure, Emulator skipped. Andere Fehlerkonstellationen bleiben ausgeschlossen; x86_64 und erfolgreiche Gesamtworkflows unverändert. Derselbe Nachweis bei Download erneut; bisherige Artefaktidentität, SHA256, signiertes APK, natives Paket/Signer/Version und expliziter Installer bleiben unverändert. Keine CI-/Workflowänderung, kein neuer Gate oder Provider. Offline-Regressionen ergänzt. Lokaler Git-DNS FAIL und PySide6/launchpadlib fehlen (geprüft); neue CI und Geräteabnahme offen. WF.1 Performance und WF.3 weiterhin offen.


### LPD.WF.1 – 0.1.251 (IN_PROGRESS)
Gerätefeedback 0.1.249: Paketdetailkarte zeigt Git-SHAs, Branch, Versionsstrings und ModuleNotFoundError, aber keine verständliche Wirkung des Updates. Gemeinsame package_next_step-Projektion aus bereits beobachtetem Zustand unterscheidet Rezeptänderung, Quellcodeimport, Neubau, laufenden Bau, Bau-/Uploadproblem, Publikation, unbekannten/veralteten Stand und App-internen Prüfungsfehler. Android zeigt die Handlungserklärung vor Aktionszeile und technischen Details, gruppiert identische Hinweise nach Ziel, vollständige Belege bleiben aufklappbar. Existierende Analyse und Korrekturpfade bleiben zuständig, keine erfundene Fehlerursache oder neue automatische Mutation. Quellpaketreader verwendet lzma/bz2; im gepinnten p4a 3762c88c56e3443efb8eba2a02a2604b680240fd sind liblzma/libbz2 explizite optionale Abhängigkeiten für _lzma/_bz2 und fehlten im Mobile-Deployment. Beide vorhandenen nativen Rezepte ergänzt; konkrete Ursache des Screenshot-Fehlers ohne Modulname noch nicht eindeutig bestätigt. Technischer Fehler nennt nun das fehlende Modul; Android-Start prüft beide Codecs diagnostisch, kein neues Gate. Offline-Regressionen ergänzt; CI und Geräteabnahme offen. WF.3 PLANNED.


### LPD.WF.1 – 0.1.252 (IN_PROGRESS)
0.1.251 Head 5e27ea665a4cc5af66912f050331a95b01efa033: Linux 49084160892, Windows 49084160930 und Mobile-Host 150985645515 success. Android ARM64 150985645771 und x86_64 150985645835 FAIL beim Bau von liblzma: autoreconf ruft autopoint auf, das auf dem Runner nicht vorhanden ist (No such file or directory). Emulator skipped. Bestehende mobile CI-Abhängigkeitsinstallation um autopoint/gettext ergänzt; keine Änderung an Codec-Versionen, Laufzeitlogik, Signaturen oder Gates. Koordinierter 0.1.252-Build und native Codec-/Geräteabnahme offen.


### Android CI – Maven Central HTTP 429 (IN_PROGRESS)
0.1.252 Head 885da2d6ff1ec4249129b448b29b0bacd8c1f2c8: Windows 49096827337, Linux 49096827334, Mobile-Host 151025661209 und x86_64 151025660911 success; ARM64 151025661132 erreichte Gradle, scheiterte beim externen Maven Central HTTP 429. Bestehende setup-java-Aktion speichert Gradle-Abhängigkeiten und Wrapper gemeinsam für beide ABIs; Cache-Key aus eingecheckten Toolchain-Eingaben, nicht Produktversion. Gepinnter p4a-Gradle-Aufruf erhält genau einen Retry nach 30 Sekunden ausschließlich bei belegtem Maven Central 429, ohne erneuten nativen Build. Keine Spiegelserver, keine Änderung von Signatur, Berechtigungen oder CI-Gates. Offline-Vertragstests ergänzt; tatsächlicher Cache-Hit und CI-Wirkung noch offen. Produktversion bleibt 0.1.252 (reine CI-Korrektur). Bereits laufender ARM64-Retry bleibt erhalten; neuer Cache wirkt ab nächstem regulären Android-Workflow.


### LPD.WF.1 – 0.1.253 (IN_PROGRESS)
0.1.252 Head 885da2d6ff1ec4249129b448b29b0bacd8c1f2c8: Windows 49096827337, Linux 49096827334 und Android 49096827322 nach Retry vollständig success. Nächster Performance-Slice: account_recipe_matches liest bei verschiedenen GitHub-Repositories desselben Kontos erneut die Recipe-Collection, obwohl der erfolgreiche zielbezogene Index nur den ersten Treffer speichert. Vollständig gelesene reine DetailRow-Inventur nun kontogetrennt innerhalb der bestehenden sequenziellen Vergleichscharge wiederverwenden, Kontext vor jedem Ergebnis zurücksetzen. Unvollständige oder fehlerhafte Inventur nicht übernehmen; Import-URL/Backreference, aktueller Ref, Rezept und Ziel weiterhin wie bisher prüfen. Keine Ausweitung des bestehenden Zeit-/Seitenlimits und keine Cache-Schreibautorität. Debug-Laufzeit je Ergebnis ohne Identitäten; Regressionen für einen statt zwei Inventarabrufe, frische Importprüfung und Teilinventur. Neue CI/Live-Laufzeitmessung/Geräteabnahme offen; WF.3 PLANNED. Erstmalige reguläre CI mit Gradle-Cache und gezieltem Retry aus e324c75.


### LPD.WF.1 – 0.1.254 (IN_PROGRESS)
0.1.253 Head 46abaa5a235295602dc20f86097c1c50555733ab: Windows 49101640901, Linux 49101640941 und Android 49101641133 vollständig success. Mobile Navigation während Sammelprüfung: bestehende _batch_result_ready-Freigabe jetzt auch für beobachteten Build, exaktes Fehlerlog und vorhandene Leseaktionen; keine neue Parallelabfrage. Beim Verlassen einer aktiven Sammelprüfung zur Kindansicht eine einzige seitenlokale Rückkehrbeobachtung (Request + DetailPage, keine reviewed DTOs) behalten. Bereits laufende Abfrage abbrechen/auslaufen lassen, spätes Ergebnis verwerfen; Zurück zeigt die geladene Liste sofort und erfordert für Paketaktionen eine erneute Prüfung. Konto-/Workspace-Wechsel und clear verwerfen Rückkehrbeobachtung. QML-Regression mit blockierter zweiter Abfrage und Rückkehr ohne neuen Inventurabruf ergänzt. Kein neuer Worker, Gate, Provider oder Write-Owner. CI/Geräteabnahme offen; echte Hintergrundfortsetzung und globale Aktivitätsansicht weiterhin offen, WF.3 PLANNED.


### LPD.WF.1 – 0.1.255 (IN_PROGRESS)
Mobile-Host 0.1.254 (151056248885) und Linux 49106507415 success, restliche CI beim Weiterarbeiten noch offen. Android-Aktivität erhält direkte aktuelle Projekt-Buildansicht für explizite owner/PPA-Ressourcen sowie aktuelle Ansicht der geladenen Archivliste. Der vorhandene multi_dashboard-Owner akzeptiert qualifizierte PPA-Identitäten für diese Lesestrecke und nutzt unverändert current_build_snapshot (Debian-Versionsordnung vor Statusfilter, PPA/Serie/Architektur getrennt, Teilbeobachtung unbekannte Zähler). Maximal fünf PPAs pro Seite; keine Behauptung kontoweiter vollständiger Zähler, keine neue Polling-Schleife oder parallele Statusautorität. Historisches Dashboard, Log-/Buildnavigation und Schreibowner bleiben erhalten. Regressionen für gleichnamige PPAs unterschiedlicher Eigentümer, Filter-/Identitätserhalt und QML-Projekteinstieg. Neue CI und Geräteabnahme offen. WF.1 verbleibend: aktuelle Fehlergruppen und reale Laufzeitmessung, WF.3 PLANNED.


### LPD.WF.1 – 0.1.256 (IN_PROGRESS)
0.1.255 Head d94d9dcd0bfa3c9f3e51dc99dcf5a32305a93f8e: Windows 49106897590, Linux 49106897544 und Android 49106897593 success. Fehleranalyse jetzt aus aktueller Android-Aktivität über sichtbare, beobachtete Binärversuche (maximal zwölf HTTPS-Logs im vorhandenen Worker). Ohne Git-SHA und Quellpublikationsidentität bleiben Versuche einzeln; exakte Projektquellgruppen unverändert. Gemeinsame build_log_problem_summary-Projektion aus normalisierter Signatur, verständliche nächste Handlung vor ausklappbaren technischen Belegen, Navigation zum vorhandenen Log. Tests für historische/abgebrochene Ausschlüsse, fehlende gemeinsame Identität, Diagnose und QML-Einstieg ergänzt. Neue CI und Geräteabnahme offen. WF.3 als nächster fachlicher Abschnitt; WF.1 Live-Messung/Abnahme offen.


### LPD.WF.3 – 0.1.257 (IN_PROGRESS)
Erster durchgängiger Android-Slice: vorhandenes Preflight-Ergebnis (maximal acht Ziele) als Vorschlag lokal im bestehenden kontobezogenen QSettings-Store speichern, ein Plan pro Konto, expliziter Ersatz. Exakte Rezept-/Ref-/PPA-/Serienidentität über Digest, Reihenfolge und offene Kanten aus bestehendem DependencyGraph; keine Tokens, keine reviewed DTOs. Unter Aktivität offline erneut öffnen, explizites Paketstände prüfen nutzt review_recipe und bestehende read-only Session-Wiederverwendung, erkennt geänderte Identität oder fehlende Bestätigung und Veröffentlichung des geplanten SHA. Unveröffentlichte direkte Vorgänger werden als Wartehinweis angezeigt. Keine automatische Mutation, keine neue Datenbank oder Worker. Offline-Regressionen und QML-Einstieg ergänzt; CI/Live-Abnahme offen. Noch offen: persistente bestätigte Ausführungsschritte, Pause/Fortsetzen konkreter Aufträge, POST-Unsicherheit, Abgleich mit Refresh-/Setup-/Repair-Belegen, Desktop-Parität.


### LPD.WF.4 – 0.1.258 (IN_PROGRESS)
0.1.257 Head af3bedb14b419c3c705bb0eddb43794ef3eb5146: Windows 49114289062, Linux 49114289098, Android 49114289071 vollständig success. Gerätefeedback Desktop: Buildlog zeigt Ursache, aber unklarer nächster Schritt. Primäre Korrektur vorbereiten führt in bestehenden packaging_analysis-Worker, schließt alten Logdialog; kompakter Problemtext, Ziel und technische Details getrennt. Ergebnis unterscheidet neueren erfolgreichen Build, vorhandenen Fix, geprüften Vorschlag und fehlende eindeutige Korrektur; passende Hauptaktion vor Details. Auch klassischer reviewed Vorschlag kann bei vollständiger exakter Zielidentität und bestehender Authentifizierung über explizite Commit-und-Bau-Bestätigung in unveränderten RepairCycle eintreten. Keine neue Analyse-/Schreibautorität oder CI-Gates. UI-Regressionen ergänzt; CI/Windows-Runtime und konkrete Live-Reparatur vdr-plugin-web offen. WF.3 bleibt IN_PROGRESS.


### LPD.WF.4 – 0.1.259 (IN_PROGRESS)
0.1.258 Head 585b798b794aa583782be891a9c81d3dc04d3c91: Windows 49119592916, Linux 49119592944 und Android 49119592931 success. Live-Windows-Feedback: vdr-plugin-web vorhandener Fix auf main erkannt, Rezeptänderung bestätigt, Resolute-Auftrag 4128137 accepted/Needs building. Veröffentlichung nicht belegt; Noble separat prüfen. Statusdialog projiziert jetzt exakt beobachteten RefreshTarget und bestehende RepairCycle-/RepairFollowupPage-Phasen als verständliche Schritte; keine Erfolgsmeldung aus altem Quellpaket oder angenommenem Auftrag. Beide Desktop-Statusdialoge nutzen dieselbe Anzeige, Rohbelege aufklappbar. Nach bestätigter Veröffentlichung gezielte bestehende project_correction_readback-Aktualisierung für betroffene Quelle im aktiven Projekt. Keine Änderung der Reparaturmutation, Zeitlimits oder Retry-Owner. Regressionen ergänzt; CI/Windows-Runtime offen. WF.3 bleibt IN_PROGRESS.

### LPD.WF.4 – 0.1.260 (IN_PROGRESS)
0.1.259 Head fce4b15158ee030ff5a68d73fc7a799b768d8e62: Windows 49121720547 und Linux 49121720529 success; Android 49121720541 beim Abruf in_progress. Desktop-Bestätigung priorisiert vorhandenen Fix gegenüber Alternativcommit, erklärt Rezeptzweigwechsel, betroffene Serien, ausgewähltes Bauziel, GitHub-Commit bzw. dessen Entfall. Vorhandener Fix im selben Zweig nutzt denselben Dialog; vollständige technische Belege und Diffs aufklappbar, Cancel bleibt Default. Bestehende Mutations- und Statusowner unverändert. UI-Regressionen ergänzt; lokale Ausführung, CI 0.1.260, Windows-Runtime und Live-Veröffentlichung NOT_VERIFIED. WF.3 bleibt IN_PROGRESS.

### LPD.WF.4 – 0.1.261 (IN_PROGRESS)
0.1.260 Head 419c92e1987ed52b3775d554246947e7cbab361b: Linux 49122979410 success, Windows 49122979414 und Android 49122979406 in_progress beim Abruf. Desktop: Hauptfenster besitzt Timer der bestehenden begrenzten Reparaturfortsetzung; Schließen der Fortschrittsansicht beendet sie nicht. Kontenbezogenes lokales Journal exakter Reparaturziele, keine Diffs/Quellpatches oder wiederhergestellte Schreibfreigabe. Nach Neustart und nach Ende der begrenzten Live-Fortsetzung gezielte lesende Nachverfolgung über bestehenden Worker/Readback, 60s mit Backoff bei Fehlern. Ungewisse Mutation erfordert vorhandenen expliziten Folgepfad, kein POST aus gespeichertem Journal. Statusleistenmenü für laufende/pausierte/abgeschlossene Reparaturen, vorhandene optionale Desktop-Notices, gezielte Projektaktualisierung bei beobachtetem Wechsel. Nur eine live automatische Fortsetzung gleichzeitig wie zuvor, andere Aufträge lesend verfolgt. Bekannte laufende Projektziele standardmäßig automatisch lesen, explizite Einstellungen unverändert. UI-/Persistenzregressionen ergänzt; lokale Ausführung, CI, Windows-Runtime, Live-Abnahme und Android-Parität offen. WF.3 bleibt IN_PROGRESS.

### LPD.WF.3 – 0.1.262 (IN_PROGRESS)
0.1.261 Head bfd9f2c5bdc377e06437aadec5a8504bd0a40aaa: Windows 49123726531, Linux 49123726548 und Android 49123726544 vollständig success. Desktop-Auftragszentrum als globale nichtmodale Sicht auf bestehende Setup-Journale, Reparaturbelege, einen gespeicherten Kettenvorschlag pro Konto und bekannte laufende/fehlgeschlagene Zielbeobachtungen des geladenen Projekts. Getrennte Typen, keine irreführende Gesamtzahl eindeutiger Aufträge; bestehende Status- und Schreibowner, lokale Setup-Liste ohne Remote-Mutation, vorhandene Aktionen/Readback, kein neuer Timer. Desktop-Preflight speichert denselben advisory Chain-Plan wie Android und prüft ihn explizit über package_chain_page im vorhandenen Worker. Kein automatischer Build aus dem Plan, keine Wiederherstellung von Schreibautorität. UI-/Kontentrennungsregressionen ergänzt; lokale Ausführung, CI 0.1.262, Windows-/Live-Abnahme offen. Nächster Slice: persistente bestätigte Ausführungsschritte und Abgleich mit bestehenden Refresh-/Setup-/Repair-Belegen. WF.4 bleibt IN_PROGRESS.

### LPD.WF.3 – 0.1.263 (IN_PROGRESS)
0.1.262 Head ce2c206b050cb9a4e500f436aaeb8c0e03709911: Linux 49155665892 Job 151212496835 FAIL vor Tests bei apt update (packages.microsoft.com noble InRelease HTTP 403), Windows 49155665931 und Android 49155665875 beim Abruf in_progress. Desktop-Paketketten: bestehender Vorschlag erhält konten-/plandigestbezogenen lokalen Ausführungszustand, Zeitstempel und letzte Schrittbeobachtungen ohne reviewed DTOs. Explizites Aktivieren/Pausieren/Fortsetzen ohne POST. Frische vorhandene Kettenprüfung korreliert exakte Import-/Buildbelege, passende Einrichtungs- und Reparaturaufträge; bestätigte Publikation der Vorgänger vor Vorschlag des Einzelschritts. Explizite zielbezogene Bestätigung und erneuter Worker-Abgleich vor genau einem Import oder Build über advance_refresh mit bestehendem persistierten Intent. Keine Wiederholung akzeptierter/unbestätigter phase-specific Buildbelege. Kein automatischer Build aus gespeichertem Plan, keine neue Queue/Timer. Regressionen ergänzt; CI/Live/Windows und mobile Parität offen. Nächster Slice: explizit bestätigte abhängige automatische Fortsetzung, keine implizite Mutation nach Neustart.

### LPD.WF.3 – 0.1.264 (IN_PROGRESS)
0.1.263 Head c0e48e586e7485010386158dd8787428286db369: Windows 49156382702, Linux 49156382757 und Android 49156382743 vollständig success. Desktop: explizite Bestätigung des konkreten gespeicherten Kettenplans (SHA, Rezept, PPA, Serie, Reihenfolge, offene Abhängigkeiten), laufzeitgebundene automatische Ausführung über bestehenden gemeinsamen Reparatur-Hintergrundtakt und serialisierten Worker. Pro Durchlauf frischer begrenzter Planabgleich, höchstens ein Import-/Buildschritt über vorhandenen advance_refresh-Owner, direkte Vorgänger erst nach exakt bestätigter Veröffentlichung. Vorhandene Auftragsbelege und bereits versuchte Schritte verhindern automatische Wiederholung; geänderte Ziele, Buildfehler oder ungewisse Worker-Fehler pausieren. Wartezeit mit Backoff bis 480 s; keine neue Queue oder Timer, keine automatische Schreibfreigabe nach Neustart/Kontowechsel. Auftragszentrum zeigt Automatik und Abschluss; manuelle Einzelschritte bleiben. Offene externe/virtuelle Abhängigkeiten weiterhin keine APT-Garantie. Regressionen ergänzt; CI/Live/Windows-Abnahme offen. Nächster Slice: Reparatur innerhalb laufender Ketten mit expliziter Anpassung geänderter Quellidentität; Android-Parität folgt. WF.4 bleibt IN_PROGRESS.

### LPD.WF.3/4 – 0.1.265 (IN_PROGRESS)
0.1.264 Head bb2a10607bbdd1e807d01444c2a3b15143a7d6bc: Windows 49158485326, Linux 49158485492 und Android 49158485193 vollständig success. Desktop-Auftragszentrum: ausgewählten fehlgeschlagenen Kettenschritt frisch gegen das exakte Planziel prüfen; vorhandenen Buildbeleg oder beobachteten konkreten Fehlversuch auswählen und bestehenden repair_build/packaging_analysis-Owner öffnen. Automatik pausiert. Neuer Reparaturstand nur als read-only Übernahmevorschlag aus kontobezogenem Reparaturbeleg und frisch verifizierter Quell-/Binärveröffentlichung; alter Identitätsdigest einschließlich vorherigem Rezepttext/Zweig/SHA muss passen. Erneute begrenzte Preflight-Metadatenprüfung derselben Ziele, Graph neu berechnen; unveränderte Zielidentitäten erhalten, Änderungen einzeln offenlegen. Explizite Planübernahme, danach bestehende manuelle Prüfung/erneut bestätigte Automatik. Kein neuer Schreibowner, kein automatisches Umdeuten fremder Quell-/Rezeptänderungen; komponierte Packaging-Komponenten und weitere geänderte Ziele ohne passenden Reparaturbeleg erfordern neue Vorabprüfung. Regressionen ergänzt; CI/Live/Windows-Abnahme offen. Nächster Slice: mobile Parität der Ketten und Reparaturführung.

### LPD.WF.3/4 – 0.1.266 (IN_PROGRESS)
0.1.265 Head f688a7b5bc8b3ef01efd045ec134e91b599c963d: Linux 49160041994 success, Windows 49160042090 und Android 49160042071 in_progress beim ersten Abruf. Android erweitert bestehenden Aktivitätsbereich um Paketketten-Auftragsansicht und konto-/actorbezogenes Reparaturjournal; Setup und Build-Aktivität bleiben bestehende Owner. Gemeinsame chain_execution/repair_tracking-Module im APK; persistente Planphase und Beobachtungen, explizite Bestätigung exakter Schritte/ganzer Plan, sitzungsgebundener automatischer Tick, Pausieren, vorhandene Reparaturanalyse und bestätigte Reparaturübernahme mit neuer Graphprüfung. Bestehender 30s Setup-Takt verteilt freie Command-Worker-Slots fair, Backoff und kein Android-Hintergrunddienst für Mutationen. Reparaturjournal lesend weiterverfolgen, pausieren und öffnen; nach Prozessende keine automatische Ausführung. Android: vorhandene Quellkorrektur/Recipe-Branch-Update über bestehende Bestätigungs- und Schreibowner; explizit bestätigter sitzungsgebundener RepairCycle mit begrenzter Laufzeit, shared timer/worker und lesender Nachverfolgung danach. Reparaturdetails bleiben in der vorhandenen mobilen Ansicht; keine identische Desktop-Tabellenoberfläche. Geräte-/Live-Abnahme und CI offen. WF.3/4 bleiben IN_PROGRESS.

### 0.1.267 – Bedienkorrektur Paketketten / Projektzentrale (IN_PROGRESS)
Maintainer-Test 0.1.264: Paketketten waren hinter Weitere Projektwerkzeuge → Build-Vorabprüfung und separatem Auftragsdialog nicht intuitiv erreichbar. Funktionale WF.4-Wiederverwendung zurückgestellt, vorhandene WF.3/4-Owner unverändert. Desktop: sichtbare Register Pakete/Paketketten/Aktivität/Paket einrichten; echte Statuszahlen und kompakte Filter; direkte Kettenplanung aus Projektzielen (PPA/Serie, vorhandenes Limit acht, nicht geprüfte Ziele ausweisen), bestehender Preflight-Worker liefert Inline-Graph, explizite Übernahme in vorhandenen Plan. Gespeicherter Plan visuell mit tatsächlichen Abhängigkeitskanten und beobachtetem Status; vorhandene Automatik, Prüfung, Einzelschritte und Reparaturen direkt im selben Register. Aktivität eingebettet, technische Belege bei Bedarf. Kontoweiter Einzelplanvertrag und alle bestehenden Schreibowner bleiben erhalten. Android nicht verändert. Fokus-Regressionen ergänzt; CI/Windows-Runtime und Nutzerabnahme offen, keine neue Backend-Funktion.

### LPD.WF.4 – 0.1.268 (IN_PROGRESS)
0.1.267 Head 8861194ea423af20fd157eb0de66ac6975e30fe7: Linux 49162709234, Android 49162709294 success, Windows 49162709210 FAIL durch alten Reitertest; Korrektur 0d6ac1488029810961603f9731a439b6410962ce ohne Versionsänderung löste gemäß bestehendem Workflow keinen neuen Lauf aus. Wiederaufnahme funktionaler Roadmap: bestehendes Repair-Tracking erweitert um Hash konkreter erkannter Fehlerbelege (keine Rohlogs), Buildtyp/Architektur/Buildreferenz und Fix-Digest; bestehende Publikationsprüfung bleibt einzige Erfolgsautorität. Nur ein frisch unabhängig geprüfter deterministischer oder optionaler KI-Kandidat, gleicher kontobezogener Fehler, gleiche Repository- und Rezept-/Zielidentität und gleicher Diff bzw. exakt bereits veröffentlichter Quellcommit erhalten einen Hinweis auf bekannten Erfolg. Vorhandene Bestätigung und Schreibowner bleiben unverändert, keine automatische Wiederanwendung. Alte Belege ohne Signatur bleiben Historie, keine Treffer; Komponenten und abweichende Serien/Rezepte/Fixes nicht als identisch bewerten. Desktop-Aktivität enthält Provenienz; Android verwendet denselben Hinweis und Journal. Regressionen ergänzt; CI/Live/Windows/Android-Abnahme offen. Weiter: native Debian-Dateiansicht/-editor und Mehrdatei-Korrektur über vorhandene Draft-Owner, danach Quilt und DEB-Inspektion.

### LPD.WF.4 – 0.1.269 (IN_PROGRESS)
0.1.268 Head 814133a535e121d9ba656c658725d9af9591ebb0: Linux 49172989124 success, Windows 49172989132 und Android 49172989102 FAIL durch Architekturzugriff bei veraltetem Log (gemeinsamer Regressionstest); Android APKs und Emulator erfolgreich. Fehlerpfad korrigiert. Desktop-Paketübersicht: direkt sichtbare Aktion Debian-Dateien bearbeiten, ausgewähltes bestätigtes einfaches Basisrezept; vorhandener Worker liest gepinnten debian-Baum mit bis zu 24 regulären UTF-8-LF-Dateien (inkl. oberer patches-Ebene), zeigt ausgelassene Dateien. Native Mehrdatei-Bearbeitung mit sichtbaren Änderungen, Grundhervorhebung, Review/Diff; frische Rezept-/Branch-/Repository-/Tree-/Preimage-Prüfung, gemeinsamer packaging_draft-Finalizer, bestehender GitHub-Commit- und RepairCycle-Owner, optionaler Import/Build. Keine zusätzliche Schreibautorität, keine automatische Mutation beim Öffnen, keine neue Persistenz. Konto-/Projektwechsel und geänderte Quellen invalidieren Übernahme; unbestätigte Änderungen bleiben im Editor. Erste Version bearbeitet vorhandene Dateien; Neuanlage/Löschung, Quilt-spezifische Konflikt-/Serienverwaltung, zusammengesetzte Rezepte, Android-Editor und DEB-Inspektion bleiben offen. Regressionen ergänzt; CI/Live/Windows-Abnahme offen.


### LPD.WF.4 – 0.1.270 (IN_PROGRESS)
0.1.269 Head c61dbfe2f219385dfe3b3ef432dfae604e080619: Windows 49177957764 und Linux 49177957719 success, Android 49177957755 beim Abruf queued. Erster Quilt-UI-Slice im bestehenden Debian-Editor: vorhandene series-Datei explizit auswählen; flache Einträge in tatsächlicher Reihenfolge anzeigen, umsortieren, aktivieren/deaktivieren, vorhandene ungenutzte Patchdateien aufnehmen und zur Bearbeitung öffnen. Kommentare, Optionen und LF/EOF bleiben erhalten; nur explizite Disable-Markierung wird als inaktiver Eintrag interpretiert. Unveränderter gemeinsamer Draft-/Commit-/RepairCycle-Owner, keine zusätzliche Remote-Operation. Regressionen ergänzt; lokale Ausführung, CI und Windows-Runtime offen. Neuanlage von Patchdateien und exakte Konfliktprüfung gegen gepinnten Upstream folgen; WF.4 bleibt IN_PROGRESS.


### LPD.WF.4 – 0.1.271 (IN_PROGRESS)
Quilt-Neuanlage regulärer flacher .patch/.diff-Dateien zu vorhandener geladener series-Datei über bestehenden Mehrdatei-Draft- und Commit-Owner; neue Pfade nur bei frischem Fehlen im gepinnten Baum, Modus 100644, keine allgemeine Dateianlage. Gemeinsame source_patches-Engine prüft tatsächliche series-Dateien und gepinnte Quellpreimages inklusive lokaler Änderungen (bis vier series, je 24 Patches und 32 Quelldateien). Exakte Anwendung, Kontextabweichung und nicht prüfbarer Umfang als advisory Evidenz im Review, kein zusätzlicher Commit-Gate und keine Behauptung dpkg-source-/Build-Erfolg. Regressionen ergänzt; lokale Ausführung, CI, Windows-Runtime und Live-Abnahme offen. Erstinitialisierung ohne series-Datei, verschachtelte Patchdateien im UI und Android-Parität offen. Nächster fachlicher Abschnitt nach Abnahme: DEB-Inspektion.


### LPD.WF.4 – 0.1.272 (IN_PROGRESS)
Abschließende Querschnittsprüfung des Quilt-Slices: Android build_apk.sh kopiert die neuen gemeinsamen Quilt-Module explizit mit (packaging_draft importiert quilt_series), bestehende Android-UI bleibt unverändert. Desktop weist auf flache Patchnamen hin; exakte Replay-Evidenz unterscheidet Kontextkonflikt und nicht aktive geänderte Dateien. Offscreen-UI- und Staging-Regression ergänzt. Keine neue CI-Sperre. CI und reale Windows-/Linux-/Live-Abnahme offen; 0.1.272 gemeinsame Version. WF.4 bleibt IN_PROGRESS; DEB-Inspektion nächster fachlicher Abschnitt.


### LPD.8.0 – Desktop-Redesign nach Maintainer-Feedback (0.1.273, IN_PROGRESS)
Die visuelle Abnahme der bisherigen Oberfläche ist laut Maintainer fehlgeschlagen. Freigegebenes Ziel: projektzentrierte native IDE mit linker Navigation, zentraler Arbeitsfläche und kontextbezogenem Inspektor statt Aktionssammlungen und separater Fenster. DEB-Inspektion als nächste Funktionsphase zurückgestellt. Erster struktureller Slice: vorhandener ProjectProfilesPanel in der Seitenleiste, kompakte Projektliste; Paketübersicht als Master-Detail mit ausschließlich tatsächlich beobachteten Daten und zentralen Aktionen (Rezept, Historie, GitHub, Debian-Editor, vorhandene Status-/Update-/Korrekturpfade). Auswahl bei inkrementeller Aktualisierung über exakte Zielidentität erhalten. Bestehende Paketketten-/Aktivitäts-/Setup-Owner und Persistenz unverändert. Hell/Dunkel konsistente Navigation. Offscreen-Regression ergänzt; CI/Windows-Runtime/visuelle Abnahme offen. Nächster Slice: integrierter Debian-/Quilt-Editor und Build-Diagnose, keine produktiven Mockup-Daten.


### LPD.8.0 – Integrierte Arbeitsflächen (0.1.274, IN_PROGRESS)
0.1.272 Windows 49179543325 und Linux 49179543190 success; Android 49179543225: beide APKs und Emulator success, Host 151288972931 scheiterte vor Tests bei apt (packages.microsoft.com HTTP 403). Desktop: vorhandener Debian-/Quilt-Editor als temporäre Projektarbeitsfläche, Quilt-Pane und Editor/Diff im selben Splitter; kein zweites Patchfenster. Vorhandenes lokales Entwurfs-/Review- und Commit-Verhalten erhalten; Kontextwechsel invalidiert Review, Entwurf bleibt bis Schließen bzw. Rückkehr erhalten. Projektbezogenes Buildlog als integrierte Arbeitsfläche mit bestehenden Aktionen, Kontextwechsel schließt alte Logansicht. Keine Änderung der Worker/Adapter/Autorisierungen. Offscreen-Tests ergänzt, CI/Windows-Runtime/visuelle Abnahme offen. Redesign bleibt IN_PROGRESS; weitere Detailflächen und Android-Layout separat.


### LPD.8.0 – Paketstatus und gemeinsames Designsystem (0.1.275, IN_PROGRESS)
0.1.273 Linux 49181243016 success beim Abruf. Paketstatus aus vorhandenem compact_package_status/package_stage_summary als integrierte Projektarbeitsfläche, vier getrennte Beobachtungsphasen, vorhandene Navigation und technische Evidenz; keine erneute API-Abfrage beim Öffnen, projekt- und kontogebundene Folgeaktionen. Inspector benennt die tatsächliche nächste Handlung, blendet doppelte Aktionen aus und kompaktifiziert Fakten. Native palette-basierte gemeinsame Widget-Stile für Hauptfenster und Dialoge, vorhandene Hell/Dunkel-Einstellung unverändert. Offscreen-Regression für Kontextwechsel und aktualisierter bestehender Late-Probe-Testkontext. CI/Windows-Runtime/visuelle Abnahme offen; keine Behauptung vollständiger Mockup-Parität. Weitere Build-/Rezept-/Reparaturdetailflächen sowie Android-Redesign folgen im selben LPD.8.0-Auftrag.


### LPD.8.0 – Persistente Projektnavigation (0.1.276, IN_PROGRESS)
0.1.273 Windows 49181243105 Job 151294400380 FAIL: 624 Tests, ein alter Layout-Test erwartet ProjectProfilesPanel als Kind von PackageHome statt neuer Seitenleiste. 0.1.274 Linux 49181436967 success. Sidebar bleibt nun durchgehend sichtbar, auch in Ressourcenansichten; bestehende Profilwahl öffnet die Projektzentrale ohne neue Konto-/Quellautorität. Test für explizite fremde PPA prüft weiterhin exakten Read-Pfad und unverändertes Konto, zusätzlich persistente Seitenleiste und Projektwechsel aus Ressourcenansicht. CI/Windows-Runtime und visuelle Abnahme offen; keine neue Funktion außerhalb des UI-Redesigns.


### LPD.8.0 – Sidebar-Bedienkorrektur (0.1.277, IN_PROGRESS)
0.1.274 Windows 49181436988 Job 151295022904 FAIL (625 Tests): alter Panel-Parent-Test und fehlender sync_editor_context-Mock; beide Testkontexte bereits in 0.1.275/276 angepasst. Aktives Projekt in der persistenten Sidebar erneut anklicken öffnet Projektzentrale auch aus Ressourcenansicht. Vorhandene lokale Profiloperationen direkt im sichtbaren Verwaltungsmenü, Reihenfolge und Entfernen ohne Remote-Schreibpfad; Entfernen leert lokale aktive Arbeitsfläche. Regression für erneute Auswahl und Menüstatus ergänzt. CI und visuelle Windows-/Linux-Abnahme offen. Redesign bleibt IN_PROGRESS; keine behauptete vollständige Mockup-Parität.


### LPD.8.0 – Dashboard-Regression (0.1.278, IN_PROGRESS)
0.1.277 Linux 49181958309, Android 49181958305 und APK 49183330634 success; Windows 49181958308 (Job 151296733607) FAIL: 624/625 Tests bestanden, verbliebene veraltete Erwartung in test_dashboard_uses_contextual_filters_and_compact_ppa_selection (project_profiles.isHidden()). Test korrigiert auf persistente sichtbare Sidebar mit expliziter Parent-Prüfung; alle übrigen Dashboard-Assertions unverändert. Relevante Navigations-, Kontext-, Layout- und Desktop-Tests auf weitere alte Sichtbarkeits-/Parent-Erwartungen geprüft. Produktivlogik unverändert. Neue CI und visuelle Abnahme ausstehend; LPD.8.0 bleibt IN_PROGRESS.


### LPD.8.0 – Rezept-, Build- und Reparaturarbeitsflächen (0.1.279, IN_PROGRESS)
0.1.278 Linux 49225812941, Android 49225812882, APK 49227294971 success; Windows 49225812894 erster Versuch alle 625 Regressionen PASS, Installerbau abgebrochen, Wiederholung beim Abruf in_progress. Rezeptdetails aus Projekt erhalten explizite Request-Identität, bestehende Editorlogik als Arbeitsfläche mit unveränderten Speicheroperationen, Kontextwechsel erhält Entwurf und deaktiviert kontextfremde Aktionen. Projektbezogene Builddetails und Reparaturanalyse als Arbeitsflächen über bestehende DTOs/Worker; bestehende Commit-/Retry-/KI-Aktionen und Bestätigungen erhalten, exakter Projektkontext auch beim erneuten Analyseaufruf. Kontextfremde Ergebnisse werden nicht als aktuelles Projekt dargestellt. Offscreen-Regression erweitert. Neue CI und visuelle Abnahme offen; Android-Layout und weitere Reparaturstatus-/Konfigurationsflächen noch offen.


### LPD.8.0 – Daily-Konfiguration und Reparaturstatus (0.1.280, IN_PROGRESS)
Daily-/Ubuntu-Konfiguration als native Projektarbeitsfläche, paralleler lokaler Rezeptentwurf bleibt beim Wechsel erhalten; bestehender RecipeSettings-Speicherpfad und Kontextprüfung. Projektzugehöriger manueller Reparaturstatus integriert; automatische Reparatursteuerung bleibt bewusst accountweiter bestehender modeless Owner, da Schließen die autorisierte Fortsetzung nicht beenden darf. Kontextfremde späte Build-/Log-Ergebnisse verworfen. Regression für echte Rezept-/Daily-Widgets und Kontextwechsel ergänzt. CI und visuelle Abnahme offen; Android-Layout und accountweite Fortschrittsdarstellung weiter offen.


### LPD.8.0 – Verbindliche Mockup-Referenz und Paketübersicht (0.1.281, IN_PROGRESS)
Maintainer bestätigt den hellen Desktop-Entwurf ausdrücklich als perfekte Windows-Referenz: Paketkopf mit Versions-/Statuskennzeichnung, Breadcrumb, horizontale Bereichsnavigation, zweispaltige Informations-/Statusflächen, Schnellaktionen, Aktivität und Buildhistorie. Der zuvor vorhandene Inspektor allein erfüllt dieses Ziel nicht. Android behält die separate A1/A2/A3-Designboard-Referenz. Implementiert: eigene dynamische Paketübersicht aus exakter ausgewählter Projektzeile, erneute Projektion bei Statusänderung, kein Wechsel auf fremdes Ziel; bestehende Paketaktionen und Worker wiederverwendet. Buildversuche nur aus vorhandenen Beobachtungen, keine vollständige Historie behauptet. DEB-Inspektion als noch nicht implementiert markiert; Upstream-/Maintainer-/Abhängigkeitsdaten nicht erfunden. Fokusregression ergänzt. Visual-/Windows-/CI-Abnahme offen. Nächste Schritte: echte integrierte Quell-/Build-Historienflächen, optische Angleichung der Navigation und Android-Designboard; kein DONE vor tatsächlicher Abnahme.


### LPD.8.0 – Paketübersicht Nachprüfung (0.1.282, IN_PROGRESS)
Exakte vorhandene binary_builds-Reihenfolge (Architektur, Status, Link) geprüft und Projektion korrigiert; Binärbuild-Detailnavigation nutzt denselben vorhandenen DashboardBuildContext, keine zusätzliche Build-Abfrage beim Rendern. Stale-Hinweis und Sprache der vier Phasen aus bestehendem Vertrag, XML-Escaping korrigiert. Fokusregression prüft reale DTO-Felder und Aktionsweitergabe. CI/visuelle Abnahme ausstehend.


### LPD.8.0 – Lebenszyklus eingebetteter Registerkarten (0.1.283, IN_PROGRESS)
0.1.282 Windows 49237494650 (Job 151475773497) FAIL: 625/626 Tests bestanden; ausgeblendeter Paketstatus blieb nach Projektwechsel registriert. Ursache im Presenter: close() bei einem durch QTabWidget ausgeblendeten Dialog garantiert kein finished-Signal. Explizites Detach mit anschließender Ablehnung bei Projektwechsel und Tab-Ersatz, keine Annahme ausstehender Aktionen; Rezept-/Daily-Entwürfe bleiben projektübergreifend erhalten. Vorhandene Regression unverändert in ihrer Erwartung, zusätzlich verdeckten Tab-Ersatz und Registerkartenanzahl geprüft. Linux 49237494604, Android 49237494627 und APK 49239337798 success. Neue CI ausstehend. Präzisierung der Designreferenz: Der vom Maintainer zuletzt ausdrücklich bestätigte Windows-Entwurf zeigt die dunkle IDE mit Arbeitsbaum, Quilt-Patchliste, Editor und Diff nebeneinander, unterem Log-/Analysebereich sowie rechtem Paketinspektor. Der helle Entwurf ist ergänzende Übersichtsreferenz, nicht Ersatz für die bestätigte dunkle Vorlage.


### LPD.8.0 – Dunkle IDE-Arbeitsfläche (0.1.284, IN_PROGRESS)
0.1.283 Windows 49253190005, Linux 49253190065, Android 49253190070 und APK 49255527989 success. Umsetzung der bestätigten dunklen Windows-Referenz im bestehenden DebianEditor: Datei-Navigation links, Quilt-Serienliste oben, Editor/Diff nebeneinander, Prüf-/Ausgabe unten, exakter Paket-/Zielinspektor rechts. Lokale, verzögerte und begrenzte Dateidiff-Vorschau ohne I/O, getrennt vom durch bestehenden Review gelieferten Gesamtdiff; keine zusätzliche Commit-Autorität. Builddetails/Log nutzen beobachtete Buildidentitäten und vorhandene Owner. Projektstatistiken während Editorarbeit ausgeblendet. Regression ergänzt; neue CI und visuelle Windows-Abnahme offen. Noch offen: gemeinsamer Projekt-/Dateibaum und tatsächliche Log-/Analyseflächen innerhalb des unteren Bereichs, Patchtabellen-Spalten, Metadaten/Abhängigkeiten, Android-Design und DEB-Inspektion.


### LPD.8.0 – Quilt-Tabelle (0.1.285, IN_PROGRESS)
Patchliste in der dunklen IDE-Arbeitsfläche als native vier-spaltige Tabelle, Reihenfolge und Zustand ausschließlich aus bestehendem series_rows-Vertrag, Beschreibung nur tatsächlicher DEP-3-/Subject-Header, nicht geladene Dateien gekennzeichnet. Keine per-Patch-OK-/Konfliktbehauptung aus serienbezogenem Replay. Kompakte zweizeilige Aktionsleiste statt überbreiter Reihe, Auswahl nach Dateiname bzw. physischem Zeilenindex erhalten. Vorhandener lokaler Quilt- und Remote-Review-/Commit-Owner unverändert. Regression für Spalten, Auswahl und Zustand ergänzt. Neue CI und visuelle Abnahme offen; untere echte Log-/Analyseintegration sowie gemeinsamer Arbeitsbaum bleiben offen.


### LPD.8.0 – Windows-Regressionslauf stabilisieren (0.1.286, IN_PROGRESS)
0.1.285 Head 8fc684c6508d2dba1f346ff290bf37eb6f289a73: Linux 49275763324 und Android 49275763031 success; Windows 49275763020 cancelled während Regression, Job-Limit 40 Minuten erreicht. 0.1.283 Windows 49253190005: 626 Tests in 1845.321 s bestanden. Navigationstest-Fixture hat kein QApplication.exec(); DeferredDelete explizit zustellen und tatsächliche MainWindow-Freigabe prüfen, späte Timer-Callbacks gegen die geschlossene Fixture absichern. Unveränderte globale Palette/Stylesheet nicht erneut setzen; Regression für unverändertes und geändertes Theme ergänzt. Windows unittest unbuffered mit vollständiger Laufzeitenliste, keine Testauslassung, keine Timeout-Erhöhung, keine neue Zeit-Sperre. Ursache der gesamten Laufzeit und Windows-Besserung erst mit neuem Lauf bestätigt; CI/Windows-Runtime offen. Dunkle IDE-Referenz und offene LPD.8.0-Slices unverändert.


### LPD.8.0 – Gemeinsamer Projekt-/Dateibaum (0.1.287, IN_PROGRESS)
0.1.286 Head 632426fd29a2f400eb63e8c7e911a495c4ce1178: Windows 49333591905 success (627 Regressionen in 732.749 s statt 1845.321 s bei 0.1.283; Installer, Start, Upgrade/Neustart success), Linux 49333591802 success, Android 49333591892 success nach x86_64-Download-Timeout und Wiederholung; Emulator success. Projektliste in bestehender globaler Rail als nativer Baum; aktiver kontextgültiger DebianEditor projiziert exakte Repository-/Branch-/HEAD-Identität, geladene Verzeichnisse/Dateien, nicht geladene deaktiviert und lokale Änderungen. Auswahl und Quilt-Aktionen nutzen den bestehenden Editor-Draft; interner Dateibereich bei eingebetteter aktiver Arbeitsfläche ausgeblendet, außerhalb erhalten. Kontext-/Ansichtswechsel entfernt Dateiknoten ohne Entwurfsverlust. Keine neue Remote-Operation oder vollständige Upstream-Baum-Behauptung. Fokusregression ergänzt, CI/visuelle Abnahme offen. Nächster Slice: echte Buildlog-/Analyseflächen im unteren Editorbereich; danach Metadaten/Abhängigkeiten, horizontale Bereichsnavigation und DEB-Inspektion.


### LPD.8.0 – Integrierter Build-/Analysebereich (0.1.288, IN_PROGRESS)
Die vorhandenen Build-Details-, Log- und Reparaturanalyse-Dialoge werden bei aktiver kontextgültiger Debian-Arbeitsfläche und exakt übereinstimmender Projekt-, Repository-, Rezept-, PPA-, Serien- und beobachteter Buildidentität als Tabs im unteren Bereich eingebettet. Bestehende Dialogaktionen, Such-, Kopier-, Export-, Prüf-, Korrektur- und Remote-Owner bleiben erhalten. Nicht passende Buildkontexte behalten den bisherigen Projekt-Tab. Bei Kontextverlust/Editorende werden eingebettete Ausgaben explizit entfernt; keine Annahme ausstehender Aktionen durch Schließen. Fokusregression ergänzt. CI und visuelle Abnahme offen; Metadaten/Abhängigkeiten und horizontale Bereichsnavigation sowie DEB-Inspektion folgen.


### LPD.8.0 – Paketmetadaten und Abhängigkeiten (0.1.289, IN_PROGRESS)
0.1.288 Head a5f27345bb476083aac0c51cbc4e0b39d10298e3: Windows 49343260791, Linux 49343260792 und Android 49343260838 success. Rechter Debian-Inspektor projiziert begrenzt geladene control-Stanzas, eindeutige Quellidentität und Changelog-Version aus vorhandenem Draft; Maintainer, Homepage, weitere deklarierte Felder, Binärpakete, getrennte Build-/Laufzeitrelationen inklusive Alternativen, Architektur-/Profilbedingungen und Substvars unverändert in ihrer Bedeutung. Lokaler Entwurf sichtbar getrennt von Git-Quellstand und beobachteter PPA-Version; fehlende oder mehrdeutige Metadaten nicht erfunden. Keine Auflösung, Installation, zusätzlichen Remote-Abfragen oder Änderungen am Review-/Commit-Owner. Fokus-Contract und Qt-Regression ergänzt; CI/visuelle Abnahme offen. Horizontale Bereichsnavigation und DEB-Inspektion folgen.


### LPD.8.0 – Durchgängige Paketnavigation (0.1.290, IN_PROGRESS)
0.1.289 Head bc09fbdba5fa8a27c30501e785f6a5fdcc9549ca: Windows 49347591499, Linux 49347591461 und Android 49347591444 success. Gemeinsame horizontale Paketnavigation oberhalb der vorhandenen Projektarbeitsflächen; Übersicht, Debian-Quelle, Quilt, beobachtete Builds und Logs anhand aktueller exakter Paketidentität. Vorhandener Editor bleibt Entwurfsowner, Quelle/Patches wechseln lokal; beobachtete Build-/Log-Ausgabe bleibt im Editor bzw. vorhandener Projektansicht. Aktiver Abschnitt aus sichtbarem Tab, kein neuer Remote-Owner. Vollständige Buildhistorie und GitHub bleiben über vorhandene Schnellaktionen erreichbar. DEB-Inspektion noch deaktiviert; Fokusregression ergänzt, CI/visuelle Abnahme offen.


### LPD.WF.4 / LPD.8.0 – Lokale DEB-Inspektion (0.1.291, IN_PROGRESS)
Erster nativer DEB-Leseslice in der horizontalen Paketnavigation: benutzergewählte lokale Datei, tatsächliches Debian-ar-Format 2.0, begrenzte Control-/Daten-tar-Streams (gzip, xz/lzma, bzip2, unkomprimiert, Zstandard mit verfügbarer Python-Laufzeit), Control-Text inklusive deklarierter Abhängigkeiten sowie Dateiliste mit Typ, Modus, Größe und Linkziel, Steuerdateien/Skriptnamen. Keine Extraktion auf Dateisystem, Installation oder Ausführung. Bestehender Detail-Worker, Projekt-/Konto-/Paketscope, veraltete Antworten verworfen; keine neue Remote- oder Schreibautorität. Begrenzte Liste explizit gekennzeichnet, lokale Datei ausdrücklich ohne bestätigte Launchpad-Provenienz. Direkte Auswahl veröffentlichter PPA-Binärdateien und Android-Parität noch offen. Contract- und UI-Regression ergänzt; CI/visuelle Abnahme offen.


## LPD.API – Systematischer API-Ausbau Launchpad und GitHub (beauftragt 2026-12-14)

Status: IN_PROGRESS. Bestehende LPD.WF.4–8, LPD.6, LPD.8 und LPD.AND erweitern, nicht ersetzen. Ziel: die für Entwicklung, Paketierung und Veröffentlichung relevanten offiziell verfügbaren Funktionen vollständig inventarisieren und in durchgängigen Arbeitsabläufen erschließen. Kein Nachbau jedes Endpunkts ohne fachlichen Nutzen. Klassische Nutzung ohne KI, bestehende Autoritäten/Adapter und Berechtigungen, native UI, kein Pflichtserver. AGENTS.md unverändert. API_EVALUATION.md erhält die fortlaufende Capability-Matrix (dokumentiert / implementiert / Live-Evidenz / nicht verfügbar getrennt). Keine neuen CI- oder Freigabegates.

| Teilphase | Inhalt / Ergebnis | Status |
| --- | --- | --- |
| LPD.WF.4 | Direkte DEB-Inspektion exakter Launchpad-Binärpublikationen, Quellarchive, Control-/Datei-/Versionsvergleich; lokal weiterhin unabhängig | IN_PROGRESS |
| LPD.WF.5.0 | API-Inventar beider Anbieter: Ressourcen, Operationen, Versionen, Rechte, Pagination, Limits, Fehler, aktuelle Implementierung und konkrete Lücken | IN_PROGRESS |
| LPD.WF.5.1 | GitHub-Quellcodebrowser, Branch-/Tag-/Commit-Historie, Diffs und Vergleiche; vorhandene gepinnte Git- und Draft-Owner wiederverwenden | IN_PROGRESS |
| LPD.WF.5.2 | Upstream/Forks: ahead/behind/diverged, Sync, verfügbare Änderungen und überholte Patches; Übernahme nur über bestehende bestätigte Schreibpfade | IN_PROGRESS |
| LPD.WF.5.3 | Pull Requests, Reviews, Kommentare, Mergezustand; Launchpad Merge Proposals nach API-Evaluation | IN_PROGRESS |
| LPD.WF.5.4 | Actions/Checks erweitern: Artefakte, Check Runs, Annotationen, Job-/Run-Vergleich und gezielter Retry, bestehende Owner | IN_PROGRESS |
| LPD.WF.5.5 | GitHub Issues und Launchpad Bugs, Labels, Zuweisungen, Meilensteine, verknüpfte Fehler/Builds; Launchpad-Projekt-/Teamfunktionen | IN_PROGRESS |
| LPD.WF.6 | Releases, Tags, Changelog/Release Notes, projektweite Versionen, Daily/Stable-Promotion und Publikationsnachweis | PLANNED |
| LPD.STATS | PPA-Downloadzahlen je exakter Binärpublikation, Version/Zeitraum; Builder-/Warteschlangeninformationen und tatsächliche Abdeckung | PLANNED |
| LPD.SEC | Verfügbare GitHub-Sicherheits-/Dependabot-/Code-Scanning-/Dependency-Review-Daten sowie Launchpad-Bug-/CVE-Bezüge; Rechte/Plan und Evidenz prüfen | PLANNED |
| LPD.API.EXT | Relevanzprüfung weiterer Launchpad-Funktionen (Blueprints, Übersetzungen, Snap/Rock/Charm) und GitHub Projects/GraphQL; keine pauschale Verfügbarkeitsbehauptung | PLANNED |
| LPD.WF.7 | Lokale Paketbuilds (Linux / optional WSL2), Benachrichtigungen | PLANNED |
| LPD.AND | Android-/Tablet-Parität der neuen Funktionen über denselben Core | IN_PROGRESS |
| LPD.8 | Gesamt-Abnahme, Performance, Signierung/Distribution und Release 1.0 | IN_PROGRESS |

Reihenfolge: unmittelbare DEB-Erweiterung, Inventar parallel fortschreiben, dann WF.5.1–5.5 und WF.6; Statistiken und Sicherheit als gezielte Erweiterungen, Android-Parität und Produktabnahme kontinuierlich berücksichtigen. Unbekannte oder nicht autorisierte API-Fähigkeiten nicht als verfügbar ausgeben. Keine globalen Vollscans, keine Scraping-Fallbacks. Gezielte offizielle API-Evaluation pro Slice; bestehende Limits/Fehlerpfade, serverseitige Berechtigungen und Remote-Readback. Keine künstliche CI-Pause.

0.1.291 Head f116e744899ba850b225ebd85e3b606d0778ae36: Windows 49356151178, Linux 49356151316, Android 49356151352 jeweils success. Direkte PPA-DEB-Inspektion noch offen; nächste produktive Arbeit.


### LPD.WF.4 – Verifizierte PPA-DEB-Inspektion (0.1.292, IN_PROGRESS)
Die DEB-Navigation bietet bei beobachteter exakter Quellpublikation die Wahl PPA oder lokale Datei. Bestehender Worker lädt die aktuelle Published-Quellpublikation anhand API-Identität (PPA, Serie, Name, Version), listet begrenzt die direkt zugehörigen Published-Binärdatensätze; explizite Auswahl mit Version und Architektur. Erneute Identitätsprüfung, vorhandener binaryFileUrls(include_meta=True)-Owner verifiziert HTTPS, Größe und SHA256 (gezielte Datei bis 64 MiB, bestehendes begrenztes Lesefenster). Gemeinsamer DEB-Parser liest dieselben Archivstrukturen im Speicher; Control-Identität muss Name/Version/Architektur bestätigen. Publikationsbeleg getrennt von Git-Provenienz. Keine neue Remote-Schreibautorität; lokaler Pfad unabhängig, Auswahl/Ergebnis konto-/projekt-/publikationsgebunden. Contract-Regression ergänzt; CI/Live-PPA-/visuelle Abnahme offen. Nächster Slice WF.5.0/5.1: GitHub-Inventar, Quellbrowser und Historie.


### LPD.WF.5.0/5.1 – GitHub-Quellbrowser und Historie (0.1.293, IN_PROGRESS)
0.1.292 Head 09858919b8306735898ffcb0b7297aeb3c94aece: Windows 49374237954, Linux 49374237847, Android 49374237958 jeweils success. Native GitHub-Quelle in gemeinsamer Paketnavigation; beobachteter SHA oder explizit aufgelöster Standardbranch, unveränderlicher Git-Commit/Baum, bedarfsgerechte Verzeichnisnavigation, reguläre UTF-8-Dateien bis 256 KiB mit SHA-1-Git-Blob-Abgleich, keine Submodul-/Symlink-Verfolgung. Commit-Liste gepinnt und paginiert, Commitdetails und verfügbare Textdiffs separat, historischer Snapshot wählbar. Bestehende GitHub-Credentials/REST/PinnedTree, Worker und Projektscope; keine zusätzlichen Schreibrechte, Entwürfe unverändert. Contract- und UI-Einstiegsregression ergänzt. CI, visuelle/Live-Abnahme, Branch-/Tag-Auswahl und Upstream-Vergleich offen; Android-UI-Parität folgt.


### LPD.WF.5.1 – Branches, Tags und Commit-Vergleich (0.1.294, IN_PROGRESS)
Quellbrowser: paginierte offizielle Branch-/Tag-Listen, Öffnen der jeweils beobachteten Commit-SHAs, gerichteter Vergleich aktueller Snapshot als Base → gewählter Ref/Commit als Head. Status ahead/behind/diverged/identical, API-Zähler und maximal 300 gemeldete Dateien mit verfügbaren Patch-Ausschnitten; kein vollständiger Diff behauptet. Keine Änderung der Rezeptquelle, Branches, Tags oder Entwürfe. Contract-Regression ergänzt; 0.1.293 CI beim Abruf laufend, aktuelle CI und visuelle/Live-Abnahme offen. Nächster Slice WF.5.2 Upstream/Fork-Vergleich anhand bestätigter Eltern-/Quellrepository-Identität.


### LPD.WF.5.2 – Upstream-/Fork-Vergleich (0.1.295, IN_PROGRESS)
GitHub-Quellbrowser listet die direkt durch GET repository gelieferten parent/source-Beziehungen eines Forks. Nutzer wählt bestätigte Beziehung; Upstream-ID/Name/Standardbranch und Branch-Commit frisch gelesen. Vergleich gepinnter Fork-Snapshot als Base gegen Upstream-SHA als Head innerhalb GitHub-Forknetzwerk, getrennte Upstream-only/Fork-only-Commitzahlen und vorhandene Dateipatches. Keine automatische Sync-/Merge-/Rezeptänderung; Commit-Divergenz ist kein Nachweis entbehrlicher Quilt-Patches. Contract-Regression ergänzt. 0.1.294 CI beim Abruf laufend; Live-/Geräteabnahme, gezielte Patch-Übernahmeprüfung und expliziter Sync-Workflow offen. WF.5.3 Pull Requests und Reviews folgen.


### LPD.WF.5.3 – Pull Requests und Reviews, lesender Slice (0.1.296, IN_PROGRESS)
GitHub-Quellbrowser: paginierte PR-Liste (open/closed/all), Details mit tatsächlichem Draft-, Merge- und Mergeable-Zustand (null bleibt unbekannt), Quell-/Zielrefs, Beschreibung, Dateidiffs, Reviews samt Commit-ID, allgemeine und Inline-Kommentare. Detailseiten an ausgewählte PR-Nummer/Head-/Base-SHA gebunden und vor/nach Collection-Read geprüft. Bestehende REST-/Credential-/Worker-Owner, keine zusätzliche Remote-Schreibautorität; kein Merge-Versprechen aus mergeable. Contract-Regression für Pagination, Kommentare und geänderten PR-Stand ergänzt. CI und Live-/Geräteabnahme offen. Nächste Slices: explizite PR-Erstellung, Kommentare/Reviews und Merge über vorhandene autorisierte Schreibpfade, danach WF.5.4 Checks/Artefakte.


### LPD.8.0 / WF.5 – Direkter GitHub-Arbeitsbereich ohne PPA (0.1.297, IN_PROGRESS)
0.1.296 Head 1476d647d9c055ebc0a200761634be1d28a0a010: Windows 49385825264, Linux 49385825191, Android 49385825200 success. Maintainer-Screenshot 0.1.292: Repository ohne bestätigte Zuordnung, sichtbarer Inspector führte über Paketübersicht oder separaten GitHub-Listenbereich. Der seit 0.1.293 vorhandene native Quellbrowser war bereits über Paketnavigation ohne PPA erreichbar; nun expliziter Einstieg im Inspector und in Schnellaktionen, Nur-GitHub-Primäraktion nutzt denselben Owner. Repository-Übersicht bezeichnet den tatsächlichen Kontext ohne PPA-/Serien-Platzhalter und zeigt keine Paketbauaktion ohne Zuordnung. GitHub-Quellarbeitsfläche nutzt vorhandenen Platz ohne Projektkopf. Bestehende Repository-Verwaltung, Einrichtung, Paketkontext und Remote-Owner bleiben erhalten. Fokusregression ergänzt. CI und visuelle Geräteabnahme offen. Nächster funktionaler Slice WF.5.3 schreibende PR-Aktionen; weitere Rail-/PPA-Gruppen-Verbesserungen nach visueller Prüfung.


### LPD.WF.5.3 – Schreibende PR-Aktionen (0.1.298, IN_PROGRESS)
Native PR-Erstellung im gewählten Zielrepository mit explizitem Quellrepository, Head-/Base-Branch, Titel, Beschreibung und Draft-Option; allgemeine PR-Kommentare, Review (Approve/Comment/Request changes) und Merge (merge/squash/rebase). Bestehender GitHub-Transport, authentifizierte Identität und serialisierter Detail-Worker, frische PR-Head-/Base-Identität vor Änderung, Merge mit erwartetem Head-SHA, gezielter Readback der erzeugten Ressourcen, kein automatisches Wiederholen. Keine produktive Testmutation. Contract-Regression ergänzt; CI, Live-/Geräteabnahme offen. Ausgehende PRs direkt aus der Fork-Upstream-Ansicht und Inline-Review-Kommentare bleiben offen; danach WF.5.4 Checks/Artefakte.


### LPD.WF.5.3 – Ausgehende Upstream-PRs und Inline-Kommentare (0.1.299, IN_PROGRESS)
Aus der bestätigten Fork-Beziehung parent/source direkt einen PR vom expliziten Fork-Branch zum gewählten Upstream-Branch erstellen; Remote-Beziehung und Zielidentität frisch prüfen, vorhandenen PR-Erstellungsowner wiederverwenden. Bestätigte PR-Details mit tatsächlicher Zielidentität bleiben im ursprünglichen Projekt sichtbar; optionaler GitHub-Link. Einzeilige Inline-Kommentare in vorhandenen vollständigen Diff-Hunks mit LEFT/RIGHT und tatsächlicher Dateizeile; vor POST dieselbe PR-Dateiseite und Head/Base erneut lesen, spezifischen Kommentar per GET bestätigen. Keine produktive Testmutation. Contract-Regression für Diff-Positionen, abweichende Zeilen und Fork-Ziele ergänzt; CI/Live-/Geräteabnahme offen. Mehrzeilige Kommentare und umfassende fremde PR-Arbeitsbereiche noch offen. Nächster funktionaler Slice WF.5.4 Checks/Artefakte.


### LPD.8.0 – Kompakte Projekt-/Ressourcen-Navigation (0.1.300, IN_PROGRESS)
Maintainer-Screenshot: ein einzelnes Projekt beansprucht fast die gesamte Rail-Höhe, Ressourcenbereich unten mit Scrollbar. Ursache: Projektpanel mit Stretch 1, Ressourcenliste auf 330px limitiert. Projektbaum verwendet sichtbare Zeilen als bevorzugte Höhe (begrenzte Vorschau für lange Bäume, eigener Scrollbereich), Ressourcenliste direkt darunter mit freier Resthöhe; keine feste 330px-Grenze. Datei-Baum bleibt beim aktiven Editor integriert; keine Änderung an Auswahl, Navigation, Daten oder Remote-Owner. Fokusregression für Einzelprojekt und viele Projekte ergänzt; CI/Windows-visuelle Abnahme offen. WF.5.4 bleibt nächster funktionaler Slice.


### LPD.8.0 – Gemeinsame Zurück-Navigation (0.1.301, IN_PROGRESS)
Maintainer meldet fehlenden konsistenten Rückweg. Globaler nativer Header-Button und Alt+Links; begrenzter sitzungsbezogener Ressourcenverlauf mit Anfrageidentität und Seitenoffset, Projektregisterkarten-Verlauf innerhalb derselben Projektidentität, GitHub-Unteransichten mit bereits beobachteten DTOs. Projektpicker und Editor-Ausgabe können ohne Schließen verlassen werden; bestehende Entwürfe und Registerkarten bleiben erhalten. Kein Wiederausführen von Schreibaktionen; vorhandene Navigation/Worker und Kontoscope bleiben maßgeblich. GitHub-Pagination klar als Seitenwechsel bezeichnet. Fokusregression für Ressourcenverlauf und offene Projektregisterkarten ergänzt. CI und visuelle Windows-Abnahme offen. Nicht alle eigenständigen modalen Dialoge oder Editor-Unterzustände haben bereits einen Verlauf; Android-Parität offen. WF.5.4 bleibt nächster funktionaler Slice.


### LPD.8.0 – Zurück innerhalb des Debian-Editors (0.1.302, IN_PROGRESS)
Begrenzter lokaler Navigationsverlauf für geladene Dateien, Quelle/Quilt, Serienauswahl und tatsächlich noch vorhandene Ausgaberegisterkarten. Globaler Zurück-Button nutzt den Editor-Verlauf zuerst; eigener Editor-Rückweg auch außerhalb des eingebetteten Arbeitsbereichs. Entwürfe, Revisionen, Review-/Commit-Owner und offene Ausgaben bleiben erhalten. Kontextverlust leert Verlauf; keine Wiederherstellung geschlossener Ausgaben, keine Mutation beim Zurückgehen. Fokusregression ergänzt. CI und visuelle Abnahme offen; eigenständige modale Dialoge und Android noch separat zu prüfen. WF.5.4 bleibt nächster funktionaler Slice.


### LPD.8.0 – Android-Hauptnavigation und Build-Log-Rückweg (0.1.303, IN_PROGRESS)
Android: nativer Rückweg auch außerhalb der API-Unterseiten; begrenzter Verlauf der Hauptbereiche, tatsächliche Herkunft einer neu geöffneten Remote-Ansicht und gemeinsamer Header-/System-Back. Vorhandener RemoteViews-Unterverlauf bleibt maßgeblich; bewusst durch Hauptnavigation verworfene Provider-Ansichten werden nicht wiederbelebt. Konten-/Projektkontextwechsel leert Verlauf. Desktop: eingebettete Build-Details bleiben beim Öffnen des Logs erhalten; eigenständiger Build-Log kann über die ursprüngliche Build-Identität frische Details laden. Fokusregression für mobile Hauptnavigation und Rückkehr zur Herkunft ergänzt. CI und Geräteabnahme offen; weitere eigenständige Dialogketten separat prüfen. WF.5.4 bleibt nächster funktionaler Slice.


### LPD.WF.5.4 – Check Runs, Annotationen und Run-Artefakte (0.1.304, IN_PROGRESS)
Checks im nativen GitHub-Quellbereich zum ausgewählten Commit, paginiert mit filter=all und tatsächlichen GitHub-Status-/Ergebnis-/Ausgabefeldern. Annotationen zum ausgewählten Check mit Datei, Zeilen, Spalten, Meldung und Details; Check-ID/Head-SHA vor Collection-Read verifiziert. Run-Artefakte über bestehende Actions-Ansicht mit Workflow-/Run-/Head-Identität, Größe, Ablauf, Digest; keine versuchsspezifische Zuordnung behauptet. Bestehende REST-/Credential-/Worker- und Navigationsowner. Fokusregression ergänzt, CI/Live-/Geräteabnahme offen. Nativer Artefaktdownload, Job-/Run-Vergleich, einzelner Job-Retry und mobile Parität folgen.


### LPD.WF.5.4 – Nativer Artefaktexport (0.1.305, IN_PROGRESS)
Aus ausgewähltem Workflow-Run das konkrete ZIP-Artefakt über Dateidialog speichern; Run/Workflow/Head und Artefakt-ID/Name/Größe/Digest vor Download erneut prüfen. Bestehenden HTTPS-Streaming-Owner wiederverwenden, temporäre Datei am Zielort, atomare Übernahme nach ZIP- und verfügbarer SHA-256-Prüfung. Ohne gelieferten Digest lokale Prüfsumme ausdrücklich als nicht gegen GitHub verifiziert kennzeichnen. Keine automatische Extraktion, Installation oder Ausführung. Regression für Digest-Abweichung, Ablauf und fehlenden Digest ergänzt; CI/Live/visuelle Abnahme offen. Nächster Slice: einzelner Job-Retry, Job-/Run-Vergleich, mobile Parität.


### LPD.WF.5.4 – Gezielter Job-Neustart (0.1.306, IN_PROGRESS)
Aus der bestehenden Jobliste einen konkreten abgeschlossenen Job wiederholen. Vor POST die beobachtete Jobseite des exakten Versuchs und aktuellen Run-Zustand prüfen; bestehende GitHub-Identität, Schreibowner und Worker nutzen. GitHub kann abhängige Jobs mit ausführen; UI weist darauf hin. HTTP-Annahme und beobachteter Run-Zustand getrennt, kein automatisches Wiederholen nach ungewisser Antwort. Contract-Regression ergänzt; CI/Live-Abnahme offen. Job-/Run-Vergleich und mobile Parität folgen.


### LPD.WF.5.4 – Run-/Job-Vergleich (0.1.307, IN_PROGRESS)
Aus ausgewähltem Workflow-Run zwei konkrete Run-/Attempt-Identitäten der geladenen Seite vergleichen, auch frühere Versuche desselben Runs. Run-/Workflow-/Attempt-/Head-Identität vor und nach paginiertem Job-Read prüfen. Status, Ergebnis, tatsächliche Dauer, Delta B−A und Schrittübersicht; Zuordnung nur bei eindeutigem Namen und vollständig gelesenen Seiten. Mehrdeutige Namen und Teilansichten separat, laufende Versuche als Momentaufnahme gekennzeichnet. Bis zu zehn Jobseiten je expliziter Vergleichsseite, keine automatische Vollinventur. Bestehende Navigation, REST- und Worker-Owner. Regression ergänzt; CI/Live/visuelle Abnahme offen. Mobile Funktionsparität und zusammenhängende Abnahme folgen.


### LPD.WF.5.4 / LPD.AND – Actions-/Checks-Funktionsparität (0.1.308, IN_PROGRESS)
0.1.307 Head 3242b5138b952c8709a3cdc9dde86615050df637: Windows 49409665811, Linux 49409665863 und Android 49409665810 success. Mobil: Check Runs von Branch-/Run-SHA, Annotationen desselben Checks, Run-Artefaktliste, expliziter ZIP-Export mit Digestvergleich bzw. getrennt ausgewiesener lokaler SHA-256, gezielter Job-Neustart nach bestehender Bestätigung, frühere Versuche und Vergleich zweier konkreter Run-/Attempt-Identitäten der beobachteten Seite. Bestehende Core-Adapter, RemoteViews-Verlauf und Read-/Command-/Export-Worker. Android-Dokumentanbieter erhalten erst das vollständig lokal geprüfte Archiv; keine atomare Ersetzung des externen content-Dokuments behauptet. Auswahllisten für ältere Versuche aus beobachteter Versuchszahl; Verfügbarkeit beim Lesen geprüft. Contract-Regression ergänzt. CI und echte Geräte-/Live-Abnahme offen. WF.5.4 bleibt IN_PROGRESS bis zur Abnahme; nächster fachlicher Slice WF.5.5 Issues/Bugs.


### LPD.WF.5.5 – GitHub Issues, lesender Slice (0.1.309, IN_PROGRESS)
Native Desktop-Issue-Liste (open/closed/all), Details, Labels, Zuweisungen, Meilenstein, Statusgrund und paginierte Kommentare. GitHub-PRs aus der Issues-Collection ausgefiltert; leere gefilterte Seiten behalten API-Pagination. Issue-/Kommentar-Identität am Repository und der Issue-Nummer geprüft, nicht am Git-Snapshot. Android: offene/geschlossene Issues über Repository-Karten, Details und Kommentare im bestehenden Verlauf. Gemeinsamer REST-/Credential-/Worker-Owner, keine Mutation. Contract-Regression ergänzt; CI/Live/visuelle Abnahme offen. Schreiben (Erstellung/Bearbeitung/Kommentare/Status), Metadatenverwaltung, Launchpad Bugs und Verknüpfungen folgen.


### LPD.WF.5.5 – GitHub Issue-Schreibfunktionen am Desktop (0.1.310, IN_PROGRESS)
0.1.309 Head 796021bb6b8a3c2468d33aac511f84481fdbdcaa: Windows 49471211298, Linux 49471211330, Android 49471211534 success. Native Desktop-Erstellung, Textbearbeitung, Schließen/Wiederöffnen und Kommentare über bestehenden GitHub-Transport und Detail-Worker. Repository-/Issue-/Kontokontext, beobachtete Text- bzw. Statuswerte und gezielter Remote-Readback; keine automatische Wiederholung. Contract-Regression ergänzt; CI/Live/Geräteabnahme offen. Android-Schreibparität, Label-/Zuweisungs-/Meilensteinverwaltung, Launchpad Bugs und Verknüpfungen bleiben offen.


### LPD.WF.5.5 / LPD.AND – GitHub Issue-Schreibparität (0.1.311, IN_PROGRESS)
Android nutzt dieselben Issue-Erstellungs-, Bearbeitungs-, Status- und Kommentaroperationen wie Desktop 0.1.310, bestehende kontogebundene CommandJobs und native Formularfelder. Erzeugtes Issue öffnet sich mit bestätigtem DTO; Rückweg zur Liste bleibt erhalten. Beobachtete Felder/Status werden vom gemeinsamen Core geprüft; kein erneuter Schreibversuch. Contract-Regression ergänzt; CI/Live/Geräteabnahme offen. Nächste Slices: Label-/Zuweisungs-/Meilensteinverwaltung, Launchpad Bugs und Verknüpfungen.


### LPD.WF.5.5 – Issue-Metadatenzuordnung (0.1.312, IN_PROGRESS)
Desktop und Android: native, paginierte Repository-Kataloge für Labels, zuweisbare Nutzer und Meilensteine (alle Zustände), tatsächliche aktuelle Zuordnung, gezieltes Hinzufügen/Entfernen und Setzen/Entfernen eines Meilensteins. Exakte beobachtete IDs/Namen und bisheriger Zustand vor dem Schreibauftrag geprüft; nur einzelne Zuordnung geändert, Readback, keine automatische Wiederholung. Contract-Regression ergänzt; CI/Live/Geräteabnahme offen. Repositoryweite Label-/Meilenstein-Erstellung/Bearbeitung, Launchpad Bugs und Verknüpfungen bleiben offen.


### LPD.WF.5.5 – Repository-Labels und Meilensteine (0.1.313, IN_PROGRESS)
Native Desktop-/Android-Kataloge mit Pagination, Erstellung und Bearbeitung von Label-Name/Farbe/Beschreibung und Meilenstein-Titel/Beschreibung/Status/Fälligkeit. Gemeinsamer REST- und Command-Owner, exakte beobachtete IDs/Felder und GET-Readback nach POST/PATCH. Bestehende Fälligkeit kann unverändert bleiben oder durch ein neues Datum ersetzt werden; Entfernen einer vorhandenen Fälligkeit nicht als unterstützt behauptet. Keine repositoryweite Löschung in diesem Slice. Regression ergänzt; CI/Live/Geräteabnahme offen. Launchpad Bugs und Verknüpfungen folgen.


### LPD.WF.5.5 – Launchpad Projekt-/PPA-Bugs, lesender Slice (0.1.314, IN_PROGRESS)
Native öffentliche Projekt- und PPA-Buglisten (unaufgelöst/alle Status) über devel searchTasks, begrenzte Pagination ohne N+1, tatsächliche Ziel-/Status-/Wichtigkeits-/Zuweisungs-/Meilensteinfelder. Detail und Kommentare über beobachtete Task-/Bug-/Zielidentität; verschiedene betroffene Ziele nicht zu einem Status zusammenfassen. Desktop-Einstieg aus Projekt-/PPA-Ansichten, Android aus Projekt-/PPA-Karten. Gemeinsamer Launchpad-Read-Owner; keine Mutation und keine private Bug-Abdeckung behauptet. Contract-Regression ergänzt; CI/Live/Geräteabnahme offen. Authentifizierte Bug-Reads, Schreibaktionen, Watches/Build-/PR-Bezüge und Projekt-/Teamfunktionen folgen.


### LPD.WF.5.5 – Authentifizierte Launchpad-Bug-Bearbeitung (0.1.315, IN_PROGRESS)
Desktop/Android: Konto-gebundene authentifizierte Bug-Reads, anonyme Reads bleiben möglich; native Bug-Text-/Tag-, Task-Status-/Wichtigkeits-/Zuweisungs- und Kommentarformulare. Gemeinsame Mutation mit separatem Task-/Bug-Readback und ohne Wiederholung. Contract-Regression ergänzt; CI/Live/Geräteabnahme offen. Bug-Erstellung, Meilensteinzuweisung, Watches/Build-/PR-Bezüge und Projekt-/Teamfunktionen folgen.


### LPD.WF.5.5 – Projekt-Bug-Erstellung und Meilensteine (0.1.316, IN_PROGRESS)
Native Desktop-/Android-Erstellung für Launchpad-Projekt-Bugs mit expliziter öffentlicher/privater Sichtbarkeit, Titel, Beschreibung, Tags; gemeinsame createBug-Operation und bestätigtes Task-/Bug-Readback. Projekt-Meilensteinname wird über getMilestone aufgelöst und die Task-Zuordnung bestätigt. PPA-Erstellung und PPA-Meilensteine nicht als verfügbar behauptet; API-Vertrag bzw. Live-Nachweis offen. Weitere Schritte: Bug-Watches, Build-/PR-Bezüge, Projekt-/Teamfunktionen. CI/Live/Geräteabnahme offen.


## LPD.8.0.UX – Neue Benutzerführung (beauftragt 2026-12-15)

Ziel: native Startseite ohne vorausgesetzte Projekt-/Paketkenntnis, direkte Anbieterbereiche und getrennte projektbezogene IDE. Bestehende Funktionen, Konten, Daten, Adapter und bestätigte Arbeitsabläufe erhalten. Reihenfolge:

| Slice | Inhalt | Status |
| --- | --- | --- |
| UX.1 | Kontobezogene Startseite: Repositories, PPAs und Launchpad-Projekte direkt; lokale Projekte, Aktivität und Einstellungen separat | IN_PROGRESS |
| UX.2 | Einheitliche Hauptnavigation, Objektlisten und Rückwege; Werkzeuge kontextbezogen | IN_PROGRESS |
| UX.3 | GitHub-Einstieg nach Benutzer/Organisation mit Repository-Liste und Detailarbeitsbereich | IN_PROGRESS |
| UX.4 | Launchpad-Einstieg nach Benutzer/Team mit PPA-/Projektliste und Detailarbeitsbereichen | IN_PROGRESS |
| UX.5 | Bidirektionale Ressourcenverknüpfungen: GitHub-Repository/Branch → Launchpad-Ziel-PPA, Serie, Rezept; PPA → tatsächliche Paketquellen und gewünschte Zuordnungen | IN_PROGRESS |
| UX.6 | Android-/Tablet-Benutzerführung | IN_PROGRESS |
| UX.7 | Visuelle und funktionale Abnahme | PLANNED |

0.1.317: eigenständige native Desktop-Startseite (Startzustand statt automatischer Projektprüfung) mit direkten GitHub-/Launchpad-Einstiegen, lokalen Projekten, Projektanlage, Auftragszentrum und Einstellungen. Android: Anbieter/Projekte zuerst, Paketstatus und Vorschauen nach expliziter Auswahl; Launchpad-Einstieg öffnet PPAs statt Paketprüfungen. Vorhandene Projekt-IDE, Rückwege und API-Owner erhalten. Erster Navigationsregressionstest ergänzt. CI und visuelle Geräteabnahme offen; providerbezogene Arbeitsbereiche und einheitliche Navigation folgen.

### LPD.8.0.UX.2 / UX.6 – Direkte Hauptnavigation (0.1.318, IN_PROGRESS)
Desktop: permanente direkte GitHub- und Launchpad-Einstiege zusätzlich zu Start und bestehenden Projektbaum-/Ressourcenaktionen. Android: Hauptnavigation Start, GitHub, Launchpad, Projekte und Setup; Aktivität und Paketaufgaben bleiben auf Start erreichbar. GitHub-Liste ohne automatische Paketprüfung, Launchpad öffnet eigene PPA-Liste; bisherige persönliche Paketansicht explizit in Paketaufgaben. QML-Regressionsabläufe auf neue Sichtbarkeit umgestellt, fachliche Paket- und Kontoprüfungen beibehalten. CI/visuelle Abnahme offen; aktive Bereichskennzeichnung und eigenständige Anbieterflächen folgen.

### LPD.8.0.UX.3 – Eigenständiger GitHub-Repository-Arbeitsbereich Desktop (0.1.319, IN_PROGRESS)
GitHub-Repository-Liste öffnet ausgewähltes Repository direkt im nativen Hauptarbeitsbereich statt Branch-/Paketierungsumweg. Vorhandener Quellbrowser, Branches, Tags, Historie, Upstream, PRs/Reviews, Issues und Kataloge mit demselben Core, Worker und Schreibowner; Actions direkt erreichbar. Scope an aktives Konto, GitHub-Actor und beobachtetes Repository gebunden. Rückweg zur Liste und innerhalb des Repository-Browsers; kompakter Rasteraufbau statt überlanger Buttonreihe. Bestehende Projekt-IDE und Paketaktionen erhalten. Fokusregression ergänzt, CI/visuelle Abnahme offen. Anbieterlisten optisch weiter trennen, Android-Repository-Detailnavigation und unabhängiger Launchpad-Arbeitsbereich folgen.

### LPD.8.0.UX.3 / UX.6 – GitHub-Repository-Arbeitsbereich Android (0.1.320, IN_PROGRESS)
Repository-Karten mit direktem Öffnen, lokale Übersichtsseite aus beobachtetem Repository-DTO, Quellbaum und Textdateien auf bestätigtem SHA, lesende PR-Übersicht/Detail/Dateien/Reviews/Kommentare sowie vorhandene Branches, Issues und Actions als direkte Bereiche. Kein Paket-Read beim Öffnen, Paketierung bleibt explizit erreichbar. Gemeinsamer GitHubSourcePage-Owner, bestehende Request-Historie und Actor-Bindung. Regression ergänzt; PR-Schreibparität, Anbieterlisten, visuelle Abnahme offen. 0.1.319 Android ARM64-Build scheiterte mit Netzwerk-Timeout, mobile-workspace und x86_64 APK erfolgreich.

### LPD.8.0.UX.4 / UX.6 – Eigenständiger Launchpad-Einstieg (0.1.321, IN_PROGRESS)
Desktop und Android: eigene native Launchpad-Bereichsseite mit direkten Einstiegen in PPAs, Rezepte, Builds, Projekte/Bugs, Git-Importe und Kopieraufträge; PPA-Erstellung explizit erreichbar. Keine implizite Paket-/PPA-Auswahl beim Einstieg. Desktop PPA-Liste mit explizitem Öffnen und Bugs, vorhandene Paketverwaltung und Dashboard-Worker erhalten. Android Rückwege und aktive Anbieterkennzeichnung, bestehende Paketaufgaben separat erreichbar. Navigationsregressionen ergänzt; PPA-Detailgestaltung, vollständige Provider-Trennung und visuelle Abnahme offen.

### LPD.8.0.UX – Navigationsregressionen und Kontextwechsel (0.1.322)
Windows 0.1.319 Run 49515993521: zwei Navigationsregressionen. Rückweg verglich die alte Detailquery trotz eigenständiger Arbeitsfläche; Vergleich bereits in 0.1.321 an sichtbaren View gebunden. Vorherige Primäraktion Paketverwaltung bewusst durch Repository öffnen / Actions ersetzt; Regression prüft beide neuen Primäraktionen und unveränderte Erreichbarkeit der Paketverwaltung im Aktionsmenü. Eigenständiger GitHub-Browser verwirft sichtbare Beobachtungen und Verlauf bei Actor-/Kontowechsel. Weitere fokussierte Regression ergänzt. Android mobile-workspace 0.1.321 Run 49519693892 erfolgreich; neue CI und Laufzeitabnahme ausstehend.


### LPD.8.0.UX.1–4 / UX.6 – Kontobezogener Einstieg (0.1.323, IN_PROGRESS)
Maintainer bestätigt 2026-12-15: zuerst Benutzer/Organisation bzw. Launchpad-Benutzer/Team und die zugehörigen Objekte, erst danach Funktionen. Start und Hauptnavigation öffnen auf Desktop/Android vorhandene Repository-/PPA-Listen direkt; Launchpad-Projekte direkt von Start erreichbar. Kontonamen in Startkarten, lokale Projekte klar getrennt; bisheriger Launchpad-Werkzeugbereich sekundär erreichbar. Bestehende Read-/Write-Owner und Rückwege erhalten. 0.1.322 CI Windows 49519990295, Linux 49519990196, Android 49519990217 success. Neue Regressionen hinzugefügt; 0.1.323 CI und visuelle Abnahme offen. Nächste Slices: Kontowechsel/Team-/Organisationsauswahl direkt in Anbieterlisten, kontextbezogene PPA-/Projekt-/Repository-Details, bidirektionale Zuordnungen. Vorhandene Projektprofile und Mapping-/Paketierungsverträge wiederverwenden. Verifizierte Herkunft (Import/Recipe/Commit/Publikation), lokale gewünschte Zielzuordnung und unaufgelöste Herkunft getrennt zeigen; keine Zuordnung aus bloß gleichem Paketnamen und keine automatische Remote-Mutation.


### LPD.8.0.UX.2–4 / UX.6 – Eigentümerwahl in Anbieterlisten (0.1.324, IN_PROGRESS)
Desktop/Android: direkter Wechsel zu Repositories eines Benutzers/einer Organisation und zu PPAs/Projekten eines Launchpad-Benutzers/Teams. Wechsel PPAs ↔ Projekte beim selben Eigentümer. Keine Änderung des angemeldeten Kontos, der lokalen Projektprofile oder der gespeicherten Teamzuordnung. Desktop: andere GitHub-Eigentümer öffentlich; Android: erkannte GitHub-Mitgliedschaften zusätzlich über bestehenden authentifizierten Organisationsreader. Kein Anspruch auf vollständige private Organisationslisten auf Desktop. Bestehende Navigation, Pagination und API-Owner; Regressionen ergänzt. 0.1.323 Mobile-Workspace-Job 152518759468 success, übrige Builds noch nicht abgeschlossen beim Abruf. 0.1.324 CI und Laufzeitabnahme offen. Nächster Slice: kontextbezogene Detailarbeitsbereiche und gemeinsame Zuordnungen über bestehende Projekt-/Paketierungsverträge.


### LPD.8.0.UX.2–5 / UX.6 – Kontextbezogene Launchpad-Zuordnungen (0.1.325, IN_PROGRESS)
Eigentümer-/Listenidentität bei Aktualisierung beibehalten, doppeltes öffentliches GitHub-Eingabefeld zugunsten der direkten Eigentümerwahl ausgeblendet. Desktop/Android: assoziierte Launchpad-Rezepte aus dem geöffneten GitHub-Repository direkt über vorhandenen repository_recipes-Reader, lokal gespeicherte Zuordnung optional wiederverwenden, Import-URL/Beobachtungsgrenzen und Rücknavigation erhalten. Keine neue Remote-Mutation, keine automatische Zielzuordnung und kein behaupteter Build-/Publikationsnachweis aus Recipe-Assoziation. Fokusregressionen ergänzt; CI/Live/visuelle Abnahme offen. UX.5 bleibt offen für PPA → tatsächliche Paketquellen und gewünschte Zielzuordnungen über vorhandene Projekt-/Paketierungsverträge.


### LPD.8.0.UX – Windows-Regressionstest (0.1.326, IN_PROGRESS)
0.1.325 (0e7075e): Linux Run 49539058867 und Android Run 49539058775 success. Windows Run 49539058785 failure: 665 Tests, ein AttributeError in test_late_github_probe_does_not_restart_completed_project, da das SimpleNamespace-Testobjekt update_start_provider_owners nicht enthält. Installerbau, Installed executable smoke test und Windows upgrade and automatic restart smoke test erfolgreich. Testfixture um Mock und Aufrufassertionen ergänzt; keine Änderung am produktiven Verhalten oder an CI-Gates, Versionsmarker aktualisiert. Neue CI ausstehend; UX.5 und visuelle/live Abnahme bleiben offen.


### LPD.8.0.UX.5 – PPA → GitHub-Importquellen und lokale Ziele (0.1.327, IN_PROGRESS)
Explizite Aktion in Desktop-PPA-Liste und PPA-Dashboard sowie Android-PPA-Liste. Exakte Daily-Ziel-PPA (Eigentümer/Name) in einer Seite der Rezepte des PPA-Eigentümers, Import-URL nur mit korrekter Repository-/Import-Rückreferenz; höchstens acht verschiedene Basisimporte und bestehendes Zeitbudget. Unaufgelöste Quellen bleiben sichtbar, leere Ergebnisse sind kein Beweis fehlender Pakete. Keine Aussage über publizierte Pakete oder historische Build-SHAs; andere Rezept-Eigentümer/manuelle Uploads nicht abgedeckt. Lokale Projekt-PackageExpectations separat als geplant dargestellt, auf erster Seite, keine neue Speicherung und keine automatische Zuordnung. Exaktes Rezept bzw. GitHub-Repository kann geöffnet werden. Fokusregressionen ergänzt; CI/Live/visuelle Abnahme offen. Weiter: geplante Ziele direkt aus GitHub konfigurieren und tatsächliche Publikationsnachweise, wo verfügbar, zuordnen.


### LPD.8.0.UX.5 – GitHub → gewünschte Paketierungsziele (0.1.328, IN_PROGRESS)
Geplante Ziele direkt im eigenständigen Repository-Arbeitsbereich bearbeitbar. Desktop nutzt vorhandenen Soll-Konfigurationsdialog mit exakt einem Repository; Android bearbeitet denselben PackageExpectation-Vertrag. Lokales Projekt auswählen, mehrere PPA/Recipe/Serie/Branch-Zeilen oder nur GitHub; Speichern ersetzt nur Regeln dieses Repositories, erhält übrige Regeln und Konto-/Projektidentität. Fehlt die exakte Projektmitgliedschaft, vorhandenen Projekteditor mit Repository vorbelegen bzw. lokale Projekte verwalten. Keine Remote-Mutation, keine automatische Paketierung. PPA-Rückansicht nutzt dieselben Regeln. Tests ergänzt, CI/Live/visuelle Abnahme offen; tatsächliche Publikationsprovenienz bleibt separater Nachweis.


### LPD.8.0.UX.3 / UX.6 – Branch-Datum und Sortierung (0.1.329, IN_PROGRESS)
Maintainer Android-Rückmeldung 2026-12-15: Branch-Liste nach Datum. Beide Desktop-Branch-Ansichten und Android zeigen Zeit des HEAD-Commits (UTC), neueste zuerst, älteste zuerst und Name A–Z lokal umschaltbar. Eine vorhandene REST-Seite plus höchstens eine lesende GitHub-GraphQL-Abfrage für deduplizierte exakte OIDs mit vorhandenem Token. Keine N+1-Abfragen, keine Änderung an Branches, keine Datumsbehauptung bei fehlendem Token oder GraphQL-Fehler. Sortierung einer geladenen Seite explizit gekennzeichnet; GitHub bietet keinen Branch-Commit-Date-Order für refs/heads (TAG_COMMIT_DATE gilt nur für Tags). Bestehende SHA-Aktionsidentität beibehalten, Regressionen für Batch, unbekannte Daten und Fallback ergänzt. CI und visuelle/live Abnahme offen.


### LPD.8.0.UX.5 – Paketnachweise aus PPA-Zuordnung (0.1.330, IN_PROGRESS)
Aus beobachtetem PPA-Rezeptziel direkt vorhandenen Paketstatus prüfen (Desktop/Android). Exakte Rezeptreferenz, Eigentümer und erwartetes Archiv werden an team_recipe_status weitergegeben; lokal geplante Ziele ohne Remote-Rezept bzw. abweichende Archive lösen keine Prüfung aus. Bestehende Manifest-/Quellpublikations-/Binärnachweise und technische Details werden wiederverwendet, keine neue Zuordnungsheuristik oder automatische Paketabfrage. Fehlende Manifest-/Publikationsnachweise bleiben unbekannt. Fokusregressionen ergänzt; CI/Live/visuelle Abnahme offen. 0.1.329 Linux Run 49555533875 success; Android Run 49555533852 mobile-workspace und x86_64 erfolgreich, ARM64 vor Build bei apt-get update HTTP 403 packages.microsoft.com fehlgeschlagen, Emulator übersprungen; Windows beim Abruf laufend. Kein CI-Gate geändert.\n

### LPD.8.0.UX.3 / UX.6 – Kompakte Repository-Übersicht Android (0.1.331, IN_PROGRESS)
Repository-Einstieg ohne doppelte Überschrift und Ein-Zeilen-Filter. GitHub-Kernnavigation (Quellcode, Branches, Pull Requests, Issues, Actions) direkt, geschlossene Vorgänge und Kataloge explizit aufklappbar; Launchpad-Rezepte, Paketprüfung und gewünschte Ziele in eigenem Bereich. Bestehende Aktionsidentität, Revision, Rücknavigation und lokale Sollregeln unverändert. QML-Interaktionsregression ergänzt, CI/Live/Geräteabnahme offen. Desktop-Detailgestaltung folgt separat. 0.1.330 CI: Windows 49559607043, Linux 49559607330, Android 49559607172 success.


### LPD.8.0.UX.3 / UX.6 – Kompakter Repository-Arbeitsbereich Desktop (0.1.332, IN_PROGRESS)
Eigenständiger Repository-Arbeitsbereich: Quellbaum, Branches, Historie, PRs, Issues und Actions direkt; Tags, Upstream, Checks und Standardbranch-Refresh in explizitem GitHub-Menü, Launchpad-Zuordnungen und lokale Paketierungsziele in eigenem Menü. Kontextaktionen und projektbezogene IDE erhalten, Repository-Rückweg statt doppeltem Schließen. Qt-Grid-Insertion korrigiert. Android-Einzelübersicht ignoriert vorherigen Listenfilter. Desktop-/QML-Regressionen ergänzt; CI/Live/visuelle Abnahme offen. PPA-Detailgestaltung folgt.


### LPD.8.0.UX.4 / UX.6 – Kompakte PPA-Liste und PPA-Navigation Android (0.1.333, IN_PROGRESS)
PPA öffnen und Pakete direkt, weitere Listenaktionen aufklappbar. Geöffnetes PPA-Dashboard zeigt exakten Eigentümer/PPA und direkte Pakete sowie GitHub-Quellen/Ziele; weitere vorhandene PPA-Ansichten über Menü. Wiederverwendung der child_requests-Ziele und bestehenden Request-/Revisions-/History-Verträge, keine impliziten Zusatzabfragen oder Remote-Mutationen. QML-Regression für fremde PPA, Rücknavigation und lokale Expansion ergänzt. Desktop-PPA-Detailgestaltung und Geräteabnahme offen. 0.1.332 CI Windows 49591246828, Linux 49591247118, Android 49591247238 success; 0.1.331 Windows/Linux success, Android cancelled.


### LPD.8.0.UX.4 – Kontextbezogene Desktop-PPA-Navigation (0.1.334, IN_PROGRESS)
Geöffnete PPA mit exakter Eigentümer-/Archividentität; Dashboard, Quellpakete, veröffentlichte Binärpakete und öffentliche PPA-Einstellungen direkt. GitHub-Quellen/Ziele und Launchpad-Bugs bleiben im Kontext. Bestehende öffentliche Reader, lokale Filter, Seiten und Rücknavigation wiederverwendet; neue Paket-/Einstellungsansichten lesend, bisherige persönliche PPA-Verwaltung unverändert. Fokusregressionen für fremde PPAs und Reader-Scope ergänzt. CI/Live/visuelle Abnahme offen. 0.1.333 CI Windows 49594704483, Linux 49594704603, Android 49594704488 success.


### LPD.8.0.UX.4 / UX.6 – Kontextbezogene Launchpad-Projektansichten (0.1.335, IN_PROGRESS)
Android-Projektliste mit direktem Öffnen und Bugs, weitere Projektfunktionen aufklappbar. Geöffnetes Projekt zeigt exakten Projektnamen und vorhandene Bug-/Import-Aktionen; Repositories bleiben eigentlicher Inhalt. Desktop-Projektansicht zeigt die tatsächliche Projektidentität, restauriert Projektfeld beim Rückweg und verwendet den aktiven Projektkontext als Importvorgabe; Bugs direkt. Bestehende Request-, Reader-, Formular- und Schreibowner erhalten; keine zusätzliche Remote-Abfrage beim Aufklappen. Fokusregressionen ergänzt; CI/Live/Geräteabnahme offen.


### LPD.8.0.UX.2 / UX.6 – Aktive Hauptnavigation und Anbieter-Rückwege (0.1.336, IN_PROGRESS)
Desktop markiert Start/GitHub/Launchpad anhand der sichtbaren Ansicht; Android/Tablet leiten genau einen aktiven Hauptbereich aus Seite, Projekt-Scope und tatsächlichem Request-Anbieter ab, nicht aus einem veralteten Einstiegsflag. Anbieterwechsel und Rückweg aktualisieren die Kennzeichnung. Bestehende Navigation/History und Reader unverändert; Fokusregressionen ergänzt. CI und visuelle/live Abnahme offen. UX.1 laut Roadmap weiterhin IN_PROGRESS bis Abnahme.


### LPD.8.0.UX.5 – Assoziiertes Rezept → exakte Ziel-PPA und Paketnachweise (0.1.337, IN_PROGRESS)
GitHub-/Launchpad-Rezeptliste übernimmt beobachteten Daily-Archivlink in das bestehende DetailRow-DTO. Desktop/Android öffnen die exakte Ziel-PPA und prüfen auf ausdrückliche Aktion den Paketstatus des beobachteten Rezepts mit getrenntem Rezept- und Archiv-Eigentümer sowie expected_archive. Kein Rückschluss aus Paketnamen, lokaler Sollregel oder ungültiger Archividentität; Zielkonfiguration bleibt von Build-/Publikationsnachweis getrennt. Bestehende Reader, History und Statusprüfung wiederverwendet. Fokusregressionen ergänzt; CI/Live/Geräteabnahme offen. 0.1.336 CI Windows 49619983004, Linux 49619982963, Android 49619982745 success.


### LPD.8.0.UX.5 / UX.6 – Paketierungsziele aus Branch-Liste (0.1.338, IN_PROGRESS)
Desktop/Android öffnen den bestehenden Soll-Editor aus dem ausgewählten beobachteten Branch. Neue Zeilen übernehmen den Branchnamen, alle bestehenden Repository-Regeln bleiben sichtbar und bis explizitem Speichern unverändert. Desktop bindet an die sichtbare Branch-Beobachtung, Android an Zeile/Revision und Konto. Bestehende PackageExpectation-Validierung und Speicherung, keine automatische Zuordnung/Build-Auslösung oder Remote-Mutation. Fokusregressionen ergänzt; tatsächliche Recipe-Branch-/Build-Provenienz bleibt separater Nachweis, CI/Live/Geräteabnahme offen.


### LPD.8.0.UX.5 – Soll/Ist-Abgleich der ausgewählten Rezeptkonfiguration (0.1.339, IN_PROGRESS)
Aus GitHub-Rezeptzuordnung (Desktop/Android) und PPA-Rezeptzuordnung (Android) vorhandene Projektkette mit lokal erwarteten Zielen anreichern. Rezept-Basisbranch aus bestehendem recipe_branch-Parser; exakte Import-Rückreferenz, konfiguriertes Archiv und gelesene Ubuntu-Serien getrennt vergleichen, fehlende Nachweise offen. Übereinstimmung der Konfiguration ist kein Build-/Publikationsnachweis, dafür vorhandene Paketstatusprüfung. Keine zusätzlichen API-Abfragen oder Speicherung. Maintainer-Anweisung: UX-Umfang fertigstellen, danach systematische schrittweise Fehlerbereinigung/Abnahme in UX.7. Reale CI-Fehler weiterhin gezielt beheben. Fokusregression ergänzt, CI/Live/Geräteabnahme offen.


### LPD.8.0.UX.5 – Soll/Ist auch aus Desktop-PPA-Zuordnung (0.1.340, IN_PROGRESS)
Desktop-PPA-Zuordnungsansicht öffnet dieselbe Projektkette mit bestehenden lokalen Erwartungen wie GitHub-/Android-Einstieg; Refresh und Rückweg erhalten. Historische Build-Serie überschreibt nicht die gelesenen konfigurierten Zielserien. Fokusregression ergänzt. CI und Abnahme offen; keine Remote-Mutation.


### LPD.8.0.UX.4 / UX.5 – Quellpublikation aus Desktop-PPA öffnen (0.1.341, IN_PROGRESS)
Quellpaketansicht einer expliziten PPA behält SourcePublication-Identität, direkte Paketkette (Button/Doppelklick), Umschalten Binär-Builds/Binärpublikationen und Rückweg zur exakten Eigentümer/PPA/Seite. Bestehender publication_chain-Reader prüft unverändert API-Referenz und Paketidentität; keine Mutation oder Rezeptprovenienz aus Paketname. Android besitzt diesen Pfad bereits. Fokusregressionen ergänzt; CI/Live/Geräteabnahme offen.


### LPD.8.0.UX – Branch-Zieldialog-Testkorrektur (0.1.342)
0.1.338 Linux 49632762207 und Windows 49632762265 erfolgreich. Android 49632762219: mobile-workspace 152858286344 scheitert im neuen Regressionstest beim Lookup des Popup-Objekts im Seitenbaum (NoneType); ARM64 152858285504 erfolgreich, x86_64 152858286181 Buildozer-Build fehlgeschlagen, Emulator übersprungen. Popup wie vorhandene Dialogtests über QObject und contentItem lokalisieren, alle fachlichen Assertions unverändert. Kein Eingriff in Produktlogik oder CI-Gates. Aktuelle CI/Live/Geräteabnahme offen. Maintainer meldet zahlreiche Laufzeitprobleme; diese werden nicht als behoben behauptet. Funktionsumfang fertigstellen, danach UX.7 schrittweise anhand tatsächlicher Nutzerabläufe.


### LPD.8.0.UX.5 / UX.6 – Binärpublikation → erzeugender Build (0.1.343, IN_PROGRESS)
Die explizite Binärpublikationskette übernimmt den beobachteten Build-Link in DetailRow. Desktop und Android öffnen die vorhandene Build-Detailansicht mit exakt diesem Link; ohne Referenz keine Navigation. Kein zusätzlicher automatischer Read, kein Rückschluss auf Rezept/Commit und keine Remote-Mutation. Fokusregressionen ergänzt. 0.1.342 CI Windows 49636543015, Linux 49636543125, Android 49636543024 success; neue CI und Laufzeitabnahme offen.


### LPD.8.0.UX.4 / UX.5 / UX.6 – PPA-Binärpaketliste → erzeugender Build (0.1.344, IN_PROGRESS)
Auch die direkte Binärpaketliste einer PPA übernimmt den beobachteten Build-Link. Persönliche und eigenständige Desktop-PPA-Ansicht sowie Android verwenden die bestehende Build-Detailaktion. Status-/Namensfilter, Pagination und PPA-Kontext bleiben unverändert. Kein automatischer Build-Read, keine Zuordnung aus Paketnamen, keine neue Schreiboperation. Fokusregressionen ergänzt; CI/Live/Geräteabnahme offen.


### LPD.8.0.UX.5 – Eigenständige Identität der Binärpublikation (0.1.345, IN_PROGRESS)
Die beiden Binärpublikationslisten übernehmen die exakte Publikationsreferenz getrennt vom Build-Link. Tabellenidentität bleibt eindeutig, auch wenn ein Build mehrere Pakete erzeugt. Bestätigter Build-Zustand überschreibt keine Publikationsdaten (Pocket/Quellname/Status); bestehender Build-Detailowner bleibt unverändert. Fokusregressionen ergänzt; CI/Live/Geräteabnahme offen.


### LPD.8.0.UX.5 / UX.6 – Binär-Build → aktuelle Quellpublikation (0.1.346, IN_PROGRESS)
BuildDetails übernimmt die dokumentierte devel-Referenz current_source_publication_link und Quellname/-version. Desktop und Android öffnen darüber die bestehende Publikationskette; der Reader prüft Ressourcentyp, exakte Referenz, Build-Archiv, Quellname, Version und Serie. Rücknavigation zur ursprünglichen Ansicht; keine automatische Zusatzabfrage oder Mutation. Historische Builds ohne aktuelle Referenz bleiben offen (getLatestSourcePublication ist separat dokumentiert). Fokusregressionen ergänzt. 0.1.345 CI Windows 49643083362, Linux 49643083344, Android 49643083526 success; neue CI/Live/Geräteabnahme offen.


### LPD.8.0.UX.5 / UX.6 – Historische Quellpublikationen (0.1.347, IN_PROGRESS)
Die dokumentierte devel-GET-Operation getLatestSourcePublication liefert auch inaktive Quellpublikationen (https://api.launchpad.net/devel/#build). Fehlt die aktuelle Referenz, bieten Desktop und Android bei vollständiger beobachteter Binär-Build-Identität den bisherigen Quellpfad an. Erst auf Nutzeraktion exakten Build erneut lesen, Typ/Archiv/Name/Version/Serie prüfen, latest-Operation auf diesem Build ausführen und Quellidentität erneut prüfen. Null-Ergebnis explizit anzeigen, keine Paketnamenssuche, keine zusätzlichen automatischen Reads oder Mutationen. Fokusregressionen ergänzt. 0.1.346 CI Windows 49706137849, Linux 49706137811, Android 49706137770 success; neue CI/Live/Geräteabnahme offen.


## LPD.8.0.WF.6 – Guided Development & Packaging Workflows (beauftragt 2026-12-16)
Maintainer bestätigt die Designreferenz Screenshot 1000097411.webp: „Was möchtest du als Nächstes tun?“, große native Aktionskarten mit Titel, kurzer Erklärung und nächstem Schritt. Kontextabhängig aus Repository/Branch, PPA, Quellpaket, Rezept, Build und Quilt; tatsächliche Beobachtungen von Möglichkeiten trennen, vorhandene Schritte überspringen, jederzeit zurück/Alternativen/Expertenwerkzeuge. Kein zusätzlicher Gate. Zusammenhängende Änderungen in einem Versionscommit bündeln; UX.7 echte Abnahme bleibt offen.

| Slice | Inhalt | Status |
| --- | --- | --- |
| WF.6.1 | Kontextbezogene Handlungskarten, bestehende Owner | IN_PROGRESS |
| WF.6.2 | Geführte vorhandene Paketaktualisierung | IN_PROGRESS |
| WF.6.3 | Ziel-PPA-Abhängigkeiten durchsuchen, vollständige Debian-Struktur aus ausgewähltem Quellpaket übernehmen | IN_PROGRESS |
| WF.6.4 | Fork-/Upstream-/Quilt-Abgleich, getrennte Packaging-Branches | IN_PROGRESS |
| WF.6.5 | Debian-Version oberhalb relevanter vorhandener Versionen, Changelog-Historie und Urheber erhalten | IN_PROGRESS |
| WF.6.6 | Geführte Rezept-/Import-/Build-Kette mit vorhandenen Ownern | IN_PROGRESS |
| WF.6.7 | Geführte Fehlerbehebung | IN_PROGRESS |
| WF.6.8 | Spätere Synchronisierung fremder Paketierungen | IN_PROGRESS |
| WF.6.9 | Desktop-/Android-Parität und Abnahme | IN_PROGRESS |

0.1.348: erste Repository-Handlungskarten Desktop und Android, bestehende Rezeptansicht und Paketierungsassistent direkt vom eigenständigen Repository erreichbar; Desktop Upstream und lokale Ziele ebenfalls direkt. Vorlagensuche priorisiert bis zu acht beobachtete öffentliche Abhängigkeiten der ausgewählten Ziel-PPA, bei Fehler bleiben unabhängige Kandidaten verfügbar. Keine behauptete vollständige Übernahme: vollständiger DSC-geprüfter debian/-Baum mit Modi/Lizenz/Changelog, deterministische Versionierung, Patch-Replay und Review/Commit über bestehende Owner folgen. CI/Live/Geräteabnahme offen; UX.5/6 bleiben bis tatsächlicher Abnahme IN_PROGRESS.


### LPD.8.0.WF.6.3–6.5 – Deterministische Fremdpaketierung (0.1.349, IN_PROGRESS)
Aus ausgewählter Vorlagenpublikation im Desktop-Paketierungsassistenten vollständigen unterstützten regulären LF-UTF8-debian/-Baum (3.0 native/quilt, bestehende DSC-Prüfsummen-/Größenlimits, bis 256 Dateien, Modi erhalten) in vorhandenen Draft-Owner übernehmen; generiertes historisches Recipe-Manifest auslassen, Lizenzdatei und Changelog-Historie bewahren. Ziel-/Abhängigkeits-Publikationen begrenzt prüfen, Debian-Versionsvergleich, höhere Revision derselben Upstream-Version, tatsächlichen Changelog-Autor abfragen, Recipe-Version explizit mit revtime. Exakte Quilt-Prüfung auf gepinntem Fork, Konflikte advisory, keine automatische Patch-Deaktivierung. Bestehender Commit-/Setup-Owner und Rückbestätigung, keine neue Schreibautorität. Android-UI, binäre/symlink/weitere Archive, separate Packaging-Branch-Übernahme, Versionshistorie/Refresh und Live-Abnahme offen. 0.1.348 CI Windows 49713743327, Linux 49713743269, Android 49713743405 success; neue CI offen.


### LPD.8.0.WF.6.3–6.6 / 6.9 – Übernahme weiterführen (0.1.350, IN_PROGRESS)
Desktop: wählbare höhere Debian-Version (auch expliziter Upstream-Wechsel, kein automatischer Quellversionsnachweis), automatische Suffix-Fortschreibung, übernommene Quilt-Dateien vor Commit bearbeiten und am gepinnten Baum erneut prüfen. Android: fehlende Paketierung als auswählbare Quellpublikationen, Autor/optionale Version, gemeinsamer deterministischer Draft-Reader, Diff/Quilt/Plan und expliziter GitHub-Commit mit Actor-/Konto-/Revisionsbindung. Commit-Readback und separat bestätigter Launchpad-Plan verwenden gemeinsamen Owner; kein automatischer Patch-Drop. APK-Staging ergänzt. Android Patch-Editor, getrennte Packaging-Branches, spätere Synchronisierung und tatsächliche Live/Geräteabnahme offen. 0.1.349 CI Windows 49795152226, Linux 49795152082, Android 49795152126 success; neue CI offen.


### LPD.8.0.WF.6.4 / 6.8 – Getrennte Packaging-Branches und Synchronisierungsvergleich (0.1.351, IN_PROGRESS)
Vorhandener separater Packaging-Branch/-Repository ohne debian/ kann als Übernahmeziel gewählt werden; vorhandenes nest-part-Rezeptmodell, genaue Quell- und Packaging-HEADs, gemeinsamer Commit-Owner, Quilt-Prüfung gegen eigentlichen Quellbranch. Desktop und Android übernehmen dieselbe Zielkonfiguration. Neue Changelog-Einträge speichern die genaue Fremd-Quellpublikation. Desktop-Paketierungsassistent: explizite alte/neue Quellpublikation (alte optional aus Changelog) und gepinnter lokaler Packaging-Branch, DSC-geprüfte Bäume, Datei-/Modus-Drei-Wege-Vergleich mit lokal/geändert/übernehmbar/Konflikt/entfernt, Diff-Vorschau. Noch keine Synchronisierungs-Mutation, kein automatisches Entfernen; automatische Kandidatensuche, konkrete Auswahl/Entwurf/Commit, Changelog-Zusammenführung, Android-Vergleich und Live-Abnahme offen. 0.1.350 CI beim Arbeitsbeginn laufend, neue CI offen.


### LPD.8.0.WF.6.8 / 6.9 – Synchronisierungsentwurf und Commit (0.1.352, IN_PROGRESS)
Leere neue Publikationsreferenz sucht begrenzt (50) nach neuerer veröffentlichter Version im exakt beobachteten Fremdarchiv und derselben Serie. Drei-Wege-Vergleich liefert unveränderliche Datei-/Modus-Belege. Unveränderte lokale Dateien vorausgewählt, Konflikte standardmäßig lokal behalten; explizite Fremdwahl oder Desktop-Textbearbeitung, keine Löschung. Changelog lokale Einträge bewahren, fehlende Fremdversionen ergänzen, abweichende gleichversionige Einträge kennzeichnen; höherer Versionsvorschlag mit vorhandenen Ziel-/Abhängigkeitsbeobachtungen. Gepinnter Entwurf, bestehender GitHub-Commit-Owner, Android-Vergleich/Auswahl/Commit. Bei getrennten Quell-/Packaging-Bäumen gemeinsame Quilt-Prüfung noch offen; Quell-HEAD wird vor Commit bestätigt. Rezeptversion, Import und Paketaktualisierung nach Sync-Commit bleiben expliziter Folgeweg (noch nicht automatisch angebunden). Keine CI-/Live-Abnahme behauptet.


### LPD.8.0.WF.6.4 / 6.8 – Kombinierte Quilt-Prüfung (0.1.353, IN_PROGRESS)
Gemeinsamer Quilt-Reader verwendet bei getrennten Branches Debian-Pfade aus gepinntem Packaging-HEAD einschließlich beibehaltenen Dateien und Entwurfsänderungen, sonstige Quellpfade aus gepinntem Source-HEAD. Auch unveränderte aktive series werden bei Synchronisierung geprüft; neue series in bestehenden Verzeichnissen berücksichtigt. Überlappender debian/-Baum als unbestätigt gekennzeichnet; kein Buildnachweis, keine neue Sperre oder Mutation. Desktop und Android verwenden denselben Owner. Fokusregressionen ergänzt, lokal nicht ausgeführt; CI/Live/Geräteabnahme offen. Rezept-/Import-/Build-Fortsetzung und WF.6.7 bleiben offen.


### LPD.8.0.WF.6.6 / 6.8 / 6.9 – Folgeaktionen nach Synchronisierung (0.1.354, IN_PROGRESS)
Bestätigter GitHub-Sync-Commit erhält Ziel-PPA, Serien, Debian-Version und Quell-/Packaging-Kontext im flüchtigen Entwurf. Explizite Rezeptprüfung auf Desktop/Android: vorhandener Konto-Rezeptindex, maximal acht Kandidaten im Ziel-PPA, frischer Branch-/Import-/Recipe-/Serienabgleich, bei getrennten Bäumen exakte nest-part-Zuordnung. Versionsmuster als Vorschlag; vorhandene Rezeptdetails und Paketstatus/Import-/Build-Owner direkt erreichbar. Kein automatischer Recipe-Write oder Build; nach separater Recipe-Bearbeitung erneute Statusprüfung erforderlich. Reale kombinierte Import-/Build-Fortsetzung und WF.6.7 noch offen. Regressionen ergänzt, lokal nicht ausgeführt; CI/Live/Geräteabnahme offen.


### LPD.8.0.WF.6.6 / 6.7 / 6.9 – Direkter Buildverlauf (0.1.355, IN_PROGRESS)
Desktop erhält zusätzlich zur Rezept-/Paketstatusaktion direkten Buildverlauf des ausgewählten Rezepts mit vorhandener Fehlerdiagnose (Android bereits 0.1.354). Erneute Rezeptprüfung verwirft vorherige Auswahl, Zeilenumbrüche der Zusammenfassung korrigiert, explizite Navigation hat Vorrang vor Dialog-Schließen-Refresh. Keine neue Analyse-/Schreibautorität; geführte Fehlerbehebung selbst und automatische kombinierte Import-/Build-Fortsetzung bleiben offen. Regressionen ergänzt; CI/Live/Geräteabnahme offen.


### LPD.8.0.WF.6.5 / 6.6 / 6.9 – Versionsvorschlag und getrennte Import-Refs (0.1.356, IN_PROGRESS)
Rezeptprüfung enthält tatsächliche importierte Ref-SHAs beider Komponenten (deduplizierte Reads innerhalb des Reviews); fehlende/abweichende SHAs bleiben unbestätigt. Direkter Einstieg in vorhandene Git-Importverwaltung für jede Komponente. Versionsvorschlag ersetzt ausschließlich den beobachteten deb-version-Token; Desktop Übernahmebutton im bestehenden Editor, Android vorbereiteter bestehender Formulartext nur bei unveränderter Rezeptidentität, Text und PPA. Bestehende Speicher-/Importowner bleiben unverändert. Kein automatischer Build; durchgängige Build-Fortsetzung und WF.6.7 noch offen. Regressionen ergänzt; CI/Live/Geräteabnahme offen.


### LPD.8.0.WF.6.5 / 6.6 / 6.8 / 6.9 – Durchgängige explizite Folgeaktionen (0.1.357, IN_PROGRESS)
Im Sync-Kontext direkt Versionsvorschlag speichern, fehlenden Komponentenimport anfordern, nach erneuter Prüfung beider importierter Ref-SHAs einen Build für ausgewählte Serie anfordern. Bestehende save_recipe_text/request_import/request_recipe_build-Owner, frische exakte Recipe-/PPA-/Serien-/Git-Identitätsprüfung, vorhandene Import-/Build-Auftragsbelege einschließlich beider HEADs im Build-Schlüssel; unbestätigte Aufträge nicht wiederholen. Keine neue globale Sperre oder Mutation ohne Benutzeraktion. Desktop/Android, Fokusregressionen ergänzt; CI/Live/Geräteabnahme offen. Automatisches Monitoring/Fortsetzen und geführte Fehlerbehebung selbst bleiben offen.


### LPD.8.0.WF.6.6 / 6.7 / 6.9 – Auftragsstatus und direkte Fehleranalyse (0.1.358, IN_PROGRESS)
Explizite Sync-Rezeptprüfung liest vorhandene Auftragsbelege für die exakten Quell-/Packaging-HEADs und Zielserie, maximal acht zusätzliche Build-Reads pro Review. Exakte zurückgegebene Buildidentität, Ressourcentyp, Archiv und Serie geprüft; fehlende/unbestätigte Aufträge bleiben sichtbar, keine Wiederholung oder Publikationsbehauptung. Desktop/Android öffnen bestätigte Builddetails, vorhandene Logs und bei Fehlern bestehenden Packaging-Analyse-/Reparaturpfad mit exakt zugeordnetem Rezept. Automatisches Monitoring/Fortsetzen und nach Korrektur neuer Sync-Auftrag noch offen. Regressionen ergänzt; CI/Live/Geräteabnahme offen.


### LPD.8.0.WF.6.6 / 6.9 – Bestätigte Import-/Build-Fortsetzung (0.1.359, IN_PROGRESS)
Explizite Aktion für gewähltes Rezept/PPA/Serie fordert fehlende Komponentenimporte über bestehende Owner und Auftragsbelege an (pro Importidentität dedupliziert), prüft nur exakte ausgewählte Ref-Stände mit begrenztem abbrechbarem Backoff (10/20/30 Sekunden) und nutzt nach bestätigten Refs vorhandene Build-Anforderung. Kein neuer persistenter Auftrag oder selbständiger Hintergrunddienst; bei Ablauf erneut explizit fortsetzen, vorhandene Belege erhalten. Windows 0.1.358 Run 49840224709 Fehler fehlender SimpleNamespace-Import im UI-Test; Android Run 49840224546 alter template_owners-Testvertrag; beide korrigiert, Linux Run 49840224249 success. Neue CI/Live/Geräteabnahme offen. Dauerhafte Fortsetzung und WF.6.7 Kontextaktionen noch offen.


### LPD.8.0.WF.6.6 / 6.9 – Wiederaufnehmbare Synchronisierungsaufträge (0.1.360, IN_PROGRESS)
Bestätigte Sync-Build-Fortsetzung im vorhandenen kontogebundenen package_setup_v1-Journal, stabiler Schlüssel über Rezept, exakte Ref-/PPA-/Serienidentität; keine Patchinhalte oder Tokens gespeichert. Vorhandener CAS-Claim, Import-/Build-Belege und Setup-Scheduler (konfigurierbares Intervall/Backoff) statt Schlafschleife. Neue Auftragsart in bestehenden Desktop-/Android-Auftragsansichten, Anhalten und Neustart-Wiederaufnahme bei aktiver Anmeldung. Konflikt bei geändertem Rezept/HEAD; unbestätigte POSTs nicht wiederholen. Fokusregressionen mit Cache-Neuinstanz ergänzt; CI/Live/Geräteabnahme offen. WF.6.7 Fehlerkarten und Rückführung nach Reparatur bleiben offen.


### LPD.8.0.WF.6 / LPD.WF.5.3 – Fork-PR-Überwachung und Upstream-Reaktionen (0.1.361, IN_PROGRESS)
Maintainer beauftragt ausdrücklich PR-Erstellung UND Überwachung/Markierung des Forks plus Meldung bei Upstream-Reaktionen. Desktop-Projektzeilen zeigen beobachtete offene PRs, Reviewzustand und Zeitstempel; konfigurierbarer bestehender Projektmonitor wechselt Paket- und PR-Reads ab, auch für GitHub-only Quellen. Exakte GitHub-Fork-/Ziel-IDs, begrenzte jüngste PR-Seite je parent/source/eigenem Repo, maximal sechs offene ausgehende PR-Reaktionsabfragen pro Pass (Reviews, allgemeine/Inline-Kommentare); Teilabfragen markiert. Kontogebundener SQLite-Beleg speichert nur Status und Reaktions-IDs, keine Bodies; eigene Pushes/Kommentare nicht als Upstream-Reaktion behandeln. Desktop-Tray-Meldung und Prüfprotokoll, geführter Einstieg in bestehende Upstream-PR-Erstellung und Fork-PR-Liste. Android explizite gemeinsame PR-Ansicht; automatische Markierung/Monitoring, PR-Erstellung mobile, vollständige Pagination/gezieltes Tracking älterer PRs, Live-/Geräteabnahme offen. 0.1.360 Windows 49846553752, Linux 49846553670, Android 49846553859 success. Neue CI offen.


### LPD.8.0.WF.6 / LPD.WF.5.3 – Dauerhafte PR-Meldungen und bekannte ältere PRs (0.1.362, IN_PROGRESS)
Kontogebundener bestehender SQLite-PR-Beleg hält ungelesene Ereignisgenerationen über Neustarts und erneute Abfragen. Explizites Quittieren nur der tatsächlich angezeigten Generationen, spätere Ereignisse bleiben ungelesen. Bekannte offene PRs außerhalb der aktuellen Seite gezielt per exakter Ziel-/PR-Identität nachlesen (bis vier zusätzliche Detail-Reads je Pass), alte bestätigte offene Zustände bei begrenzter Abdeckung sichtbar lassen. Reaktionsabfragen nach letzter Prüfung rotieren. Android nutzt vorhandenen Workflow-Timer, Worker und ausgewähltes Projekt für In-App-Hinweise und Quittierung; keine neue Hintergrunddienst- oder Schreibautorität. Android-Systembenachrichtigungen, vollständige Discovery-Pagination (auch noch unbekannte ältere PRs), PR-Erstellung Android und Live-/Geräteabnahme offen. WF.6- und WF.5-Übersicht an bereits belegte Implementierung angepasst, keine DONE-Markierung. 0.1.361 CI Windows 49874963113, Linux 49874962964, Android 49874962973 success. Neue CI offen.


### LPD.8.0.WF.6 / LPD.WF.5.3 – Inkrementelle PR-Discovery und mobile PR-Aktionen (0.1.363, IN_PROGRESS)
Zusätzlich zur aktuellen updated-Seite pro beobachtetem Ziel eine creation-asc-Seite mit kontogebundenem persistentem Cursor im vorhandenen SQLite-Cache; Identität über Ziel-ID, Fortschritt gemeinsam mit Belegen speichern, nach letzter Seite neu beginnen. Keine unbeschränkte Abfrage, keine Vollständigkeitsbehauptung bei laufender Pagination oder dynamischer Liste. Android opt-in Systemmeldung bei beobachteter PR-Änderung über bestehenden Android-Bridge mit eigenem Kanal und ID, keine neue Hintergrunddienstlogik. Native mobile PR-Erstellung im PR-Bereich und vom bestätigten parent/source über gemeinsamen write_github_pull-Owner, explizite Branch-/Titel-/Draft-Angabe, bestätigte Details/Rückweg. Fokusregressionen ergänzt. Vollständige Reaktions-Pagination, weitere mobile PR-Schreibparität, Geräte-/Live-Abnahme offen. 0.1.362 CI Windows 49885027500, Linux 49885027538, Android 49885027510 success. Neue CI offen.

### LPD.8.0.WF.6.7 / 6.9 – Rückkehr aus gespeicherten Sync-Aufträgen (0.1.364, IN_PROGRESS)
Kontogebundener, identitätsgeprüfter Sync-Auftragsbeleg projiziert das exakte Rezept in bestehende Desktop-/Android-Auftragsansichten. Auch nach abgeschlossenem Auftrag Buildverlauf öffnen; Build beauftragt statt Veröffentlichung bestätigt. Bestehende Build- und Reparatur-Owner, keine zusätzliche Mutation oder Polling. Direkte Auswahl des exakt beauftragten Builds und neue Sync-Fortsetzung nach Reparatur bleiben offen. Regression im Neustart-Test ergänzt; CI/Live/Geräteabnahme offen.

### LPD.8.0.WF.6.7 / 6.9 – Exakter Build aus Sync-Auftrag (0.1.365, IN_PROGRESS)
Bestätigter Build-Link aus dem bestehenden kontogebundenen Sync-Journal; Desktop und Android öffnen konkrete Details nach frischem Identitäts-/PPA-/Serienabgleich und bestehende Fehleranalyse bei beobachtetem Fehler. Rezeptverlauf bleibt verfügbar. Kein neuer POST. 0.1.364 CI Windows 49894042715, Linux 49894042888, Android 49894042620 success. Neue CI/Live/Geräteabnahme offen. Rückführung nach Reparatur in einen neuen Sync-Kontext bleibt offen.

### LPD.8.0.WF.6.7 / 6.9 – Reparaturbeleg im Sync-Auftrag (0.1.366, IN_PROGRESS)
Exakter akzeptierter Rezept-Build, Konto, Rezepttext, PPA, Serie und historische Ref-Identität verknüpfen eindeutig zugeordneten bestehenden Reparaturbeleg mit Sync-Auftrag. Desktop und Android öffnen denselben Reparaturstatus mit Import-/Build-/Publikationsprüfung; keine zweite Build-Autorität, keine automatische Wiederholung oder wiederhergestellte Schreibfreigabe. Mehrdeutige Belege, Branch-Wechsel und nicht zuordenbare Fehler bleiben getrennt. Durchgängige Live-/Geräteabnahme, weitere Reparaturversuche und dauerhafte automatische Fortsetzung nach Neustart offen. Regressionen ergänzt; CI offen.

### LPD.8.0.WF.6.7 / 6.9 – Mehrstufige Reparaturbelege (0.1.367, IN_PROGRESS)
Beobachtete Folgefehler-Identitäten in bestehendem Reparaturstatusbeleg erhalten, auch bei später geändertem HEAD; eindeutige Folgebelege über exakten Vorgängercommit und unveränderte Ziel-/Ref-Identität verknüpfen, begrenzt auf bestehendes Reparaturlimit. Mehrdeutige Folge bleibt am letzten eindeutigen Beleg. Desktop explizite Wiederaufnahme nach frischer Prüfung ohne wiederhergestellte Schreibfreigabe; Android nächste beobachtete Reparatur mit Versuchszähler, vorhandene bestätigte Fortsetzung. Keine zweite Mutation oder neuer Timer. Rezept-Branch-Wechsel, unbeaufsichtigte Schreibfortsetzung nach Neustart und Live-/Geräteabnahme offen. Regressionen ergänzt; CI offen.

### LPD.8.0.WF.6.7 – Reparaturstatus-Kompatibilität (0.1.368, IN_PROGRESS)
0.1.367 Linux 49901843954 und Android 49901844065 success; Windows 49901844098: ein Fehler in 714 Tests (DetailPage ohne phase in show_repair_followup). Optionale typisierte Status-/Folgefehlerfelder defensiv lesen, vorhandenen Regressionstest unverändert erhalten. Neue koordinierte CI offen. Dauerhafte unbeaufsichtigte Schreibfortsetzung ist nicht Teil dieses Fehlerfixes.

### LPD.8.0.WF.6.7 – Dauerhafte Reparaturfortsetzung (0.1.369, IN_PROGRESS)
Explizite Fortsetzung eines frisch bestätigten Reparaturbelegs ohne Rezept-Branch-Wechsel als Auftragsart im vorhandenen package_setup_v1-Scheduler. Konten-/Actor-Bindung, CAS-Claim vor Import/Build, bestehender advance_repair_followup und Publikationsreadback. Nach Neustart bei gleicher aktiver Anmeldung weiter prüfen, Auftragsansicht anhaltbar; keine automatische neue Korrektur. Bestehende flüchtige initiale Reparaturkette und Branch-Wechsel noch nicht migriert. 0.1.368 CI Windows 49983969579, Linux 49983969504, Android 49983969565 success. Neue CI/Live/Geräteabnahme offen.

### LPD.8.0.WF.6.7 – Dauerhafte Reparaturaufträge: Bedienung und Regression (0.1.370, IN_PROGRESS)
Reparatur-Auftragskarte zeigt Import, Build und Veröffentlichung; Statusöffnung und Anhalten im vorhandenen Job-Center, explizite Android-Neustart-Einwilligung. Cache-Neuinstanz-Regressionsfall mit unverändertem Actor, Konto, unbestätigter Anfrage und bestätigter Publikation ergänzt. CI und Live-/Geräteabnahme offen; initiale flüchtige Reparaturkette sowie Branch-Wechsel noch offen.

### LPD.8.0.WF.6.7 – Initiale Reparatur im dauerhaften Journal (0.1.371, IN_PROGRESS)
0.1.370 CI 3/3 success (Windows 49989792379, Linux 49989792309, Android 49989792827). Initialer ausdrücklich bestätigter gleichzweigiger Commit bzw. vorhandener Quellstand wird vor Launchpad-Dispatch im bestehenden Setup-Journal registriert; kein unjournaled Fallback bei Persistenzfehler. Beobachtungsphase und genaue Fehlerbelege ins bestehende Tracking projizieren. Android reiner Commit bleibt getrennte Nutzeraktion. Rezept-Branch-Wechsel und Live-/Geräteabnahme offen. Regressionen ergänzt; CI ausstehend.

### LPD.8.0.WF.6.7 – Rezeptzweigwechsel im Reparaturjournal (0.1.372, IN_PROGRESS)
Explizit bestätigter Recipe-Branch-Wechsel nutzt selben Auftrag inklusive Recipe-Schritt. Exakte alte/neue Konfiguration, GitHub-Refs und Importzuordnung prüfen; CAS-Claim vor vorhandenem Recipe-Writer, unbestätigte Änderung nur lesen. Desktop-/Android-Aktionen gehen über vorhandenen Scheduler. Alt-Cycle für Regression/Kompatibilität noch enthalten. Sync-Linie über Branch-Wechsel und Live-/Geräteabnahme offen. Regressionen ergänzt; CI ausstehend.

### LPD.8.0.WF.6.7 – Reparaturlinie über Rezeptzweigwechsel (0.1.373, IN_PROGRESS)
Exakte ursprüngliche Recipe-/PPA-/Serien-/Import-/Build-Identität und geprüfter alter Branch/Text/Commit für Single-Base-Wechsel; nach eindeutig beobachtetem Folgefehler neue Branch-/Text-/Commit-Identität für Folgereparatur übernehmen. Mehrdeutigkeit oder abweichender alter HEAD nicht automatisch zuordnen. Kein produktiver flüchtiger Fallback nach Commit. Alt-Cycle-Code für bestehende Regressionen noch enthalten; Live-/Geräteabnahme und CI offen.

### LPD.8.0.WF.6.7 – Android-Regression (0.1.374, IN_PROGRESS)
0.1.373 Windows 49996124545 und Linux 49996124546 success; Android 49996124553: APKs und Emulator success, Mobile-Workspace 1 Fehler/230 Tests (veralteter ExistingRepairSource-Test erwartet direkten Write ohne Journal). Test prüft stattdessen tatsächliche SQLite-Auftragsregistrierung, Konto/Actor und keine Remote-Mutation vor Scheduler. CI und Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.7 – Alt-Cycle entfernt (0.1.375, IN_PROGRESS)
Alten flüchtigen Cycle, Desktop-/Android-Dispatch und Timer entfernt; Tests auf dauerhafte Aufträge umgestellt. Bestehende lesende Tracking- und explizite manuelle Statusaktionen bleiben. Neue CI und Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.8 – Wiederaufnahme nach Synchronisierungscommit (0.1.376, IN_PROGRESS)
0.1.375 CI 3/3 success (Windows 50014155725, Linux 50014155722, Android 50014155778); WF.6.7 Live-/Geräteabnahme offen. Bestätigter Sync-Commit speichert minimalen Quell-/Packaging-/Ziel-/Versionskontext als abgeschlossenen Nur-Lese-Beleg im vorhandenen Journal, ohne Patchinhalte oder Schreibautorität. Desktop/Android öffnen von der Auftragsliste vorhandene exakte Rezeptprüfung; Import/Build weiterhin separat bestätigen. Cache-Neuinstanz-Regressionsfall ergänzt. CI und Live-Abnahme offen.

### LPD.8.0.WF.6.8 – Wiederaufnahme-Regressionsverträge (0.1.377, IN_PROGRESS)
Fehlenden Testklassen-Import durch vorhandene TestCase-Basis korrigiert, Desktop-/Android-Navigation aus wiederhergestelltem Commit-Beleg ohne automatische Mutation geprüft; gemeinsamer Fortschritts-DTO ergänzt. CI und Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.9 – Android-Dateizusammenführung (0.1.378, IN_PROGRESS)
Mobile Drei-Wege-Ansicht bietet pro unterstützter Datei dieselbe manuelle Zusammenführung wie Desktop; lokaler Textentwurf, verwerfen, Fremdauswahl hat Vorrang, kein automatisches Löschen. Kontext bleibt bei Rücknavigation vom Entwurf erhalten; bestehender prepare_sync_draft-/Quilt-/Commit-Owner. Host-Regressionsvertrag ergänzt, CI/Live/Geräteabnahme offen. Android-Patchbearbeitung nach erstmaliger Vorlagenübernahme bleibt eigener Paritätspunkt.

### LPD.8.0.WF.6.9 – Android-Quilt-Editor bei Vorlagenübernahme (0.1.379, IN_PROGRESS)
Mobile Erstübernahme bietet Quilt-Dateien einzeln zur Bearbeitung an; bestehender revise_adoption-Owner prüft gepinnte Git-Identität und Quilt im Worker erneut. Geprüfter Entwurf und Vorversion bleiben über Rücknavigation erhalten; GitHub-Commit weiterhin separate Aktion. Host-Regression ergänzt. CI und funktionale Windows-/Android-/Live-Abnahme offen.

### LPD.8.0.WF.6.1 / 6.4 / 6.9 – Geführte Repository-Einstiege (0.1.380, IN_PROGRESS)
0.1.379 CI 3/3 success (Windows 50021160608, Linux 50021160408, Android 50021160623, HEAD d43d02ab). Desktop bietet fünf Repository-Handlungskarten, Android zuvor zwei. Mobile Upstream-/Fork-PR- und Paketierungsziel-Karten verwenden dieselben vorhandenen Request-/Editor-Owner, Expertenaktionen bleiben erhalten. QML-Regressionsvertrag für Karten, exakte Navigation und Rückweg ergänzt. Neue CI, durchgängige WF.6.1–6.9-Funktionsprüfung und Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.3 / 6.9 – Suchbelege bei Fremdpaketierung (0.1.381, IN_PROGRESS)
0.1.380 CI 3/3 success (Windows 50030606423, Linux 50030606401, Android 50030606448; HEAD 64e5b8e5). Android zeigt bei Vorlagensuche den tatsächlichen Ergebnistitel und die gemeinsame template_summary mit Suchgrenzen, Fehlerbelegen, Build-/Upstream-Hinweisen und GitHub-Referenzen; der echte Paketierungsplan bleibt separat gekennzeichnet. Keine zusätzliche Abfrage oder Mutation. DTO-/Textregressionen ergänzt; neue CI, Live-/Geräteabnahme und weiterer Funktionsabgleich offen.

### LPD.8.0.WF.6.2 / 6.9 – Launchpad-Zuordnung im geführten Einstieg (0.1.382, IN_PROGRESS)
0.1.381 CI 3/3 success (Windows 50033707023, Linux 50033707226, Android 50033707137; HEAD 89f0ae67). Android kann direkt aus der assoziierten Rezeptansicht einen exakten Launchpad-Git-Pfad erneut prüfen, auch bei leerem Ergebnis, lokal merken oder zurücksetzen. Bestehende Dialog-, Read- und QSettings-Owner; aufgelöste Repository-Identität für Folgeseiten erhalten. QML-Navigationsregression ergänzt. Neue CI, Live-/Geräteabnahme und weiterer Funktionsabgleich offen.

### LPD.8.0.WF.6.3 / 6.9 – Tatsächliche GitHub-Vorlagensuche auf Android (0.1.383, IN_PROGRESS)
Android hatte seit 0.1.381 die Beleganzeige, aber der produktive Setup-Review rief die öffentliche GitHub-Vorlagensuche noch nicht auf. Jetzt derselbe begrenzte, abbrechbare search_github_templates-Owner mit Desktop-Standardquellen; GitHub-Referenzen bleiben Hinweise, nur Launchpad-Quellpublikationen sind übernehmbar. Worker-Regression für ergebnislose Launchpad-Suche und GitHub-Belege ergänzt. Kein KI-Zwang oder Remote-Write. Individuelle Quellkonfiguration und Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.8 / 6.9 – Zielkontext der Synchronisierung (0.1.384, IN_PROGRESS)
0.1.383 CI 3/3 success (Windows 50054597782, Linux 50054597493, Android 50054597453; HEAD f136a0fd). Android-Sync-Vergleich übernimmt dieselben expliziten Branch-/PPA-/Serienvorgaben wie Setup; unbekannte Ziele bleiben leer. Quell- und Packaging-Branch bleiben separat editierbar. Formularregression ergänzt, CI/Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.1 / 6.4 / 6.9 – Branchbezogener Paketierungseinstieg (0.1.385, IN_PROGRESS)
Desktop und Android öffnen aus der Branchliste den bestehenden Setup-Owner mit dem konkret gewählten Branch. Android erhält die Repository-Identität aus dem vorherigen Kontext und öffnet die Konfiguration, statt einen unpassenden repositoryweiten Auftrag wiederaufzunehmen. Keine Provider-Mutation beim Einstieg, bestehende Bestätigungen bleiben. Desktop-/QML-Navigationsregressionen ergänzt; CI/Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.1 / 6.9 – Branchvorrang bei Projektvorgaben (0.1.386, IN_PROGRESS)
Expliziter Branch hat Vorrang vor gespeicherter Projekt-Branchvorgabe; Rezept/PPA/Serien bleiben erhalten. Repositoryweiter Einstieg behält seine bisherige Wiederaufnahme. Fokussierter Mobile-Regressionstest ergänzt; CI/Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.3 / 6.9 – Individuelle Android-Vorlagenquellen (0.1.387, IN_PROGRESS)
0.1.386 CI 3/3 success (Windows 50105336131, Linux 50105336013, Android 50105336150; HEAD 89fd716a). Mobile Einstellungen für öffentliche Launchpad-/GitHub-Vorlagenquellen, gemeinsame Desktop-Schlüssel und Standardwerte, explizit speichern/zurücksetzen; leer bleibt leer. Read-only Review erhält unveränderlichen Quellen-Snapshot und nutzt vorhandene Such-/Parser-Owner. Einstellungen-/Worker-/QML-Regressionen ergänzt; CI/Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.3 / 6.9 – Erweiterte öffentliche PPA-Suche (0.1.388, IN_PROGRESS)
Mobile Suchergebnisse erhalten den vom gemeinsamen Suchowner erzeugten Launchpad-Suchlink auch ohne Kandidaten. Expliziter externer Einstieg wie Desktop, keine künstliche Kandidatenzeile, keine Provider-Mutation. Navigationstest prüft tatsächliche Setup-Aktion mit Quellen-Snapshot sowie Link und Kontextwechsel. CI/Live-/Geräteabnahme offen.

### LPD.8.0.WF.6 / LPD.WF.5.3 – Fortsetzbare Upstream-Reaktionspagination (0.1.389, IN_PROGRESS)
Die vorhandene Fork-Überwachung liest pro Reaktionsart weiterhin höchstens eine Seite je PR und Prüflauf, setzt aber beim gespeicherten Cursor fort und beginnt nach letzter Seite neu. Reviews laut GitHub REST chronologisch; während Teilscan bisherigen Status bewahren, nach Abschluss letzte beobachtete Stimmen zusammenführen. Bestehender kontogebundener Beleg speichert nur Cursor, Reaktions-IDs und vorübergehend Reviewer-Digest/Status, keine Inhalte. Neustart-/Deduplizierungsregression ergänzt. Dynamische Listen bleiben beobachtungsbasiert; Live-/Geräteabnahme und weitere mobile PR-Schreibparität offen. CI ausstehend.

### LPD.8.0.WF.6.4 / 6.9 / LPD.WF.5.3 – Mobile PR-Schreibparität (0.1.390, IN_PROGRESS)
0.1.389 CI 3/3 success (Windows 50162133201, Linux 50162133137, Android 50162133364; HEAD 8d562779). Android ergänzt Kommentar, Review, Merge-Methode und Inline-Kommentar an tatsächlich beobachteter Diff-Zeile. Vorhandener write_github_pull-Owner prüft Ziel/Actor/Head/Base, Diff und Remote-Readback; keine neue Transport- oder Schreibautorität. Bestätigtes Ergebnis bleibt im PR-Kontext, Inline-Rückweg vorhanden. Dispatch-/Navigationsregressionen ergänzt; CI/Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.9 / LPD.WF.4 – Klassischer Debian-Editor Android (0.1.391, IN_PROGRESS)
0.1.390 CI 3/3 success (Windows 50173720215, Linux 50173720226, Android 50173720265; HEAD 8e903017). Mobiler Einstieg aus bestätigtem Paketstatusziel, bestehender read_debian_editor-/prepare_debian_editor-Owner, lokale Mehrdateiänderungen und Wiederherstellung einzelner Originale, gemeinsame Metadaten-/Quilt-Prüfung und Diff. Separat bestätigter Commit über bestehenden Reparatur-Writer und Statusfolge, kein KI-Aufruf. Unterstütztes Basisrezept und Textdateigrenzen wie Desktop. Native strukturierte Quilt-Bedienung (Reihenfolge, Aktivierung, neue Patches), weitergehende Metadaten-/Editor-Parität und Geräte-/Live-Abnahme offen. Host-Regression ergänzt; CI ausstehend.

### LPD.8.0.WF.6.9 / LPD.WF.4 – Strukturierte Android-Quilt-Verwaltung (0.1.392, IN_PROGRESS)
Mobile Serien-Dateikarten bieten Aktivierung, Reihenfolge, Hinzufügen vorhandener Patches und neue lokale Patch-Dateien mit expliziter Serienzuordnung. Gemeinsame series_rows/change_series/append_patch-Owner wie Desktop, Kommentare/Optionen erhalten, neue Entwürfe bearbeitbar/verwerfbar; kein Löschen bestehender Git-Dateien. Gemeinsamer prepare_debian_editor prüft alle Dateiänderungen vor separatem Commit. Host-Regressionsvertrag ergänzt; CI/Live-/Geräteabnahme sowie weiterer Metadaten-/Bedienabgleich offen.

### LPD.8.0.WF.6.9 / LPD.WF.4 – Metadaten und lokale Diff-Vorschau (0.1.393, IN_PROGRESS)
0.1.392 CI 3/3 success (Windows 50216125477, Linux 50216125529, Android 50216125663; HEAD bd80d8a). Gemeinsame Debian-Editor-Fakten für Quell-/Binärpakete, deklarierte Abhängigkeiten und begrenzte lokale Diff-Vorschau; Android unterscheidet veröffentlichten Stand, geladenen Git-Stand und lokalen Entwurf. Lokale Vorschau getrennt von Remote-Prüfung/Commit, kein zusätzlicher Provider-Aufruf. Fokussierte Regressionen ergänzt; CI/Live-/Geräteabnahme offen.

### LPD.8.0.WF.6.3 – LZMA-Quellarchive (0.1.394, IN_PROGRESS)
0.1.393 HEAD cad014a29afb375852aa88db1cbe309a25f5e724: Windows 50220119228 und Linux 50220119143 success; Android 50220119222 erster Versuch: Host und beide APKs success, Emulator scheitert vor dem Ziel-Upgrade beim Start des vorherigen 0.1.392-Payloads (100374), genaue Ursache nicht belegt. Fehlgeschlagenen Job unverändert erneut gestartet. Gemeinsamer DSC-/Quellpaket-Reader unterstützt zusätzlich LZMA-alone (.tar.lzma) für 3.0 native/quilt einschließlich orig-Komponenten und vorhandener Manifest-/Packaging-Lesewege. Bestehende Prüfsummen-, Größen- und Pfadgrenzen bleiben erhalten; Decoder speicherbegrenzt, kein Dateisystem-Extract. Regressionen für Archivsatz und unvollständige/überlange Daten ergänzt. Binärdateien, symbolische Links, Format 1.0, Live-/Geräteabnahme weiterhin offen; neue CI ausstehend.

### LPD.8.0.WF.6.9 – Debian-Unterverzeichnisse (0.1.395, IN_PROGRESS)
Gemeinsamer klassischer Editor lädt jetzt auch Textdateien in verschachtelten Debian-Verzeichnissen, insbesondere source/format, source/options, tests/control und upstream/metadata. Bestehende 24-Dateien-/64-KiB-Grenzen, geprüfter Git-Stand, lokaler Entwurf und vorhandener Review-/Commit-Owner bleiben erhalten. Begrenzter Unterbaum-Scan meldet nicht geladene Pfade; Links werden nicht verfolgt. Regressionen ergänzt; CI/Live-/Geräteabnahme offen. Binär-/Symlink-Übernahme und ältere Quellformate weiterhin offen.

### LPD.8.0.WF.6.3 / WF.6.8 – Binäre und symbolische Packaging-Dateien (0.1.396, IN_PROGRESS)
DSC-geprüfte 3.0 native/quilt-Paketierungen übernehmen zusätzliche reguläre Dateien bytegetreu (auch Nicht-UTF-8, NUL, CRLF) und relative, innerhalb des Quellbaums bleibende symbolische Links als Git-Modus 120000. Kein Folgen oder Extrahieren von Links. Kernmetadaten bleiben regulärer Text; Hardlinks, Sonderdateien, externe/absolute Links und Dateien oberhalb bestehender Größenlimits nicht unterstützt. Drei-Wege-Vergleich berücksichtigt Bytes und Modi; Binärdiff zeigt Größe und SHA-256, Linkdiff Ziel. Desktop/Android bieten Fremdfassung oder lokale Fassung statt Textmerge bei diesen Dateien. Bestehender Git-Data-Writer erzeugt Base64-Blobs und prüft Git-Objekthash sowie vollständigen Commit-Readback vor nicht erzwungenem Ref-Update; klassischer Editor und Quilt-Replay bleiben textbasiert. Regressionen ergänzt; CI/Live-/Geräteabnahme offen. Format 1.0 weiterhin offen.
