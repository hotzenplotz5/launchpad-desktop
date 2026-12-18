# Launchpad App – Desktop / Android parity

Desktop baseline: 0.1.68. "Implemented" means a mobile code path exists; it does not mean accepted on a real device. Public product APK startup was confirmed at c10a4af. Host tests and Android runs must be reported separately. No production mutations used for testing.

| Function | Android status | Remaining work / evidence |
|---|---|---|
| Shared Python core | Implemented | Extend existing adapters, no duplicate API |
| Projects add/edit/sort/remove | Implemented | Logo picker with app-private PNG copy implemented; device content URI interaction pending |
| Project selection/account separation | Implemented | Device interaction test pending |
| GitHub PAT / private and shared repos | Implemented | Real GitHub connection and close/reopen persistence confirmed on Android 17 #38; private repository navigation and instrumented process death pending |
| Launchpad OAuth system browser | Implemented | Maintainer screenshot #38 confirms authenticated Launchpad identity on Android 17; exact OAuth exchange vs restore and restart/logout still pending |
| Android Keystore / restore / logout | Implemented | API-35 x86_64 synthetic AES/GCM write/restart/restore/delete, upgrade 100036 -> 100037 and extracted QML recovery PASS in 47855734855; real #38 Keystore ready and both provider identities retained after close/reopen; instrumented process death, update preservation and logout pending |
| GitHub repos / branches / workflows / runs / jobs / logs | Implemented | Full device navigation pending |
| Launchpad account PPAs / recipes / projects / repositories | Implemented | Maintainer screenshots confirm public PPA list on ARM64; other interactions pending |
| PPA source/binary lists, dashboard, details, architecture read | Implemented | Server-side exact package/build state and binary publication filters implemented using shared adapters; direct build list added; device tests pending |
| Multi-PPA build dashboard | Implemented | Explicit selected account PPAs, shared grouped bounded reader and server state filter; device validation pending |
| Exact source publication build and binary chain | Implemented | Device tests pending |
| Recipe details/builds, project chain, edit/create/build request | Implemented | Device verification pending |
| Git import details / associated recipes / create/request | Implemented | Device verification pending |
| Build details/logs; retry/cancel | Implemented | Mobile log preview search/copy and public log link copy added; complete log export via native save dialog implemented (core streaming, scoped content URI); Host regression PASS in 47855734855; actual Android document-provider interaction pending |
| PPA create/edit/architecture/dependency changes | Implemented | Native typed forms; device verification pending |
| Package copy/compare/remove, persistent copy status | Implemented | Batch selection on loaded page, shared sequential copy worker, per-item report and exact binary comparison/history details implemented; device verification pending |
| Workflow dispatch/cancel/rerun failed jobs | Implemented | Device verification; mocked command routing only |
| GitHub repository create/description/archive/restore; GitHub and Launchpad delete | Implemented | Shared permission/identity checks and multi-step deletion confirmation; device verification pending |
| Project assistant: inspect, repository/project/import/recipe/build steps | Implemented | Shared recipe template options (source ref, version pattern, packaging repo/ref) implemented; host regression PASS in 47855734855; full guided-device flow pending |
| Persistent theme and full localization | Implemented | Persistent system/light/dark and German/English switching, common labels/statuses, generated summaries/project evidence, form choices, copy results and diagnostic messages localized; residual translation and device review NOT_VERIFIED; provider text and OS dialogs retain their own language |
| Pull to refresh, optimized large lists | Implemented | Single virtualized ListView with bounded server pages and local filter, header/forms/logs remain in the same viewport; host QML run 47791895768 failed after filtered row navigation invalidated its delegate; persistent window navigation correction and strengthened host regression PASS in 47855734855; device gesture/performance NOT_VERIFIED |
| Build monitoring and lifecycle | Partial | Opt-in foreground monitoring of selected PPA build pages with shared transition tracker and pause on inactivity implemented; opt-in native Android notifications for observed foreground transitions implemented; opt-in OS JobScheduler background polling candidate and shared transition journal implemented; actual native job startup, permission/delivery and suspended lifecycle NOT_VERIFIED |
| Updates | Implemented | Authenticated bounded discovery of newer successful matching-ABI artifacts, digest/package/version/signer verification, explicit Android installer handoff and configurable daily foreground check implemented; x86_64 emulator adb in-place install and synthetic Keystore preservation PASS in 47855734855; authenticated in-app download/install and retained GitHub identity confirmed by maintainer for #38 → #39; full QSettings/profile preservation and Launchpad identity after upgrade NOT_VERIFIED |
| Inline repository comparison and package refresh | Partial | Desktop table and Android card action implemented in 0.1.68; exact published commit, durable import continuation and live end-to-end acceptance pending |
| Release/signing/documentation | Partial | Maintainer-signed ARM64 build 47691831107 installed after clean install; #37 signer and versionCode 100037 verified in build logs, emulator in-place upgrade PASS; direct signed #38 APK installed on Xiaomi on second attempt; full data preservation not verified; no publication authorized |
| Mobile UI/UX redesign | Implemented | Signed build a5d1171 starts redesigned overview on device; safe-area overlap observed, candidate correction implemented, retest deferred |

