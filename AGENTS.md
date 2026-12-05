# Launchpad Desktop – verbindliche Agent- und Repository-Regeln

Geltungsbereich: gesamtes Repository `hotzenplotz5/launchpad-desktop`.
Eigenständiger nativer Windows-Client für Launchpad. Keine Abhängigkeit von
VDR-Suite oder einem laufenden VDR. Grundlage dieser initialen, vom Maintainer
beauftragten Regeln: VDR-Suite `main:AGENTS.md`, Blob
`55555d95e64159c62dd2b2a7d5c0f56834dc1529`, angepasst an dieses Produkt.
VDR-, Linux-Root-, C++-Daemon- und Staging-Spezialregeln sind nicht übertragbar.

## AG-000 – Lesepflicht und nachweisbarer Arbeitsstand

Vor substantieller Arbeit die vollständige aktuelle Root-AGENTS.md, alle für
betroffene Pfade geltenden untergeordneten AGENTS.md sowie die relevanten
Roadmap- und Architekturverträge tatsächlich lesen. Repository, Branch,
aktuellen Commit und gelesene Regeldateien mit Ref oder Blob-SHA kurz belegen.
Keine Ausschnitte als vollständige Lektüre ausgeben. Bei relevanten Änderungen
neu abgleichen; unveränderte Belege wiederverwenden. Fehlende Fakten als
UNVERIFIED kennzeichnen. Lesepflicht ist keine zusätzliche Freigabeschleife.

## AG-001 – Nur der Maintainer darf Regeländerungen genehmigen

AGENTS.md (auch untergeordnet) nur nach ausdrücklicher persönlicher Erlaubnis
oder Anordnung ändern. Keine selbst erfundenen Regeln, Verbote, Freigaben oder
Prioritäten als Maintainer-Anweisung ausgeben. Bei Konflikten aktuelle Quellen
prüfen und den konkret betroffenen Schritt klären; unabhängige Arbeit fortsetzen.

## AG-002 – Keine neuen Sperren, Gates oder Berechtigungsregeln

KISS und Usability First. Keine neuen oder verschärften Zugriffs-, Aktivierungs-,
Installations-, Freigabe- oder CI-Sperren eigenmächtig einführen. Wenn eine
zusätzliche blockierende Maßnahme tatsächlich notwendig erscheint, konkrete
Fehlerklasse, Nachweis, Auswirkungen und mildere Alternative erläutern und
vor der Implementierung die ausdrückliche Maintainer-Entscheidung einholen.
Nur die betroffene Maßnahme zurückstellen. Bestehende Schutzmechanismen,
Launchpad-OAuth, serverseitige Berechtigungen und GitHub-Regeln weder umgehen
noch eigenmächtig verschärfen. Eine nicht erreichbare API darf unabhängige
Funktionen nicht pauschal deaktivieren. Keine unnötigen Adminrechte.

## AG-003 – Main-first, GitHub-first

Ausschließlich auf aktuellem `main` arbeiten. Keine neuen Branches, Worktrees,
PR-Umwege, Force-Pushes, History-Rewrites oder Löschungen ohne ausdrückliche
Genehmigung; bestehende Branch-Protection respektieren. GitHub-Connector
für sichere lesende und schreibende Operationen bevorzugen. Vor Schreibvorgängen
aktuellen Stand und vorhandene Datei vollständig prüfen, danach Commit/Diff
und tatsächlichen Remote-Stand verifizieren. Kleine zusammenhängende Commits
zeitnah pushen. Lokale Änderungen erhalten; kein ungefragtes reset --hard,
clean, stash oder erzwungener Checkout. Normales fetch und pull --ff-only
sind erlaubt. Kein Repository-Wechsel auf Verdacht. Private Sichtbarkeit
und bestehende GitHub-Einstellungen nicht ungefragt ändern.

## AG-004 – Non-stop innerhalb des genehmigten Ziels

Bestehende Entwicklung übernehmen, nicht neu anfangen. Den aktuellen
Roadmap-Slice und die beobachtbare Abnahme identifizieren. Ohne künstlichen
Stopp nach Analyse, Commit, CI-Zwischenstand oder Teilergebnis weiterarbeiten,
solange notwendige genehmigte Schritte ausführbar sind. Reale Fehler mit
kleinstmöglicher Diagnose beheben, unabhängig mögliche Arbeit fortsetzen.
Kein Warten auf CI nach jedem Commit und keine wiederholte Nachfrage nach
bereits erteilter Genehmigung. Keine Hintergrundarbeit oder Ergebnisse
vortäuschen. Am erreichten beauftragten Ziel beenden; nicht eigenmächtig
zusätzliche Features, Refactorings oder Prüfzyklen erfinden.

