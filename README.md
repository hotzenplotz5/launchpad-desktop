# Launchpad Desktop

Native Windows-Anwendung für die Verwaltung von Launchpad-PPAs und Paketbuilds.
Aktueller Entwicklungsstand: 0.1.51 – Ein-Klick-Update mit automatischem Programmneustart.
Keine Browserhülle, keine VDR-Suite-Abhängigkeit.

## Entwicklungsversion starten (Windows PowerShell)

Im vorhandenen Repository-Checkout auf main ausführen. Die bereits
angelegte venv unter LOCALAPPDATA wird wiederverwendet:

```powershell
$python = "$env:LOCALAPPDATA\LaunchpadDesktop\venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
& $python scripts/compile_translations.py
& $python -m unittest discover -s tests -v
& $python -m launchpad_desktop
```

Launchpad-Benutzernamen eingeben und Aktualisieren wählen. Öffentliche PPAs
werden direkt über launchpadlib geladen. Eine PPA auswählen und Pakete
anzeigen anklicken, um veröffentlichte Quellpakete seitenweise abzurufen.
Rezepte zeigt die öffentlichen Rezepte des Kontos; eine Zeile auswählen und
Rezept-Builds anzeigen öffnet ihre Historie. Binär-Builds zeigt die Builds
der ausgewählten PPA, optional nach exaktem Source-Namen und Build-Zustand.
Build-Log anzeigen lädt einen verfügbaren öffentlichen Log (Text/Gzip),
mit Kopierfunktion und einer gekennzeichneten Vorschau bis 2 MiB.
Die neuen Build- und Log-Abfragen sind lokal mit Testtransport getestet;
die Windows-Live-Abnahme steht aus. Nach erfolgreicher Abfrage ist
auch ein Offline-Start aus dem lokalen Cache möglich. Noch kein Installer. Über Anmelden die anwendungsspezifische
OAuth-Berechtigung für öffentliche Änderungen erteilen. Gespeicherte
Tokens werden beim nächsten Refresh aus dem Windows Credential Locker
wiederverwendet. Lokal abmelden entfernt ausschließlich den lokalen
Anwendungseintrag. Rezepte → Rezept auswählen → Rezeptdetails / Ziel-PPA:
aktuelles Ziel prüfen; bei Bedarf neues öffentliches Ziel-PPA wählen und
explizit speichern. Erst der bestätigte API-Readback aktualisiert die
Rezeptzeile. Veröffentlichte Pakete werden dabei nicht verschoben.
Windows-Live-Abnahme des neuen Logins, Token-Reuse und Rezept-Writes offen.
Der optionale Windows-Credential-Store-Test verwendet keine echten Tokens:
`python credential_store_smoke.py` (keyring muss installiert sein).

## Paketkopie und Rezeptverwaltung (0.1.4)

Links PPAs / Pakete auswählen, gewünschte PPA und Published-Quellpaket
markieren, dann Paket kopieren. Ziel-PPA und Serie explizit wählen;
Binärpakete optional. Die Quelle bleibt unverändert. Kopierstatus prüfen
fragt die Zielpublikation und ggf. die beobachteten Binärpakete ab.
Neue Aufträge werden ab 0.1.5 pro Konto lokal in SQLite gespeichert.
Ein angenommener Auftrag ist noch kein veröffentlichtes Paket.
In Rezepte kann der Rezepttext separat vom Daily-Ziel gespeichert oder
über Build anfordern ein Build für ein gewähltes PPA und eine gewählte
Ubuntu-Serie ausgelöst werden. Keine automatische Mutation.
Der angemeldete Schreibzugriff, neue Qt-Navigation und Live-Operationen
sind auf Windows noch nicht abgenommen. 12 neue isolierte Tests PASS.

## Binärpakete und Kopieraufträge (0.1.5)

- Binärpakete: PPA auswählen, Binärpaketname optional eingeben,
  Publikationsstatus auswählen und Binärpakete laden anklicken.
- Kopieraufträge: gespeicherte Aufträge mit Status und letzter Prüfung;
  Auftrag prüfen oder Binärstatus anzeigen. Automatik 60/120/300 s oder aus.
- Bereits vor 0.1.5 ausgeführte Kopien sind nicht als Aufträge gespeichert.
  Stattdessen im ursprünglichen PPA das konkrete Quellpaket auswählen,
  Veröffentlichungen vergleichen, Ziel-PPA und Serie wählen und Nur
  vergleichen anklicken. Das ist rein lesend, keine erneute Kopie.
- Paket entfernen: ausgewählte Quellveröffentlichung inklusive ihrer
  Binärpakete; exaktes PPA/Version/Serie prüfen, Begründung und Aktion
  bestätigen. Keine automatische Entfernung; Live-Löschung noch offen.
  Vor Entfernen der MP3-Quelle zuerst Ziel-Binärpublikation prüfen.

8 neue isolierte Tests PASS. Vollständiger Regressionstest und neue
Windows-/Live-Abnahme stehen aus.

## Build-Management (0.1.6)

Dashboard öffnen, PPA auswählen und Builds aktualisieren: serverseitige
Binär-Build-Zähler und paginierte Liste. Die Recipe-Build-Historie bleibt
unter Rezepte separat. Build-Details zeigt die ausgewählte Build-Ressource,
Zeiten, Status und Link. Angemeldet sind Wiederholen und Abbrechen möglich,
wenn Launchpad die jeweilige Aktion für diesen Build unterstützt.
Nur nach ausdrücklicher Auswahl; bestätigter Zustand wird neu gelesen.
Auto-Refresh für sichtbare Build-Seite: 60/120/300 s oder aus. Build-Log
anzeigen: Suche und heuristische Hervorhebung; vollständigen öffentlichen
Log unabhängig von der Vorschau als Datei exportieren. Keine produktive
Build-Änderung für Tests durchgeführt. 12 neue fokussierte Tests PASS;
Qt, Windows-Live-Abnahme und Gesamtregression stehen aus.