Device report on b480453: main tabs and German UI visible, no safe-area overlap observed in screenshots. AndroidKeyStore unavailable on real ARM64 and emulator; native classloader correction candidate and font-independent theme icon added, retest pending. Run 47793374402: host and both APKs PASS; emulator FAIL at Keystore open.

Update with each implementation slice; acceptance remains separate from implementation.

Run 47800841154: host and both APKs PASS; native Android emulator synthetic AES/GCM write, process restart, restore and delete PASS. Maintainer reports update check ineffective in previously installed APK (exact installed revision not confirmed). Explicit manual-check feedback for missing verified GitHub identity/Keystore and permission errors added; actual private download and installation remain NOT_VERIFIED.

Device report after update: old b480453 build label and sign-in failure; installed package revision not verified. Native package/extracted identity diagnostics and extraction recovery candidate added. Run 47804002374 native startup FAIL (SIGSEGV before Python marker), not accepted as a release.

In-place upgrade test extended within the existing emulator job: prior successful signed APK when available, preserve synthetic encrypted fixture across adb install -r, check target runtime identity, restore/delete then repeat local roundtrip. Result pending.


Run 47810456694 actual x86_64 API-35 emulator logs confirm two successful
APK installations and four fixture phases, i.e. the in-place baseline
upgrade scenario executed. Synthetic AndroidKeyStore restoration and
target payload identity passed. Actual ARM64/Android-17 stability, real
provider login/restore and in-app installer flow remain NOT_VERIFIED.
Deterministic QtCore-first JNI startup, QML hash/extraction marker
reconciliation and reuse of the verified TLS context in the download
opener are the next stabilization corrections; native retest pending.


