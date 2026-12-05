# Launchpad Desktop

Native Windows-Anwendung für die Verwaltung von Launchpad-PPAs und Paketbuilds.
Aktueller Entwicklungsstand: 0.1.4 – Seitennavigation, Paketkopie, Rezepttext und manuelle Builds.
Keine Browserhülle, keine VDR-Suite-Abhängigkeit.

## Entwicklungsversion starten (Windows PowerShell)

Im vorhandenen Repository-Checkout auf main ausführen. Die bereits
angelegte venv unter LOCALAPPDATA wird wiederverwendet:

```powershell
$python = "$env:LOCALAPPDATA\LaunchpadDesktop\venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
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
Aufträge werden nur während der App-Sitzung pro Konto gehalten.
Ein angenommener Auftrag ist noch kein veröffentlichtes Paket.
In Rezepte kann der Rezepttext separat vom Daily-Ziel gespeichert oder
über Build anfordern ein Build für ein gewähltes PPA und eine gewählte
Ubuntu-Serie ausgelöst werden. Keine automatische Mutation.
Der angemeldete Schreibzugriff, neue Qt-Navigation und Live-Operationen
sind auf Windows noch nicht abgenommen. 12 neue isolierte Tests PASS.

[Roadmap](ROADMAP.md) · [Architektur](ARCHITECTURE.md) ·
[API-Evaluation](API_EVALUATION.md) · [Entwicklungsregeln](AGENTS.md)
