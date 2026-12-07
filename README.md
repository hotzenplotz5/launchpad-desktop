# Launchpad App

Native Anwendung zur Verwaltung von GitHub-Repositories und Launchpad-Paketprojekten für Windows, Linux und Android.

Git-Quellen, Launchpad-Importe, Source-Package-Rezepte, PPAs, Builds und veröffentlichte Pakete in einem Arbeitsbereich verbinden. Keine Browserhülle, kein eigener Server, keine Abhängigkeit von VDR-Suite.

**Entwicklungsstand: 0.1.71 (7. Dezember 2026).** Die Anwendung befindet sich in der Testphase; es gibt noch keinen freigegebenen öffentlichen 1.0-Release. Der neue Produktname ersetzt die bisherigen sichtbaren Bezeichnungen Launchpad Desktop und Launchpad Mobile ab 0.1.69. Bestehende Installationen zeigen bis zum entsprechenden Update noch den bisherigen Namen; technische Installationsidentitäten bleiben unverändert. Unabhängiges Projekt, keine offizielle Anwendung von Canonical oder GitHub.

## Funktionen

| Bereich | Funktionen |
| --- | --- |
| Projekte | Lokale Projektprofile, zugeordnete Ressourcen, Projektassistent, Navigation entlang der Projekt- und Paketkette |
| GitHub | Öffentliche und autorisierte Repositories, Branches, Commits, Beschreibung, Erstellung und weitere angebotene Repository-Aktionen |
| GitHub Actions | Workflows, Runs, Jobs, Schritte, Logs, Workflow-Start, Abbruch und Wiederholung fehlgeschlagener Jobs bei entsprechenden Rechten |
| Launchpad | Öffentliche PPAs, Quell- und Binärpakete, Git-Importe, Rezepte und Build-Historien |
| PPA-Verwaltung | PPA-Erstellung, Einstellungen, Architekturen und Build-Abhängigkeiten; Paketkopie, Vergleich, Kopierstatus und gezielte Paketentfernung |
| Paketaktualisierung | GitHub-Commit mit dem tatsächlich gebauten PPA-Quellstand vergleichen; bei neueren Sourcen Paketbau anstoßen |
| Monitoring | Build-Dashboard, Statusfilter, Log-Vorschau, vollständiger Log-Export und optionale Benachrichtigungen |
| Anwendung | Deutsch/Englisch, System-/Hell-/Dunkel-Darstellung, lokale Einstellungen und plattformspezifische Updates |

Die Tabelle beschreibt implementierte Funktionswege, nicht eine abgeschlossene Live-Abnahme auf sämtlichen Plattformen. Die Android-Abdeckung und verbleibende Tests sind in [ANDROID_PARITY.md](ANDROID_PARITY.md) dokumentiert.

## Plattformen und Installation

| Plattform | Testdistribution | Aktualisierung |
| --- | --- | --- |
| Windows x64 | Setup-EXE, benutzerbezogene Installation | Integrierter geprüfter Installer-Download, Setup und Neustart |
| Linux amd64 | Ubuntu-24.04-Testpaket (.deb) | Neuere DEB über den Paketmanager |
| Android | Signierte Test-APK (arm64-v8a, x86_64 für Emulator) | In-App-Download mit Prüfung und expliziter Android-Installation |