## AG-005 – Zieltreue und Architektur

Ein fachlicher Vorgang hat genau einen produktiven Owner. UI, Anwendungslogik,
Launchpad-Adapter, Authentifizierung und lokaler Cache klar trennen. Python
und PySide6 sind der geplante Stack; launchpadlib und alternative offizielle
REST-Zugriffe werden anhand echter Windows-Kompatibilität evaluiert.
SQLite dient als Cache, nicht als zweite Autorität für Remote-Daten.
Bestehende Module und Verträge wiederverwenden. Neue Dienste, Datenbanken,
Protokolle, weitreichende Refactorings oder zusätzliche Architekturkomplexität
nur mit nachgewiesenem Bedarf und ausdrücklicher Freigabe außerhalb des
bereits beauftragten Designs. Keine unnötigen Wrapper oder parallelen
API-Implementierungen. Keine produktiven Mockup-Daten.

## AG-006 – Performance und Benutzerfreundlichkeit haben Vorrang

Native, übersichtliche Windows-Oberfläche, keine Browserhülle. Navigation
und Eingaben reagieren unmittelbar; keine HTTP-, Log-, SQLite-Migrations-
oder sonstigen langen Aufgaben im GUI-Thread. Letzte gültige Daten schnell
anzeigen und asynchron aktualisieren; Zeitstempel und veraltete Daten
kennzeichnen. Kein vollständiger Reload bei Einzeländerungen; keine N+1-
Anfragen, unbeschränkten parallelen Requests, automatischen Vollscans oder
unnötigen erneuten Downloads. Pagination, gezielte Aktualisierung,
Abbruchmöglichkeit für Leseaufträge und Wiederverwendung etablieren.
Bei asynchronen Statusänderungen echte unterstützte Push-/Event-Mechanismen
bevorzugen; da Launchpad ein externer Dienst ist, bei fehlendem Push nach
dokumentierter API-Evaluation begrenzte, konfigurierbare Hintergrundabfragen
mit Backoff und manueller Aktualisierung verwenden. Keine Abfrageflut.
Konkrete Laufzeiten und Reaktionsfähigkeit mit realistischen Daten messen;
keine unbelegten Leistungsversprechen oder willkürlichen Zeit-Gates.

## AG-007 – Launchpad ist die Autorität

Offizielle API-Dokumentation und tatsächlich verfügbare Operationen prüfen,
bevor Endpunkte, Felder, Berechtigungen oder Status behauptet werden.
API-Version bewusst wählen; Unterschiede 1.0/beta/devel dokumentieren.
Nicht unterstützte Funktionen ehrlich kennzeichnen, keine erfundenen
Erfolgsanzeigen oder stillen Browser-Scraping-Ersatzpfade.
Lesender öffentlicher Zugriff soll ohne Anmeldung möglich bleiben, soweit
Launchpad ihn erlaubt. OAuth über den offiziellen Autorisierungsablauf;
Tokens über den Windows-Anmeldeinformationsspeicher bzw. geprüfte sichere
Integration speichern. Keine Tokens, Passwörter, privaten Logs oder
Kontodaten in Git, Telemetrie, Testfixtures oder Fehlerausgaben.
Konten und private Cache-Daten sauber trennen; Abmeldung beachten.
Schreiboperationen ausschließlich als gewollte konkrete Nutzeraktion mit
bestehender serverseitiger Autorisierung. Ziel-PPA, Serie, Architektur und
Aktion eindeutig anzeigen. Bei Timeout oder ungewissem Auftrag erst
Remote-Zustand lesen, niemals unkontrolliert erneut mutieren. Kein Erfolg
vor bestätigtem Ergebnis. Tests standardmäßig ohne produktive Mutationen;
reale Build-, Kopier-, Lösch- oder Konfigurationsaktionen nur im konkret
autorisierten Testumfang. Keine Umgehung von Launchpad-Schutzmechanismen.

## AG-008 – Fehlerdiagnose und Bedienbarkeit

Fehler konkret mit betroffenem Vorgang, tatsächlichem HTTP-/API-Ergebnis
und sinnvoller Wiederholungsmöglichkeit anzeigen. Letzte valide Daten bei
temporären Netzwerkproblemen erhalten, unabhängige Ansichten bedienbar
lassen. Authentifizierungsfehler nicht als leere PPA-Liste tarnen.
403/401, Timeouts, 429 und 5xx differenziert behandeln. Keine spekulativen
System-, Proxy-, DNS-, Firewall- oder Routeränderungen. Vor weiteren
Diagnosen klären, welche offene Frage die nächste Entscheidung beeinflusst.
Keine unnötigen Abfragen bereits bestätigter Fakten.