## Rezept- und Git-Importverwaltung (0.1.7)

Rezepte: Daily-Einstellungen bearbeiten Beschreibung, automatische Builds
und Ubuntu-Serien; Rezepttext und Ziel-PPA bleiben separat bedienbar.
Rezept erstellen legt ein neues Rezept unter dem angemeldeten Konto an.
Git-Importe: Launchpad-Projekt eingeben oder konkreten Repository-Pfad
öffnen. Importdetails anzeigen, Status neu laden, Import anfordern oder
projektbezogenen Git-Import aus öffentlicher Quell-URL erstellen. Der
Review-Status und letzte erfolgreiche Import sind getrennte Angaben.
Keine Recipe-Löschung über die nicht exportierte devel-Operation.
14 neue isolierte Tests PASS; Windows-/Live-Abnahme und Gesamtregression
stehen aus.

## Meine Git-Projekte (0.1.8)

Links Git-Projekte öffnen. Standardmäßig erscheinen eigene sichtbare
Launchpad-Projekte; Doppelklick öffnet das ausgewählte Projekt. Im Auswahlfeld
persönliche Launchpad-Repositories, Repositories eines Projekts oder
GitHub-Repositories (öffentlich/angemeldet) auswählen. GitHub-Kontoname
standardmäßig aus Launchpad-Konto, separat änderbar. Suche filtert die
aktuelle Seite; Weiter/Zurück wechselt die Seite. Branches / Commits zeigt
HEAD-SHAs, nicht automatisch den Launchpad-Build-Commit.