Die Testartefakte stammen aus [GitHub Actions](https://github.com/hotzenplotz5/launchpad-desktop/actions). GitHub-Anmeldung und die erforderlichen Repository-/Actions-Rechte sind für den vorgesehenen authentifizierten Artefaktzugriff nötig. Artefakte können ablaufen. Es gibt keinen öffentlichen APT- oder stabilen Release-Kanal.

- **Windows:** Workflow [Windows test installer](https://github.com/hotzenplotz5/launchpad-desktop/actions/workflows/windows-installer.yml) öffnen, passenden erfolgreichen Run und Setup-EXE auswählen. Windows-Testinstaller sind noch nicht mit einer vertrauenswürdigen Herausgebersignatur versehen. Betriebssystemschutz nicht umgehen.
- **Linux:** Workflow [Linux test package](https://github.com/hotzenplotz5/launchpad-desktop/actions/workflows/linux-package.yml) öffnen, passendes DEB aus einem erfolgreichen Run beziehen und über den Paketmanager installieren. Ubuntu 24.04 amd64 ist die erste Testplattform. Die Anwendung selbst läuft ohne Root.
- **Android:** Für Geräte mit ARM64 den Workflow [Android direct APK](https://github.com/hotzenplotz5/launchpad-desktop/actions/workflows/android-direct-apk.yml) verwenden. Er stellt die unveränderte signierte APK eines erfolgreichen passenden Hauptbuilds als direkte Datei bereit, ohne ZIP-Entpacken am Telefon. Android entscheidet über die Installationsberechtigung und bestätigt die Installation. Vorhandene Installationen nicht für ein reguläres Update deinstallieren.

### Letzter dokumentierter Buildstatus (0.1.68)

0.1.71 umfasst die Umbenennung und die verbesserte automatische Rezeptzuordnung; koordinierte CI und praktische Abnahme sind noch nicht verifiziert.

Quellstand [d0f89bd](https://github.com/hotzenplotz5/launchpad-desktop/commit/d0f89bd12e0953a30dbceb9b77dcfc3fe825faa6).

| Plattform | Workflow | Ergebnis |
| --- | --- | --- |
| Windows | [#54](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897317924) | PASS |
| Linux | [#35](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897317947) | PASS |
| Android | [#41](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47897318096) | FAIL: Maven Central HTTP 429 bei ARM64-Gradle-Abhängigkeiten; Host und x86_64 PASS, Emulator übersprungen |

Ein erfolgreicher CI-Lauf ersetzt keine Live-Abnahme. Auf dem realen Android-Gerät wurde mit Build #38 die Anmeldung bei Launchpad und GitHub sowie deren Erhalt nach Schließen und Wiederöffnen bestätigt; das anschließende In-App-Update auf #39 und der Erhalt der GitHub-Identität wurden ebenfalls bestätigt. Die vollständige Profil-/Einstellungsübernahme und die Live-Abnahme von 0.1.68 stehen noch aus.

## Erste Schritte

1. Launchpad-Kontonamen auswählen. Öffentliche Daten sind soweit vom Anbieter erlaubt ohne Anmeldung lesbar.
2. Für autorisierte Launchpad-Aktionen den offiziellen OAuth-Ablauf über die App starten und die angezeigte Identität prüfen.
3. Optional GitHub verbinden: [Fine-grained Personal Access Token](https://github.com/settings/personal-access-tokens/new) erstellen und ausschließlich im maskierten lokalen App-Dialog eingeben.
4. Nur die benötigten Repositorys und Rechte freigeben. Metadata: Read und Contents: Read für Repository-/Branch-Lesezugriff; Actions: Read für Actions und App-Updates, Actions: Write für unterstützte Workflow-Befehle. Administration: Read and write nur für die gewünschten administrativen Repository-Aktionen. Der Anbieter entscheidet über die wirksamen Rechte.
5. Ein Projektprofil oder eine PPA auswählen und den gewünschten Bereich öffnen. Lokaler Arbeitsbereich, GitHub-Identität und Launchpad-Identität sind voneinander getrennt.

## GitHub → Launchpad: Pakete aktualisieren

Seit 0.1.68 befindet sich die Aktion direkt in der GitHub-Repository-Liste (Desktop-Tabelle bzw. Android-Karte).

1. Beim gewünschten Repository **Vergleichen** wählen. Es wird nur dieses Repository untersucht, kein automatischer Vollscan.
2. Die App prüft die tatsächliche Import-/Rezeptzuordnung und den verwendeten Rezeptbranch. Wenn die Standardpfade nicht zu einem passenden Rezept führen, prüft die App die tatsächlichen Basis-Repositories der eigenen Launchpad-Rezepte und deren Import-URLs, auch bei unterschiedlichen Namen. Ergebnisse einer vollständigen Prüfung werden kurz lokal wiederverwendet. Mehrere passende Rezepte/Ziele separat auswählen; bei verbleibend unklarer Zuordnung kann weiterhin ein Launchpad-Pfad eingegeben werden.
3. Die App vergleicht den GitHub-Commit mit dem Commit im veröffentlichten PPA-Quellpaket je Ubuntu-Serie, ersatzweise mit dem belegten Recipe-Checkout. Bei neueren Sourcen erscheint **Aktualisieren** in Grün. **Aktuell** setzt übereinstimmenden Quellcommit und erfolgreiche zugehörige Binär-Builds voraus; fehlende Belege bleiben sichtbar. Android: Start → Pakete aktualisieren.
4. Nach ausdrücklicher Auslösung verwendet die App die bestehenden autorisierten Import- und Build-Funktionen. Import, Rezeptbuild, Binärbuild und Veröffentlichung sind unterschiedliche Zustände.
5. Paket- und Buildstatus in der zugehörigen Launchpad-Ansicht kontrollieren.

| Anzeige | Bedeutung |
| --- | --- |
| Vergleichen | Noch keine aktuelle Prüfung dieser Repository-Zeile |
| Aktualisieren (grün) | Neuere GitHub-Sourcen oder neuer Recipe-Build erforderlich, auch bei bereits aktuellem Import |
| Aktuell (grau) | Übereinstimmender Commit im PPA-Quellpaket und bestätigte zugehörige Binär-Builds |
| Unklar / laufend | Details lesen und Status erneut prüfen; keine unkontrollierte erneute Mutation |

Noch offen: Live-Abnahme und exakter historischer Commit-Nachweis. Ist der Import nach der begrenzten Beobachtung noch nicht abgeschlossen, erneut vergleichen. Rezepte mit zusätzlicher Packaging-Anweisung werden mit ihrem unveränderten Inhalt gebaut; bei nicht sicher zuordenbaren Refs bleibt der Status unbekannt.

## Arbeitsabläufe

- **Builds diagnostizieren:** PPA/Dashboard oder Rezepte öffnen, konkreten Build auswählen, Status und Log ansehen; bei Bedarf vollständigen Log exportieren. GitHub-Job-Logs sind über Repository → Actions → Run → Jobs erreichbar.
- **Paket kopieren:** Konkrete Quellpublikation auswählen, Ziel-PPA, Serie und optionale Binärkopie festlegen. Quelle bleibt erhalten. Angenommene Kopieraufträge über die Kopierstatus-/Publikationsansicht nachverfolgen.
- **Projekt anlegen:** Projektassistent verwenden, vorhandene Ressourcen prüfen und die angebotenen Erstellungsschritte einzeln bestätigen. Rezeptvorlagen sind editierbar, aber kein Packaging-Nachweis.
- **Rezepte pflegen:** Rezepttext, Ziel-PPA und Daily-Einstellungen getrennt prüfen bzw. speichern. Eine Änderung des Daily-Ziels verschiebt keine bereits veröffentlichten Pakete.
- **App aktualisieren:** Windows und Android bieten eine integrierte Suche nach passenden neueren Testbuilds; Linux wird derzeit über neue DEB-Pakete aktualisiert. Der installierte Stand wird in der App angezeigt.

## Sicherheit und Datenschutz

Launchpad und GitHub bleiben die Autoritäten für ihre Daten und Berechtigungen. Die App speichert Einstellungen und geeignete lokale Cache-Daten getrennt von Anmeldedaten. Windows verwendet den Credential Store, Linux den unterstützten Desktop-Secret-Service und Android den Android Keystore mit verschlüsselter app-privater Ablage. Keine Klartext-Token in Git, Chat, Logs oder SQLite. Keine Telemetrie.

Schreiboperationen erfordern eine konkrete Nutzeraktion und wirksame serverseitige Autorisierung. Eine angenommene Anfrage ist noch kein erfolgreicher Build oder eine bestätigte Veröffentlichung. Bei ungewissem Auftrag zunächst den Remote-Status lesen. Öffentliche Lesezugriffe bleiben unabhängig von einer GitHub-Anmeldung.

## Fehlerbehebung

- **Anmeldung fehlgeschlagen:** Betroffenen Anbieter, aktive Identität, Token-Rechte und gegebenenfalls Credential-Store-/Keystore-Status prüfen; keine Zugangsdaten in Fehlermeldungen oder Screenshots veröffentlichen.
- **Update nicht angeboten:** Passenden erfolgreichen neueren Build, Architektur, Repository-Zugriff und Actions: Read prüfen. Ein fehlgeschlagener Build ist kein installierbares Update.
- **Netzwerkfehler:** Angezeigten HTTP-/DNS-Befund prüfen; erneut aktualisieren, statt ein leeres Resultat als bestätigten Remote-Zustand zu interpretieren.
- **Paketstand unbekannt:** Importzuordnung, Rezeptbranch, Ziel-PPA, Serie und Publikation separat kontrollieren.
- **Desktop-Fenster nicht sichtbar:** Falls keine Instanz läuft, Anwendung mit `--reset-window` starten. Dies setzt die Fensterdarstellung zurück, nicht die Konten und Zugangsdaten.

## Entwicklung

Python/PySide6 mit gemeinsamem fachlichem Kern, Qt Widgets für Windows/Linux und Qt Quick/QML für Android. Offizielle Anbieter-APIs statt Browser-Scraping, lokale SQLite-Daten und native Credential Stores. Der technische Repository- und Modulname bleibt aus Kompatibilitätsgründen vorerst `launchpad-desktop` bzw. `launchpad_desktop`.

In einem bestehenden Checkout auf `main`:

### Windows (PowerShell)

```powershell
$python = "$env:LOCALAPPDATA\LaunchpadDesktop\venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
& $python scripts/compile_translations.py
& $python -m unittest discover -s tests -v
& $python -m launchpad_desktop
```

Der Block setzt die bestehende Entwicklungs-venv voraus. Für lokale Installer-Builds: `requirements-build.txt` und `scripts/build_windows.py`; für Setup zusätzlich Inno Setup über den dokumentierten `--iscc`-Pfad.

### Linux (grafische Ubuntu-Sitzung)

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/compile_translations.py
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m launchpad_desktop
```

Qt-Systembibliotheken und Desktop-Secret-Service müssen verfügbar sein. Paketbuild: `python -m pip install -r requirements-build.txt` und `python scripts/build_linux.py`.

Android-Build und Tests verwenden die bestehenden nativen CI-Workflows und den gemeinsamen Python-Kern. Android-Testsignatur und Laufzeit-Keystore haben unterschiedliche Aufgaben. Eine gemeinsame Versionsanhebung auf main startet koordinierte Builds aller drei Plattformen; reine Dokumentationsänderungen benötigen keinen neuen Installer.

## Weitere Dokumentation

- [Changelog](CHANGELOG.md) – Versionsänderungen
- [Roadmap](ROADMAP.md) – Ziele, offene Arbeiten und Abnahmen
- [Architektur](ARCHITECTURE.md) – technische Verträge und Entwicklungshistorie
- [Android-Parität](ANDROID_PARITY.md) – Funktionsinventar und Gerätenachweise
- [API-Evaluation](API_EVALUATION.md) – Anbieter-API und Grenzen
- [AGENTS.md](AGENTS.md) – verbindliche Entwicklungsregeln
- [Historische README vor der Neuordnung](https://github.com/hotzenplotz5/launchpad-desktop/blob/d0f89bd12e0953a30dbceb9b77dcfc3fe825faa6/README.md) – frühere Entwicklungsanleitungen und Zwischenstände

