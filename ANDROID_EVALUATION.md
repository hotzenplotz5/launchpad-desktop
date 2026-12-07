# Launchpad Mobile – LPD.AND.0

Stand: 2026-12-06. Ausgangspunkt main 1db2e57211e8e9d54ba72cdc9d56ba44f07f3baf (Desktop 0.1.66).
Status: AND.0/AND.2 technischer lesender Nachweis PASS; Hardware, Authentifizierung und Produktabnahme offen.

## Befund und Entscheidung

- Qt 6.11.3 bleibt erste Kandidatenversion, da Desktop sie bereits verwendet.
  Offizielle PySide6- und Shiboken6-Wheels für Android aarch64 und x86_64
  tragen CPython-3.11-Tags. Desktop-Python 3.14.5 bleibt unverändert.
  Android-Host-Build unter Linux; Zielinterpreter gemäß Qt-Wheel/Toolchain.
- Qt Quick/QML, eigener Composition-Root, keine WebView. Erst eine
  diagnostische native App, dann produktive mobile Oberfläche.
- Die vorhandenen Module project_profiles, dashboard_metrics, build_notices,
  table_state, repository_preferences und DTOs sind Kandidaten für direkte
  Wiederverwendung. launchpad, git_discovery, github_actions, application,
  operations, recipe_admin, ppa_admin, project_assistant und weitere
  fachliche Module bleiben die einzigen API-/Workflow-Owner.
- __main__, ui_*, native Dialoge, Tray, Fenstergeometrie, PyInstaller,
  Windows-Update und QtWidgets sind Desktop-spezifisch. Cache (sqlite3),
  QSettings und QStandardPaths sind auf Android praktisch zu prüfen.
  Keine vorsorgliche Verschiebung aller Module.
- launchpadlib 2.3.0 ohne keyring-Extra zuerst auf Android testen:
  lazr.restfulclient, wadllib, httplib2, oauthlib, Zertifikatsspeicher
  und alle transitiven Abhängigkeiten inventarisieren. Pure-Python-Wheel
  allein belegt keine Android-Funktion. Native Erweiterungen benötigen
  passende Target-Wheels oder Rezepte. Bestehende devel-Semantik erhalten.
  Bei nachgewiesenem Problem erst konkrete Abhängigkeit lösen; direkter
  offizieller REST-Transport mit OAuth 1.0a wäre eine Alternative, nicht
  vorsorglich eine zweite produktive API-Implementierung.
- GitHub verwendet bereits urllib/JSON, feste Origin und nicht
  weitergereichte Authorization-Header. Öffentliche Reads ohne Token
  testen. Für Anmeldung vorhandenen PAT-Vertrag erhalten, zusätzlich
  GitHub-App OAuth (PKCE bzw. Device Flow) evaluieren; kein Client-Secret
  in der APK, keine Registrierung oder Scope-Änderung in diesem Slice.
- auth.py verwendet Windows Credential Locker oder Linux Secret Service
  und webbrowser.open. Android braucht eigenen Store mit get_password,
  set_password, delete_password sowie Systembrowser-Integration.
  Android Keystore hält einen nicht exportierbaren AES-Schlüssel,
  verschlüsselte Tokens in app-privatem Speicher; Konten-/Service-Trennung,
  Logout und Wiederanmeldung testen. Kein Klartext-Fallback. Launchpad
  Request-Token, Browserfreigabe, Polling/Exchange und lp.me-Prüfung
  beibehalten, soweit auf Android funktionsfähig.
- Hintergrundmeldungen später über WorkManager bzw. native Android-
  Integration; periodische Arbeit ist nicht sekundengenau, kein Server,
  keine permanent laufende Desktop-Instanz.

## Praktische Probe

android/probe/main.py ist ausschließlich ein Evaluationsprogramm, keine
Produktfreigabe. Es startet eine QML-Oberfläche, prüft dieselbe
Projektprofil- und Ressourcenlogik, SQLite und TLS-Basis; gezielter
öffentlicher GitHub-Read im Worker. Keine API-Schreiboperation.
Der Android-Workflow kopiert nur die benötigten vorhandenen Core-Dateien
in ein isoliertes Staging-Verzeichnis (keine zweite Quellcodebasis).
Host-Smoke mit CPython 3.11 und Desktop-PySide6 ist von Android-Runtime
getrennt; der ARM64-Build verwendet die offiziellen Target-Wheels.
launchpadlib wird zunächst im Host-Kompatibilitätstest ohne keyring
geprüft; Target-Bündelung und Android-Live-Launchpad bleiben offen.
Keine Änderung an Desktop-Packaging oder bestehenden CI-Gates.