Run [47855734855 (#37)](https://github.com/hotzenplotz5/launchpad-desktop/actions/runs/47855734855), head 5ae49dc686ecc228d9d38cce60bacfb0946b3c88: 92 host tests and both APK jobs PASS, deterministic QtCore-first deployment verified in both build logs. Native x86_64 API-35 startup, actual signed baseline upgrade, target payload identity, synthetic credential persistence and deliberate extracted QML corruption/repair PASS (emulator job 146762528291). No native crash observed in that log. The host product smoke reported null-context QML TypeErrors after its start marker; explicit QML engine teardown and a real entry-point regression are a subsequent unverified correction, not part of #37. Signed ARM64 artifact 16076806070 is the device acceptance candidate. Real Xiaomi Android 17 startup, GitHub/Launchpad login and restart restoration, actual workspace/settings preservation, authenticated in-app download/installation, and outstanding device parity scenarios remain NOT_VERIFIED. No production mutations were used.


2026-12-07 maintainer device screenshot: signed #37 starts on Xiaomi Android 17 and shows exact build 5ae49dc686ec / 100037. Launchpad reports gaierror; GitHub login, restart restoration, actual workspace/settings preservation and in-app update remain unverified. A DNS resolution error is not proof of a Keystore failure, and the failing network host/stage or cause is not established by this screenshot. Maintainer reports the account-entry and authorization separation is confusing. The combined Launchpad account panel places explicit sign-in directly beside account entry, with a separate local-only workspace action, current identity and inline error. Explicit login changes the workspace without triggering a competing automatic restore; local-only selection retains existing noninteractive restoration behavior. Shared OAuth reports fixed diagnostic stages to the mobile caller, and DNS errors receive localized feedback, without logging URLs, account names, credentials or changing resolver/TLS policies. Focused controller and QML regressions added; new build and live DNS diagnosis pending.


2026-12-07: maintainer requests direct APK download on Android without manually extracting ZIPs. GitHub Actions upload-artifact v7 supports archive: false (https://github.blog/changelog/2026-02-26-github-actions-now-supports-uploading-and-downloading-non-zipped-artifacts/). Separate Android direct APK download workflow reuses an existing successful main mobile ARM64 artifact, checks archive digest, expected package, version, ABI and maintainer signer, and uploads the unchanged signed APK as a single file. Initial source is verified run #38 / 47876002888; future successful mobile runs and manual selection supported. Existing ZIP-based updater, emulator and mobile build workflow remain unchanged, no public release, no new mandatory CI gate or rebuild. Direct download and Android installer interaction pending actual workflow/device evidence.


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


### 0.1.85 – Paketorientierte Einstiege und Filter

Desktop und Android: persönliche und Team-Paketnavigation, lokale Status-/Namensfilter ohne Netzwerkzugriff, überprüfte Ziel-PPA/Serie und vorhandene Publikationsversion, sichtbare Prüfzeit. Android behält Originalindex und Revision bei gefilterten Zeilen bei. Gemeinsame Statusklassifikation, QML-Regression ergänzt. Koordinierter Testbuild, praktische Bedienung und Live-Provider-Abnahme NOT_VERIFIED; Offline-Listenstart, Sortierung und vollständige Dashboard-Ressourcen noch offen.


0.1.86: direkte Rezept-Build-Historie für eindeutige Paketziele sowie lesbare PPA-/Seriennamen ergänzt. Geräteabnahme offen; 0.1.84 Host-/ABI-/Emulatornachweise siehe Roadmap.


0.1.87: lokale Namenssortierung und direkte Status-Einstiege auf beiden Oberflächen, sichtbare Filter bei der mobilen Sammelauswahl berücksichtigt. Host-Navigationstest deckt fehlenden und wiederhergestellten GitHub-Zugang ab; aktuelle CI und Geräteabnahme offen.


0.1.88: Android personal resource links independent of team, explicit public repository scope and exact repository entry; desktop equivalent lookup. Team administration moved to Accounts. Real device verification pending; see roadmap for 0.1.87 CI failure details.


0.1.89: Android personal resource preview added; actual public repo and recipe names, four each, no fake totals; desktop explicit list paths equivalent, automatic preview still pending. 0.1.88 Android host 130 tests PASS (147660447737). Device acceptance pending.


0.1.90: approved desktop/mobile mockup direction first implemented: compact rows, provider entrances, real observed status summary, team separation and collapsible tools; wide mobile layout uses two columns. Desktop and mobile package checks independent of status filter. Full visual match, tablet side navigation and real device verification remain pending.


0.1.91: mobile native side rail at tablet widths, bottom nav on phones; original local vector icons and explicit personal/team package and PPA entrances. 0.1.90 host and Linux tests PASS; new tablet geometry and team action regressions pending. Physical device acceptance open.


0.1.92: mobile team recipe rows and verified package state entry; desktop exact compare and both platforms update shortcut. Test version synchronized. Full visual/device and live Launchpad acceptance pending.


0.1.93: native dashboards expose private own repositories where authorized; explicit team preview loading/retry and readable stale labels. Added authenticated preview regression and private status presentation test. Device acceptance remains NOT_VERIFIED.


0.1.94: native personal package action opens personal Launchpad recipes with existing comparison, selection and confirmed update paths; GitHub repository access stays independent. Personal counters use recipe observations only. Added desktop/mobile routing regressions; full device acceptance open.


0.1.95: stable mobile row identity during comparison, explicit single-read progress and update/recipe-target labels. Host regression added; real device scrolling and live package update remain NOT_VERIFIED.


0.1.96: filter visibility regression addressed; exact own-recipe update-dialog scenario and loaded-page recipe counts, independent of preview length. New CI and actual device/live acceptance pending.


0.1.97: mobile stable row presentation revised after host UI test failure; explicit paginated own-recipe inventory on mobile and desktop. New CI, actual scroll and update acceptance pending.


0.1.98: explicit personal GitHub owner button opens public repository collection rather than preview/team list; authenticated private repository scope remains available. Host and device acceptance pending.


0.1.99: Android device feedback on 0.1.98: owner entry works; missing explicit package statuses and empty personal dashboard corrected in source. CI and real device verification pending.


0.1.100: fixed missing package_overview.py in Android staging, compacted dashboard and package rows. Native APK payload check, device and live Launchpad comparison pending.


0.1.101: preserve last status across failed inline checks, explicit per-row read error; share reviewed recipe observations with personal overview. New CI and actual device/live acceptance pending.


0.1.102: package list compact filters/actions and stage-specific read errors. CI, final APK payload and live/device acceptance pending.


0.1.103: compact navigation regression updated to exercise actual controls, actual recipe count on tile, preserved wider inventory; native overview import and APK bytecode diagnostics added. New CI/live/device evidence pending.


0.1.104: mobile package commands retain last observation and row-specific outcome, then read affected packages once via existing comparison reader. Native CI and actual Launchpad build/readback acceptance pending.


0.1.105: shared PPA version display also works with import pending or active build, marking unconfirmed provenance. CI and real provider/device acceptance pending.


0.1.106: Android automatic bounded entry check, configurable and without repeated automatic reads on reopening. Desktop equivalent and real device/live comparison pending.


0.1.107: Android direct dashboard selection of own GitHub repositories including authorized private entries; separate import and build evidence on rows. New CI/device/live acceptance pending.


0.1.108: direct repository/recipe navigation and source evidence retained when later PPA reads fail; bounded same-base multiple-recipe review. Live/device acceptance pending.

### LPD.8.DND automatic package setup

Android: repository-card Add to Launchpad entry uses the existing native QML form, a read-only shared PackageSetupPlan review, one concrete confirmation and the shared journal/adapter execution. Package setup jobs page supports progress, manual continuation and cancellation; foreground timer uses the existing worker and shared persisted backoff. Touch drag is not implemented; equivalent button path is available. Tests added, Android runtime and LIVE-LAUNCHPAD NOT_VERIFIED.

0.1.144: mobile CI 48365338919, Head 664d237b02b55733c903f1bf4102ddfe91f68bc8, Host/QML/ARM64/x86_64/Emulator PASS; direkter APK-Workflow 48367988301 PASS. Maintainer-Geräteabnahme, echter Launchpad-Auftrag und Touch-Drag bleiben offen.

0.1.145: mobile home and package card density corrections after explicit device rejection of 0.1.144. No claim of approved mockup parity; device acceptance open. Existing commands retained, automatic setup is primary for eligible unmapped repositories, manual setup remains in details. QML regression updated, CI NOT_VERIFIED.

0.1.146: recovered mobile design reference and replaced home hierarchy with provider tiles, status chips, mixed four-entry preview, one primary check action, collapsed teams/tools, separate local projects. Existing manual/automatic setup and package details unchanged. Actual device parity pending; QML navigation regression updated for setup_options; CI pending.

0.1.147: compact multi-target package card with observed PPA/target summary; exact target rows and technical evidence available on expansion, single-target version preview, less verbose project header. Existing actions remain. Four-target QML regression added; new CI/device acceptance pending.

0.1.148: mobile setup journal has structured progress and localized status labels, technical details expandable, existing action authorization unchanged. Pending/uncertain/confirmed receipts visually distinct; build acceptance is not build success. Projection regression added; CI and runtime pending.

0.1.149: recipe-list card title uses exact reviewed GitHub base source; PPA remains actual archive, recipe technical detail or explicitly marked fallback before source verification. No guessed source names, no new network requests. QML regression added, CI pending.

0.1.150: mobile build details expose direct observed-log navigation in the header; prominent copy text/link in existing log viewer, complete streaming export unchanged. Contract/QML clipboard regressions added; CI/device acceptance pending.

0.1.151: account settings use a dedicated Flickable instead of a changing header on an empty ListView. Update status and available actions can change without navigation resets. Regression for both asynchronous check outcomes and scroll retention added; CI/device acceptance pending.

0.1.152: correct reserved QML import step key using string switch after 0.1.151 parser failure. Both APK builds succeeded previously, emulator JNI error separately open; new CI/device acceptance pending.

0.1.153 Phase A: vector refresh and setup status glyphs, compact build summary from observed existing DTO, technical rows on demand, direct log access unchanged; background setup poll no longer shows generic command activity banner and same job retains detail expansion across revisions. CI and device acceptance pending.

0.1.154: separate navigation identity from action revision for same-view package/setup card details, scope scheduler read errors to setup jobs, hide false empty message when build technical fields are collapsed. Regression added; CI/device acceptance pending.

0.1.154 CI 48481142594: both APKs and emulator PASS; host 149/150 FAIL because the build-details fixture omitted can_retry/can_cancel. Test-only correction uses real BuildDetails DTO in both fixtures, production code unchanged; new CI pending.

0.1.155 Phase A: preserve package/setup row expansion across delegate recycling and local filter changes using the existing viewEpoch and row identity. Clear expansion on navigation; build technical expansion resets on a new view epoch. Extended actual QML scenario for hide/show, unrelated row isolation and scope change. New CI/device acceptance pending. 0.1.154 corrected Android run 48487062874: all four jobs PASS, direct-download/device acceptance separate.

0.1.156: update scroll anchor and real input regression including repeated checks; observed package lifecycle and direct build-details/log navigation for known recipe attempts and failed binary builds. Device and new CI acceptance pending. 0.1.155 host and x86_64 PASS, ARM64 Maven Central HTTP 429, emulator skipped.

0.1.157: simplified package setup/retry entry, matching unfinished jobs shown through existing journal instead of requiring a raw Launchpad path; advanced tools retain manual mapping. Regression covers partial mapping and scoped existing job. 0.1.156 full CI and signed direct APK PASS; new CI/device acceptance pending.

0.1.157 CI 48505876713: both APKs PASS; host 150/151 FAIL because the scenario left advanced tools open. Test-only correction verifies both normal hidden and explicitly enabled advanced mapping/manual setup. New CI pending.

0.1.158: live observed read phase and batch progress outside scroll header; last observed package state separate from waiting/checking, diagnostic for unknown results. QML regression added; CI and device acceptance pending.

0.1.159: desktop presentation-only project tabs; Android setup device failure remains open. Windows observed recipe setup is not proof of Android setup or publication.

0.1.160: first builds selected by default in both automatic setup forms, opt-out preserved; no change to shared write/readback or previously confirmed jobs. CI/device acceptance pending.


0.1.331: compact repository overview separates GitHub navigation and Launchpad packaging, with explicit expansion of secondary GitHub actions. Existing scoped routes and target editor retained; QML regression added. CI and real-device visual acceptance pending.


0.1.332: Android singleton repository overview is independent of previously entered list filters. Desktop compact menus preserve existing source table and callbacks. Focused regression extended; CI and runtime acceptance pending.


0.1.333: mobile PPA list and single-PPA dashboard compact navigation, including exact cross-owner PPA mapping and back navigation regression. CI and device acceptance pending.


0.1.334: desktop single-PPA workspace now offers direct scoped source/binary/settings reads alongside dashboard and mappings. Existing mobile PPA navigation unchanged. New scoped desktop reads do not imply write parity; CI and device acceptance pending.


0.1.335: compact mobile Launchpad project list and project-scoped bug/import navigation, plus desktop exact project context restoration. Focused regression coverage added; CI and runtime acceptance pending.


0.1.336: phone and tablet main navigation share one derived active area, including cross-provider back navigation; desktop marks the visible provider. CI/runtime acceptance pending.


0.1.337: associated recipe rows expose target PPA and explicit package-status navigation on desktop/mobile, with distinct owners and exact archive evidence. Focused regression added; CI/device acceptance pending.


0.1.338: desktop and Android branch lists open existing local target editor with selected branch prefilled for new targets. Existing repository targets and explicit save semantics retained; CI/runtime acceptance pending.


0.1.339: selected recipe chain on desktop/mobile shows configured base branch and local target comparison. No inferred build proof; CI and runtime acceptance pending.


0.1.340: recipe configuration comparison available from desktop and Android PPA mappings and GitHub associated recipes. CI/runtime acceptance pending.


0.1.341: desktop scoped PPA source rows now expose the existing exact source publication chain as Android does; CI/runtime acceptance pending.


0.1.342: Android branch-target dialog regression uses existing Qt Quick popup lookup pattern; no product behavior change. 0.1.338 ARM64 build succeeded, mobile-workspace regression and x86_64 build failed, emulator skipped. New CI/runtime acceptance pending.


0.1.343: source binary-publication rows expose the exact observed producing build through the existing build details action; missing reference exposes no action. Host regression added; CI/device acceptance pending.


0.1.344: direct PPA binary lists expose the same observed producing-build action as source binary-publication lists. Existing filters and navigation scope retained; CI/device acceptance pending.


0.1.346: binary build details expose current-source builds and binaries through the shared publication-chain reader and existing request history. Missing current source references are not inferred. Host regression added; CI/device acceptance pending.


0.1.347: binary build details also offer source navigation without an active source link when exact build identity is available. The shared reader resolves historical publications on explicit action; missing source is reported. Host regression added; CI/device acceptance pending.


0.1.348: guided cards on the standalone repository overview route to associated recipes and the existing automatic package setup options using the observed repository row and revision. Existing expert actions preserved. Full dependency adoption and guided stages remain open; CI/device acceptance pending.


0.1.350: source template selection, changelog author/version, shared adoption draft preview and explicit GitHub commit followed by existing setup plan available in mobile. Patch editing before commit currently desktop only. APK staging includes packaging_templates; CI/device/live acceptance pending.


0.1.351: existing Android setup form preserves separate packaging repository/branch/import configuration into the shared adoption draft and commit readback. Read-only three-way donor synchronization comparison currently desktop only; device/live acceptance pending.


0.1.352: mobile package setup configuration offers donor update comparison, incoming-file multi-selection, author/version fields, reviewed sync draft and confirmed GitHub commit. Manual merged text editing remains desktop only; recipe refresh follow-up not yet directly wired. Device acceptance pending.


0.1.353: synchronization uses the shared combined-source Quilt replay, including retained patch series and new edits, on desktop and Android. Device/live acceptance pending.


0.1.354: committed synchronization exposes explicit recipe review and existing recipe details, target status and build history actions. The shared core verifies the selected source and packaging branch scope. Device/live acceptance pending.


0.1.356: post-sync recipe review exposes source and separate packaging import details and passes the reviewed version proposal into the existing recipe form only if its current text and archive still match. Device/live acceptance pending.


0.1.357: the sync review exposes explicit version, component import and selected-series build actions through shared core adapters. Account-bound reviewed rows and existing command forms remain authoritative; device/live acceptance pending.


0.1.358: confirmed sync build receipts expose direct build details, logs and existing packaging error analysis, with the originating recipe preserved. CI/device acceptance pending.


0.1.359: the selected sync recipe exposes a confirmed import-then-build command for an explicit series; the shared worker bounds polling and retains existing receipts. Corrected the observed obsolete automatic setup test expectation. New CI/device acceptance pending.


0.1.360: confirmed import/build continuation opens existing package setup jobs, survives app restart in the account-scoped journal, and advances through the existing authorized scheduler. Existing cancel and manual check actions apply. Device/live acceptance pending.


0.1.361: explicit fork PR view and native PR detail navigation use shared exact-identity reader and account-scoped observations. Desktop-only automatic project monitoring and tray alerts; Android automatic markers, notifications and upstream PR creation parity remain open.


0.1.362: selected-project foreground workflow polling now observes one fork at a time using the shared reader and existing command slot. In-app project notices display persistent unread events and support acknowledgement. OS notification delivery and mobile PR creation remain open; device/live acceptance pending.


0.1.363: Android foreground fork-watch events can deliver opt-in native system notifications using the existing Android bridge and separate PR channel. Native direct PR creation and upstream creation from observed parent/source are available through the existing command dialog and shared writer. Real device notification permission/delivery and live PR creation acceptance remain open; background PR polling not promised.

0.1.364: persisted sync jobs expose the exact recipe build history, including after completed request; existing history and repair navigation retained. Device/live acceptance pending.

0.1.365: accepted synchronization job can open exact build details after archive/series verification; failed build exposes existing repair analysis. Device/live acceptance pending.

0.1.366: synchronization job links to its unique exact tracked repair receipt and existing repair followup view. No new automatic writes; device/live acceptance pending.

0.1.367: exact observed subsequent repair failure opens analysis with incremented attempt; linked sync job follows unique repair lineage. Existing explicit automatic followup remains available after fresh read; device/live acceptance pending.

0.1.369: explicit same-branch repair continuation moves to existing durable setup job view and scheduler; same account/actor required, no repeat of uncertain requests. Existing branch-update cycle retained. Device/live acceptance pending.

0.1.371: verified same-branch existing-source repair registers the exact durable job; commit-only action is unchanged, with separately confirmed continuation. Scheduler projects observed status and follow-up failures to tracking. Branch updates and device/live acceptance pending.

0.1.372: confirmed existing-source branch changes and subsequent automatic continuation use the same persistent setup repair job, with restart consent and recipe-change progress. Device/live acceptance pending.

0.1.373: shared sync lineage follows exact reviewed single-base branch transitions; same navigation/status projection for desktop and Android. CI and device/live acceptance pending.

0.1.375: remove obsolete mobile in-memory repair cycle and timer slot, leaving persistent setup scheduler and manual readback. Device/live acceptance pending.

0.1.376: confirmed sync commit context persists in setup jobs and opens exact existing recipe review after restart, with no automatic import/build authority. CI/device/live acceptance pending.

0.1.378: mobile per-file manual merge in donor synchronization shares desktop's eligible files and existing pinned draft/Quilt checks; local draft retained on back navigation, discard or choose incoming explicitly. Initial adoption patch editing remains open. CI/device/live acceptance pending.

0.1.379: initial adoption Quilt-file editing is available on Android using the shared pinned revise_adoption worker and separate commit confirmation. Prior reviewed draft remains in navigation history. CI/device/live acceptance pending.

0.1.380: mobile repository workspace exposes the same five guided entry cards as desktop; upstream, fork PRs and packaging targets reuse existing read/navigation/editor actions. QML navigation regression extended; CI/device/live acceptance pending.

0.1.381: mobile template search uses the existing desktop evidence summary and actual search result title instead of the setup-plan confirmation text. Incomplete/empty search and reference evidence remain visible; only source-publication candidates are selectable. CI/device/live acceptance pending.

0.1.382: guided associated-recipe view now exposes manual Launchpad Git mapping, local remember/reset and resolved repository pagination on Android, matching the desktop entry. Empty results retain the correction action; QML navigation regression extended. CI/device/live acceptance pending.

0.1.383: Android setup review now invokes the same bounded public GitHub template search as desktop with default sources; the existing shared summary also displays reference-only results when no Launchpad donor is found. Custom source configuration and live/device acceptance remain open. Worker regression added; CI pending.

0.1.384: donor synchronization on Android carries the same explicit branch, PPA and series defaults as package setup, preserving editable split-source inputs. Unknown targets remain unselected. Form regression added; CI/device/live acceptance pending.

0.1.385: selected-branch package setup is available on desktop and Android, retaining the exact branch and repository context. Mobile opens the existing configuration owner rather than an unrelated repository-wide resume. Navigation regressions added; CI/device/live acceptance pending.

0.1.386: selected-branch setup preserves the explicit branch despite a different project policy branch, without losing recipe/PPA/series preferences. Focused navigation regression added; CI/device/live acceptance pending.

0.1.387: Android packaging-template source configuration now matches desktop keys/defaults and supports explicit save, empty lists and reset. The same read-only search owner uses the configured sources. Settings/worker/QML regressions added; CI/device/live acceptance pending.

0.1.388: Android exposes the existing public PPA search link from the shared result even with no adoption candidates, matching desktop. Navigation regression covers source snapshot and link scope. CI/device/live acceptance pending.

0.1.389: shared fork PR monitoring reaches later reaction pages on desktop and Android using persisted cursors and unchanged request budget; observed verdict and unread notices remain distinct. Restart regression added; CI/device/live acceptance pending.

0.1.390: Android adds PR comment, review, merge-method selection and exact diff-line inline comments using the existing desktop writer; confirmed result navigation and actor isolation covered by focused regression tests. CI/device/live acceptance pending.

0.1.391: Android classic Debian text editing from verified package targets shares the desktop read/review/commit owners; multi-file local changes, restore, metadata and Quilt evidence, confirmed diff/commit and follow-up. Structured series controls and new-patch creation remain open. Host regression added; CI/device/live acceptance pending.

0.1.392: structured mobile Quilt activation, ordering, existing-patch addition and new local patch creation/discard use the desktop series helpers and shared pinned multi-file review. Host regression added; CI/device/live acceptance pending.

0.1.393: Android classic Debian editor displays the same declared metadata/dependency facts as desktop and separates observed publication from local draft. On-demand per-file local diff uses the same bounds and is not a reviewed commit. Focused regressions added; CI/device/live acceptance pending.

0.1.394: shared source publication and adoption reader adds LZMA-alone tar archives, also used by Android. No separate mobile implementation or new dependency. CI/device/live acceptance pending; symlink and binary packaging still unsupported.

0.1.395: the shared classic Debian editor includes nested source/test/upstream text files using bounded pinned-tree traversal and existing omitted-file display. Android uses the same snapshot as desktop; local review/commit unchanged. CI/device/live acceptance pending.

0.1.396: shared foreign-package adoption/synchronization supports bounded binary files and internal relative symlinks. Mobile uses existing incoming-file selection; non-text items cannot open a multiline merge/Quilt editor. Byte/mode readback is shared. CI/device/live acceptance pending.
