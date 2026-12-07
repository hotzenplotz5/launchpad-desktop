# Desktop / Android parity (development inventory)

Desktop baseline: 0.1.66. "Implemented" means a mobile code path exists; it does not mean accepted on a real device. Public product APK startup was confirmed at c10a4af. Host tests and Android runs must be reported separately. No production mutations used for testing.

| Function | Android status | Remaining work / evidence |
|---|---|---|
| Shared Python core | Implemented | Extend existing adapters, no duplicate API |
| Projects add/edit/sort/remove | Implemented | Logo picker with app-private PNG copy implemented; device content URI interaction pending |
| Project selection/account separation | Implemented | Device interaction test pending |
| GitHub PAT / private and shared repos | Implemented | Real login/device verification pending |
| Launchpad OAuth system browser | Implemented | Maintainer reported successful real device sign-in 2026-12-06; restoration/logout still pending |
| Android Keystore / restore / logout | Implemented | Host + ARM64/x86_64 APK + native emulator Keystore probe green (47664092730); synthetic AES/GCM restart/restore/delete emulator test failed in 47760751674 (JNI ArrayStoreException); scalar-varargs fix removed ART abort (47784426662) but fixture encrypt returned TypeError; native Java crypto bridge candidate implemented, retest and real account restoration pending |
| GitHub repos / branches / workflows / runs / jobs / logs | Implemented | Full device navigation pending |
| Launchpad account PPAs / recipes / projects / repositories | Implemented | Maintainer screenshots confirm public PPA list on ARM64; other interactions pending |
| PPA source/binary lists, dashboard, details, architecture read | Implemented | Server-side exact package/build state and binary publication filters implemented using shared adapters; direct build list added; device tests pending |
| Multi-PPA build dashboard | Implemented | Explicit selected account PPAs, shared grouped bounded reader and server state filter; device validation pending |
| Exact source publication build and binary chain | Implemented | Device tests pending |
| Recipe details/builds, project chain, edit/create/build request | Implemented | Device verification pending |
| Git import details / associated recipes / create/request | Implemented | Device verification pending |
| Build details/logs; retry/cancel | Implemented | Mobile log preview search/copy and public log link copy added; complete log export via native save dialog implemented (core streaming, scoped content URI); CI and device tests pending |
| PPA create/edit/architecture/dependency changes | Implemented | Native typed forms; device verification pending |
| Package copy/compare/remove, persistent copy status | Implemented | Batch selection on loaded page, shared sequential copy worker, per-item report and exact binary comparison/history details implemented; device verification pending |
| Workflow dispatch/cancel/rerun failed jobs | Implemented | Device verification; mocked command routing only |
| GitHub repository create/description/archive/restore; GitHub and Launchpad delete | Implemented | Shared permission/identity checks and multi-step deletion confirmation; device verification pending |
| Project assistant: inspect, repository/project/import/recipe/build steps | Implemented | Shared recipe template options (source ref, version pattern, packaging repo/ref) implemented; full guided-device flow and CI pending |
| Persistent theme and full localization | Implemented | Persistent system/light/dark and German/English switching, common labels/statuses, generated summaries/project evidence, form choices, copy results and diagnostic messages localized; residual translation and device review NOT_VERIFIED; provider text and OS dialogs retain their own language |
| Pull to refresh, optimized large lists | Implemented | Single virtualized ListView with bounded server pages and local filter, header/forms/logs remain in the same viewport; host QML run 47791895768 failed after filtered row navigation invalidated its delegate; persistent window navigation correction and strengthened regression pending retest; device gesture/performance NOT_VERIFIED |
| Build monitoring and lifecycle | Partial | Opt-in foreground monitoring of selected PPA build pages with shared transition tracker and pause on inactivity implemented; opt-in native Android notifications for observed foreground transitions implemented; opt-in OS JobScheduler background polling candidate and shared transition journal implemented; actual native job startup, permission/delivery and suspended lifecycle NOT_VERIFIED |
| Updates | Implemented | Authenticated bounded discovery of newer successful matching-ABI artifacts, digest/package/version/signer verification, explicit Android installer handoff and configurable daily foreground check implemented; real download/install and update preservation NOT_VERIFIED |
| Release/signing/documentation | Partial | Maintainer-signed ARM64 build 47691831107 installed after clean install; in-place update verification pending; no publication authorized |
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
