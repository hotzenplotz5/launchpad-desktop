# Launchpad Desktop

Native Windows-Anwendung für die Verwaltung von Launchpad-PPAs und Paketbuilds.
Aktueller Entwicklungsstand: 0.1.0 – erste öffentliche PPA-Ansicht.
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
werden direkt über launchpadlib geladen. Nach erfolgreicher Abfrage ist
auch ein Offline-Start aus dem lokalen Cache möglich. Noch kein Installer,
keine produktiven Schreiboperationen oder OAuth-Integration in der GUI.
Die separate OAuth-Probe war erfolgreich; sichere Tokenablage steht aus.

[Roadmap](ROADMAP.md) · [Architektur](ARCHITECTURE.md) ·
[API-Evaluation](API_EVALUATION.md) · [Entwicklungsregeln](AGENTS.md)