Für private eigene GitHub-Repositories optional im GitHub-Konto einen
Fine-grained Personal Access Token erstellen (https://github.com/settings/personal-access-tokens/new),
gewünschte Repositories freigeben, Metadata: Read, für Branches Contents:
Read. Nur in GitHub verbinden im lokalen maskierten App-Dialog eingeben,
niemals in Chat oder Git. Identität wird vor Ablage im Windows Credential
Locker geprüft. GitHub lokal abmelden entfernt diesen lokalen Eintrag;
Launchpad-OAuth bleibt unverändert. Public funktioniert auch ohne Token.
Eine öffentliche GitHub-Quelle kann den Git-Import-erstellen-Dialog mit
Name und URL vorbelegen; Projekt auswählen und ausdrücklich bestätigen.
Private Quellen nicht als öffentliche Importe verwenden. Keine GitHub-Writes.
10 neue fokussierte Tests PASS mit Mock-Transport/Store und Adapter-Harness;
Windows-Keyring, echte GitHub-/Launchpad-Abfragen, Qt und Gesamtregression offen.

## GitHub-Repository-Verwaltung (0.1.9 / 0.1.10)

Git-Projekte → GitHub-Repositories. GitHub verbinden akzeptiert den
vorhandenen optionalen Fine-grained PAT im lokalen maskierten Dialog.
Für Beschreibung bearbeiten und Repository erstellen zusätzlich
Administration: Read and write für die gewünschten Repositories bzw.
die Erstellung freigeben. Ein zuvor rein lesender Token reicht dafür
nicht. Öffentliche Listen bleiben ohne Token verfügbar.
Der Beschreibungsdialog zeigt verbleibende Zeichen und eine ausdrückliche
Speicheraktion. Erfolg bzw. API-Fehler werden zusätzlich als Dialog angezeigt.
Beschreibung bearbeiten speichert nur die Beschreibung der ausgewählten
Zeile. Repository erstellen legt nach ausdrücklicher Auswahl Name,
Beschreibung, privat/öffentlich (Standard privat) und optionales README
an. Danach Repository-Liste aktualisieren. Keine automatische Änderung
anderer GitHub-Einstellungen oder Launchpad-Importe.
18 fokussierte Tests PASS (8 neu). Der Maintainer hat am 2026-12-05
unter Windows mit 0.1.10 den GitHub-Beschreibungsworkflow erfolgreich
abgenommen und die Änderung direkt auf GitHub bestätigt.
Repository-Erstellung und Gesamtregression bleiben offen.

## Projektkette (0.1.11)

Rezepte → sichtbares Rezept auswählen → Projektkette. Die Ansicht folgt
exakten Launchpad-Referenzen vom Rezept zum Basisrepository und Import,
liest öffentliche GitHub-Metadaten, Fork-Elternrepository und den gleichen
Branch-HEAD auf beiden Plattformen. Daily-Ziel, Serien und bis zu fünf
Recipe-Builds werden dargestellt. Der Standardbranch ist nicht zwingend
der Rezeptbranch. Der gebaute Commit und Paketpublikationen bleiben ohne
eindeutigen Nachweis unbekannt. Kein Schreibzugriff, kein Vollscan.
Projektkette aktualisieren lädt die Auswahl erneut; Zurück zu Rezepten
führt zur Liste. 6 fokussierte Mock-Tests PASS, vollständige Regression,
Qt-/Windows-Runtime und Live-API dieses neuen Slices NOT_VERIFIED.

## Direkter Rezepteinstieg (0.1.12)

Nach Programmstart direkt links Rezepte wählen. Die Abfrage wird während
des Konto-Bootstraps vorgemerkt und danach ausgeführt. Eine vorherige
GitHub- oder PPA-Auswahl ist nicht erforderlich. Rezepte aktualisieren
wiederholt die Leseabfrage ohne Seitenwechsel. Direkter Rezepteinstieg
unter Windows am 2026-12-05 vom Maintainer bestätigt. Keine Änderungen
an Launchpad oder GitHub durch diesen Ablauf.

## GitHub Actions (0.1.13)

Git-Projekte → GitHub-Repositories → Repository auswählen → GitHub Actions.
Workflow auswählen und Runs anzeigen; anschließend Run auswählen und Jobs
anzeigen. Doppelklick führt ebenfalls zur nächsten Ebene. Jobs beziehen
sich auf den angezeigten Run-Versuch. Schritte anzeigen liest die bereits
übermittelten Step-Daten; Job-Log anzeigen lädt auf Anforderung eine
native Textvorschau bis 2 MiB mit Suche/Kopieren. Zurück und Aktualisieren
bleiben innerhalb der Actions-Navigation. Öffentliche Daten ohne Token;
für angemeldeten Zugriff muss der PAT Actions: Read für das Repository
enthalten. Keine automatischen Schreiboperationen oder Log-Persistenz.
6 isolierte Adaptertests PASS; Qt-, Windows- und Live-Abnahme offen.
Dispatch, Retry/Cancel und vollständiger Actions-Log-Export folgen.

## GitHub-Actions-Befehle (0.1.14)

Workflow markieren und Workflow starten wählen. Branch oder Tag eingeben;
optionale Inputs als JSON-Objekt, z. B. {} für Standardwerte. GitHub entscheidet,
ob der Workflow workflow_dispatch unterstützt. In der Run-Liste startet
Run-Aktion für abgeschlossene Runs die Wiederholung fehlgeschlagener Jobs,
für nicht abgeschlossene Runs den Abbruch. Ziel und Versuch werden vor dem
Befehl erneut geprüft; Annahme ist kein Abschluss. Für Schreibbefehle ist
Actions: Write erforderlich. Älterer Versuch öffnet die Jobs eines
gewählten historischen Versuchs. 8 isolierte Befehls-Tests PASS; UI,
Transportintegration, vollständige Regression und Live-Writes offen.

## Vollständiger GitHub-Job-Log (0.1.15)

Job-Log anzeigen → Vollständigen Log exportieren … speichert den gesamten
Log des geöffneten Jobs, unabhängig von der 2-MiB-Vorschau. Zielpfad ist
explizit wählbar. Export streamt in eine temporäre Datei und ersetzt das
Ziel erst nach vollständiger Übertragung. Fehler, Abbruch oder eine
abweichende deklarierte Länge erhalten vorhandene Zieldateien. Private
Logs werden nicht automatisch persistiert. Fünf isolierte Exporttests
PASS; Qt- und Windows-/Live-Abnahme bleiben offen.

## Paketkette (0.1.16)

PPAs / Pakete → Quellpaket in der geladenen PPA auswählen → Paketkette.
Die Ansicht folgt der konkreten Quellpublikations-ID zu ihren Binär-Builds
und Binärpublikationen. Build-Archiv (auch bei kopierten Paketen), Version,
Architektur, Status und API-Referenzen bleiben sichtbar. Die Binärpublikations-
ansicht enthält auch historische Status; Zurück zu Quellpaketen kehrt zur
ursprünglichen Seite zurück. Kein Rückschluss auf einen bestimmten
Recipe-Build oder Git-Commit. 5 isolierte Tests PASS; Live-Abnahme offen.

## Repositorybezogene Rezepte (0.1.17)

Git-Projekte → Launchpad-Git-Repository auswählen → Zugehörige Rezepte.
Die direkte Repository-Collection liefert auch assoziierte Rezepte anderer
Eigentümer und unterscheidet Basisrepository und weitere Assoziationen.
Bei einem ausgewählten GitHub-Repository führt dieselbe Aktion über einen
manuell eingegebenen Launchpad-Repository-Pfad zur Prüfung der Import-URL.
Eine nicht bestätigte Zuordnung wird ausdrücklich gekennzeichnet; die Liste
zeigt weiterhin die tatsächlichen Launchpad-Rezepte. Projektkette öffnet
das gewählte Rezept; Zurück führt zur ursprünglichen Repository-Seite.
Keine automatische globale Suche, keine dauerhafte manuelle Zuordnung,
keine Mutation. Sechs isolierte Tests PASS; Windows-/Live-Abnahme offen.

## Repository-Zuordnungen merken (0.1.18)

In der GitHub-Repository-Liste Zugehörige Rezepte wählen, beim ersten Mal
Launchpad-Pfad eingeben. Nach der Abfrage Zuordnung merken wählen. Beim
nächsten Öffnen wird das gespeicherte Ziel direkt verwendet. Zuordnung
ändern öffnet die Pfadeingabe mit gespeichertem Wert; neues Ziel laden
und erneut merken oder leeres Feld + OK zum Vergessen. Die lokale Auswahl
ist kein Provenienznachweis und kann auch eine bewusst manuelle Zuordnung
sein; der tatsächliche Importbefund wird bei jedem Aufruf frisch geprüft.
Nur ein öffentlich aufgelöster Launchpad-Link als lokale Einstellung,
kein Token, kein privater Repository-Klarname im Zuordnungsschlüssel.
11 isolierte Tests PASS (6 Regression, 5 neu); Qt-/Windows-Abnahme offen.

## Projektassistent (0.1.19)

Projektassistent oben in der Anwendung öffnet eine gemeinsame Maske für
GitHub-Repository, vorhandenes Launchpad-Projekt, Git-Import und Rezept.
Eine gewählte GitHub-Zeile belegt Eigentümer/Name vor. Status prüfen liest
bestehende Ressourcen und lädt eigene PPAs/aktive Ubuntu-Serien. Die drei
Erstellungsaktionen sind separat und verwenden die vorhandenen Adapter.
Ein neues Repository wird hier ausdrücklich öffentlich und mit README
initialisiert. Andere Repository-Typen bleiben in der normalen GitHub-
Verwaltung verfügbar. Für den Import muss die Quelle öffentlich bestätigt
sein. Der einfache editierbare Git-Rezeptvorschlag ist kein Packaging-Test;
Ziel-PPA/Serien und Rezepttext prüfen. Daily-Builds bleiben aus, kein
expliziter Build-Auftrag und keine automatische Folgeerstellung. Bei Fehler
oder ungewissem Auftrag Status neu prüfen; vorhandene Ressourcen nicht
überschreiben. Der Assistent erstellt noch kein Launchpad-Projekt und
keine PPA. Sieben isolierte Adaptertests PASS; Qt-/Windows-/Live-Abnahme offen.

## Oberfläche und Mouseover-Hilfe (0.1.20)

Navigation, Hauptfenster und Projektassistent erklären ihre wichtigsten
Aktionen per Mouseover; die Texte dienen auch als AccessibleDescription.
Kontextabhängige Schaltflächen wechseln ihren Hilfetext mit der Funktion.
Ansichtsaktionen und Verwaltung sind auf zwei Leisten verteilt. Die PPA-
Liste bleibt nur bei Dashboard, Quellpaketen, Binär-Builds und Binärpaketen
sichtbar; die Auswahl bleibt beim Wechsel erhalten. Die übrigen Ansichten
nutzen mehr Platz für ihre eigenen Daten. Drei isolierte Hilfetext-Tests
PASS; zwei Qt-Integrationstests ergänzt, hier mangels PySide6 nicht ausgeführt.
Windows-Darstellung, DPI und Gesamtregression noch zu prüfen.

## Design und Dashboard (0.1.21)

Design oben rechts: System, Hell oder Dunkel; die lokale Einstellung
wird gespeichert. Qt erhält einen Farbschema-Wunsch; der Plattformstil
entscheidet über die tatsächliche Unterstützung. Navigation mit nativen
Icons. Das Dashboard zeigt fünf Zähler der ausgewählten PPA aus der
bestehenden getBuildCounters-Abfrage (Binär-Builds, keine Recipe-Builds).
Fehlende/ungültige Werte sind unbekannt, nicht null. Letzter bestätigter
Stand bleibt bei Aktualisierungsfehler als solcher gekennzeichnet; bei
Kontextwechsel werden die Zähler zurückgesetzt. Keine zusätzliche API-
Abfrage. Vier isolierte Tests PASS, Qt-Syntax geprüft; Qt-/Windows-
Abnahme und vollständige Regression offen.

## Fensteraufteilung und Statusindikatoren (0.1.22)

Navigation und PPA-/Ergebnisbereich sind per Trennlinie verstellbar.
Fensterposition/-größe und beide Aufteilungen werden lokal gespeichert;
bei ausgeblendeter PPA-Liste bleibt die letzte sichtbare Aufteilung
erhalten. Statusspalten für Builds, Publikationen, Kopieraufträge und
GitHub-Runs/Jobs zeigen zusätzlich zum unveränderten Text farbige Punkte
mit Mouseover-Hilfe. Unbekannte Zustände und normale Paketnamen werden
nicht eingefärbt. GitHub completed ist kein Erfolgsnachweis. Fünf isolierte
Tests PASS; Qt-/Windows-/DPI-Abnahme und Gesamtregression offen.

## Tabellenspalten und Auswahl (0.1.23)

Ergebnisspalten lassen sich am Tabellenkopf verschieben in der Breite;
die Breiten werden pro Ansichtsart und Spaltenschema gespeichert. Spalten
zurücksetzen stellt automatische Breiten wieder her. Aktualisierungen
behalten eine eindeutig identifizierte Auswahl bei, auch bei geänderter
Reihenfolge. Fehlende/mehrdeutige IDs oder geänderte Run-Versuche lassen
keine automatische Ersatzauswahl zu. Tabellen ohne stabile Referenz
stellen die Auswahl nicht wieder her. Die Reihenfolge der DTOs und
bestehende Seiten-/Filterlogik bleiben erhalten. Sechs isolierte Tests
PASS; drei zusätzliche Qt-Tests implementiert, hier nicht ausgeführt.

## PPA-Verwaltung (0.1.24)

Im PPA-Bereich stehen PPA-Einstellungen und PPA erstellen zur Verfügung.
Öffentliche Ubuntu-PPAs lassen sich ohne Anmeldung ansehen. Nach Anmeldung
können Anzeigename, Beschreibung, Publishing und Debug-Symbol-Einstellungen
bearbeitet oder eine neue öffentliche PPA angelegt werden. Architektur-
Liste und maximal 50 Abhängigkeiten werden lesend angezeigt; ein nicht
abrufbarer Zustand ist keine leere Liste. Nach bestätigter Änderung die
Kontodaten aktualisieren. Keine Änderung von Sichtbarkeit, Eigentümer oder
PPA-URL, keine Löschung. Sechs isolierte Adaptertests PASS, Qt-/Windows-
und Live-Abnahme sowie Gesamtregression offen.

## PPA-Build-Konfiguration (0.1.25)

PPA auswählen → Architekturen: aktuelle Auswahl und von Launchpad
bekannte Prozessoren lesen, bei Anmeldung die Architekturmenge ändern.
Abhängigkeiten: erste 50 Einträge mit Pocket, Komponente und Pin-Priorität
anzeigen, eine öffentliche Ubuntu-PPA (owner/ppa, Release/main, Standard
500) hinzufügen, ausgewählte Priorität ändern oder Abhängigkeit entfernen.
Pinning wirkt nur auf die Launchpad-Build-Umgebung. Kein Paket wird
entfernt oder explizit gebaut. Unbekannte oder veränderte Einträge werden
nicht als bestätigter Schreibvorgang ausgegeben. Nach einmaligem Auftrag
frisches Readback; keine automatische Wiederholung. Andere Pocket-/
Komponentenänderungen und private Archive sind hier noch nicht vorgesehen.
6 neue + 6 bestehende isolierte Adaptertests PASS; Qt und Live offen.

## PPA-übergreifendes Build-Dashboard (0.1.26)

Dashboard → Mehrere PPAs: öffentliche PPAs und optionalen Build-Status
wählen. Pro Seite bis zu fünf PPAs, jeweils zehn Builds plus Lookahead.
Zähler pro PPA und gemeinsame Karten für die sichtbare PPA-Gruppe (nicht
für alle ausgewählten PPAs über mehrere Seiten). Der Statusfilter gilt
nur für die Build-Liste, nicht für die Serverzähler. Fehlende Zähler
bleiben unbekannt; ein Fehler in einem Archiv blendet andere nicht aus.
Build-Details und Log-Aktionen verwenden die vorhandenen Referenzen.
Zurück/Weiter wechselt die PPA-Gruppe, Builds aktualisieren lädt diese
Gruppe neu, Einzel-PPA führt zur vollständigen Einzelhistorie. Die
Mehr-PPA-Ansicht wird nur manuell aktualisiert. Sechs isolierte Tests
PASS; Qt-/Windows-/Live-Abnahme offen.

## Paket-Mehrfachauswahl (0.1.27)

PPAs / Pakete → Mehrere Pakete kopieren: veröffentlichte Quellpakete
auf der geladenen Seite (bis zu 50) auswählen, gemeinsame Ziel-PPA und
Ubuntu-Serie festlegen, Binärkopie optional aktivieren. Quelle bleibt
unverändert. Der Worker verarbeitet die konkreten CopyRequests einzeln,
benutzt die vorhandene copyPackage-Operation und Auftragsverfolgung;
identische offene Aufträge werden geprüft statt erneut gesendet. Ein
Ergebnisdialog zeigt den Status pro Paket einschließlich Teilausfällen
und Fehlern beim lokalen Speichern. Keine atomare Sammeltransaktion,
kein Löschen und keine pauschale Bestätigung der Veröffentlichung.
Sechs isolierte Orchestrierungstests PASS; Qt-/Windows-/Live-Abnahme offen.

## Infobereich und Benachrichtigungen (0.1.28)

Oben rechts → Desktop: optional beim Schließen im Infobereich weiterlaufen
und/oder Build-Benachrichtigungen einschalten. Beide Optionen sind zunächst
aus und lokal gespeichert. Das Tray-Menü öffnet das Fenster oder beendet
die Anwendung vollständig. Ohne verfügbaren Tray bleibt normales Schließen
möglich. Die vorhandene Build-Automatik aktualisiert die zuletzt geladene
Einzel-PPA-/Build-/Recipe-Build-Seite; Mehr-PPA und Paketkette bleiben
manuell. Meldungen entstehen nur für beobachtete Übergänge bekannter
aktiver Builds zu Erfolg/Fehler auf derselben Seite. Kein Alarm für alte
Fehler, kein Vollscan, kein Autostart, keine Meldung nach Prozessende.
Betriebssystemeinstellungen können die Anzeige unterdrücken. Sechs
isolierte Tests PASS; zusätzlicher Qt-Test implementiert, Windows-Tray
und Zustellung noch nicht verifiziert.

## Lokaler Windows-x64-Build (0.1.29)

Erster Buildweg mit PyInstaller 6.22.3 (Python-3.14-Unterstützung),
One-Directory-Bundle ohne Konsolenfenster. Der komplette Bundle-Ordner
ist erforderlich; die EXE allein ist nicht portabel. Keine Installation
oder Veröffentlichung durch den Build. In einem separaten Build-venv:

```powershell
& {
    Set-Location "$env:USERPROFILE\launchpad-desktop"
    git pull --ff-only origin main
    if ($LASTEXITCODE -ne 0) { return }
    $python = "$env:LOCALAPPDATA\LaunchpadDesktop\venv\Scripts\python.exe"
    $buildEnv = "$env:LOCALAPPDATA\LaunchpadDesktop\build-venv"
    & $python -m venv $buildEnv
    if ($LASTEXITCODE -ne 0) { return }
    $buildPython = Join-Path $buildEnv "Scripts\python.exe"
    & $buildPython -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) { return }
    $env:PYTHONPATH = Join-Path (Get-Location) "src"
    & $buildPython -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { return }
    & $buildPython scripts\build_windows.py
}
```

Die Ausgabe EXE= zeigt den tatsächlichen Startpfad. Jeder Build erhält
ein eigenes Verzeichnis unter .build/windows. Das Manifest enthält
App-Version, Git-HEAD, Dirty-Flag zu Beginn, installierte Paketversionen
und SHA-256 der Bundle-Dateien. Die Versionsliste ermöglicht spätere
Rekonstruktion, ist aber noch kein vollständiger Dependency-Lock und
kein Beleg für bitidentische Builds.

Optional mit bereits installiertem Inno Setup (6.3+ oder 7) kompilieren:
den tatsächlichen Pfad zu ISCC.exe an scripts/build_windows.py --iscc
übergeben. Das erzeugt zusätzlich die Setup-EXE im neuen Build-Verzeichnis.
Benutzerbezogene Installation unter LocalAppData\Programs\LaunchpadDesktop,
Startmenüeintrag, keine Adminrechte, kein Autostart. Einstellungen,
Credential Store und Cache liegen außerhalb des Installationsordners und
werden von der Setup-Konfiguration nicht gelöscht. Upgrade durch erneute
Ausführung einer bewusst ausgewählten neueren Setup-EXE ist vorgesehen,
aber noch nicht abgenommen (inklusive alter Bundle-Dateien).
Für private Updates vorerst Git-Checkout und lokaler Neubau; kein
eingebetteter Token und kein automatisches Download-/Installationssystem.

Offizielle Referenzen: https://pyinstaller.org/en/stable/usage.html und
https://jrsoftware.org/inno-setup/documentation/topic_setup_privilegesrequired.htm.
Fünf isolierte Tests der Build-Helfer PASS. Weder Windows-Bundle noch
Setup kompiliert oder gestartet; OAuth/Qt-Plugins/Upgrade/Deinstallation
sowie Drittanbieter-Lizenzhinweise vor Distribution noch zu prüfen.
Kein Release-Artefakt veröffentlicht.

## Privater Windows-Testinstaller über GitHub Actions

Der Workflow [Windows test installer](https://github.com/hotzenplotz5/launchpad-desktop/actions/workflows/windows-installer.yml)
baut auf Windows Server 2025 mit x64-Python 3.14.5 und dem vorhandenen
Buildskript die Setup-EXE. Seit 0.1.67 startet eine gemeinsame Produktversionsanhebung
in `src/launchpad_desktop/__init__.py` auf `main` die Windows-, Linux- und Android-Builds
für denselben Quellstand. Android behält zusätzlich seine bestehende pfadbezogene CI.
Zwischencommits ohne Versionsanhebung und reine Dokumentationsänderungen lösen keine
Desktop-Installer-Builds aus; manuelle Builds bleiben möglich. Der Installer wird als einzelnes
privates Artefakt ohne ZIP hochgeladen, das Manifest separat (14 Tage).
Kein öffentlicher Release und kein eingebetteter GitHub-Token.

Für einen Test auf einem Windows-x64-Rechner ohne Entwicklungsumgebung:
im eigenen GitHub-Konto anmelden, den konkreten Workflow-Run öffnen,
unter Artifacts die Setup-EXE herunterladen und starten. Setup ist
zunächst unsigniert. Regressionstests und installierter Start werden
separat ausgewiesen; ein erzeugtes Testartefakt ist keine Freigabe und
kein Beleg für erfolgreiche Tests. Keine produktiven API-Mutationen.
Erster Windows-Build und Installation/Fensterstart auf dem Laptop am
2026-12-06 bestätigt (Run 47620092102). Das unsignierte Setup wurde
zunächst von Smart App Control blockiert; nach Installation läuft die
Anwendung auch mit wieder aktiviertem Smart App Control. Weitere
Windows-/Upgrade-/Live-Funktionsabnahmen und vertrauenswürdige
Signierung bleiben offen.

## Eigenständiges App-Icon und internationale Roadmap (0.1.30)

Das eigene blau-türkise Paket-/Aufwärtspfeil-Symbol stammt aus
src/launchpad_desktop/assets/app.svg. Keine übernommene Launchpad-
Logografik. Qt verwendet dieses SVG für Fenster und Tray, der
Windows-Build erzeugt daraus die ICO-Ressource für EXE und Setup.
Vier isolierte Tests PASS; neuer Windows-Build und sichtbare Icons
noch zu prüfen. Produktname/Markenhinweise vor öffentlicher Freigabe
gesondert bewerten.

Die Roadmap umfasst jetzt Deutsch/Englisch, native Linux-Version,
praktische Schreiboperations-Abnahme, Updates, echte Screenshots,
Video-Demo und Community-Vorstellung.

## Automatischer Anmeldestatus (0.1.31)

Kontoaufträge werden unabhängig von Ansichtsaufträgen vorgemerkt.
Ein bestätigtes OAuth-Ergebnis desselben aktiven Kontos wird auch nach
Ansichtswechsel angezeigt. Explizites Abbrechen und Kontowechsel
verwerfen alte Ergebnisse. Fünf neue Qt-Regressionsfälle; CI und erneuter
Live-OAuth noch offen. Update-Hinweise und expliziter Installer-Download
sind in LPD.8d konkretisiert, noch nicht implementiert.

## Private Update-Hinweise (0.1.32)

Oben im Menü Updates: automatische Prüfung (abschaltbar), manuelle
Suche, Download des erkannten Installers und Build-Details. Ein
vorhandener GitHub-Token des gewählten GitHub-Kontos muss Zugriff
auf hotzenplotz5/launchpad-desktop und Actions: Read haben.
Keine zusätzlichen Tokens im Installer. Nach dem Start bei freiem
Worker, höchstens einmal täglich pro Konto; kein automatischer
Download oder App-Neustart. Fehler beeinträchtigen Launchpad nicht.
Erst ab 0.1.32 gibt der Workflow nach erfolgreichen Tests und
Installationsstart ein zusätzliches Update-Bereitschaftsartefakt aus;
ältere Testinstaller bleiben manuell verfügbar. Nur passende,
neuere, nicht abgelaufene Installer desselben abgeschlossenen Runs
werden angeboten. Download öffnet GitHub im Browser; dort anmelden
und Setup selbst ausführen. In-App-Download/Signaturprüfung und
automatischer Installer-/Neustartpfad bleiben LPD.8d.2.
Verfügbarkeit auf 100 jüngste Artefakte begrenzt, maximal drei
Run-Verifikationen. Live-Test mit privatem Token noch offen.

## Integrierte Aktualisierung (0.1.33)

Updates → Update herunterladen und prüfen, danach Geprüftes Update
installieren. Die App prüft den konkreten GitHub-Run, das Ready-Manifest
und die SHA-256-Prüfsumme der EXE. Download in temporären Ordner,
unvollständige Downloads werden entfernt. Windows-Internetmarkierung
bleibt erhalten. Unsignierter Testinstaller: keine vertrauenswürdige
Herausgebersignatur; Windows kann weiterhin blockieren. Normaler
Installer-Start und App-Ende erst auf ausdrückliche Bestätigung.
Nach Setup erneut über das Startmenü starten. GitHub-Browser-Download
bleibt verfügbar. CI und realer privater Download/Upgrade noch offen.

## Versionsanzeige und Release Notes (0.1.34)

Die installierte Version steht dauerhaft im Hauptfenster und im
Updates-Menü. „Was ist neu?“ lädt die versionsbezogenen Änderungen
aus dem SHA-256-geprüften Ready-Manifest des gewählten Builds, ohne
die EXE herunterzuladen. Das Manifest enthält den exakten Abschnitt
aus CHANGELOG.md; ältere Builds ohne Notes werden entsprechend
gekennzeichnet. Nach erfolgreicher interaktiver Installation bietet
Setup die vorausgewählte Startoption an; kein Autostart und kein Start
bei stiller Installation. CI und tatsächlicher Upgrade-/Neustartpfad
auf dem Laptop noch offen.

## Zentraler GitHub-Zugang (0.1.35)

Launchpad- und GitHub-Anmeldung werden unabhängig und dauerhaft oben
angezeigt. GitHub-Zugang prüfen/ändern/abmelden ohne Wechsel in die
Repository-Ansicht. Bestehende gespeicherte Tokens bleiben erhalten;
bei eindeutiger Altzuordnung wird der Zugang erneut über /user
verifiziert. Bei mehreren gespeicherten Konten das gewünschte Konto
auswählen, Token-Feld leer lassen, um vorhandenen Zugang zu prüfen.
Der Eigentümerfilter öffentlicher Repositories beeinflusst weder
private Repository-Liste noch Updateprüfung. Updates benötigen
zusätzlich Repository-Zugriff auf hotzenplotz5/launchpad-desktop
und Actions: Read; 401, 403/404 und fehlender lokaler Token sind
unterschiedliche Befunde. CI und Live-Abnahme offen.

0.1.36: Durch Navigation abgebrochene Zugangsprüfungen werden nach
Freiwerden des Workers erneut vorgemerkt. Manuelle Update-Suche
wartet auf laufende Zugangsprüfung. Nach zentraler Zugangsprüfung
oder Kontowechsel einmal neu suchen, anschließend höchstens täglich
in der laufenden Sitzung; manueller Check bleibt möglich.

## Fenster-Wiederherstellung (0.1.37)

Bei Problemen mit Fensterposition oder Tray: Menü Desktop →
Fensterposition zurücksetzen. Alternativ die installierte EXE mit
--reset-window starten, wenn keine Instanz mehr läuft. Nur Geometrie,
Splitter und Schließen-in-Tray werden zurückgesetzt; Konten, Tokens,
Cache und sonstige Einstellungen bleiben erhalten. Initiale Geometrie
erst nach Auswahl der Ansicht wiederherstellen, außerhalb des Bildschirms
liegende Fenster einpassen. Breite Aktionsleisten scrollen innerhalb
des Inhalts, statt das native Fenster zu vergrößern. Drei neue Qt-Tests;
CI und realer Windows-Fokuswechsel noch offen.

## Kompakter Arbeitsbereich (0.1.38)

Konten & Einstellungen klappt Kontoeingaben, An-/Abmeldung, Design,
Desktop-Optionen, Projektassistent und Monitoring-Intervalle ein.
Die beiden Zugangszustände sowie Version und Updates bleiben sichtbar.
PPA verwalten bündelt PPA-Einstellungen, Architekturen, Abhängigkeiten
und Erstellung. Je Ansicht bleiben höchstens zwei ausgewählte
Hauptaktionen in der Aktionsleiste; Weitere Aktionen enthält die
übrigen kontextabhängigen Befehle und Spalten-Reset. Die ursprünglichen
Callbacks und Bestätigungsdialoge bleiben erhalten. Git-Import-Aktionen
erscheinen nicht mehr auf GitHub-Seiten. Windows-Sichtprüfung offen.

## Aufgeräumte Hauptansicht (0.1.39)

Einstellungen öffnen ein eigenes Fenster mit Konten und Darstellung/
Automatik; das Hauptfenster enthält keine aufgeklappte Kontenleiste
mehr. Oben bleiben Version, Updates, Projektassistent und zwei
Anmeldeanzeigen mit tatsächlich gezeichnetem grünem Haken bei
bestätigter Anmeldung, neutralem bzw. Warnsymbol sonst.
Status- und Fehlermeldungen bleiben in der Fensterstatusleiste
sichtbar. Dashboard-PPA-Bereich kompakter, bei fehlenden Daten
kein leerer Paket-Tabellenkopf und keine stehengebliebene Ladeanzeige.
Paginierung nur bei vorhandenen weiteren Seiten. Zwei neue Qt-Tests,
bestehende UI-/Anmeldetests angepasst; CI und Windows-Sichtprüfung offen.

## Header und Update-Zugang (0.1.40)

Header und Kontenstatus haben feste vertikale SizePolicy; ausschließlich
der Arbeitsbereich erhält den vertikalen Stretch. Keine mehrzeiligen
Anmeldelabels im normalen Header. Separates Statussymbol am Update-Menü:
bestätigte Artefaktabfrage grün, Fehler Warnsymbol. Bei HTTP 403/404
bestehenden Fine-grained Token auf Zugriff zum privaten Produktrepository
und Actions: Read prüfen (vorhandene Rechte erhalten). Links zu
Token-Einstellungen und Builds im Browser auch ohne API-Zugriff.
Zwei neue Qt-Tests für Geometrie und unabhängige Statusanzeige.
CI/visuelle Abnahme offen; lokale Token-Berechtigungen unbekannt.

## Öffentliche Launchpad-Abfragen (0.1.41)

Anonyme HTTP-Abfragen nutzen nun einen eigenen launchpadlib-Cache
unter dem AppLocalDataLocation-Verzeichnis (anonymous-http). Der
bisherige Standardcache wird nicht gelöscht. OAuth-Cache, SQLite-
Snapshot und Credential Locker bleiben getrennt. Bei PermissionError
werden errno/winerror und gegebenenfalls die bekannte Bibliotheks-
Funktion angezeigt, ohne Pfade oder HTTP-/Token-Inhalte. Ein
PermissionError in der öffentlichen Abfrage wurde auf Windows
gemeldet; die konkrete Ursache ist noch nicht nachgewiesen.
Erneuter Live-Refresh und CI stehen aus.

## PPA- und Paketansicht (0.1.42)

Die PPA-Liste nutzt höchstens die Höhe von fünf sichtbaren Zeilen
und scrollt bei größeren Konten. Ein Klick lädt die zur aktuellen
Ansicht passende PPA-Abfrage; programmgesteuerte Cache-/Live-Auswahl
löst keine zusätzliche Abfrage aus. Pakete aktualisieren bleibt als
explizite Wiederholungsmöglichkeit. Paketansicht unterscheidet
Auswahlhinweis, Laden, Fehler und bestätigte leere Ergebnisse; bei
vorhandenen Paketdaten bleiben diese nach einem Fehler sichtbar.
Leere Beschreibungen beanspruchen keinen Platz. Zwei zusätzliche
Qt-Regressionen, bestehender Sichtbarkeitstest angepasst.
Windows-Sichtprüfung und Live-Abfrage noch offen.

[Änderungen](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Architektur](ARCHITECTURE.md) ·
[API-Evaluation](API_EVALUATION.md) · [Entwicklungsregeln](AGENTS.md)

## Sprache (Vorschau)

Unter Einstellungen → Darstellung & Automatik kann System, Deutsch oder
Englisch gewählt werden. Die Auswahl gilt nach einem normalen Neustart.
Der Windows-Installer enthält den kompilierten Qt-Katalog. Im Quellcheckout
`python scripts/compile_translations.py` ausführen. Die englische Vorschau
übersetzt die Hauptoberfläche; Detaildialoge und Fehler bleiben teilweise
Deutsch. Ohne kompilierten Katalog bleibt der deutsche Quelltext sichtbar.

## Linux-Entwicklungsversion (Ubuntu Desktop, noch nicht live abgenommen)

In einem bestehenden Checkout auf main und einer grafischen Ubuntu-Sitzung:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/compile_translations.py
PYTHONPATH=src python -m launchpad_desktop
```

Python mit venv-Unterstützung, Qt-Systembibliotheken und für OAuth/GitHub
Secret Service über die Desktop-D-Bus-Sitzung (z.B. GNOME Keyring) müssen
vorhanden sein. Qt-Systembibliotheken siehe Qt Linux Requirements:
https://doc.qt.io/qtforpython-6/overviews/qtdoc-linux-requirements.html.
Mit `python credential_store_smoke.py` kann der native Store mit einem
bedeutungslosen Testwert geprüft werden. Keine Klartextalternative.
Windows-Updates werden auf Linux nicht angeboten; Linux-Paketierung und
reale Abnahme folgen. Keine Änderung der Windows-Installationsprofile.

## Ubuntu-Testpaket (24.04 LTS, amd64)

Der separate GitHub-Actions-Workflow `Linux test package` baut die private
`.deb` und ein Build-Manifest aus main. Keine öffentliche APT-Quelle.
Zum lokalen Build im bestehenden Checkout auf Ubuntu 24.04 amd64:

```bash
python -m pip install -r requirements-build.txt
python scripts/build_linux.py
```

Das Paket und Manifest liegen im ausgegebenen eigenen `.build/linux/`-
Verzeichnis. Das Paket enthält die native App, den Qt-Katalog und einen
Anwendungsmenü-Starter. Es installiert keine Dienste und startet die App
nicht als root. Die Paketinstallation benötigt reguläre Paketmanagerrechte;
Updates erfolgen auf Linux über neue Pakete, nicht den Windows-Updater.
Ubuntu 24.04 ist die erste Testplattform; andere Releases, Desktop-Sitzungen,
Live-OAuth und öffentliche Distribution sind noch nicht abgenommen.

## Ein-Klick-Update (ab 0.1.51)

Im Updates-Menü die gewünschte Version mit „Jetzt aktualisieren“ auswählen.
Download, Prüfung, reguläres Beenden, Setup-Fortschritt und Programmneustart
folgen ohne weitere App-Bestätigungen. Laufende Aufträge werden abgewartet.
Windows kann bei unsignierten Testinstallern weiterhin Sicherheitsmeldungen
zeigen; diese werden nicht umgangen. Der erste Umstieg aus einer älteren
Version nutzt noch deren bisherigen Installationsablauf.

## Datenschutz und Veröffentlichungsstatus

Launchpad- und GitHub-Anmeldedaten gehören ausschließlich in den lokalen
Credential Store bzw. den vorgesehenen GitHub-Actions-Secretspeicher.
Keystore-Dateien, private Konfigurationen, Datenbanken und Logs gehören
nicht in Git. Die Android-Testsignierung verwendet einen außerhalb des
Checkouts erzeugten Schlüssel. Testinstaller sind keine stabilen Releases.
Der bestehende Windows-Updatepfad nutzt weiterhin den bestätigten lokalen
GitHub-Zugang und prüft Run, Artefaktidentität und SHA-256-Prüfsummen.
Ein öffentlicher Update-Kanal ohne PAT ist noch nicht implementiert.
