# Launchpad Desktop

Native Windows-Anwendung für die Verwaltung von Launchpad-PPAs und Paketbuilds.
Aktueller Entwicklungsstand: 0.1.2 – öffentliche PPA-, Quellpaket-, Rezept- und Build-Ansichten.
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
````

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
auch ein Offline-Start aus dem lokalen Cache möglich. Noch kein Installer,
keine produktiven Schreiboperationen oder OAuth-Integration in der GUI.
Die separate OAuth-Probe war erfolgreich; sichere Tokenablage steht aus.
Der optionale Windows-Credential-Store-Test verwendet keine echten Tokens:
`python credential_store_smoke.py` (keyring muss installiert sein).

[Roadmap](ROADMAP.md) · [Architektur](ARCHITECTURE.md) ·
[API-Evaluation](API_EVALUATION.md) · [Entwicklungsregeln](AGENTS.md)