Lokale Umgebung: Python 3.13.5, SSL und SQLite vorhanden; PySide6,
launchpadlib, lazr, adb und SDK fehlen, GitHub-DNS nicht verfügbar.
Vollständiger Checkout/Build lokal nicht möglich. CI soll diese Lücke
für Host-Smoke und APK-Build schließen, nicht als vorweggenommener PASS.

| Nachweis | Stand |
| --- | --- |
| Qt-Wheels ARM64/x86_64 | ARM64/x86_64-Download und APK-Build PASS |
| Gemeinsamer Core | Quellbefund, Probe implementiert |
| Host-QML-Start / Regression | PASS (6 Tests, erster Run) |
| Android APK | PASS (beide ABIs, Run 47648619862) |
| Android Emulator | PASS (Run 47658354577, API 35 x86_64) |
| Android Hardware | NOT_VERIFIED |
| Android SQLite / TLS-Kontext | PASS (Run 47650023055) |
| Android Launchpad HTTPS | PASS, 2 PPAs (Run 47654497386) |
| Android GitHub HTTPS | PASS, 8 Repositories (Run 47658354577) |
| Android OAuth / Keystore | NOT_VERIFIED |

## Quellen

- https://doc.qt.io/qtforpython-6.11/deployment/deployment-pyside6-android-deploy.html
- https://doc.qt.io/qtforpython-6.11/overviews/qtdoc-supported-platforms.html
- https://download.qt.io/official_releases/QtForPython/pyside6/
- https://download.qt.io/official_releases/QtForPython/shiboken6/
- https://documentation.ubuntu.com/launchpadlib/introduction.html
- https://pypi.org/project/launchpadlib/
- https://pypi.org/project/lazr.restfulclient/
- https://docs.github.com/en/apps/creating-github-apps/about-creating-github-apps/best-practices-for-creating-a-github-app
- https://developer.android.com/privacy-and-security/keystore
- https://developer.android.com/develop/background-work/background-tasks/persistent

Nächste Abnahme: echte APK, tatsächlicher Android-Start und getrennte
lesende API-Proben. Erst dann LPD.AND.0 abschließend bewerten.

## CI-Evidenz: erster Lauf

Run [47646519872](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47646519872), Head 6ac2292bdd10686ef3927eb8b9f1b8dc83f3b86b:

- Host CPython 3.11.18: sechs Projektprofil-Regressionstests PASS; QML-Start,
  SQLite- und TLS-Kontextprobe PASS. Keine Android-Laufzeitaussage.
- launchpadlib 2.3.0, lazr.restfulclient 4.1.0, wadllib 2.1.0,
  httplib2 0.32.1 und oauthlib 4.0.1 auf Host installierbar; pip check PASS.
- Launchpad-Read: HTTP 404 für den gewählten Kontonamen ubuntu; FAIL.
  GitHub-Read dadurch nicht ausgeführt. Folgeversuch mit bekanntem Konto,
  getrennten Schritten und Ergebnisprotokoll.
- Offizielle ARM64-Wheels erfolgreich heruntergeladen. SDK-Einrichtung
  scheiterte an fehlendem sdkmanager (127); APK-Build nicht erreicht.
  Folgeversuch mit expliziter Android-SDK-Einrichtung und JDK 21 gemäß
  Qt-6.11-Plattformvorgaben; x86_64 unabhängig für Emulator-Ziel.
- QML-Datei separat, damit die Deployment-Toolchain QML-Imports erkennen
  kann. Keine Änderung der Desktop-Laufzeit oder Release-Version.

Quellen zur Build-Umgebung: https://github.com/android-actions/setup-android
und https://doc.qt.io/qt-6.11/android.html.

## CI-Evidenz: zweiter Lauf

Run [47646998836](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47646998836), Head 15ac6d8202c6c0f678871ed787f57c83669930f6:

- Host: 6/6 Regressionen, QML-Start, SQLite, TLS-Kontext, pip check PASS.
- Echte öffentliche API-Abfragen über vorhandene Adapter: 2 Launchpad-PPAs
  (hotzenplotz5), 8 GitHub-Repositories (octocat), beide PASS auf Linux.
- Beide Android-Architekturen: SDK/JDK-Einrichtung und Wheel-Download PASS.
- APK-Deployment FAIL vor Kompilierung: PySide6 meldet jinja2, pkginfo,
  tqdm und packaging==24.1 als fehlend. Die mitgelieferte
  scripts/requirements-android.txt wird jetzt im isolierten Build-venv
  installiert. Desktop-Anforderungen bleiben unverändert.

## CI-Evidenz: dritter Lauf

Run [47647371988](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47647371988), Head 2bdbefcb9454b52ae01528250dceda2816a8b89d:

- Host-Job mit allen bisherigen Prüfungen erfolgreich.
- Qt-Deployment-Abhängigkeiten installiert; beide Architekturen erreichen
  Buildozer 1.5.0 und python-for-android. SDK/NDK und Java erkannt.