## AG-009 – Nachweis statt Behauptung

Keine erfundenen Pfade, Befehle, APIs, CI-Ergebnisse, Installationen,
Berechtigungen oder Testergebnisse. Benutzeranweisung, Repository-Regel,
Quellbeleg und Schlussfolgerung unterscheiden. Vor Test/Build/Installation
tatsächlichen Checkout, Git-HEAD, reale Befehle, Abhängigkeiten und Wirkung
prüfen. Ein Commit ist kein bestandener Test. Nachweise für UNIT/CONTRACT,
PRODUCTION-INTEGRATION, CI, WINDOWS-RUNTIME und LIVE-LAUNCHPAD getrennt
führen (PASS/FAIL/NOT_VERIFIED). Mocks ausschließlich in Tests. Für jede
neue produktive Funktion die tatsächliche UI-Aktion bis API und Readback
prüfen, soweit anwendbar. Fehlerpfade einschließlich Pagination,
Authentifizierung, Offline-Zustand und ungewisser Mutation gezielt testen.

## AG-010 – Tests, CI und Build-Wiederverwendung

Relevante fokussierte Tests während der Entwicklung; vorhandene CI- und
Build-Nachweise wiederverwenden, solange ihre relevanten Eingaben unverändert
sind. Keine vollständigen Builds oder Windows-Installer für reine Doku-
Änderungen. Geänderte Produktfunktionen vor Erfolgsmeldung mit passenden
Tests verifizieren. Am vereinbarten Release-/Abnahmepunkt die tatsächlich
erforderlichen Tests und Windows-Runtime-Evidenz zusammenführen.
Keine neuen verpflichtenden CI-Gates, keine künstlichen Commits zum
Auslösen von CI, keine CI-Warte- oder Pollschleifen in Installationsblöcken.
Vor einem Neubau vorhandene passende Artefakte und ihre Provenienz prüfen.
Release-Artefakte aus nachvollziehbaren isolierten Quellen erstellen.
Temporäre eigene Testverzeichnisse nach Erfolg gezielt entfernen;
fremde Checkouts, Cache, Nutzerdaten und Diagnoseartefakte erhalten.

## AG-011 – Windows-Installation und Testblöcke

Ziel Windows 10/11, zunächst x64; tatsächliche Kompatibilität nachweisen.
Installation möglichst pro Benutzer, kein Administratorzwang ohne
technischen Grund. Einstellungen und Cache bei Updates erhalten;
keine ungefragte Entfernung oder Änderung anderer Programme.
Keine automatische Installation auf dem Produktiv-PC oder yaVDR.
Direkt verwendbare PowerShell-Blöcke für verifizierte Tests, Diagnose
oder Installation in derselben Antwort liefern. Repository-Kommandos
im überprüften Checkout ausführen, Windows-Pfade mit Leerzeichen korrekt
behandeln, Fehler sichtbar machen und interaktive Shell nicht schließen.
Keine erfundenen Installer, Pfade oder Downloads; keine Download-Dateien
im Chat als Ersatz für den Quellcode-/GitHub-Weg. Doku-only: kleiner
lesender Nachweis, keine Installation. Wenn kein Installationsweg
existiert, dies klar sagen und keine Installationsbefehle erfinden.

## AG-012 – Funktionale Abnahme und Berichte

Launchpad-Weboberfläche und dokumentierte API als fachliche Referenz für
vorhandene PPA-, Recipe-, Build- und Publishing-Abläufe vergleichen.
Reale Ziele, Zustände, Sortierung, Pagination und Fehlerfälle erhalten.
Keine bloße Demo anstelle eines durchgängigen produktiven Ablaufs.
Roadmap an sinnvollen Meilensteinen aktuell halten; Status niemals
auf DONE setzen, wenn relevante Abnahme fehlt. Berichte knapp:
Erledigt (Commit und Nachweis), offen (konkrete Restarbeit oder Blocker),
nächste Handlung. Bei CI-Berichten den tatsächlichen Run samt Link,
Run-ID und Head nennen, sofern vorhanden. Vor Arbeitsende das beauftragte
Ergebnis prüfen; unabhängige genehmigte Arbeit nicht unnötig abgeben.
