# Launchpad Desktop – Architekturvertrag

Stand 2026-12-05 | LPD.0 | [AGENTS.md](AGENTS.md) | [ROADMAP.md](ROADMAP.md)

## Ziel und Entscheidungen

Native Qt-Widgets-Anwendung für Windows, ohne Webview als primäre GUI,
ohne zusätzlichen Server und ohne VDR-Abhängigkeit. Launchpad ist die
einzige Autorität für Remote-Objekte; SQLite ist ausschließlich Cache.
Ein Benutzerkonto ist konfigurierbar, hotzenplotz5 ist der erste reale
Akzeptanzfall und kein fest verdrahtetes Anwendungsprofil.

Entwicklungsbaseline: CPython 3.12 x64, PySide6 6.8 bis <7 (genaue
Release-Version nach Windows-Test fixieren), launchpadlib[keyring] 2.2
bis <3 (OAuth mit anwendungsspezifischem Consumer ab 2.2), stdlib
sqlite3, unittest für erste Tests. Dies sind gewählte Zielversionen,
keine Behauptung über bereits getestete Kompatibilität. PySide6 stellt
Windows-x64-Wheels bereit; konkrete Windows-10/11- und Qt-Versionen
im Runtime-Test prüfen. Kein Zwang zum jeweils neuesten Qt.
Windows-CI später für relevante Tests und Installer, keine neuen
Branch-Protection- oder Installations-Gates.

## Modulgrenzen (Zielstruktur, noch nicht implementiert)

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

## API-Verträge und Fehler

[API-Evaluation](API_EVALUATION.md) beschreibt den geprüften Katalog.
1.0 für dokumentierte verfügbare Operationen, devel gezielt bei fehlender
1.0-Operation; API-Version nicht ohne Vertragsprüfung wechseln. Trotz
offiziell historischer 1.0-Lifecycle-Angabe ist Referenz erreichbar;
Live-Verfügbarkeit noch testen. beta nicht pauschal als stabilere
Alternative behandeln. Sessionkontext je Version zentral kapseln.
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

- Windows-API-Transport und launchpadlib-Installation tatsächlich testen.
- OAuth-Token-Austausch, sichere Speicherung und erneute Anmeldung prüfen.
- 1.0/devel für die genutzten Operationen live bestätigen.
- Konkrete Dependency-Versionen nach erfolgreichem Windows-Test festlegen.
- Keine Produktimplementierung oder Runtime-Abnahme in diesem Dokument
  behauptet.