- APK FAIL: Buildozer erwartet den alten SDK-Pfad tools/bin/sdkmanager;
  Google liefert das Werkzeug unter cmdline-tools/<version>/bin.
  Kompatibilitätslink ausschließlich auf dem isolierten Runner, anschließend
  Versionsprobe über den alten Pfad. Keine Änderung der SDK-Funktion oder
  Desktop-Abhängigkeiten. NDK r27c gemäß Qt 6.11 bleibt gesetzt; das aktuelle
  python-for-android develop empfiehlt r28c, dessen tatsächliche Eignung
  für die Qt-Wheels noch offen ist. Deployment-Dateien für Diagnose erhalten.
- Quellen: https://developer.android.com/tools/sdkmanager und
  https://doc.qt.io/qt-6.11/android.html sowie
  https://github.com/kivy/buildozer/issues/1503 .

## CI-Evidenz: vierter Lauf

Run [47647636849](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47647636849), Head f59755f93421290c4c9aad662b5e0098d1d1bf88:

- Host weiterhin PASS; SDK-Kompatibilitätslink funktioniert.
- Beide Architekturen erreichen die native Kompilierung. Abbruch in libffi
  mit undefiniertem LT_SYS_SYMBOL_USCORE; libltdl-dev wird ergänzt (siehe
  https://github.com/libffi/libffi/issues/210).
- Unabhängig davon wurde hostpython3 3.14 gebaut, obwohl die Android-Wheels
  CPython 3.11 verlangen. Qt 6.11.3 setzt p4a.branch=develop ohne Commit-Pin.
  Der Evaluation-Build pinnt jetzt p4a auf 3762c88c56e3443efb8eba2a02a2604b680240fd
  (Python-Rezept 3.11.13 direkt im Upstream geprüft). Dieser Pin ist nur
  für die technische Probe, keine Sicherheits-/Release-Freigabe.
  Siehe https://github.com/evadeflow/pyside-p4a-example und
  https://github.com/kivy/python-for-android/blob/3762c88c56e3443efb8eba2a02a2604b680240fd/pythonforandroid/recipes/python3/__init__.py .
- Isoliertes, versionsgeprüftes Deployment-Konfigurationsskript; kein Patch
  an Desktop-Python oder Qt-Produktcode. Android API 36, min API 28,
  INTERNET für die lesende Probe; Java-kompatibler temporärer Paketname.
  APK- und Laufzeitnachweis weiterhin offen.

## CI-Evidenz: fünfter Lauf

Run [47648619862](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47648619862), Head c0025d033d97587c741670b509023307cfbd1805:

- Alle drei Jobs PASS. Gradle BUILD SUCCESSFUL für arm64-v8a und x86_64;
  beide Logs zeigen libpython3.11.so in den Zielbibliotheken.
- Private Debug-APK-Artefakte erfolgreich hochgeladen, IDs 15987038793
  (ARM64) und 15987418220 (x86_64). Kein Release, kein Hardwaretest.
- Folgeworkflow lädt nur die finale APK hoch, prüft Signatur und ABI,
  installiert x86_64 im API-35-Emulator und verlangt echte QML-, Core-,
  SQLite-, TLS-Kontext- und GitHub-Lesemarker. Öffentlicher Read startet
  auf Android automatisch; kein Zugangstoken und keine Schreiboperation.
- Emulator und GitHub-TLS-Handshake sind bis zum tatsächlichen Ergebnis
  NOT_VERIFIED. Launchpadlib ist weiterhin nicht im Target gebündelt.

## Android-Launchpad-Transport: nächste praktische Probe

Host-Lauf 47650023055 bestätigt erneut die beiden öffentlichen Reads und
liefert die vollständige Paketliste ohne keyring-Extra. Die neun konkret
installierten Launchpad-Abhängigkeiten werden in requirements-android.txt
festgelegt und an die p4a-Zielkonfiguration übergeben. certifi 2026.11.20
(https://pypi.org/project/certifi/2026.11.20/) ergänzt die Mozilla-CA-Datei
für den eingebetteten Python/OpenSSL-Transport; Zertifikatsprüfung bleibt
aktiv. Nur Android setzt SSL_CERT_FILE und den app-privaten Launchpad-Cache.
Der vorhandene list_public_archives-Adapter bleibt unverändert. Zwei
unabhängige Worker und getrennte Laufzeitmarker für GitHub und Launchpad.
Keine Anmeldung, kein Keyring-Extra und keine API-Schreiboperation.
Die Target-Bündelung und Android-Live-Reads sind bis zur CI-Auswertung
NOT_VERIFIED; der frühere Emulator-Lauf war bei diesem Commit noch aktiv.

## CI-Evidenz: sechster und siebter Lauf

- [47650023055](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47650023055): Host und beide signierten APKs PASS; Installation im API-35-Emulator PASS. Tatsächliche Marker LPD_AND_QML_START_OK und LPD_AND_CORE_SQLITE_TLS_OK belegen nativen Start, gemeinsame Projektlogik und SQLite. GitHub-Read FAIL (URLError, Ursache nicht genauer protokolliert).
- [47650562188](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47650562188): Host und beide APKs mit launchpadlib und allen Zielabhängigkeiten PASS. Buildlog zeigt certifi/cacert.pem und launchpadlib im Python-Bundle. Installation PASS; keine erhaltenen Laufzeitmarker, Emulator FAIL. Ursache noch unbewiesen.
- Folgekandidaten: CA-Datei zusätzlich als explizites App-Asset aus derselben festgelegten certifi-Version; PEM-Assetfilter und INTERNET im APK-Manifest prüfen. Android-only SSL_CERT_FILE und httplib2.CA_CERTS, keine deaktivierte TLS-Verifikation. Startup-Phasen, Fehlerklassen/errno/verify_code und fortlaufendes Logcat statt überschreibender Snapshots, damit frühe Fehler nicht verlorengehen. Keine Secrets oder Antwortinhalte protokollieren. Live-Reads weiterhin erforderlich.

## CI-Evidenz: achter Lauf

Run [47654497386](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47654497386), Head 90d4171608e750e562b286d75b45cbf40a7b34ef:

- Host und beide signierten APKs einschließlich INTERNET-Manifestprüfung PASS.
- Emulator: Installation, Python-Start, CA-Datei (113 Roots), Cache,
  native QML-Oberfläche, gemeinsame Projektlogik und SQLite PASS.
- Launchpadlib: tatsächlicher öffentlicher HTTPS-Read liefert 2 PPAs, PASS.
- GitHub: URLError SSLCertVerificationError errno=5 verify_code=20, FAIL.
  Ursache der unvollständigen Vertrauenskette noch nicht bewiesen.
- Folgekorrektur: expliziter SSLContext aus gepacktem CA-Asset und den
  vorhandenen Android-System-CAs (Conscrypt-APEX bzw. Systempartition,
  keine User-CAs), installiert über standardmäßigen urllib HTTPSHandler.
  Hostname- und Zertifikatsprüfung bleiben zwingend aktiviert; keine
  Änderung der Adapter-/Redirect-/Tokenlogik. Android-Probe protokolliert
  Root-Anzahlen und Proxy-Vorhandensein ohne Adressen oder Zugangsdaten.
  Vier isolierte TLS-Regressionen plus Host-Live-Read mit explizitem Kontext.
  Quellen: https://docs.python.org/3.11/library/ssl.html und
  https://docs.python.org/3.11/library/urllib.request.html .
  Android-GitHub-Erfolg weiterhin nicht vorweggenommen.

## CI-Evidenz: neunter Lauf

Run [47656025594](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47656025594), Head 407732e152b286a88f79f65736b2b9644ce5ad2c:

- Host PASS: sechs Core- und vier TLS-Regressionen, expliziter CA-Kontext
  mit 113 Roots, GitHub 8 Repositories, Launchpad 2 PPAs.
- Beide APK-Builds PASS. Emulator FAIL im Schritt Enable KVM on hosted
  runner (exit 1 nach udevadm trigger und sofortigem Zugriffstest),
  noch vor der APK-Installation. Android-TLS-Korrektur daher NOT_VERIFIED.
- Runner-Setup wartet auf udev, versucht bei fehlendem Device die passenden
  Kernelmodule und korrigiert nur die Rechte des vorhandenen KVM-Devices.
  Bei fehlendem KVM übernimmt der Emulator-Runner im auto-Modus die
  Software-Emulation (-accel off, Implementierung in src/main.ts und
  src/emulator-manager.ts geprüft). Größeres Boot-Zeitbudget; die echten
  App-/API-Marker bleiben unverändert erforderlich, kein continue-on-error
  für die Laufzeitabnahme. Keine Änderung des Anwendungscodes.

## CI-Evidenz: zehnter Lauf – technischer Nachweis PASS

Run [47658354577](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47658354577), Head f22f4072642709894d1fcc1eb94318b3b0578b21:

- Alle vier Jobs abgeschlossen, success; KVM verfügbar, Emulator API 35 gebootet.
- APK-Installation success. Logmarker: LPD_AND_QML_START_OK,
  LPD_AND_CORE_SQLITE_TLS_OK, LPD_AND_GITHUB_READ_OK count=8,
  LPD_AND_LAUNCHPAD_READ_OK count=2. App-Prozess weiterhin vorhanden.
  am start -W meldete zunächst timeout; die späteren realen Marker und
  Prozessprüfung belegen erfolgreichen Start.
- ARM64-Artefakt 15992070905, x86_64-Artefakt 15991995793, private Debug-APKs.
- Technische Evaluation und lesender APK/Emulator-Slice abgeschlossen;
  keine Aussage zu ARM64-Hardware, OAuth/Keystore oder produktiver UI.
- Gemeinsamer Core wird in den nächsten Phasen ohne Kopie weiter genutzt.

## AndroidKeyStore-Kandidat (Produkt-APK)

Der vorhandene p4a-Pin 3762c88c verwendet PyJNIus 1.7.0; Qt baut
libmain_<abi>.so aus start.c ohne WebView_AndroidGetJNIEnv. Der isolierte
Produkt-Runner übernimmt den Linkerfix aus
https://github.com/kivy/python-for-android/pull/3308 (gemerged 2026-05-02)
und bindet die bereits im Pin vorhandene webview/pyjniusjni.c in Qt ein
(analog https://github.com/kivy/python-for-android/pull/3403, noch offen).
Kein Wechsel des Python-3.11-Pins und keine Änderung des Probe-Builds.
Die bestehende Produkt-Emulatorprüfung erwartet den Keystore-Ready-Marker
nach tatsächlichem KeyStore.getInstance/load, nicht bloßen Import.
Vollständiger AES/GCM-Roundtrip, Prozessneustart mit echtem Token und
Live-OAuth bleiben bis zum konkreten Nachweis offen.

### PyJNIus native wheel correction

Run [47663139650](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47663139650), x86_64 job 146125006962: the PyJNIus PEP 517 build created an isolated environment around the relocated p4a host interpreter. Its backend failed importing `math`, before compiling JNI. The mobile-only PyJNIus recipe now uses `--no-isolation` with the recipe's host prerequisites (`Cython~=3.1.2`, `wheel`), preserving the p4a host extension path. This is a targeted candidate fix, not evidence of successful APK compilation. Probe/desktop configuration unchanged.

Run [47662573734](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47662573734): both APKs and host tests passed; emulator job 146126280269 installed APK but `am start -W` returned timeout and neither expected marker nor app crash evidence appeared. Do not attribute this to QML or CI infrastructure without evidence. Current smoke collects bounded app/activity/process and crash-buffer diagnostics on failure; acceptance assertions remain unchanged.

## Product Keystore provider evidence

Run [47664092730](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47664092730), head 6c3ddd68312eef9bcebddef9db180b5ec75f077c: host, ARM64 and x86_64 APK builds and Android emulator all completed successfully. The native provider open/load and product start checks passed. This does not yet verify the AES/GCM credential roundtrip, actual account authorization or login restoration after restart.

Extended the existing product emulator smoke to exercise a synthetic local fixture in an isolated service namespace, through actual AES/GCM encryption, random IV, non-exportable Android key, account isolation, process restart, decryption and removal. The private fixture flag is created only by the debug emulator runner via run-as; normal startup only opens the provider. No real credentials or provider mutations. Results pending.

## First real-device feedback (2026-12-06)

Maintainer installed ARM64 product build from run 47666303651 (head 880680ee); screenshots show native startup, local workspace, navigation and actual public PPA records. Initial Launchpad OAuth reported ServerNotFoundError; maintainer subsequently reported successful sign-in. GitHub sign-in reported unsuccessful, exact error unknown. No device restart/credential restoration or live mutations verified. UI density and appearance rejected; redesign implemented as native QML presentation changes. These are maintainer observations, not synthetic CI acceptance.

Redesign host run 47678885531 (fbd38f2): host QML start and regression job passed; new Android runtime verification and visual acceptance on hardware remain pending.

## APK provenance diagnosis (2026-12-06)

Maintainer screenshot after attempted update still shows the pre-redesign layout. Run 47679506094 ARM64 job 146177019158 logs confirm checkout c416047795848f471366e5bc02af3c8c4749eba4, staging Main.qml and uploaded artifact 16000117971; the final APK bytes and installed device version were not independently inspected. APK names and manifest display version were previously identical, and no stable debug signing identity was configured. Neither a rejected update nor stale extraction is proven. At the pinned p4a revision, private_version includes a timestamp; identical versionName alone does not establish stale assets.

Mobile artifacts now carry the full Git SHA in their archive and APK filenames, and the app displays the short SHA from a bundled build-info.json. Startup compares actual unpacked QML bytes with the bundled digest, and the existing packaging step reports the final private.tar identity and signer certificate fingerprint. No credentials in diagnostics, no data deletion, no new release gate. Manifest version and package ID unchanged. Stable signing remains separate; no keys generated, published or silently replaced.

## Private test signing and installation (2026-12-06)

Run 47681307670, ARM64 job 146182749788: APK payload identity MATCH for 9925d91c7d55c2c05ca567281563b9eac1bc5192; certificate SHA-256 c895d8679c951f62611b9e265f32ae960a80569cdfe1b5f007a8d3c9f4570c96; package org.launchpadmobile.launchpadmobile, versionCode 10281. Both ABI builds and host passed. Emulator job 146185788195 reported exact unpacked QML identity match and native startup, but synthetic Keystore write phase failed. Maintainer reports APK installation rejected; installed signer and PackageInstaller failure code unknown. A signing mismatch is plausible but not proven.

The existing mobile workflow optionally re-signs each debug test APK after building, using a maintainer-owned PKCS12 key (alias launchpad-mobile) from two Actions secrets. This step alone receives the signing material. If neither secret exists the existing debug artifact remains available, explicitly not a reliable update; a partially configured or invalid key is not silently replaced. Private signed test filename ends in -signed-test.apk. Both modes use the same package and existing versionCode, no public release. The original ephemeral private key cannot be recovered from its public certificate. If the installed signer differs, a one-time clean install is necessary unless the original signing key is available. Uninstallation deletes local app data and AndroidKeyStore credentials. Never remove the installed app automatically.

Maintainer setup: generate the signing key locally outside Git, back it up securely, then use an authenticated GitHub CLI to set LPD_ANDROID_SIGNING_KEY_B64 (base64 PKCS12 file) and LPD_ANDROID_SIGNING_PASSWORD via stdin in repository hotzenplotz5/launchpad-desktop. Keep the alias launchpad-mobile and use the same password for store/key. Run the existing mobile-workspace.yml workflow on main. Do not send key or password through chat or commit them. Compare the final signer fingerprint on subsequent builds. Actual signed test APK and in-place update remain NOT_VERIFIED until the maintainer configures the secrets. This is separate from application AndroidKeyStore encryption and public release signing.

## First signed device startup and safe-area correction (2026-12-06)

Manual run 47691831107 produced a maintainer-signed ARM64 artifact 16006226015 with verified certificate SHA-256 ead5f45d362dce9c8cce78f1ab617aa0930b076b73b7eac78a4ebadd291ac767 and matching QML payload. After a clean installation, maintainer screenshot confirms startup of build a5d117180c38 and the redesigned overview. The custom header overlaps the page title and bottom controls overlap Android navigation. This is hardware evidence of startup, not successful in-place update or credential restoration.

Candidate correction: place top bar, ScrollView and bottom bar in a single ColumnLayout within the automatically inset ApplicationWindow.contentItem (Qt 6.9+), instead of using unpadded window header/footer. Explicit nonoverlapping layout geometry, short navigation labels, and future host regression assertions. Reference: https://doc.qt.io/qt-6.11/qml-qtquick-controls-applicationwindow.html#safe-areas. No hosted CI or APK build authorized; runtime acceptance NOT_VERIFIED. Existing signed artifact remains unchanged.

2026-12-07: signed run 47691831107 emulator failed in write phase after the transport and workspace markers; process died without a captured Python error or native crash cause. No assertion weakened. Add fixed probe/fixture-stage diagnostics and exception class chain, broaden crash-buffer filtering for JNI/native failure. Root cause still NOT_VERIFIED. Explicit mobile retry for stored GitHub identity and platform credential storage without replacing tokens.

Run [47760751674](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47760751674), head a50a004a7f75b3e368cc0e612e3a1f915b4ea5dd: host and both APKs PASS after the failed ARM64 download was retried. Emulator job 146505647660: build identity MATCH, transport and workspace start PASS, AndroidKeyStore open PASS, persistence FAIL at fixture-encrypt. ART logged JNI pending java.lang.ArrayStoreException (String[] nested in String[]) and SIGABRT. PyJNIus 1.7.0 jnius_export_class.pxi explicitly packages Java varargs into arrays; the calls setBlockModes([GCM]) and setEncryptionPaddings([NoPadding]) incorrectly pass nested lists. Correct both to scalar varargs and add host call-contract regression. Existing AES/GCM format, key identity and emulator assertions unchanged. Native persistence after the fix NOT_VERIFIED. Source: https://github.com/kivy/pyjnius/blob/1.7.0/jnius/jnius_export_class.pxi .

Run 47784426662 (6bc9a5d): host and both APKs PASS; native workspace/transport/Keystore open PASS. Fixture encrypt FAIL with CredentialStoreUnavailable/CredentialStoreUnavailable/TypeError; no prior ART ArrayStoreException/SIGABRT observed in diagnostic output. Exact overload/byte-array failure not proven. Replace the fragile JNI crypto object calls with a typed Java AndroidKeyStore bridge, scalar Base64 strings in memory only. Existing LPD1 + 12-byte IV + GCM ciphertext/tag, aliases and atomic ciphertext persistence unchanged. Host bridge contract test added; native persistence NOT_VERIFIED.


## Native Qt library order defect (2026-12-07)

Actual CI packaging logs for run 47800841154 (x86_64) pass
`--qt-libs=Core,OpenGL,Qml,Gui,QuickControls2,Quick,Network`;
run 47804002374 (x86_64, native SIGSEGV) passes
`QuickControls2,OpenGL,Network,Qml,Quick,Gui,Core`.
Run 47810456694 x86_64 uses
`Gui,Quick,OpenGL,QuickControls2,Qml,Core,Network`, while its ARM64
artifact uses `Qml,Quick,Gui,OpenGL,Network,QuickControls2,Core`.
The actual device backtrace is QtQuick JNI_OnLoad -> QJniEnvironment ->
getJniEnv, before Python, on Android 17 ARM64. Qt 6.11.3
qjnihelpers.cpp initializes g_javaVM to nullptr and sets it in initJNI
from QtCore JNI_OnLoad; qjnienvironment.cpp dereferences that pointer.
QtLoader.java loads the qt_libs resource sequentially. PySide 6.11.3
android_config.py uses list(set(modls)); buildozer.py joins it unchanged,
and the pinned p4a build.py and libs.tmpl.xml preserve that order.
ELF dependency loading is not Java JNI_OnLoad initialization.

The isolated deployment configuration now puts Core first and orders the
remaining discovered modules deterministically (the current seven-module
inventory is dependency-ordered). No Qt binary modification or new
credential provider; existing native bridge and signature unchanged.
Permutation regression covers all 5040 orderings of the actual inventory.
New native acceptance pending; this defect is established, exclusive
causation of every crash and Android 17 hardware stability NOT_VERIFIED.

Sources:
- https://github.com/pyside/pyside-setup/blob/v6.11.3/sources/pyside-tools/deploy_lib/android/android_config.py
- https://github.com/pyside/pyside-setup/blob/v6.11.3/sources/pyside-tools/deploy_lib/android/buildozer.py
- https://github.com/qt/qtbase/blob/v6.11.3/src/corelib/kernel/qjnihelpers.cpp
- https://github.com/qt/qtbase/blob/v6.11.3/src/corelib/kernel/qjnienvironment.cpp
- https://github.com/qt/qtbase/blob/v6.11.3/src/android/jar/src/org/qtproject/qt/android/QtLoader.java

Run 47810456694 emulator job 146604082313 contains two successful
streamed APK installations and four fixture phases: write before update,
restore/remove after update, then target write and restore/remove. Thus
the baseline scenario was executed, not skipped. The script required target
SHA/QML and native versionCode markers. This verifies x86_64 API 35
in-place installation and synthetic credential preservation, not the
real Android installer UI or actual provider credentials.

The payload reconciliation now also checks the actual extracted QML hash
and both p4a extraction markers, and refuses to execute an incomplete
program extraction. Only the existing program marker is invalidated;
settings, profiles and encrypted credentials are outside files/app.
Existing emulator smoke deliberately damages only extracted QML after
a target fixture write, then verifies repair and fixture restoration.
The verified Android HTTPS context (bundled plus system roots) is passed
to the existing artifact download helper; previously its separate opener
ignored the configured global context. Redirect and authorization rules,
digest, package and signer validation unchanged. Host transport regression
added; authenticated live download and install remain NOT_VERIFIED.


## Run #37 – Android stabilization evidence (2026-12-07)

[47855734855](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47855734855), head 5ae49dc686ecc228d9d38cce60bacfb0946b3c88, completed success. Host job 146756065361: six shared profile tests, 86 mobile tests (including the 5,040 permutations and TLS transport regressions), host QML start PASS. The separate host entry-point smoke emitted null-context QML TypeErrors after its successful marker; the follow-up teardown correction and regression are NOT_VERIFIED.

ARM64 job 146756064075 and x86_64 job 146756064800: actual --qt-libs arguments Core,Gui,Network,OpenGL,Qml,Quick,QuickControls2; Gradle success, packaged payload identity MATCH, package org.launchpadmobile.launchpadmobile, versionCode 100037, same maintainer signer SHA-256 ead5f45d362dce9c8cce78f1ab617aa0930b076b73b7eac78a4ebadd291ac767. Signed ARM64 APK SHA-256 c24fd76a5300dc8a91f5bb79aae0bff94334e28937e82bede64c85697aec99b9; artifact 16076806070. Signed x86_64 APK SHA-256 b71006da184372a524f3f390d25fa8f331842d611ed0b9cc84a7e8256c40b398; artifact 16076801219. These hashes are from build logs, not independent downloads.

Emulator job 146762528291 on x86_64 API 35: baseline 0576f01060d596946761a9b411ef0bc9492a30eb / 100036 started and wrote its synthetic fixture. Target 100037 installed using adb install -r, reported matching native package and QML identity, and restored/removed the baseline fixture. Target wrote a new fixture; after the test script deliberately corrupted files/app/Main.qml, another process started with matching QML identity and restored/removed the fixture. The explicit in-place and repair PASS summaries were emitted. No SIGSEGV/SIGABRT observed in retrieved job log. This is native emulator evidence, not proof of Android 17 ARM64 stability, actual login, actual QSettings/profile survival or the in-app authenticated download and OS installer UI.

Device test: download the signed ARM64 artifact from the private run, extract the signed-test APK, install as an update without clearing data/uninstalling, confirm build label 5ae49dc686ec and versionCode 100037. Test GitHub and Launchpad login separately, restart, confirm both identities and existing workspace/settings, then test in-app update when a newer eligible signed build is available. If install is refused or startup fails, record the actual PackageInstaller error or crash category without exposing tokens; do not clear application data. No production release authorized.


2026-12-07 maintainer device screenshot: signed #37 starts on Xiaomi Android 17 and shows exact build 5ae49dc686ec / 100037. Launchpad reports gaierror; GitHub login, restart restoration, actual workspace/settings preservation and in-app update remain unverified. A DNS resolution error is not proof of a Keystore failure, and the failing network host/stage or cause is not established by this screenshot. Maintainer reports the account-entry and authorization separation is confusing. The combined Launchpad account panel places explicit sign-in directly beside account entry, with a separate local-only workspace action, current identity and inline error. Explicit login changes the workspace without triggering a competing automatic restore; local-only selection retains existing noninteractive restoration behavior. Shared OAuth reports fixed diagnostic stages to the mobile caller, and DNS errors receive localized feedback, without logging URLs, account names, credentials or changing resolver/TLS policies. Focused controller and QML regressions added; new build and live DNS diagnosis pending.


2026-12-07: device acceptance evidence for #38 (e5d5f4b742a85b86e6d1a285133d81628adf8a63, versionCode 100038). Mobile run [47876002888](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47876002888) all four jobs PASS, 6 shared and 90 mobile tests PASS, API-35 x86_64 in-place upgrade 100037 -> 100038, synthetic Keystore persistence and payload repair PASS. Direct APK workflow [47883770947](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47883770947) PASS, artifact 16088886313, verified original signed ARM64 SHA-256 33e87896822bf022075b6e83c9e759ba15a58a95f4f920b41aab03f05ec41e0b. Maintainer reports direct APK installation succeeded on second attempt; cause of first rejection unknown. Screenshot shows #38 native UI on Xiaomi, new combined Launchpad account panel, verified signed-in Launchpad identity and Keystore ready text. Real Android startup, direct manual installation and current Launchpad identity PASS by maintainer evidence; exact OAuth browser exchange versus restored credential, real credential survival across restart, GitHub login, full profile/settings preservation and authenticated in-app update remain NOT_VERIFIED. Earlier DNS error not present in this screenshot; root cause remains unknown. No production mutation or public release.


2026-12-07: subsequent maintainer screenshot on the same signed #38 (e5d5f4b742a8 / 100038) shows simultaneous verified Launchpad and GitHub identities for the maintainer account and the Android Keystore ready text. Real-device GitHub connection and concurrent provider identity display PASS by maintainer screenshot evidence. Process restart, restoration of both real credentials, actual access to private repository/Actions artifacts, profile/settings preservation and in-app update remain NOT_VERIFIED. No token captured or production mutation performed.


2026-12-07: maintainer reports closing and reopening signed Android build #38 and supplies screenshot showing both Launchpad and GitHub identities still signed in and Android Keystore ready. Reopen persistence PASS by maintainer observation; a separately instrumented process death or device reboot was not established. Next acceptance: actual authenticated in-app download/installation of a newer signed main build and preservation of both identities and workspace/settings. Existing manual mobile-workspace workflow (full scope) is sufficient to produce the newer candidate; no artificial source commit, new CI gate or public release needed.


2026-12-07: maintainer confirms actual in-app update from signed Android #38 (100038) to #39 (277c9f01a812 / 100039) on Xiaomi Android 17. Post-update screenshot shows running target identity, signed-in GitHub account, Android Keystore ready text, Launchpad sign-out control and enabled automatic update preference. Actual authenticated in-app download/installation and retained GitHub identity PASS by maintainer report and screenshot. Launchpad identity after upgrade is not directly visible in the cropped screenshot; full project/profile/settings preservation remains NOT_VERIFIED. Maintainer also reports Windows received an update; exact installed Windows version and installation path not independently confirmed. Coordinated 0.1.67 commit 16dab9d77d7b38c1e5f713940001cbc7a694a007: Windows #53 (47894109669) and Linux #34 (47894109816) CI PASS, Android #40 (47894109796) still in progress at verification. No extra build needed for this evidence entry; package refresh feature remains IN_PROGRESS.
