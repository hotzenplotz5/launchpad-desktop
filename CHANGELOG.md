# Launchpad App – Änderungen

## 0.1.396

- Shared foreign-package adoption and synchronization preserve bounded binary/CRLF files and literal internal relative symlinks. Review shows size/hash or link target, preserves incoming selection without unsafe text merging, and verifies created Git blobs and complete commit readback using the existing writer. Regression tests added; CI pending.

## 0.1.395

- Shared classic Debian editor: read nested packaging text files such as source/format, tests/control and upstream/metadata, report skipped directories and keep the existing pinned multi-file review, commit and blob budget. Regression tests added; CI pending.

## 0.1.394

- Shared source-package reader: support LZMA-alone compressed Debian/native/orig archives and component tarballs through existing DSC checks and bounded decompression. No separate Android code or remote writer. Regression tests added; CI pending.

## 0.1.393

- Android: complete the classic Debian editor's metadata and declared dependency projection, distinguish local changelog/version edits from observed publication, and open a bounded local diff preview for each changed file. Desktop and Android share the same metadata and preview helpers. Focused regressions added; CI pending.

## 0.1.392

- Android: structured Quilt series actions for activation, ordering, adding existing patches and creating or discarding new local patch files. Reuse desktop's lossless series helpers and existing multi-file review/commit, including explicit selection of the series file and preservation of options/comments. Local edits never request a remote mutation; host regression added, CI pending.

## 0.1.391

- Android: open the classic Debian text editor directly from a verified package target, retain local edits to multiple files, restore originals and review the combined pinned draft with the shared Quilt checks. Commit uses the existing confirmed repair writer and separate package follow-up. Existing supported single-base recipe/text-file scope retained. Host regression added; CI pending.

## 0.1.390

- Android: submit PR comments and reviews, select merge method, and comment on exact observed diff lines through the existing verified GitHub PR writer. Explicit action forms, pinned head/base identities, actor binding and confirmed readback navigation reuse the existing mobile command owner. Focused dispatch/navigation regressions added; CI pending.

## 0.1.389

- Fork PR monitoring now advances through review, discussion and inline-comment pages across successive checks using the existing account-scoped evidence store. The existing per-pass request budget is unchanged; partial review scans retain the previous verdict, and chronological review votes are combined before publishing a completed verdict. Restart/deduplication regression added; CI pending.

## 0.1.388

- Android: open the shared template search's public Launchpad PPA search URL directly from the results, including an empty candidate list. Keep the link separate from selectable adoption candidates and hide it in unrelated views. Navigation regression verifies the actual setup command snapshots configured sources and retains the empty-result search URL; CI pending.

## 0.1.387

- Android: configure, persist and reset preferred public Launchpad and GitHub packaging-template sources in Settings, using the existing desktop keys and shared source parsers. The read-only review worker receives a snapshot of the configured sources; empty lists remain intentional. Settings, worker and QML regression coverage added; CI pending.

## 0.1.386

- Preserve the explicitly selected branch when project packaging preferences contain another branch. Keep the existing repository-wide resume behavior and retain configured recipe, PPA and series. Focused mobile regression added; CI pending.

## 0.1.385

- Start guided package setup directly from the selected repository branch on desktop and Android. Reuse the existing setup owner and carry the exact selected branch; Android retains the repository observation and opens configuration instead of resuming an unrelated repository-wide job. Desktop and QML navigation regressions added; CI pending.

## 0.1.384

- Android donor synchronization now retains the explicit branch, PPA and Ubuntu series preferences of package setup. Both forms share target resolution; missing targets are not inferred. Separate source/packaging branches remain editable. Form regression added; CI pending.

## 0.1.383

- Android: actually run the shared bounded public GitHub template search when the packaging setup review finds missing Debian files, matching desktop's default reference search. Keep reference-only GitHub evidence distinct from adoptable Launchpad source publications, including empty donor searches. No AI or provider write; worker regression added, CI pending.

## 0.1.382

- Android: change a missing or incorrect Launchpad Git mapping directly from the guided associated-recipe view, including empty results. Reuse the existing mapping dialog, read owner and local account-scoped preferences; retain the resolved repository for pagination. Explicit local remember/reset, no provider mutation. QML regression extended; CI/device/live acceptance pending.

## 0.1.381

- Android template search displays the actual search result title and the shared desktop evidence summary, including partial coverage, failed reads, candidate build/upstream evidence and reference templates. The actual plan keeps its separate confirmation text. No extra reads or mutation; tests added, CI pending.

## 0.1.380

- Complete the five guided repository entry cards on Android: upstream comparison/PR entry, fork PR overview and packaging targets now delegate to the existing actions, alongside package update and adoption. Extend the actual QML navigation regression; CI/device/live acceptance pending.

## 0.1.379

- Add Android Quilt-file editing after initial Debian template adoption. Reuse the existing pinned revise_adoption worker, preserve the current reviewed draft on back navigation, and require the existing separate commit confirmation. CI pending.

## 0.1.378

- Android donor synchronization now offers a local per-file merge editor for the same reviewed candidates as desktop. Preserve edits when returning from draft review, allow discarding individual edits, and pass explicit overrides to the existing pinned draft and Quilt checks. No new remote writer. CI pending.

## 0.1.377

- Correct the sync journal regression test base class and verify restored desktop/mobile recipe review navigation without automatic writes. Handle completed commit receipts consistently in the shared progress projection. CI pending.

## 0.1.376

- Retain the confirmed external packaging synchronization commit and exact source/target context in the existing journal. Reopen recipe review from desktop and Android setup jobs after restart. Commit evidence is a completed read-only record, never automatic import/build authorization. CI pending.

## 0.1.375

- Remove the obsolete in-memory repair cycle, its second desktop/mobile timer and worker dispatch. The existing persistent setup journal is the sole automatic repair execution owner. Retain read-only tracking and explicit manual follow-up. Migrate remaining old regression tests to temporary SQLite journals. CI pending.

## 0.1.374

- Migrate the stale Android existing-source regression to the persistent repair journal; verify exact account/actor and branch-change plan with a real temporary SQLite cache and no remote mutation before scheduling. CI pending.

## 0.1.373

- Link synchronization jobs to exact reviewed single-base recipe branch changes and subsequent observed failed builds on the new branch. No inference from timestamps or unrelated changes. Remove the remaining desktop automatic fallback from committed repair handling; the existing journal owns confirmed follow-up. Regression coverage added; CI pending.

## 0.1.372

- Route explicitly reviewed recipe branch changes through the same persistent repair journal. Verify exact old/new recipe, source and configuration, claim once before existing recipe writer, and read back uncertain changes before import/build. Desktop and Android use the existing setup job flow; legacy cycle retained for compatibility while no new branch-update action dispatches through it. CI pending.

## 0.1.371

- Register explicitly confirmed same-branch initial repairs directly in the existing durable scheduler after the verified source commit; existing source fixes also register there. Keep commit-only mobile actions unchanged. Project exact repair observations from the journal into existing tracking, including failure evidence. Branch-update path still uses the previous explicit owner. CI pending.

## 0.1.370

- Complete durable repair job presentation and regression coverage for restart, actor/account mismatch, uncertain request, publication and no replay. Existing scheduler owns automatic advancement; repair rows open the exact follow-up and expose pause. CI pending.

## 0.1.369

- Explicit durable same-branch repair continuation uses the existing setup journal and scheduler. Persist scoped target and claim import/build before dispatch; observe exact publication, stop on conflict, and resume under the same signed-in accounts without replaying uncertain requests. Existing live repair cycle and branch-update path remain unchanged. CI and live/device acceptance pending.

## 0.1.368

- Fix the Windows regression in repair follow-up when only a generic DetailPage is available; resume and successor evidence require the typed observation fields. Existing confirmation test remains unchanged. CI pending.

## 0.1.367

- Follow subsequent repairs from the original synchronization job only through observed failed build identities and exact prior repair commits. Keep failure evidence across restarts and changed HEAD observations. Desktop can explicitly resume automatic follow-up after a fresh review; Android exposes the next observed repair attempt. Existing receipts remain authoritative; no restored write permission. CI and live/device acceptance pending.

## 0.1.366

- Link a persisted synchronization job to an unambiguous tracked repair receipt for its exact failed recipe build, recipe text, archive, series and original source/component refs. Desktop and Android reopen the existing repair follow-up, including observed publication status, without dispatching a second build or restoring write authority. CI and live/device acceptance pending.

## 0.1.365

- Open the exact accepted recipe build from persisted synchronization jobs on desktop and Android. Re-read the build resource and verify archive and series, then offer the existing repair analysis for failed builds. Recipe history remains available; no additional build request. CI and live/device acceptance pending.

## 0.1.364

- Reopen the exact recipe build history from persisted synchronization jobs on desktop and Android, including after the import/build request has completed. Distinguish a requested build from a successful publication; reuse the existing build history and repair owners. CI and live/device acceptance pending.

## 0.1.363

- Incremental persisted creation-order PR discovery alongside the recent page and known open PR readbacks. Android opt-in PR system notices reuse the native bridge on a separate channel; mobile same-repository/cross-fork PR creation reuses the authenticated shared writer and confirmed upstream relation. CI and device/live acceptance pending.

## 0.1.362

- Retain unread fork PR reactions and state changes in the account-scoped observation cache, acknowledge only displayed event generations, and revisit known open PRs beyond the recent page. Rotate bounded review reads. Reuse Android workflow polling for selected-project in-app PR notices and acknowledgement. Full discovery pagination, Android OS notifications and real device acceptance remain open.

## 0.1.361

- Add bounded incoming/outgoing fork PR observation, exact source and destination identity matching, desktop project row markers, deduplicated upstream reaction/state notifications, and a guided fork PR entry alongside existing upstream PR creation. Android offers a shared explicit fork PR view. Automatic Android project monitoring and live/device acceptance remain open.

## 0.1.360

- Persist confirmed synchronization import/build continuations in the existing account-scoped package setup journal. The existing worker resumes due jobs with bounded backoff, rechecks both pinned refs, preserves uncertain receipts and stops on changed scope or cancellation. Desktop and Android use the existing setup-job progress and cancellation views. CI/live acceptance pending.

## 0.1.359

- Add an explicitly confirmed import-to-build continuation on desktop and Android. Reuse component import/build receipts, check both exact refs with bounded cancellable backoff, and dispatch the selected build only after current confirmation. A timeout leaves the remote import alone and requires another explicit continuation. Fix the two observed Windows/Android regression-test errors from 0.1.358. CI/live acceptance pending.

## 0.1.358

- Synchronization review observes the exact returned build receipts for selected series, including uncertainty and current Launchpad state. Confirmed build identities lead directly to existing build details, logs and failure analysis on desktop and Android. No inferred publication success or automatic retry. CI/runtime acceptance pending.

## 0.1.357

- Guided synchronization can apply the reviewed recipe version, request an exact component import, and request a build for a selected series after fresh verification of both refs. Existing mutation adapters and local import/build receipts are reused, including uncertainty handling. Desktop and Android actions retain the synchronization context. CI/runtime acceptance pending.

## 0.1.356

- Post-sync recipe review shows the exact expected and imported source/packaging branch SHAs and opens each existing import manager. A header-only version proposal can be adopted in the existing desktop editor and is prefilled in the Android review form only while the observed recipe text and target still match. No automatic save or build. CI/runtime acceptance pending.

## 0.1.355

- Desktop synchronization continuation also links directly to the selected recipe's build history and existing error diagnosis. Clear prior recipe candidates during explicit recheck, preserve the selected navigation on dialog close, and correct the recipe-review summary line breaks. CI/runtime acceptance pending.

## 0.1.354

- After a confirmed packaging synchronization commit, desktop and Android can explicitly review existing recipes against the pinned source/packaging branches, selected PPA and Ubuntu series. Show the proposed version pattern and open existing recipe editing, import/package status and build history operations. No automatic recipe mutation or build request. CI/runtime acceptance pending.

## 0.1.353

- Synchronization reviews retained and changed Quilt series against the combined pinned source and separate packaging trees. New series are included, overlapping Debian directories are reported as unverified, and the result remains advisory. Shared by desktop and Android; regression and live acceptance pending.

## 0.1.352

- Find newer publications in the observed donor archive, select incoming files or keep local versions, merge changelog histories and prepare a reviewed synchronization commit. Desktop supports manual conflict-file edits; Android exposes comparison, file selection and commit. Existing recipe/import/build follow-up remains explicit. CI/runtime acceptance pending.

## 0.1.351

- Adopt published Debian packaging into an existing separate packaging branch or repository, review Quilt against the pinned source branch and confirm both heads after commit. Preserve exact donor publication provenance in changelog and expose a desktop read-only three-way packaging comparison, distinguishing local edits, incoming changes and conflicts. Sync application and device/runtime acceptance pending.

## 0.1.350

- Add explicit manual version selection and increment existing adoption suffixes, review edited Quilt files before committing, and route Android source-template selection, draft review and confirmed GitHub commit into the existing package setup plan. CI and real provider/device acceptance pending.

## 0.1.349

- Desktop package setup can select a published source template and prepare a deterministic DSC-verified Debian packaging draft, preserve supported file modes and changelog history, propose a higher version from bounded target/dependency observations and review Quilt against the pinned fork. Existing commit and setup owners remain authoritative. Android adoption UI, broader archive formats and runtime acceptance pending.

## 0.1.348

- Begin guided repository workflows on desktop and Android, retaining expert tools and routing to existing recipe and package setup operations. Prioritize observed target PPA dependencies in missing-packaging template search. Full packaging adoption and subsequent guided steps remain planned. CI/runtime acceptance pending.

## 0.1.347

- Historical binary builds without a current source reference can explicitly resolve their latest source publication using Launchpad devel getLatestSourcePublication. Validate exact build and source identity, show inactive status and distinguish missing publications from errors. No automatic extra reads or name-based search. Regression coverage added; CI/runtime acceptance pending.

## 0.1.346

- Navigate from binary build details to its current source publication and its builds/binaries on desktop and Android. Use the observed Launchpad source link and validate the source archive, name, version and series. Preserve originating navigation. Historical builds without a current source reference are not inferred. Regression tests added; CI/runtime acceptance pending.

## 0.1.345

- Keep binary-publication identity separate from the producing build, including multiple binary packages from one build. Build command readback updates only build state, not publication cells. Regression tests added; CI/runtime acceptance pending.

## 0.1.344

- Expose the producing build directly in PPA binary-package lists, including standalone/foreign PPA workspaces and Android. Preserve existing status and name filters, pagination and observed references; no automatic build reads. Regression coverage added; CI/runtime acceptance pending.

## 0.1.343

- Open the exact producing build from a source publication’s binary-publication list on desktop and Android using the existing build details reader. Missing build references remain unavailable; no inferred provenance or remote mutation. Regression tests added; CI/runtime acceptance pending.

## 0.1.342

- Correct Android branch-target regression fixture to find the native popup and its content through the Qt Quick overlay, as existing dialog tests do. Retain all behavioral assertions. No product behavior change; CI pending.

## 0.1.341

- Desktop scoped PPA source list retains the exact source publication and opens its existing binary build/publication chain, preserving archive owner and originating page. No inferred recipe provenance or mutation. Regression coverage added; runtime acceptance pending.

## 0.1.340

- Desktop PPA mappings now open the same planned/observed recipe configuration comparison as repository mappings and Android. Keep configured Ubuntu series separate from historical build series. Regression coverage extended; CI/runtime acceptance pending.

## 0.1.339

- Selected recipe chain shows the actual base branch parsed by the existing recipe parser and compares matching local target expectations with observed import, PPA and Ubuntu-series configuration. Desktop/mobile reuse the same local policies and explicit recipe read. Configuration agreement remains separate from build and publication evidence. Regression coverage added; runtime acceptance pending.

## 0.1.338

- Open existing local packaging-target editor directly from a selected GitHub branch on desktop and Android. New target rows prefill that branch; existing repository rules remain visible and unchanged until explicitly saved. Exact observed branch and view context retained. No remote writes or automatic builds. Regression coverage added; CI/runtime acceptance pending.

## 0.1.337

- Open the exact configured PPA and explicitly check package status directly from associated Launchpad recipes on desktop and Android. Preserve distinct recipe and archive owners, observed archive identity and navigation history. Reuse existing public readers and provenance checks; configured targets are not proof of publication. Focused regressions added; CI/runtime acceptance pending.

## 0.1.336

- Synchronize active main navigation with the visible provider/workspace on desktop, phone and tablet. Cross-provider detail navigation and back restore the active area from existing request/view state rather than a stale entry flag. Local project and home/setting states remain explicit. Regression assertions added; CI/runtime acceptance pending.

## 0.1.335

- Compact Launchpad project navigation: Android lists prioritize opening repositories and bugs, secondary project actions expand explicitly; opened projects expose the existing bug and import routes. Desktop restores the exact active project identity and import default on navigation, with direct bug access. No new remote operations. Focused regression tests added; CI/runtime acceptance pending.

## 0.1.334

- Desktop single-PPA workspace: exact owner/archive identity and direct dashboard, source package, published binary and public settings views. Keep GitHub mappings and Launchpad bugs accessible in context. Reuse existing public readers and pagination; scoped package/settings views are read-only, existing personal PPA management remains unchanged. Regression coverage added; CI and runtime acceptance pending.

## 0.1.333

- Compact Android PPA list and contextual PPA dashboard: direct archive opening and packages, expandable secondary list actions, exact owner/archive navigation from the dashboard to existing package, mapping, build, binary, settings and bug views. Preserve request revision and back history. Focused QML regression added; CI and runtime acceptance pending.

## 0.1.332

- Compact native desktop repository workspace: primary source/branch/history/PR/issue/Actions navigation remains direct, secondary GitHub functions and Launchpad destinations use explicit menus. Keep the existing source table and scoped callbacks; correct grid-only layout insertion. Android single-row overview ignores any previously entered list filter. Desktop and mobile regression coverage added; CI/runtime acceptance pending.

## 0.1.331

- Compact Android repository overview: remove duplicate title and irrelevant single-row filter; separate GitHub navigation and Launchpad packaging, keep primary routes directly accessible and expose secondary GitHub functions through an explicit expandable control. Existing request and target contracts unchanged. QML interaction regression added; CI and device acceptance pending.

## 0.1.330

- Open the existing package status and provenance review directly from observed PPA recipe mappings on desktop and Android. Preserve exact owner, recipe and archive; local plans do not imply an observed publication. No new reader, writer or automatic package scan. CI and device acceptance pending.

## 0.1.329

- Show HEAD commit timestamps in branch lists, newest first by default, with oldest-first and alphabetical sorting on Android and desktop. One bounded read-only GraphQL request per authenticated REST branch page, deduplicated by exact SHA; no per-branch fan-out. Unknown dates remain available as branches and are sorted last. Pagination remains page-local; CI and runtime acceptance pending.

## 0.1.328

- Edit desired per-repository packaging targets directly in desktop and Android GitHub repository workspaces, using the existing local project PackageExpectation storage. Preserve unrelated repository rules; offer existing project creation with repository prefilled if no exact membership exists. CI and runtime acceptance pending.

## 0.1.327

- PPA-to-GitHub source and target view on desktop and Android: exact configured daily archive, bounded owner-recipe page and import back-reference checks, unresolved sources retained, separate existing local package expectations. No publication or built-commit claim; no remote mutation. CI and runtime acceptance pending.

## 0.1.326

- Correct the desktop late GitHub-probe regression fixture to include the new start-page owner-label refresh method and assert both calls. No product behavior change apart from the version. Version 0.1.325: Linux and Android CI passed; Windows installer and both runtime smoke tests passed, with one fixture error among 665 regression tests. Retest pending.

## 0.1.325

- Preserve the exact browsed owner on refresh; remove duplicate desktop public-owner field. Open existing associated Launchpad recipes directly from GitHub repository workspaces on desktop and Android, with return navigation and existing import evidence. CI and runtime acceptance pending.

## 0.1.324

- Browse repositories, PPAs and Launchpad projects by owner directly in the provider lists. Preserve login and local project context, add Launchpad list switching, and reuse mobile observed membership choices. Other GitHub owners are public unless an observed mobile organization is accessible to the verified actor. CI and runtime acceptance pending.

## 0.1.323

- Account-oriented Start on desktop and Android: open repositories and PPAs directly, expose Launchpad projects separately, keep existing tools available as secondary actions. Clarify local projects and account context; navigation regressions added. CI and visual acceptance pending.

## 0.1.322

- Correct regression expectations for development-first navigation while retaining package actions; clear standalone repository observations on account/actor change. Return navigation correction included in 0.1.321. CI pending.

## 0.1.321

- Dedicated Launchpad workspace landing page on desktop and Android, direct PPA/recipe/build/project/bug/import/copy navigation; retain package tools. CI and visual acceptance pending.

## 0.1.320

- Android: direct repository workspace, pinned source browsing and pull-request reads using existing shared adapters. Explicit package actions preserved; CI and visual acceptance pending.

## 0.1.319

- Desktop: open repositories directly in a standalone GitHub workspace with source, branches, tags, commits, PRs, issues and Actions; reuse the existing source and command owner. Visual and CI acceptance pending.

## 0.1.318

- Persistent direct GitHub and Launchpad navigation, mobile Projects and Settings entry; existing package-task actions retained under Start. Updated QML navigation regression expectations. Visual and CI acceptance pending.

## 0.1.317

- New desktop start page and simplified Android entry: direct GitHub and Launchpad navigation, projects, activity and settings, with package tasks secondary. Existing project IDE and provider adapters retained. Visual acceptance pending.

## 0.1.316

- Desktop and Android: create Launchpad project bugs with explicit visibility, assign/remove project milestones. PPA creation and milestone support remain open; CI and live/device acceptance pending.

## 0.1.315

- Desktop and Android: authenticated Launchpad bug reads, report edits, task status/importance/assignee, comments with verified readback. Creation and milestone assignment remain open; CI and live/device acceptance pending.

## 0.1.314

- Desktop and Android: native public Launchpad project/PPA bug lists, separate task target/state, details and paged comments. Authenticated reads, writes and live/device acceptance remain open.

## 0.1.313

- Desktop and Android: create/edit repository labels and milestones using native paginated catalogs and verified readback; existing milestone due date may be retained or changed. Catalog deletion and date removal remain open.

## 0.1.312

- Desktop and Android: assign/remove existing labels and assignees, set/clear milestone via native paginated catalogs and verified targeted operations. Catalog CRUD and live acceptance remain open.

## 0.1.311

- Android: native GitHub Issue creation, editing, state and comments through the same shared Core; verified detail readback and back navigation. CI/device/live acceptance pending.

## 0.1.310

- Desktop: GitHub Issues erstellen, bearbeiten, schließen, wieder öffnen und kommentieren; gezielter Readback. Android-Schreibparität und Metadatenverwaltung folgen. CI/Live-Abnahme offen.

## Launchpad Mobile (Entwicklung)

- Logvorschau durchsuchen und kopieren; öffentliche Build-Log-Links kopieren. Gespeicherte GitHub-Anmeldung und Keystore erneut prüfen; gezieltere native Fehlerdiagnose.

- PPA-übergreifendes Build-Dashboard mit expliziter Mehrfachauswahl, gruppenweiser Abfrage, Statusfilter und direktem Build-/Log-Drilldown.

- Mehrfachauswahl veröffentlichter Quellpakete und gemeinsamer Kopierauftrag-Worker mit Einzelresultaten; vollständige Binärdetails im Vergleich und in der Kopierhistorie.

- Serverseitige Paket- und Statusfilter für Binär-Builds/Binärpublikationen wie am Desktop, direkte Buildliste pro PPA; Filter bleiben beim Blättern erhalten.

- Android-Kopf- und Fußnavigation in den automatisch sicheren Inhaltsbereich verschoben; kompakte Navigationsbeschriftungen. Hardwareprüfung nach Build-Freigabe offen.

- Eindeutige APK-Buildidentität und optionale private Testsignierung mit dauerhaftem Maintainer-Schlüssel; keine Veröffentlichung oder automatische Deinstallation.

- Native mobile UI/UX redesign: Übersicht mit Projekten und beobachteter Build-Aktivität, kompakte Karten und Aktionsraster, echte Launchpad-Buildzähler, Icon-Navigation, konsistente Hell-/Dunkel-Farben; Arbeitsbereich nur unter Konten. Keine Änderung der Remote-Adapter.

- AndroidKeyStore-Integration als Produkt-Build-Kandidat: verschlüsselte kontogetrennte Credential-Dateien, erneute Identitätsprüfung nach Neustart und lokaler Logout. Android-Evidenz noch offen.

- Lokale Projekte bearbeiten, sortieren und entfernen; stabile Identität und kontobezogene Auswahl bleiben erhalten. Keine Remote-Löschung.

- Native Kontenansicht, GitHub-Identitätsprüfung und freigegebene Repositories, gemeinsamer Launchpad-OAuth mit Systembrowser. Zugangsdaten vorläufig nur im Sitzungsspeicher; Keystore/Persistenz und Android-Live-Abnahme offen. Desktop-Version unverändert.

## 0.1.309

- Native GitHub-Issue-Liste, Details, Kommentare, Labels, Zuweisungen und Meilensteine für Desktop und Android. Pull Requests werden getrennt behandelt; API-Pagination bleibt erhalten.

## 0.1.308

- Android: Check Runs, Fehlerannotationen, Run-Artefakte, ZIP-Export mit SHA-256-Anzeige, gezielter Job-Neustart, ältere Ausführungsversuche und Run-Vergleich über gemeinsame Core-Adapter. Geräteabnahme offen.

## 0.1.307

- Vergleich konkreter GitHub-Actions-Runs und früherer Ausführungsversuche: Job-Ergebnisse, Dauer, Delta und Schritte mit eindeutiger Zuordnung und gekennzeichneten Teilansichten.

## 0.1.306

- Gezielter Neustart ausgewählter GitHub-Actions-Jobs über bestehende Jobliste; exakter Versuch und Job werden vor dem Auftrag erneut geprüft. GitHub-Annahme wird nicht als abgeschlossene Ausführung angezeigt.

## 0.1.305

- Nativer ZIP-Export ausgewählter GitHub-Actions-Artefakte mit erneuter Identitätsprüfung und SHA-256-Vergleich, sofern GitHub einen Digest liefert. Bestehende Zieldatei bleibt bei Fehlern erhalten.

## 0.1.304

- Native Check Runs und Fehlerannotation-Details am ausgewählten Git-Commit; Workflow-Run-Artefakte mit Größe, Ablaufdatum und Digest. Pagination und Rücknavigation über vorhandene Owner. CI/Live-Abnahme offen.

## 0.1.303

- Android: gemeinsamer Zurück-Verlauf für Hauptbereiche und API-Ansichten mit tatsächlicher Herkunft. Desktop: Build-Details bleiben beim Öffnen eines Logs erhalten; eigenständige Logs erhalten einen Rückweg zu den Build-Details.

## 0.1.302

- Zurück-Verlauf innerhalb des Debian-Editors für Dateien, Quilt-/Quellansicht, Serien und Build-/Log-/Analyseausgaben. Lokale Entwürfe bleiben erhalten; globale Navigation verwendet den Editor-Verlauf zuerst.

## 0.1.301

- Globaler Zurück-Button und Alt+Links für Ressourcenansichten, Projektregisterkarten und GitHub-Unteransichten; offene Entwürfe bleiben erhalten. GitHub-Seitenwechsel eindeutig beschriftet. CI/visuelle Abnahme offen.

## 0.1.300

- Kompakte linke Projekt-Navigation: ein einzelnes Projekt belegt nur eine Zeile, Ressourcen folgen direkt und erhalten die verbleibende Höhe. Dateibaum bleibt integriert, lange Listen scrollbar. Windows-Abnahme offen.

## 0.1.299

- Ausgehende Pull Requests direkt aus bestätigter Fork-/Upstream-Beziehung; native bestätigte PR-Details und optionaler GitHub-Link. Einzeilige Inline-Kommentare auf tatsächlich geladenen Diff-Zeilen mit Commit-/Datei-/Positions-Readback. CI/Live-Abnahme offen.

## 0.1.298

- Native Pull Requests erstellen, allgemeine Kommentare und Reviews verfassen sowie Merge/Squash/Rebase aus dem GitHub-Arbeitsbereich. Bestehende GitHub-Identität und Worker, zielbezogener Readback; CI/Live-Abnahme offen.

## 0.1.297

- Direkter nativer GitHub-Arbeitsbereich aus dem Projektinspektor auch ohne bestätigte PPA-/Rezeptzuordnung. Repository-Übersicht ohne unbelegten Paketbau, gemeinsame Quell-/Historien-/Upstream-/PR-Navigation, bestehende PPA-Einrichtung und Repository-Verwaltung bleiben erreichbar.

## 0.1.296

- Native Pull-Request-Ansicht im GitHub-Quellbrowser: offene/geschlossene PRs, Details, Draft-/Merge-Zustand, Dateien/Diffs, Reviews, allgemeine und Inline-Kommentare. Paginierte Leseoperationen und PR-Head-/Base-Abgleich; Schreibaktionen folgen separat.

## 0.1.295

- GitHub-Upstream-Vergleich für Forks: bestätigte parent/source-Beziehungen, tatsächlicher Upstream-Standardbranch, gepinnter Commit-Vergleich mit getrennten Upstream-/Fork-Commitzahlen und verfügbaren Dateidiffs. Rein lesend, keine automatische Synchronisierung oder Patchlöschung.

## 0.1.294

- GitHub-Quellbrowser um paginierte Branch-/Tag-Auswahl und gerichtete Commit-Vergleiche mit Ahead/Behind, Status und verfügbaren Dateidiffs erweitert. Auswahl bleibt unveränderlich am gelieferten SHA; keine Branch- oder Rezeptänderung.

## 0.1.293

- Native lesende GitHub-Quellansicht im Paketarbeitsbereich: gepinnter Commit, Verzeichnisse, UTF-8-Textdateien mit Blob-Prüfsumme, seitenweise Commit-Historie, Commit-Dateien und verfügbare Textdiffs. Vorhandener REST-/Credential-/Tree-Owner; keine Änderung von Entwürfen oder Repository-Inhalten.

## 0.1.292

- Direkte DEB-Inspektion veröffentlichter PPA-Binärdateien: exakte Quellpublikation, Auswahl von Binärpaket/Version/Architektur, vorhandener Download- und SHA256-Nachweis, gemeinsame lokale/remote Archivinspektion ohne Installation. Lokaler Dateizugriff bleibt unabhängig.

## 0.1.291

- Erste integrierte DEB-Inspektion für lokal ausgewählte Paketdateien: tatsächliche Control-Metadaten, Dateiliste, Modi, Größen und Steuerdateien/Skriptnamen. Lesender bestehender Worker, kein Entpacken auf das Dateisystem und keine Installation/Skriptausführung. Lokale Herkunft nicht als PPA-Publikation ausgegeben.

## 0.1.290

- Gemeinsame horizontale Paketnavigation über Übersicht, Debian-Quelle, Patches und beobachtete Build-/Log-Arbeitsflächen. Aktiver Abschnitt wird aus der sichtbaren Arbeitsfläche abgeleitet; exakte Paketidentität und vorhandene Editorentwürfe bleiben erhalten. DEB-Inspektion noch ausstehend.

## 0.1.289

- Rechter IDE-Paketinspektor zeigt deklarierte Debian-Metadaten, Changelog-Version, Binärpakete sowie getrennte Build- und Laufzeitabhängigkeiten aus geladenen Paketdateien. Lokale Änderungen ausdrücklich als unveröffentlichter Entwurf; keine Auflösung von Abhängigkeiten oder Verwechslung mit der PPA-Version.

## 0.1.288

- Build-Details, Buildlog und Reparaturanalyse werden für das exakt beobachtete Paket-/Buildziel als native Tabs im unteren Debian-/Quilt-Editorbereich angezeigt. Bestehende Aktionen und Kontextprüfung bleiben erhalten; bei Kontextverlust werden die Ausgaben geschlossen.

## 0.1.287

- Gemeinsamer nativer Projekt-/Dateibaum in der linken IDE-Navigation: bestätigtes Repository, Debian-Ordner, Patchdateien, lokale Änderungsmarkierung und nicht geladene Dateien. Dateiwechsel nutzt den vorhandenen Editor; keine zusätzliche Remote-Abfrage. Quilt-Aktionen und Entwürfe bleiben erhalten.

## 0.1.286

- Windows-Regression: Qt-Navigationsfenster nach jedem Test vollständig freigeben, unveränderte globale Qt-Palette/Stylesheet nicht erneut anwenden und alle Testlaufzeiten ausgeben. Bestehende Tests und CI-Zeitlimit unverändert; Windows-Nachweis ausstehend.

## 0.1.285

- Quilt-Arbeitsfläche mit echter Patch-Tabelle (Reihenfolge, Dateiname, vorhandene Description-/Subject-Angabe, aktiver/deaktivierter Series-Zustand) und kompakter Aktionsleiste. Auswahl bleibt über lokale Änderungen erhalten; keine unbelegten Patch-Prüfergebnisse.

## 0.1.284

- Dunkles Windows-Mockup: Debian-Dateinavigation links, Quilt-Verwaltung über nebeneinander angeordnetem Editor und permanent sichtbarer Diff-Vorschau, Prüf-/Ausgabebereich unten und Paketinspektor rechts. Lokale Diff-Vorschau begrenzt und klar vom geprüften Gesamtdiff getrennt. Bestehende Commit- und Build-Owner unverändert.

## 0.1.283

- Korrigiert den Lebenszyklus eingebetteter Arbeitsflächen: auch ausgeblendete Paketstatus-, Build-, Log- und Analyse-Tabs werden beim Projektwechsel oder Ersetzen explizit entfernt und verworfen. Lokale Rezept-/Daily-Entwürfe bleiben beim Projektwechsel erhalten. Regression für verdeckte Registerkarten ergänzt.

## 0.1.282

- Paketübersicht: korrekte Architektur-/Statusprojektion der beobachteten Binärbuilds, Übersetzungs-XML korrigiert, veraltete Beobachtungen ausdrücklich gekennzeichnet und direkte Navigation zu beobachteten Binärbuilds ergänzt.

## 0.1.281

- Windows-Design nach bestätigtem hellem Mockup: eigene Paketübersicht mit Breadcrumb, Paketkopf, Version/Status, horizontalen Bereichen, Informations-/Statuskarten, Schnellaktionen und beobachteten Builds. Vorhandene Paketliste und exakte Zielidentität bleiben erhalten; keine erfundenen Metadaten oder Buildhistorie.

## 0.1.280

- Desktop-Redesign: Daily-/Ubuntu-Konfiguration und projektbezogener manueller Reparaturstatus integriert. Rezept- und Daily-Entwürfe können nebeneinander bestehen und bleiben beim Projektwechsel erhalten. Keine Änderung der automatischen Reparatursteuerung; kontextfremde Build-/Log-Ergebnisse werden nicht geöffnet.

## 0.1.279

- Desktop-Redesign: Rezeptbearbeitung, projektbezogene Builddetails und Reparaturanalyse als integrierte Arbeitsflächen. Bestehende Remote-Aktionen und Bestätigungsdialoge bleiben erhalten; Rezeptentwurf bleibt bei Kontextwechsel erhalten, projektbezogene Analyse/Builddetails werden geschlossen. Keine neue Remote-Logik.

## 0.1.278

- Korrigiert die verbliebene Dashboard-Layout-Regression: Die Projektnavigation muss sichtbar bleiben und zur persistenten Seitenleiste gehören. Keine Änderung der produktiven Navigation und keine Abschwächung der übrigen Dashboard-Prüfungen.

## 0.1.277

- Desktop-Redesign: erneute Auswahl des aktiven Projekts kehrt aus Ressourcenansichten direkt zur Projektzentrale zurück. Bestehende lokale Projektverwaltung (Bearbeiten, Reihenfolge, Entfernen) kompakt im sichtbaren Verwaltungsmenü der Seitenleiste; keine Remote-Löschaktion.

## 0.1.276

- Desktop-Redesign: persistente Projektnavigation auch in PPA-, Rezept-, Build- und GitHub-Ansichten. Projektauswahl führt direkt zur Projektzentrale, Ressourcen bleiben eindeutig an bestehende Konto-/Projektidentitäten gebunden. Aktualisierte Layout-Regression prüft die neue Seitenleiste statt der früheren Projektkacheln.

## 0.1.275

- Desktop-Redesign: Paketstatus als integrierte Arbeitsfläche mit vier getrennt belegten Import-/Build-/Publikationsphasen, vorhandener Historie/Rezept-/Binärpublikationsnavigation und optionalen technischen Details. Kontextbezogene, eindeutige Paketaktionen statt doppelter Schaltflächen. Gemeinsame native Gestaltung für Hell/Dunkel, Tabellen, Eingabefelder und Dialoge.

## 0.1.274

- Desktop-Redesign: der vorhandene Debian-/Quilt-Editor und projektbezogene Buildlogs öffnen sich als Arbeitsflächen im Projekt statt separater Fenster. Integrierte Dateiliste, Quilt-Reihenfolge, Texteditor und seitliche Diff-Vorschau; Kontextwechsel erhält lokale Entwürfe ohne Übernahme alter Review-Autorität. Buildlog-Suche, klassische/optionale KI-Reparaturanalyse und bestehende Remote-Owner bleiben erhalten.

## 0.1.273

- Desktop-Redesign: kompakte Projektnavigation in der linken Seitenleiste, Master-Detail-Arbeitsbereich für Projektpakete. Statt Aktionsbuttons in jeder Tabellenzeile zeigt die Auswahl ihren Paketstatus, Ziel, Version, Quelle und passende Aktionen im rechten Inspektor. Paketketten und Aktivität bleiben direkt erreichbar. Helles/dunkles Farbschema mit gemeinsamem Navigationsstil. Vorhandene Worker, Status- und Schreibowner unverändert.

## 0.1.272

- Quilt-Plattformkorrektur: gemeinsame Quilt-Module in Android-APK-Staging übernehmen; explizite Hinweise auf Kontextkonflikte, nicht aktive geänderte Patchdateien und den flachen UI-Umfang. Offscreen- und APK-Staging-Regressionen ergänzt.

## 0.1.271

- WF.4: neue reguläre .patch/.diff-Dateien aus eingefügtem Unified Diff in einer vorhandenen series-Datei anlegen. Gemeinsamer geprüfter Mehrdatei-Commit mit frischem Nachweis der fehlenden Datei. Begrenzte exakte Quilt-Anwendungsprüfung auf dem bestätigten Rezept-Quellstand einschließlich lokaler Änderungen; Konflikt/fehlende Evidenz als Hinweis, kein zusätzlicher Commit-Gate und kein Buildversprechen.

## 0.1.270

- WF.4: direkt sichtbare Quilt-Patchliste im nativen Debian-Editor für vorhandene series-Dateien. Reihenfolge ändern, Einträge aktivieren/deaktivieren, vorhandene Patchdateien hinzufügen und direkt bearbeiten; Kommentare und Optionen bleiben erhalten. Gemeinsamer Review/Commit/Import/Build unverändert. Neue Patchdateien und exakte Upstream-Konfliktprüfung folgen separat.

## 0.1.269

- WF.4: nativer Debian-Texteditor direkt aus der Desktop-Paketübersicht für ein bestätigtes einfaches Basisrezept. Mehrdatei-Bearbeitung mit Dateiliste, exakten Git-Preimages und Modi, Diff und vorhandener gemeinsamer Draft-Validierung; bestehender Commit-/RepairCycle-Owner für Commit und optionalen Import/Build. Begrenzter Umfang bestehender regulärer UTF-8-LF-Dateien, keine Dateilöschung, kein neuer Schreibtransport. Korrektur des Stale-Log-Fehlerpfads aus 0.1.268.

## 0.1.268

- WF.4: vorhandenes konto-/GitHub-Akteur-bezogenes Reparaturjournal ergänzt um gehashte konkrete Fehlersignatur, Buildtyp/Architektur, ursprünglichen Build und Änderungsfingerabdruck. Nur bestätigte Veröffentlichung und ein erneut unabhängig geprüfter, exakt passender Kandidat werden als bekannte Korrektur in der vorhandenen Desktop-/Android-Reparaturansicht gekennzeichnet. Keine Speicherung roher Logs/Patches, kein neuer Schreibpfad, keine ungeprüfte Wiederanwendung. Frühere Belege ohne Signatur bleiben einsehbar, zählen aber nicht als Treffer.

## 0.1.267

- Desktop-Bedienkorrektur: Projektübersicht mit Statuszahlen, kompakter Filterzeile und direkt sichtbaren Registern Pakete, Paketketten, Aktivität und Paket einrichten. Paketkettenplanung mit PPA-/Ubuntu-Auswahl, visueller Vorschau und expliziter Übernahme direkt im Projekt, ohne Vorabprüfungsdialog. Gespeicherte Build-Reihenfolge als interaktiver Abhängigkeitsgraph mit realen Statusbelegen, Fortschritt, direkter Automatik-/Reparatursteuerung und optionaler Liste. Aktivität nutzt vorhandenes Auftragszentrum eingebettet; technische Details standardmäßig geschlossen. Kein neuer Backend-Owner.

## 0.1.266

- Android: bestehender Aktivitätsbereich als Auftragszentrum mit gespeicherten Paketketten, Einrichtungsaufträgen, Build-Aktivität und Reparaturjournal. Gemeinsame Kettenprüfung, manuelle Schritte, sitzungsgebundene automatische Ausführung, Fehleranalyse und bestätigte Reparaturübernahme. Vorhandener Setup-Takt und Command-Worker teilen die begrenzten Auftragsprüfungen; Reparaturbelege nach Neustart lesend verfolgen; vorhandene Quellkorrekturen und Rezeptzweigwechsel über bestehenden Owner übernehmen, bestätigte Reparatur in begrenztem gemeinsamen RepairCycle automatisch fortsetzen. Keine neue Android-Background-Schreibautorität.

## 0.1.265

- Desktop-Paketketten: fehlgeschlagenen exakten Build aus dem Auftragszentrum in der bestehenden Reparaturanalyse öffnen. Nach bestätigter Reparaturveröffentlichung den korrigierten Quellstand und gegebenenfalls den Rezeptzweig in den bestehenden Plan übernehmen; neue begrenzte Vorabprüfung der bisherigen Ziele und aktualisierte Abhängigkeitsreihenfolge vor ausdrücklicher Übernahme. Unveränderte Ziele bleiben erhalten; automatische Fortsetzung muss für den geänderten Plan erneut bestätigt werden.

## 0.1.264

- Desktop-Auftragszentrum: ausdrücklich bestätigte automatische Paketkettenausführung mit exakten Rezept-/SHA-/PPA-/Serien-Zielen. Bestehender Hintergrundtakt und Worker prüfen Veröffentlichung der Vorgänger und lösen höchstens einen konkreten Import- oder Buildschritt pro Durchlauf aus. Bereits belegte Aufträge werden beobachtet; geänderte Ziele, fehlgeschlagene Builds und ungewisse Schreibfehler halten die Automatik an. Letzte Beobachtungen bleiben gespeichert; nach Neustart keine automatische Schreibfreigabe. Manuelle Einzelschritte weiterhin verfügbar.

## 0.1.263

- Desktop-Paketketten: lokalen Ausführungsplan aktivieren, pausieren und fortsetzen; letzte Prüfergebnisse und unbestätigte Einzelschritte über Neustart erhalten. Exakte Import-, Build-, Einrichtungs- und Reparaturbelege zuordnen. Nach frischer Prüfung einen konkreten Import- oder Buildschritt ausdrücklich bestätigen; bestehender Schreibowner und Belege verhindern Wiederholung ungewisser Aufträge. Keine automatische Ausführung beim Neustart oder Aktivieren.

## 0.1.262

- Desktop-Auftragszentrum: modeless Übersicht vorhandener kontobezogener Einrichtungsaufträge, Reparaturbelege, gespeicherter Paketketten und beobachteter laufender/fehlgeschlagener Projektziele. Filter, konkrete Statusbelege und vorhandene Fortsetzungs-/Pausenaktionen; keine neue Ausführungswarteschlange. Desktop-Vorabprüfung kann einen lokalen Paketkettenvorschlag speichern/ersetzen und über den bestehenden lesenden Kettencheck erneut prüfen. Keine automatische Mutation aus dem Plan.

## 0.1.261

- Desktop-Reparaturverfolgung: Schließen des Fortschrittsfensters unterbricht nicht mehr die bestätigte automatische Fortsetzung. Exakte Reparaturziele werden kontobezogen gespeichert und nach Neustart ausschließlich lesend überwacht; ungewisse Schreibaufträge werden nicht automatisch wiederholt. Reparaturen über die Statusleiste erneut öffnen, prüfen oder pausieren. Beobachtete Statuswechsel aktualisieren die betroffene Projektquelle gezielt; optionale bestehende Desktop-Benachrichtigungen bei Veröffentlichung und erneutem Fehler. Paketverfolgung für bekannte laufende Projektziele standardmäßig 60 Sekunden, bisherige explizite Einstellungen bleiben erhalten.

## 0.1.260

- Desktop-Reparatur: verständliche Bestätigung für vorhandene Korrekturen, Rezeptzweigwechsel und neue GitHub-Commits. Ziel-PPA, Rezept, ausgewählte Ubuntu-Serie und alle durch Rezeptänderungen betroffenen Serien bleiben sichtbar. Technische Belege einschließlich vollständiger Diffs sind aufklappbar. Vorhandener Fix ist als Empfehlung hervorgehoben, Reparatur des bisherigen Zweigs als Alternative. Bestehende Schreib- und Fortschrittslogik unverändert.

## 0.1.259

- Desktop-Reparaturfortschritt: verständliche Schritte von Rezept und Import über angenommenen Bauauftrag bis zur bestätigten Veröffentlichung. Wartende Builder und unbestätigte Aufträge werden ausdrücklich unterschieden. Technische Belege standardmäßig eingeklappt. Nach bestätigter Veröffentlichung gezielte Aktualisierung der betroffenen GitHub-Quelle in der aktiven Projektübersicht.

## 0.1.258

- Desktop-Reparatur: klare Hauptaktion „Korrektur vorbereiten“, kompakter Problemdialog, verständlicher Ausgang der Analyse und technische Belege aufklappbar. Vorhandene Korrekturen, vorbereitete Änderungen und nicht bestätigte Lösungen werden unterschieden. Auch klassische geprüfte Korrekturen können bei vollständig belegtem Ziel nach expliziter kombinierter Bestätigung den bestehenden Import-/Build-Zyklus nutzen.

## 0.1.257

- Erster Paketkettenplan: Vorabprüfung als lokalen Vorschlag mit Quellstand, Rezept, PPA, Ubuntu-Ziel und Abhängigkeiten speichern; unter Aktivität erneut öffnen. Explizite Paketstandsprüfung erkennt Veröffentlichung, geänderten Plan und wartende direkte Abhängigkeiten. Kein automatischer Bauauftrag; ein gespeicherter Plan pro Konto.

## 0.1.256

- Bauprobleme direkt aus der aktuellen Projekt-Buildansicht untersuchen. Bestehende klassische Logdiagnose erklärt erkannte Probleme und nächste Schritte; technische Belege bleiben aufklappbar. Ohne bestätigte gemeinsame Quellidentität keine Zusammenfassung zu einem gemeinsamen Reparaturfall. Vorhandener Log- und Analysepfad bleibt zuständig.

## 0.1.255

- Android-Aktivität: direkte Übersicht aktueller Builds über alle ausdrücklich hinterlegten Projekt-PPAs, auch bei verschiedenen Eigentümern. Für andere PPAs steht derselbe Einstieg aus der geladenen Archivliste zur Verfügung. Bestehende Versionsgruppierung blendet überholte Bauversuche aus; Teilbeobachtungen werden nicht als vollständige Zähler dargestellt. Statusfilter, Builddetails und Fehlerprotokolle nutzen vorhandene Navigation. Historische Ansicht bleibt getrennt.

## 0.1.254

- Android: fertig geprüfte Pakete, ihre bekannten Builddetails und Fehlerprotokolle während einer Sammelprüfung öffnen. Ausstehende Prüfungen werden abgebrochen, neue Abfragen bleiben sequenziell. Zurück zeigt die bereits geladene Paketliste mit bisherigen Beobachtungen ohne erneuten Inventurabruf; erneute Prüfung vor neuen Paketaktionen.

## 0.1.253

- Paket-Sammelprüfung: vollständigen Rezeptbestand eines Kontos innerhalb derselben Prüfung einmal lesen und wiederverwenden. Unvollständige Inventuren werden nicht wiederverwendet; Import-, Quell- und Zielprüfung bleiben unverändert.
- Laufzeit pro geprüftem Paket als Debug-Diagnose erfassen, ohne Konto- oder Repositorynamen. Neue CI-Cache-/Retry-Konfiguration aus dem vorherigen Infrastrukturcommit wird regulär erprobt.

## 0.1.252

- Android-Build: fehlende Host-Werkzeuge autopoint/gettext für die native XZ-Kompressionsbibliothek ergänzt. Benutzerführung und Paketprüfung aus 0.1.251 unverändert.

## 0.1.251

- Android-Paketkarten erklären zuerst den beobachteten Zustand, die Wirkung der nächsten Aktion und wann ein Problem analysiert werden sollte. Technische Build-/Commit-/Versionsbelege unter Details, Aktionszeile vor den Belegen; Zielauswahl bleibt erhalten.
- Android-Quellpaketprüfung: optionale native p4a-Rezepte liblzma/libbz2 für Debian-Archive ergänzt. Interne Lesefehler nicht als Paketbaufehler ausgeben; fehlendes Modul in technischen Details, native Codec-Diagnose ohne Funktionssperre. Geräteabnahme offen.

## 0.1.250

- Android-Updates: Ein erfolgreicher ARM64-Build bleibt bei ausschließlich fehlgeschlagenem x86-64-Build verfügbar, wenn gemeinsame Host-Regressionen erfolgreich und der davon abhängige Emulator übersprungen sind. Exakte Job-/Run-/Commit-Identität wird vor Auswahl und Download bestätigt. Signatur-, Paket-, Versions-, Archiv- und SHA256-Prüfungen bleiben unverändert.

## 0.1.249

- Paketvergleich: bereits im selben Lesevorgang geladene Rezept-, Import- und Kontodaten wiederverwenden. Eine anonyme Launchpad-Sitzung pro sequenzieller Sammelprüfung; DNS-Fehler beim Öffnen einmal wiederholen, nach erneutem DNS-Fehler keine weiteren Sitzungsstarts in derselben Prüfung. Neue Einzel-/Sammelprüfung bleibt möglich. Android zeigt bei unbestätigter Quelle den Rezeptnamen mit eindeutigem Hinweis. Geräte-/Live-DNS-Abnahme offen.

## 0.1.248

- Android-Aktivität zeigt Buildstatus-Einstieg, bestehende Überwachung und Paketierungsaufträge zuerst. Launchpad-Verwaltung separat aufklappbar. Startseite trennt tatsächliche lokale Projektprofile von zuletzt geladenen GitHub-/Launchpad-Ressourcen.

## 0.1.247

- Android: Paketprüfung ersetzt nicht mehr den beobachteten Aufgabenstatus. Veraltete Updates separat kenntlich; wartende und laufende Karten ohne redundanten deaktivierten Aktionsbutton. Mobile Regression für neue Paketphasen korrigiert.

## 0.1.246

- Paket-Zieldetails auf Desktop und Android zeigen vier getrennte verständliche Phasen: Git-Import, letzter Quellpaketbau, Binärpaketbau zum aktuellen Quellstand und Veröffentlichung. Erfolgreicher Build wird nicht als aktuelle Veröffentlichung ausgegeben. Technische Belege bleiben separat.

## 0.1.245

- Eindeutige beobachtete Buildfehler öffnen auf Android und Desktop direkt das vorhandene Fehlerprotokoll, nicht zuerst technische Paketierungsanalyse oder Zielauswahl. Mehrdeutige Fälle bleiben auswählbar. Aufgabenansicht prüft nur sichtbare Paketstände; Rückkehr aus Details nutzt vorhandenen Bestand und erhält Aufgabenfilter.

## 0.1.244

- Android-Aufgaben der Startseite öffnen den bereits geladenen eigenen Rezeptbestand direkt, auch Treffer jenseits der ersten Seite. Teilbestand bleibt gekennzeichnet, normale Seitennavigation und expliziter Refresh bleiben erreichbar. Desktop behält zuletzt bekannte Fehler- und Buildzähler bei Abruffehlern und zeigt Uploadablehnungen auch in der Vorschau.

## 0.1.243

- Startseitenzähler und mobile Paketfilter verwenden dieselbe Aufgabenklassifikation. Veraltete Updates und aktuelle Paketstände werden erneut zu prüfen; zuletzt bekannte Buildfehler und laufende Builds bleiben gleichzeitig auffindbar. Keine zusätzliche Provider-Abfrage oder neue Schreibberechtigung.

## 0.1.242

- Android-Host-Testfixture an die vorhandene Paketlisten-Unterscheidung angepasst; Regression prüft zusätzlich den Erhalt eines bekannten Uploadproblems bei unvollständiger Prüfung und HTTP 504. Keine Änderung der Produktlogik.

## 0.1.241

- Ein laufender Rezept-Build verdeckt die letzte tatsächlich beobachtete Quellpaket-Ablehnung nicht mehr, auch bei leerem Cache. Android erhält beide exakten Build-Referenzen zur getrennten Statusanzeige und Fehlerdiagnose; Desktop-Aufgabenfilter verwenden denselben Beleg.

## 0.1.240

- Bekannte Uploadprobleme bleiben bei unvollständigen Folgeprüfungen und laufenden Builds sichtbar. Nur konkrete neuere gegenteilige Buildbelege entfernen den Hinweis, nicht ein veränderter Updatezustand.

## 0.1.239

- Letzte beobachtete Quellpaket-Ablehnung bleibt neben verfügbaren Updates auch nach Neuladen des Statuscaches sichtbar. Startseitenzähler und mobile Problemfilter berücksichtigen die unabhängige Beobachtung; ohne aktuelle exakte Buildbelege wird eine erneute Prüfung angeboten. Keine automatische Reparatur.

## 0.1.238

- Verständliche klassische Fehlerdiagnose für bereits erkannte Compiler-, Linker-, Abhängigkeits-, Patch-, Test-, Chroot-, Upload- und Installationsfehler. Desktop und Android zeigen konkrete nächste Prüfschritte vor technischen Belegen, Rohlog und Export. Unbekannte Ursachen werden nicht geraten; Rezeptversionsaktion bleibt auf belegte Upload-Kollisionen begrenzt.

## 0.1.237

- Aufgabenorientierter Einstieg auf Android: Probleme, Updates, laufende Builds und ungeprüfte Paketstände vor den Repository-Einstiegen. Direkte Filteraktionen, sichtbarer Umfang des geladenen Rezeptbestands und verständliche Hinweise bei leeren Problem-/Updatefiltern. Desktop-Projektansicht: anklickbare Aufgabenfilter mit Anzahl statt reiner Statuszählung. Bestehende Navigation, Datenquellen und Schreibowner unverändert.

## 0.1.236

- Direkter nächster Schritt beim belegten Quellpaket-Versionskonflikt: Android öffnet das exakt beobachtete Rezept zur Versionsprüfung; Desktop-Projektfehler öffnen bei vorhandenem Upload-Log zuerst die verständliche Ablehnungsdiagnose statt der technischen Paketierungsanalyse. Rezeptänderungen bleiben bewusst separat. Korrektur der Multi-Ziel-Regression: simulierter Uploadfehler in anderem Ubuntu-Ziel als der später geprüfte laufende Build.

## 0.1.235

- Eindeutige Upload-Ablehnung: Ursache und nächster Schritt aus dem tatsächlich gelesenen Protokoll stehen auf Desktop und Android vor den technischen Details. Originalprotokoll aufklappbar; bei Orig-Tarball-Kollision getrennte Upstream-Versions-/Wiederverwendungsberatung. QML-Regressionsfixture verwendet einen frischen Prüfzeitpunkt statt eines abgelaufenen statischen Datums.

## 0.1.234

- Aufgabenorientierte Paketübersicht: ein beobachteter letzter Quellpaket-Uploadfehler bleibt gleichzeitig mit einem verfügbaren Update sichtbar. Gemeinsame fachliche Beobachtung, getrennte Problem-/Updatefilter, klare Zielserie und PPA, direkter Ursachen-Einstieg. Desktop-Projektwerkzeuge standardmäßig eingeklappt. Keine neuen Provider-Reads oder Schreibaktionen.

## 0.1.233

- Android: Paketliste und konkrete Paketaktionen zuerst; Projektwerkzeuge standardmäßig eingeklappt, Sammelaktualisierung bei Einzelpaketen nicht im Vordergrund, erledigte Sammelprüfung ausgeblendet. Letzten beobachteten Quellpaket-Uploadfehler je Ziel direkt anzeigen und vorhandenes Ablehnungsprotokoll öffnen. Buildverlauf kompakt, technische Felder aufklappbar. Klassische Logdiagnose erkennt explizite Launchpad-Dateikollision und erklärt betroffene Datei und neue Versionsidentität (DE/EN). Keine automatische Reparatur oder zusätzliche API-Abfrage durch Darstellung.

## 0.1.232

- Builddiagnose: Bei fehlgeschlagenem Upload bevorzugen Listen, Builddetails und Fehlerbelege das von Launchpad gelieferte Upload-Protokoll; sonst bisheriges Build-Protokoll mit Fallback. Android-Buildstatus nach Ubuntu-Version mit kompakten PPA-Namen, klarer Publikationsaussage, zusammengefasster fehlender Architekturabdeckung und direkter Navigation zu beobachteten Uploadfehlern. Keine zusätzlichen Reads durch Darstellung.

## 0.1.231

- WF.2: isolierter CI-Diagnose-Regressionstest bindet den HTTP-Mock vor Erzeugung des Getters; kein echter Netzwerkaufruf mit Testtoken. Virtuelle-Provider-Regression unterscheidet bestätigte PPA-Architektur von nicht verifizierten Binär-Control-Belegen. Öffentlicher Live-Preflight und Binär-Control-Probe für 0.1.230 tatsächlich PASS; neue CI noch nicht verifiziert.

## 0.1.230

- WF.2: korrigierte kanonische Launchpad-PPA-Identität für Publikationsbelege und Architekturkonfiguration, Tests mit tatsächlicher API-Linkform. Öffentliche Live-Vorabprüfung darf den vorhandenen lesenden CI-Token für bestätigte öffentliche GitHub-Repositories nutzen; App-Anmeldung bleibt unverändert.

## 0.1.229

- Desktop: kompakter Paketstatus mit kontextbezogener Aktion und separaten technischen Belegen. Gemeinsame Paketstatusprojektion für Desktop und Android; Preflight-Übersicht statt Rohtext, mobile offene Abhängigkeiten aufklappbar.

## 0.1.228

- Android: verständliche kompakte Paketstatuskarten pro Ubuntu-Ziel, konkrete nächste Aktion, technische Rohdaten und doppelte Diagnose standardmäßig eingeklappt. PPA-Quellversion und bestätigte Veröffentlichung bleiben getrennt. Bestehende Schreibberechtigungen unverändert.

## 0.1.227

- WF.2: mobile Auswahl einzelner oder bis acht konkreter geprüfter Ziele, exakte Paketstatusnavigation mit erhaltenem Rezept-/Repository-/Branch-/PPA-/Serienkontext und gezieltem Refresh. Live-Preflight früher im bestehenden öffentlichen Diagnoselauf, HTTP-Rate-Limit getrennt anzeigen.

## 0.1.226

- WF.2: nachrangige fremde Architektur nur bei belegtem Multi-Arch: foreign als bedingter Kandidat; architekturunabhängige Binärdatei und Zielpublikation getrennt. Bestehende öffentliche Diagnose prüft zusätzlich echte Binär-Control- und Rezept-Preflight-Belege, ohne Remote-Mutation oder Pflicht-Gate.

## 0.1.225

- WF.2: Build-Depends-/Build-Conflicts-Felder behalten ihren jeweiligen Build-Zielkontext; exakte Konfliktpublikationen sind Hinweise, keine installierten Konflikte. Nachrangige Alternativen und unbekannte Architekturkontexte ausdrücklich kennzeichnen; konkrete Publikationslinks in Befunden.

## 0.1.224

- WF.0/1/2: optionale Desktop-KI-Erklärung des bereits vorliegenden Preflights und KI-Zusammenfassung klassischer Fehlergruppen über vorhandenen ChatGPT-Plan-/Codex-Worker. Kein erneuter Providerabruf der klassischen Daten, keine GitHub-Tools oder Patch-/Schreibübergabe. Klassische Ergebnisse bleiben bei KI-Fehler erhalten.

## 0.1.223

- WF.1: mobiler klassischer Buildfehlervergleich über denselben Kandidaten- und Gruppierungsowner wie am Desktop, aktuelle exakte Publikationsbelege und Buildnavigation; sichtbare KI-Hinweise für Zusammenfassung und Preflight bei fehlender mobiler Laufzeit.

## 0.1.222

- WF.2: gemeinsame statische Rezeptprüfung für bis zu drei explizite, disjunkte `nest`-/`nest-part`-Komponenten. Exakte Git- und Importbelege, keine Rezept-Ausführung; überlappende, verschachtelte oder Merge-/Run-Kompositionen bleiben unbekannt.

## 0.1.221

- WF.2: begrenzte tatsächliche virtuelle Provides aus SHA256-/größenverifiziertem Control exakt beobachteter Binärpublikationen, einschließlich bereitgestellter Version und belegtem Multi-Arch: allowed. Keine globale Suche, keine Paketausführung, fehlende Metadaten/Kompressionsunterstützung ausdrücklich unbekannt.

## 0.1.220

- WF.2: mobile grafische Knoten/Kanten zusätzlich zur Schichtliste, exakte beobachtete Build-/Architektur-Links und Qt-Dialogeigenschaft bereinigt. Gemeinsame Debian-Auswertung kennt übliche Ubuntu-Architekturwildcards und Profilformeln; Multi-Arch- und Profilkandidaten bei fehlender Laufzeitinformation ausdrücklich bedingt, keine APT-Garantie.

## 0.1.219

- WF.2: Android-Vorabprüfung und nativer geschichteter Abhängigkeitsgraph aus gemeinsamem Preflight-Worker; explizite sichtbare Auswahl bis acht geprüfte Ziele, Belege und offene Beziehungen, direkte bestehende Paket-/Rezept-/Build-Navigation. Kein KI- oder Build-Gate. CI und Geräteabnahme offen.

## 0.1.218

- WF.2: nativer grafischer Abhängigkeitsgraph mit gerichteten Kanten, Build-Schichten, Zyklen und ungeklärten Zielen. Auswahl eines exakten PPA-/Serienziels führt zu Paketstatus, Rezept und Build-Historie; vollständige Textbelege bleiben separat erreichbar.

## 0.1.217

- WF.2: Preflight für genau ein explizites nest-part debian/debian mit separatem Packaging-Branch oder -Repository. Rezept-/Zielidentität, beide GitHub-Commits, Packaging-Import-Ref und gepinnte Debian-Dateien prüfen; keine Rezept-Ausführung.
- Regression virtueller Abhängigkeiten prüft die exakte Verbraucheridentität statt eine positionsabhängige offene Meldung.

## 0.1.216

- WF.2: Publikationsbelege getrennt nach konfigurierter Architektur; einfache positive und negative Debian-Architekturlisten, Alternativen und Versionsbedingungen. Wildcards, Multi-Arch, Profile und APT-Auflösung bleiben ungeklärt.
- Deklarierte virtuelle Provides aus gepinntem debian/control als unverbindliche Graphkandidaten, keine abgeleiteten Pflichtkanten oder Publikationsgarantie.
- Android-QML-Regression: Matrix-Popup über eigenen Content-Item-Baum prüfen, unveränderte Filter-Assertions.

## 0.1.215

- WF.2: begrenzte lesende Binärpublikationsprüfung im Ziel-PPA, Ubuntu-Hauptarchiv und bis zu zwei konfigurierten PPA-Abhängigkeiten; Debian-Versionsrelationen und Alternativen mit konkreten Versions-/Architektur-/Pocket-Belegen. Keine APT- oder Build-Garantie; virtuelle Pakete und Profil-/Architekturqualifier bleiben offen.
- Android-Kompatibilitätsmatrix: numerisches ListView-Modell wie in der bestehenden Paketliste, separat gebundene Zeilendaten; unveränderte Vier-Ziel-Regression wartet auf Modellaktualisierung.

## 0.1.214

- Projektinterner Abhängigkeitsgraph und vorgeschlagene Build-Reihenfolge aus bestehenden Preflight-Berichten; Zyklen, mögliche Versionskonflikte und ungeklärte Abhängigkeiten sichtbar.
- GitHub-Lesebelege innerhalb eines Prüflaufs wiederverwenden; Android-QML-Kompatibilitätsfehler korrigiert.

## 0.1.213

- Klassische Build-Vorabprüfung im Projekt-Cockpit für ausgewählte Rezeptziele mit gepinntem GitHub-Dateistand, Debian-Metadaten und sichtbaren Prüfgrenzen. Keine KI oder Pflichtprüfung.

## 0.1.212

- Mobile Kompatibilitätsmatrix mit lokalen PPA-, Ubuntu- und Aufgabenfiltern, beobachteten Architektur-Builds und direkter Buildnavigation.

## 0.1.211

- Klassischer Vergleich konkreter Buildfehlermeldungen mit Gruppen pro exaktem Quell- und Zielkontext, einzelnen Builddetails und sichtbaren Prüfgrenzen.
- Android-Paketkarten zeigen beobachtete Architektur-Builds mit tatsächlichem Status und Details, fehlende Architekturabdeckung bleibt unbestätigt.

## 0.1.210

- Projekt-Kompatibilitätsmatrix für beobachtete Architektur-Builds je PPA und Ubuntu-Serie, mit direktem Einstieg in vorhandene Builddetails. Keine zusätzlichen API-Abfragen.
- Publikationsstatus an vorhandenen observed-Vertrag angepasst; exakter erfolgreicher Binärstand hat Vorrang vor früherem Rezeptfehler.

## 0.1.209

- Projekt-Cockpit mit Aufgabenübersicht, lokalem Status-, PPA-, Ubuntu- und Textfilter sowie Zeitpunkt des letzten Prüfversuchs. Bestehende Paketaktionen bleiben erhalten, keine KI-Abhängigkeit.
- Zwei Desktop-Regressionsfälle aus 0.1.208 korrigiert.

## 0.1.208

- Eigener klassischer Paketvorlagen-Einstellungsreiter, deutsche und englische Kennzeichnung der optionalen KI-Aktionen, sichtbare Hinweise auf die noch fehlende Android-KI-Laufzeit in Log- und Paketierungsansicht.

## 0.1.207

- Klassische Builddiagnose und Paketvorlagensuche standardmäßig ohne KI; zusätzliche KI-Aktionen bleiben sichtbar und führen bei fehlender Einrichtung zu den optionalen KI-Einstellungen.
- Klassische Vorlagenpräferenzen getrennt von ChatGPT/Codex-Einstellungen. Roadmap LPD.WF für Projekt-Cockpit, Preflight, Paketketten, Reparaturwissen, Upstream, Releases und optionale KI.

## 0.1.206

- Codex kann im bestehenden ChatGPT-Plan-Thread bei Bedarf gezielt Branches, Commit-Historie, Verzeichnisse, verifizierte Textdateien und Commit-Vergleiche des belegten öffentlichen GitHub-Repositories abrufen. Begrenzte lesende Dynamic Tools über vorhandenen GitHub-Adapter; keine Tokenweitergabe, keine Schreibfähigkeit oder zusätzlichen Provider. Abfrageübersicht im bestehenden Analyse-/Paketierungsdialog; Reparatur-Preimages und Bestätigung unverändert.

## 0.1.205

- Vorhandene bekannte Compiler-/Linker-Build-Depends-Korrekturen auch im aktuellen Rezept-HEAD und alternativen Nachfolger-Branches erkennen. Nur die exakt bereits hergeleitete Control-Änderung ist für den alternativen Branch zulässig; alle übrigen Debian-Einträge müssen unverändert sein. Kein zusätzlicher Codex-Aufruf bei bestätigtem Kandidaten; Abhängigkeitsauflösung und Build bleiben zu prüfen.

## 0.1.204

- Vorhandene Fehlerkorrektur in einem neueren Branch: exakte fehlende Dateien, Vorwärtsvergleich und identischer vollständiger debian/-Baum. Explizite Rezeptumstellung mit scrollbarem Vorher-Nachher-Vergleich, allen betroffenen Zielserien und unverändertem Versionsmuster/Daily-Ziel. Bestehender Recipe-Text-Owner mit erneuter Identitätsprüfung und Readback; danach bestehender Import-/Build-/Publikationszyklus. Alternative Wiederherstellung bleibt verfügbar. Geänderte Debian-Bäume und komplexe Rezeptkompositionen werden nicht automatisch umgestellt.

## 0.1.203

- Reparaturanalyse verwendet die bestehende aktuelle Buildprojektion für das exakte Binärziel. Neuer erfolgreicher Stand beendet die Altfehleranalyse vor Log-/KI-Abruf; erfolgreiche Builds sind kein Publikationsnachweis. Geprüfte vorhandene Quellen und Originaldatei-Wiederherstellung benötigen keinen Codex-Aufruf. Aktueller Quellstand als primäre Desktop-Aktion.

## 0.1.202

- Reparatur-Commit-Bestätigung mit scrollbarem vollständigem Diff, sichtbaren Zielinformationen und festen Aktionsbuttons statt bildschirmhoher QMessageBox. Abbruch bleibt Standard; Konto und laufende Aufträge nach Bestätigung erneut prüfen.

## 0.1.201

- Fehlende Installationsdateien auch außerhalb des GitHub-Default-Branches suchen: bis zu drei tatsächlich gelistete alternative Nachfolger, bevorzugt main, alle Pfade aus einem bestätigten Checkout. Historische vollständige Manifest-SHAs über Git-Data-Commit-Endpoint lesen; fehlgeschlagene Abrufe mit Repository, SHA, Phase und HTTP-Status anzeigen.

## 0.1.200

- Originaldatei-Wiederherstellung auch auf bestätigtem neuerem Rezept-HEAD möglich, wenn die betroffenen Installationsregeln unverändert sind. Bereits vorhandene Dateien bleiben unverändert; divergierende Zweige oder geänderte Deklarationen werden nicht mit alten Reparaturen überschrieben.

## 0.1.199

- Geprüfte Wiederherstellung nachweislich fehlender Installationsdateien aus Originalblobs desselben öffentlichen Repositories, einschließlich Git-Dateimodus, als gemeinsamer bestätigbarer Reparaturcommit. Ist der tatsächliche Rezeptzweig bereits weiter und enthält alle Dateien, expliziter Neubau des vorhandenen Quellstands ohne GitHub-Commit über bestehenden Reparaturzyklus. Keine Anwendung bei unklarer Zuordnung oder nicht unterstützter Komposition.

## 0.1.198

- Bei fehlenden Installationsdateien im rekonstruierten Quellpaket liest die bestehende Reparaturanalyse die exakten Pfade im gepinnten Default-Branch des durch das historische Manifest bestätigten öffentlichen GitHub-Repositories. Referenzinhalte für Codex, auch ohne eindeutiges aktuelles Recipe; keine Verwechslung mit editierbaren Zielvorlagen.

## 0.1.197

- Korrektur der Quellrekonstruktion bei Launchpad-API-Antworten mit Dateimetadaten: URL aus den tatsächlich gelieferten Datensätzen lesen, bestehende DSC-Prüfung beibehalten. Ungültige URL-Datensätze erhalten eine konkrete Diagnose statt TypeError.

## 0.1.196

- Gleichversionige Buildversuche mit fehlendem Erstelldatum bleiben bei unklarer Reihenfolge sichtbar; Multi-PPA-Statusfilter wechselt nicht unbeabsichtigt von aktuellen Builds zur Historie.

## 0.1.195

- Desktop-Builddashboard startet mit aktuellen Paketversionen je PPA, Ubuntu-Serie und Architektur; Debian-Versionsvergleich vor Statusfilter. Historische Fehler hinter umschaltbarer Buildhistorie, aktuelle Fehlerzähler bei vollständiger Beobachtung. Begrenzte Abfrage bis 250 Builds je PPA, Teilansicht und unbekannte Zähler bei unvollständiger Zuordnung. Einzel-PPA, fremde PPA und PPA-Gruppen verwenden denselben Owner.

## 0.1.194

- Fehlende oder nicht lesbare Buildlogs beenden die Reparaturanalyse nicht mehr vorzeitig. Exaktes Quellpaket und Konfiguration weiter prüfen; ein verfügbares Fehlerlog eines anderen Builds derselben Quellpublikation nur als KI-Hinweis nutzen. Direkter Einstieg in vorhandene Builddetails mit explizitem Retry. Keine automatische Korrektur ohne eigenen Fehlerbeleg.

## 0.1.193

- Direkte Binary-Build-Reparatur mit eindeutiger Recipe-Zuordnung aus dem verifizierten Quellmanifest; bei einem bestätigten Folgefehler automatisch nächste Fehleranalyse, weiterhin explizite Commit-Bestätigung und Versuchslimit. CI/Live-Abnahme offen.

## 0.1.192

- KI-Reparatur für eindeutig belegte Binary-Builds mit genau einer separaten `nest-part`-Packaging-Komponente; Import und Veröffentlichung müssen den reparierten Packaging-Commit und unveränderten Basiscommit nachweisen. Laufende Reparaturprüfung abbrechbar. CI/Live-Abnahme offen.

## 0.1.191

- Bestätigte KI-Reparatur mit anschließender automatischer, begrenzter Import-/Build-/Publikationsbeobachtung im Reparaturdialog. Ein Import und ein Build je Versuch, keine blinde Wiederholung; erneute Korrektur nur für beobachteten Fehler des reparierten Quellstands und nach neuer Bestätigung. Maximal drei Versuche, anhaltbar. CI und Live-Abnahme offen.

## 0.1.190

- Geprüfte KI-Reparatur bestehender Debian- und Quelldateien für eindeutig zugeordnete einfache Recipes, auch bei Binary-Builds mit DSC-/Manifest-/Quilt-Nachweis. Gemeinsamer bestätigter Mehrdateien-Commit und vorhandener Import-/Build-Folgeablauf; erneute Reparatur direkt aus dem fehlgeschlagenen Folgebuild. CI und Live-Abnahme offen.

## 0.1.189

- KI-Paketierungsentwurf gegen den exakten GitHub-Dateibaum prüfen, konkrete Dateien/Diff und Launchpad-Ziel anzeigen, nach Nutzerbestätigung als Multi-Datei-Commit übernehmen. Anschließend den normalen Paketierungsplan neu prüfen und zur Build-Bestätigung anzeigen. Keine ungeprüfte Übernahme; neue Debian rules werden ausführbar.

## 0.1.188

- Paketvorlagen: automatische Abfrage der öffentlichen Launchpad-PPA-Suche als Kandidatenquelle, anschließend exakte Publikationsprüfung per API. Bevorzugte PPAs und GitHub-Vorlagen sowie Codex-Entwurf bleiben erhalten. Begrenzte Suche und Fehler werden ausgewiesen; keine Vollständigkeitsgarantie.

## 0.1.187

- Paketassistent: konfigurierbare öffentliche GitHub-Paketierungsvorlagen (Seahawk/yaVDR als Startwert), exakte Branch-Commits, Upstream-/Lizenzhinweise und Paketierungsdateien. Bei aktivierter ChatGPT-Integration wird aus dem ausgewählten öffentlichen Quellstand und den Vorlagentreffern ein KI-Paketierungsentwurf im bestehenden Assistenten angezeigt; kein automatischer Commit oder Build.

## 0.1.186

- Paketvorlagen: bevorzugte Launchpad-Konten und einzelne PPAs in den KI-Einstellungen bearbeitbar. Historische Quellpublikationen als Rückfall, ausgewählte tatsächliche Paketdateien und Buildbelege, Upstream-Hinweise. Kompakte Vorlagenansicht im vorhandenen Assistenten und Link zur globalen PPA-Websuche. Keine automatische Übernahme oder KI-Paketerstellung.

## 0.1.185

- Paketassistent: bei fehlender direkter Debian-Paketierung automatisch nach gleichnamigen veröffentlichten Quellpaketen in Ubuntu und für VDR in bevorzugten Seahawk-/yaVDR-PPAs suchen. Kandidaten und Suchgrenzen anzeigen; noch keine Vorlagenübernahme oder globale PPA-Suche.

## 0.1.184

- Erste optionale ChatGPT-/Codex-Anbindung für Windows/Linux: offizielle Anmeldung für lokale Open-Source-Clients, native Credential-Ablage, ChatGPT-Plan-Provider ohne API-Key-Fallback, isolierte App-Server-Reparaturvorschläge im vorhandenen Reparaturablauf. KI-Patches zunächst ungeprüft kopierbar, nicht automatisch committet. Zusatzcredits in ChatGPT-Nutzungseinstellungen deaktivieren; Codex CLI muss installiert sein. Korrigiert außerdem zwei veraltete Desktop-Testfixtures aus 0.1.183.

## 0.1.183

- Desktop: fehlgeschlagene Builds direkt aus Projekt- und Build-Dashboard reparieren, ohne vorgeschaltetes Logfenster. Fehlerdetails zeigen konkrete Logbelege bzw. fehlende Logs, statt nur Status. Paketkette im Projekt als Details/Paketstatus bezeichnet; fehlgeschlagene Details öffnen die Reparaturanalyse.

## 0.1.182

- Windows/Linux: direkter Reparaturbutton oben im Launchpad-Buildlog, unabhängig von erkannten Fehlerklassen. Vorhandene Analyse und bestätigter Reparaturablauf bleiben erhalten; wenn keine automatische Übernahme möglich ist, wird dies im Ergebnis angezeigt.

## 0.1.181

- Quellpaketdiagnose: tatsächliche Quilt-series aus dem geprüften Debian-Archiv (Ubuntu-/Debian-Variante nur bei bekanntem Ziel) in Reihenfolge als exakte Unified-Textdiffs rekonstruieren, einschließlich Datei-Erzeugung und -Löschung. Vorher-/Nachher-Zustände getrennt, kein zweiter Archivdownload. Bei nicht unterstützten Patchformaten, Kontext/Offsets, Links oder fehlendem Patch keine erfolgreiche Rekonstruktion behaupten; bereits geprüfte Archivbelege erhalten. Keine dpkg-source-Ausführung, Build-Reproduktion oder automatische Reparatur.

## 0.1.180

- Quellpaketdiagnose: veröffentlichte DSC-Identität und SHA-256/Größen aller deklarierten Dateien prüfen. Native und Quilt-Archive einschließlich zusätzlicher Orig-Komponenten begrenzt zu einem logischen Quellbaum vor Quilt zusammenführen; ausgewählte Pfade und Texte ohne Plattenextraktion anzeigen. Abweichende Prüfsummen nicht als verifizierte Quelle verwenden. Keine Signaturprüfung, tatsächliche Quilt-Anwendung oder Build-Reproduktion.

## 0.1.179

- Paketierungsanalyse: eindeutig einem fehlgeschlagenen Binär-Build zugeordnete veröffentlichte Debian-/Native-Quellarchive direkt und begrenzt lesen, auch ohne aktuelles Recipe. Historisches Recipe-Manifest, Changelog, ausgewählte Paketdateien und exakte Install-/Quilt-series-Verweise anzeigen; archivierte Texte mit bestätigtem GitHub-Basisstand vergleichen. Keine vollständige Orig-/Quilt-Rekonstruktion, keine Prüfsummenvalidierung und keine automatische Reparatur zusammengesetzter Quellen.

## 0.1.178

- Paketierungsanalyse: zusätzliche VDR-Header und exakt fehlende Linker-Bibliotheken (ssl, crypto, sqlite3, z) als vorsichtige Build-Depends-Kandidaten; keine Ableitung aus undefinierten Symbolen. Paketbezogene .install-Dateien, wörtliche Pfadverweise, VDR-ABI-Deklarationen, benannte Quilt-Patches/series, Changelog-Version und aktuelle zusammengesetzte Recipe-Anweisungen mit belegten Dateilinks prüfen. Keine automatische Entfernung von Installations- oder Patch-Einträgen, keine ABI- oder Versionsänderung auf Verdacht.

## 0.1.177

- Android: gemeinsamer GitHub-Lesekontext in beiden Analysepfaden; lokalen Import entfernt, der den Reparaturstatus-Dispatch überschattete.

## 0.1.176

- Reparaturkreislauf: bestätigten GitHub-Commit mit dem ursprünglichen Recipe-/PPA-/Serienziel verbinden. Expliziter Import-/Build-Auftrag über bestehende Paketaktualisierung, Statusansicht mit Auftragsbeleg, Quellmanifest, Binär-Build und Publikationsnachweis sowie erneuter Logdiagnose. Kein automatischer Retry oder neuer Schreibauftrag allein durch Statusprüfung.

## 0.1.175

- Paketierungsanalyse: konkreten Vorschlag gegen den aktuellen Recipe-Zielbranch prüfen, Repository und HEAD verifizieren und nach ausdrücklicher Bestätigung ausschließlich debian/control committen. GitHubs createCommitOnBranch prüft expectedHeadOid atomar; Readback, kein automatisches Wiederholen, kein Import oder Build. Zusammengesetzte Rezepte und Binär-Builds bleiben kopierbare Vorschläge.

## 0.1.174

- Paketierungsanalyse: kopierbarer Unified Diff als ausdrücklich nicht angewandter Vorschlag für bekannte fehlende Header (VDR, OpenSSL, SQLite) und noch nicht deklarierte Build-Abhängigkeiten im belegten Basis-Commit. Bestehende Versionseinschränkungen bleiben erhalten; komplexe oder bereits deklarierte Abhängigkeiten werden nicht verändert.
- Windows-Navigationstest an die beobachtete Buildidentität angepasst.

## 0.1.173

- Buildlog: explizite lesende Paketierungsanalyse auf Desktop und Android. Tatsächlicher Build, aktuelle PPA-Konfiguration, begrenzte Paketveröffentlichungsprüfung und bei bestätigter Provenienz commitgenaue GitHub-Dateien mit Beleglinks. Keine automatischen Änderungen oder vollständige APT-Auflösung.

## 0.1.172

- Buildlog: aufklappbare, deutsch-/englischsprachige Reparaturhinweise für alle zehn erkannten Fehlerklassen. Direkter Sprung zur beobachteten Logstelle; vorhandene Projekt-/Build-/PPA-Navigation bleibt erhalten. Keine ungeprüften GitHub-Dateilinks oder automatischen Reparaturen.

## 0.1.171

- Buildlog: präzisere Linker-Erkennung mit Werkzeug-/Objektkontext; Warnungen und bloße Zitate werden nicht als undefined-reference-Fehler gewertet. APT-Paketpräfixe und pytest-Fehler bei der Testsammlung zusätzlich erfasst.

## 0.1.170

- Buildlog: zusätzliche regelbasierte Diagnose für Build-Depends, Compiler, Linker, Quilt/patch, VDR-ABI, APT, Tests, Chroot und Upload. Konkrete Logzeilen und Originaltext bleiben sichtbar; Desktop und Android, DE/EN.

## 0.1.169

- Desktop: Quellpakete und Rezepte lokal auf der geladenen Seite suchen; Suchfilter bei gleicher Abfrage erhalten, ausgeblendete Auswahl verwerfen. Aktualisierung neben der Suche, PPA-Erstellung nur über + PPA; Einstellungen und Paketaktionen unverändert erreichbar.

## 0.1.168

- Buildlog: konkrete Diagnose fatal fehlender Packaging-Dateien mit Anzahl und Pfaden; direkter Original-Buildlog auf Desktop und Android. Keine zusätzlichen Abfragen oder automatischen Reparaturen.

## 0.1.167

- Desktop: Binär-Builds und Binärpakete mit kompakter PPA-Auswahl, eine Aktualisierung direkt bei den Filtern; PPA-Verwaltung unter PPAs / Pakete. Bestehende Filter, PPA-Auswahl und Buildlog-Aktionen bleiben erhalten.

## 0.1.166

- Desktop: Dashboard-Filter bleibt beim Aktualisieren aktiv; Statusfarben auch in verknüpften PPAs. Navigationstest auf sichtbares Projektressourcen-Menü und Übersicht angepasst, fremde PPA ohne Kontowechsel weiterhin geprüft.

## 0.1.165

- Desktop: globale Schnellbuttons entfernt, Arbeitsbereich und Paketaktionen klar getrennt. Dashboard mit kompakter PPA-Auswahl, Buildfiltern für die geladene Seite und eigener Aktualisierung; Projektverwaltung in Übersicht.

## 0.1.164

- Desktop: direkter Buildlog pro Build-Zeile in Dashboard und Buildlisten; ohne bekannte Log-URL Builddetails erneut prüfen. Kein geratener Link.

## 0.1.163

- Desktop: manuell gespeicherte Spaltenbreiten exakt erhalten, übrige Spalten flexibel; Qt-Lebensdauerfehler beim Schließen der Tabelle korrigiert.

## 0.1.162

- Desktop: Ergebnislisten nutzen freie Fensterbreite für lange Namen und Versionen; kompakte Statusspalten, größere Zeilen, manuelle Spaltenpräferenzen bleiben erhalten.

## 0.1.161

- Desktop: GitHub-Lade-, Leer- und Fehlerzustände im Inhaltsbereich, keine alten Quellpaket-Spalten. Repository-Auswahlaktionen kompakt im Menü.

## 0.1.160

- Automatische Einrichtung: erste Builds für ausgewählte Ubuntu-Serien standardmäßig anfordern (Windows/Linux/Android), weiterhin abwählbar. Bestehende Aufträge unverändert; vorhandene Builds werden vom bestehenden Backend berücksichtigt.

## 0.1.159

- Windows: Pakete, Paket einrichten und Aufträge in getrennten Reitern. Repository-Auswahl nur bei Bedarf, Paketübersicht wieder im Vordergrund.
- Keine Änderung am Einrichtungsbackend; Android-Gerätefehler weiterhin offen.

## 0.1.158

- Android: laufende Paketprüfung mit tatsächlichen Prüfschritten, Fortschritt und Abbruch sichtbar; letzter Paketstand bleibt vom Abfragestatus getrennt.
- Unvollständige Paketprüfungen zeigen vorhandene konkrete Diagnose. Keine zusätzlichen Netzwerkanfragen.

## 0.1.157

- Android: Paket einrichten / fortsetzen statt manueller Launchpad-Pfad im normalen Ablauf. Bei bereits bestätigten, laufenden Aufträgen direkt deren Status und Wiederaufnahme anzeigen; andernfalls bestehenden Einrichtungsassistenten verwenden.
- Manuelle Zuordnung und manueller Assistent nur unter Repository-Werkzeugen; unvollständige Zuordnung verhindert die lesende Einrichtung nicht. Unveränderte Bestätigungs- und Readback-Regeln.

## 0.1.156

- Android: Position des Update-Buttons über laufende und abgeschlossene Updateprüfung sichern; manuelles Scrollen bleibt möglich. Echter Klick und wiederholte Suche mit vorhandenem Kandidaten in QML-Regression.
- Paketkarten: tatsächlicher beobachteter Buildstatus, separater Publikationsstand, direkter Status-/Log-Einstieg zum beobachteten Build; keine geratenen Buildlinks oder Veröffentlichung aus Bauerfolg.
- CI/Geräteabnahme offen. 0.1.155 Android ARM64 Maven Central HTTP 429, Host/x86_64 PASS.

## 0.1.155

- Phase A: Aufgeklappte Paket- und Auftragsdetails an die tatsächliche Identität der aktuellen Ansicht binden, statt an wiederverwendete ListView-Karten. Filterwechsel und Wiedererscheinen behalten den Zustand; neue Ansichten beginnen eingeklappt. Aktionsrevisionen unverändert.
- QML-Regression für Filterwechsel, Isolation zwischen Karten und Kontextwechsel erweitert. CI und Geräteabnahme für 0.1.155 offen.

## 0.1.154

- Phase A: Detailkarten behalten ihre Identität bei erneutem Lesen derselben Ansicht; Aktionsrevisionen bleiben unverändert streng geprüft. Automatische Setup-Lesefehler separat auf der Auftragsseite statt in fremden Ansichten.
- Keine irreführende Leerlistenmeldung bei bewusst ausgeblendeten technischen Builddetails. QML-Regression ergänzt. CI und Geräteabnahme offen.

## 0.1.153

- Phase A: Android-Aktualisierungssymbol und Paketierungsschritt-Symbole als lokale Vektorgrafiken statt plattformabhängiger Schriftzeichen.
- Builddetails: kompakter Status mit echter PPA, Serie, Architektur und Dauer; vollständige technische Felder aufklappbar, direkter Logzugang bleibt erhalten.
- Automatischer Paketierungs-Poll ohne generischen Auftragsbalken; Detailzustand derselben Auftrags-ID bleibt bei Readback-Revision erhalten. Keine Änderung der Schreibautorisierung.
- 0.1.152 Host/QML-Regression sowie Windows/Linux PASS; APK/Emulator separat. Neue Regression/CI/Geräteabnahme offen.

## 0.1.152

- Android: QML-Parserfehler im Paketierungsstatus korrigiert (Schrittname import als String statt unquotiertem Schlüssel).
- 0.1.151 Windows/Linux PASS, Android Host FAIL (QML-Start), beide APK-Builds PASS, Emulator FAIL (JNI_OnLoad); neue CI und Geräteabnahme offen. Keine Änderung der Update-Freigabe.

## 0.1.151

- Android: Konten- und Update-Einstellungen in eigenem stabilen Scrollbereich statt dynamischem ListView-Kopf. Statusänderungen sollen die Position nicht zurücksetzen; Navigation in andere Ansichten bleibt unverändert.
- QML-Regression für laufende Updateprüfung und beide Ergebnisse (kein Update / Update verfügbar), einschließlich Scrollposition. CI/Gerät offen.

## 0.1.150

- Android: Buildlog direkt im Kopf der Builddetails öffnen, ohne zum technischen Log-Eintrag scrollen zu müssen. Fehlender Log ausdrücklich angezeigt.
- Logansicht: zentrale Kopieraktion für den geladenen Logtext, Link kopieren und vollständigen Log speichern weiterhin verfügbar. Begrenzte Vorschau eindeutig gekennzeichnet.
- Contract- und QML-Zwischenablage-Regressionen ergänzt; CI/Gerät offen.

## 0.1.149

- Android-Paketliste: bestätigte GitHub-Quelle als Kartenüberschrift, tatsächliche Ziel-PPA und Ubuntu-Serien darunter. Rezeptname in Details; bei noch nicht bestätigter Quelle ausdrücklich als Rezept gekennzeichneter Identifikator.
- Suche berücksichtigt Quelle, Rezept und PPA; Aktionen bleiben an unveränderte Rezeptidentität gebunden. Keine Namensheuristik, keine zusätzlichen Remote-Abfragen. Neue QML-Regression; CI offen.

## 0.1.148

- Android: Paketierungsaufträge mit hervorgehobenem Zustand, Schritt-für-Schritt-Fortschritt und Fortschrittsbalken. Unbestätigte Schreibvorgänge gelb, bestätigte Schritte grün; Buildanforderung ist kein Bauerfolg. Technische Links auf Wunsch.
- Eigene Überschriften für Paketierungsseiten, keine generische Filterzeile und kein irreführendes „Öffentliche Daten“. Laufender Auftrag mit sichtbarem Aktivitätsbalken.
- Projektionstest für unbestätigten Import und Buildbeleg. Keine Änderung der Remote-Schreiblogik; CI und Geräteabnahme offen.

## 0.1.147

- Android: Paketkarten mit mehreren Zielkombinationen auf eine kompakte PPA-/Zielzeile reduziert, vollständige Einzelziele und technische Nachweise nach Aufklappen. Einzelziel mit kompakter beobachteter Versionszeile.
- Projektstatistik und zusätzliche Projektaktionen hinter Weitere Optionen verschoben; primäre Aktionen und Filter bleiben verfügbar.
- QML-Regression für vier Zielkombinationen und Auf-/Zuklappen. 0.1.146 Host/QML PASS; neue CI und Geräteabnahme offen.

## 0.1.146

- Android-Startseite anhand wiedergefundener mobiler Gestaltung neu strukturiert: GitHub/Launchpad-Kacheln, Statuschips, gemeinsame kompakte Projektvorschau, eine Prüfaktion. Lokale Projekte getrennt, Teams/PPAs/weitere Funktionen aufklappbar.
- 0.1.145: Windows/Linux CI PASS, beide Android-APKs und Emulator PASS; Host-QML-Test erwartete noch alten Assistentenaufruf. Erwartung auf tatsächlichen setup_options-Pfad korrigiert. Neue CI und visuelle Abnahme offen.

## 0.1.145

- Android: Dashboard kompakter, bedienbare Statuskacheln, kürzere Vorschauen und aufklappbare Teamoptionen. Doppelte Prüfschaltfläche entfernt.
- Paketkarten: technische Diagnose und vollständige Version/Commits erst in Details; Update-Schaltfläche ohne feste zu kleine Höhe. Automatischer Paketassistent als primäre Einrichtung, manuelle Alternative in Details.
- Gerätefeedback 0.1.144: UI-Abnahme FAIL; Originalmockup-Parität und neue Geräteabnahme offen. 0.1.144 Windows/Linux/Android CI PASS. Neue CI für 0.1.145 noch offen.

## 0.1.144

- LPD.8.DND: Projekt-Dashboard mit GitHub-Quellen, Drag & Drop auf Launchpad/konkrete PPA und gleichwertigem Button. Kompakte Konfiguration und ein bestätigter automatischer Paketierungsplan.
- Gemeinsame Debian-Analyse, direkte bzw. explizit separate Packaging-Branches/Repositories, tatsächliche Projekt-/Import-/Rezeptanlage und optionale erste Builds über vorhandene Adapter.
- Kontogetrenntes Journal in bestehendem Cache, automatische Fortsetzung mit Backoff, Readback ungewisser Schreibvorgänge und atomare Schreibreservierung auch über mehrere Pläne. Keine automatische Löschung.
- Android-/Tablet-Buttonpfad, gemeinsame Auftragsliste und Fortsetzung, bisherige manuelle Assistenten erhalten. Touch-Drag nicht implementiert.
- Neue fokussierte Regressionen; lokale Git-DNS-Auflösung und PySide6 fehlen, Testausführung, CI, Windows/Linux/Android-Runtime und LIVE-LAUNCHPAD für diesen Stand NOT_VERIFIED. Keine produktive Launchpad-Mutation. Koordinierter Testbuild über unveränderte vorhandene Workflows.

## 0.1.143

- Bedarfsgesteuerte PPA-Liste: vorgemerkter Kontobestand bleibt bei einem Ansichtswechsel vor dem Workerstart erneut abrufbar. Mehrfaches Öffnen PPA-abhängiger Ansichten nutzt denselben vorgemerkten bzw. laufenden Bestandsabruf; eine zuletzt gewählte PPA-Ansicht verdrängt nur den nicht mehr benötigten Detailauftrag.
- Zwei Qt-Navigationsregressionen ergänzt. 0.1.142 Windows 48305892722, Linux 48305892987 und Android 48305892784 erfolgreich; Windows-Ready-Artefakt 16286585564 vorhanden. Neue CI und Geräteabnahme offen.

## 0.1.142

- Windows CI 0.1.141 (48302347102): alle 417 Regressionen, Installation, Upgrade 0.1.139 → 0.1.141, Neustart und Profilerhalt PASS; Ready-Marker vorhanden. Abschließender Bericht scheiterte durch PowerShell-Parserfehler (`==`). Da der Updater einen erfolgreichen Workflow verlangt, war die Version nicht erkennbar.
- Fehlerbedingung in einen separaten abschließenden GitHub-Actions-Schritt mit nativem `if` verschoben. Bericht, Installer, Smoke-Tests und Ready-Bedingung bleiben unverändert. Neue CI und Geräteupdate offen.

## 0.1.141

- Windows-Update-Erkennung: Projektquellen-Auswahltest an den bestehenden `resume_wait=False`-Vertrag von 0.1.140 angepasst. Windows 0.1.140 (48294929854): 416/417 Regressionen, Start/Upgrade/Neustart PASS, Ready-Marker übersprungen.
- Windows-Workflow meldet fehlgeschlagene Regressionen nach der getrennten Paketierung und den Smoke-Tests als Fehler statt als Gesamterfolg. Bestehende Update-Freigabebedingung, Artefakte und Installer-Verifikation unverändert. Neue CI und Geräteupdate offen.

## 0.1.140

- Projektstart mit ausgewählten GitHub-Quellen lädt den vollständigen öffentlichen PPA-Kontobestand nicht mehr vorab. Bestehende Launchpad-/GitHub-Anmeldungsprüfung bleibt erhalten; PPA-Liste bei Bedarf in PPA-Ansichten oder explizit über Konten aktualisieren. Kein zusätzlicher Worker und keine parallelen Vollscans.
- Wartender Projektauftrag zeigt den tatsächlich laufenden Worker-Auftrag (Anmeldung, GitHub-Zugang, PPA-Liste, Update usw.), protokolliert die Wartezeit und lässt sich auch vor dem eigentlichen Start abbrechen.
- Regression für Projektstart und bedarfsgesteuerte PPA-Liste ergänzt; Laufzeit auf dem Nutzergerät und CI offen.

## 0.1.139

- Gerätebefund 0.1.137: nach ungefähr 200 s erneute Vollprüfung. Verzögerte GitHub-Verbindungsprobe darf bereits geprüfte Projektquellen bei Wechsel von anonym zu bestätigt nicht zurücksetzen; echte Wechsel eines bestätigten Kontos bleiben getrennt. Startprobe möglichst vor dem automatischen Projektauftrag, erneutes Öffnen desselben beobachteten Projekts ohne Vollscan.
- Aufklappbares kopierbares Prüfprotokoll mit gemessener Schritt-/Gesamtzeit, Worker-Wartezeit, API-Phasen, HTTP-Fehlern und Ergebnissen je Ziel. Lokaler begrenzter Sitzungsspeicher, keine Tokens, Rohlogs oder HTTP-Bodies. Keine neuen Netzwerkabfragen.
- Manifest-Verbindungsaufbau, Antwort und Auswertung getrennt sichtbar. Regressionen für verzögerte Probe und Wiederöffnung. CI/Windows-Live-Abnahme offen.

## 0.1.138

- Windows-Update-Erkennung: zwei seit der kontextbezogenen Buildfehler-Navigation veraltete Desktop-Testfixtures auf den produktiven DashboardBuildContext-Vertrag aktualisiert. Tests prüfen weiterhin exakte Fehlerlog-/Build-Auswahl sowie Projektkontext und dessen Verwerfung bei Projektwechsel.
- Windows 0.1.137 (48291583551): 413 Tests, zwei Fehler in diesen Fixtures; Start und Upgrade/Neustart erfolgreich. Ready-Marker fehlte deshalb trotz grünem Workflow. Keine Änderung der Update-Freigabe, Installer-Verifikation oder Berechtigungen.
- Neue CI/Windows-Live-Abnahme offen.

## 0.1.137

- Projektpaketprüfungen nutzen die bereits verbundene GitHub-Identität für GitHub-Lesezugriffe. Token nur aus vorhandenem Credential-Store im Worker-Kontext; keine Persistenz, keine neue Anmeldung erforderlich. Ohne Verbindung bleibt öffentliche Prüfung möglich.
- GitHub 403 mit erschöpftem Rate-Limit, HTTP 429, 401, 403 und Zeitüberschreitungen konkret unterscheiden und im Dashboard anzeigen.
- Bestätigte Importaktualisierung wird nicht mehr durch einen älteren Recipe-Buildfehler verdeckt. Historie bleibt im Detail erhalten. Gerätebefund vdr-suite-daily: GitHub ahead, 128 Commits, Noble/Resolute, tatsächliche Live-App-Ursache noch offen.
- Regressionen ergänzt; CI/Live-Abnahme offen.

## 0.1.136

- Prüfverlauf zeigt gemessene Dauer des aktuellen Schritts und des gesamten Auftrags einschließlich Wartezeit auf den Worker; Gesamtzeit bleibt nach Abschluss sichtbar. Keine geschätzte Restzeit.
- Projektprüfung übergibt bereits nachgewiesene Basisrepository-/GitHub-Identitäten direkt an vorhandene vollständige Rezeptprüfung. Doppelter vorangestellter Konto-/Rezept-/Repository-/Import-Abruf entfällt bei bekannten Zuordnungen. Alle Identitäts- und Zielprüfungen im eigentlichen Review bleiben bestehen.
- Regression für direkten Vergleich und unveränderte Fehlerfortsetzung ergänzt; CI/Live-Abnahme offen. Konkreter Zeitgewinn noch nicht gemessen.

## 0.1.135

- Gerätefeedback 0.1.134: sichtbarer Projekt-Prüffortschritt 0/N bis N/N; aktive GitHub-Quelle in der Tabelle hervorgehoben, übrige ungeprüfte Auftragsquellen als wartend markiert. Geprüfte Ergebnisse erscheinen weiterhin sofort.
- Konkrete tatsächlich begonnene Leseschritte auch während der initialen Rezeptinventur (Kontoliste, Basisrepository, Importzuordnung), später GitHub-Branch, Import-Ref, PPA/Ubuntu-Ziel, Buildhistorie, Quellmanifest und Binärpublikation. Wartender Worker und Abbruch getrennt.
- Keine zusätzlichen API-Aufrufe oder künstlichen Fortschrittsprozente; Laufzeit auf dem Nutzergerät noch nicht gemessen. Regression ergänzt; CI/Live-Abnahme offen.

## 0.1.134

- Persistenter Build-Auftragsbeleg erhält getrennten aktuellen API-Stand des tatsächlich angeforderten Recipe-Builds: bekannte exakte Beobachtung wiederverwenden, sonst gezielt dessen bestätigten Link lesen. Zielidentität prüfen; ältere Fehler nicht als Ergebnis des neuen Auftrags ausgeben.
- Paketkette öffnet direkt den angeforderten Build über den vorhandenen Detail-/Retry-Pfad. Keine neue Schreiboperation, keine automatische Wiederholung.
- Optionale Verfolgung bleibt bei einem älteren, nicht zugeordneten Fehler aktiv; ein bestätigter Fehler des konkreten Auftrags beendet sie, sofern keine anderen laufenden Vorgänge vorliegen. Regressionen ergänzt; CI/Live-Abnahme offen.

## 0.1.133

- Nach nachgewiesenem aktuellem Quellcommit und erfolgreichen Binär-Builds zusätzlich verwandte tatsächliche Binärpublikationsdatensätze lesen (maximal 200 plus Lookahead). Veröffentlicht, ausstehend und unbestätigt bleiben getrennt; beobachtete Build-Identitäten werden einzeln zugeordnet.
- Dashboard zeigt „Publikation offen“ beziehungsweise „Publikation unbestätigt“ statt grünem Aktualitätsstatus bei fehlendem Publikationsnachweis. Ausstehende Publikationen bleiben in der optionalen Paketverfolgung; Netzfehler ändern nicht den bestätigten Build-Erfolg.
- Der Nachweis erfasst mindestens eine tatsächlich veröffentlichte Binärpublikation je beobachtetem Build, nicht den vollständigen erwarteten Paketbestand. Keine zusätzliche Abfrage für ältere, unbestätigte oder laufende Builds. Regressionen ergänzt; CI/Live-Abnahme offen.

## 0.1.132

- Optionale Paketverfolgung im sichtbaren Projekt-Dashboard (aus/60/120/300 Sekunden). Nur Quellen mit laufenden oder angeforderten Vorgängen und bereits beobachteten Rezeptreferenzen werden zyklisch erneut gelesen, eine Quelle pro Tick.
- Kein erneuter Kontoinventarscan, keine automatischen Import- oder Build-Schreibaufträge. Bei belegten unvollständigen Prüfungen längere Intervalle, bis zu achtfach; keine Überlagerung laufender Aufträge, Dialoge oder anderer Ansichten.
- Auswahl der beobachtbaren Quellen im gemeinsamen Präsentationsmodell; Regression ergänzt. CI und Live-Abnahme offen.

## 0.1.131

- Paketkette direkt je Dashboard-Ziel: GitHub-Commit, Import-Ref, zuletzt beobachteter Recipe-Build, Basiscommit, Quellpublikation und Binär-Build-Nachweis getrennt. Gezielte Nachprüfung, Rezepteditor, Build-Historie und exakte Binärpublikationsliste des eigenen PPA erreichbar.
- Bestehender SQLite-Cache speichert einen Build-Auftragsbeleg pro Konto und exakter Rezept-/Commit-/PPA-/Serienidentität (Rezepttext nur gehasht). Unbestätigter Auftrag und angenommener Auftrag bleiben von bestätigten Remote-Zuständen getrennt; keine automatische Wiederholung oder neue Schreibsperre.
- Binär-Build-Erfolg bleibt von tatsächlicher Binärpublikation getrennt. Keine neuen Netzwerkabfragen im normalen Dashboard. Regressionen ergänzt; CI/Live-Abnahme offen.

## 0.1.130

- Rezepteditor zeigt beim gezielten Laden einen begrenzten lesenden Komponentencheck: Format-/Versionskopf, merge, nest, nest-part, bekannte Launchpad-Repository-/Branch-/Tag-Refs. Wiederholte Refs werden nicht erneut gelesen.
- Externe Quellen, komplexe Revisionsausdrücke, Ausführung, unbekannte Anweisungen und Netzwerkfehler bleiben ausdrücklich unbestätigt. Keine Build-Garantie, kein Ausführen des Rezepttexts, keine neue Dashboard-Inventarprüfung.
- Regressionen ergänzt; CI und Live-Abnahme offen.

## 0.1.129

- Paketassistent übernimmt eindeutige explizite Soll-Rezeptnamen, PPA (exakte API-Identität), Ubuntu-Serien und Branch als Vorschlag; mehrdeutige Rezepte/PPAs werden nicht vorausgewählt. Bestehende Remote-Ziele und Entwürfe haben Vorrang bei der Zielauswahl.
- Soll-Abweichungen beim beobachteten Rezept sind auch bei fehlendem PPA/Ubuntu-Ziel direkt korrigierbar; Rezepteditor öffnet vorhandene Daily-/Serieneinstellungen. Gezielter Readback nach diesen Änderungen; nach Setup-Versuch vorhandenen Discovery-Cache verwerfen.
- Keine neue Remote-Schreiboperation; Regression ergänzt. CI und Live-Abnahme offen.

## 0.1.128

- Dashboard-Fehlerlog enthält beobachteten GitHub-/PPA-/Serien-/Architekturkontext und direkte Aktionen zu Build-Details/Retry, Rezepteditor, GitHub und PPA. Log-Suche springt zu tatsächlichen typischen Fehlerbegriffen; keine automatische Ursachendiagnose.
- Bei nicht abrufbarem Fehlerlog wird einmalig der beobachtete Build-Detaildatensatz geladen. Build-Details bieten einen direkten Log-Einstieg.
- Expliziter Build-Retry/Abbruch nutzt unverändert die vorhandene Launchpad-Operation mit Readback. Im Dashboard folgt die gezielte Nachprüfung der betroffenen Rezeptquelle. Keine neue Remote-Schreiboperation. Regression ergänzt; CI/Live-Gerät offen.

## 0.1.127

- Projekt-Dashboard: vorhandene Sammelaktualisierung direkt erreichbar, bestätigte aktualisierbare Ziele auswählen (bis zu 50 pro Auftrag, vorhandenes Limit), Einzelresultate und anschließende Prüfung nur betroffener Quellen.
- Gezielter Readback bereits beobachteter Rezeptziele ohne erneuten Kontoinventarscan; keine Aussage über neue/unbekannte Zuordnungen. Nach Einrichtung eines Pakets bleibt die vollständige Zuordnungssuche nötig.
- Bei unvollständiger Inventar- oder Rezeptabfrage bleiben vorher beobachtete Ziele als veraltet sichtbar, ohne alte Aktualisierungsfreigabe. Regressionen ergänzt; CI/Live-Gerät offen.

## 0.1.126

- Dashboard: bestätigte Zuordnungslücken öffnen den vorhandenen Paketassistenten direkt mit der ausgewählten GitHub-Identität, ohne vorherige Repository-Ansicht. Unvollständige Prüfungen bieten erneute Prüfung statt Einrichtung; bewusst paketfreie Quellen bleiben unverändert.
- Konkrete Rezeptfehler und Soll-Abweichungen mit beobachtetem Rezept führen direkt zum bestehenden Rezepteditor. Der Buildfehler-Log bleibt unverändert erreichbar.
- Nach Dashboard-Paketaktualisierung, Rezeptänderung oder einem Schreibversuch im Paketassistenten (bei Schließen) erneute Prüfung der betroffenen GitHub-Quelle statt aller Projektquellen. Bestehende Kontoinventarsuche wird dabei noch verwendet.
- Keine neue Launchpad-Schreiboperation. CI und Geräteabnahme offen.

## 0.1.125

- Dashboard: Klick auf Buildfehler öffnet den tatsächlich beobachteten fehlgeschlagenen Rezept- oder Binär-Build-Log; bei mehreren Fehlern gezielte Auswahl, ohne Log die Build-Details. Ohne bestätigte Fehlerreferenz bleibt die Rezept-Historie erreichbar. Der letzte erfolgreiche Build wird nicht als Fehler-Log verwendet.
- Keine zusätzlichen Abrufe während der Projektprüfung; vorhandener Log-Viewer und Worker werden wiederverwendet.

## 0.1.124

- Rezeptdiagnose benennt unbestätigten Basis-, GitHub- oder Launchpad-Import-Ref bzw. PPA-/Ubuntu-Ziel separat. Konkrete Identitätsabweichungen erhalten eigene Meldungen.
- Bei Transportfehlern bleiben bereits gelesene Rezept-/Ubuntu-Ziele und Quellnachweise erhalten; die fehlgeschlagene API-Phase wird genannt. Keine neuen Netzwerkabfragen oder Schreibpfade. Projektkacheln und PPA-Gruppierung unverändert.

## 0.1.123

- Projektprüfung verwendet einen einmaligen begrenzten Rezeptindex pro Auftrag, auch bei Teilfehlern. Keine wiederholten Kontoscans und Standardpfad-Probes pro ausgewählter Quelle. Alle Projektnamen priorisieren passende Basisimporte; Teilnachweise bleiben sichtbar.
- Fortschritt zeigt aktuell geprüfte GitHub-Quelle und Rezept statt nur abgeschlossener Quellen. Netzwerkfehler der gemeinsamen Suche werden für alle betroffenen Quellen als unbestätigt gemeldet. PPA-Gruppierung und Soll-Ist bleiben erhalten.

## 0.1.122

- Optionale lokale Soll-Konfiguration pro Projekt: erwartete Rezept-/PPA-/Ubuntu-Ziele und Branch, bewusst paketfreie GitHub-Quellen. Gefundene bestätigte Ziele können explizit als Vorlage übernommen werden.
- Soll-Ist-Abweichungen unabhängig vom Buildstatus, unvollständige Suche bleibt offen. Keine automatische Änderung an Launchpad. Desktop umgesetzt; Android und Geräteabnahme offen.

## 0.1.121

- Desktop-Projektübersicht nach exakten PPA-Identitäten gruppiert; gefundene Rezept-/PPA-Zähler statt manueller Zuordnungszahlen. Automatische Suche berücksichtigt auch weitere Basisimporte innerhalb des bestehenden begrenzten Rezeptindexes.
- Rezeptname und Ziel bleiben bei Vergleichsfehlern sichtbar. Basis-/Zielprüfung getrennt vom Buildstatus, nie gebaute Ziele und letzte Buildfehler unabhängig vom Aktualisierungsstatus erkennbar. Details/Aktualisieren nutzen die bestehende Paketverwaltung.
- Soll-Konfiguration (gewünschte Branches, zusätzliche Rezeptquellen, erwartete Pakete/Serien) und Android-Umsetzung noch offen. Keine automatische Remote-Änderung.

## 0.1.120

- Desktop-Projektprüfung: neue Quellen während laufender Prüfung starten die aktualisierte Auswahl, ohne die neue Prüfung versehentlich abzubrechen. Schreib-Rückmeldung bleibt im Projekt und löst den erneuten Vergleich aus. Unvollständige Rezeptzuordnung wird nicht als fehlendes Paket interpretiert.

## 0.1.119

- Desktop-Dashboard gemäß handschriftlichem Maintainer-Entwurf: ausschließlich Projektkacheln und gewähltes Projekt. Name-only-Anlage; GitHub-Quellen direkt darunter aus angemeldetem Konto per Checkbox hinzufügen.
- Automatische Rezeptzuordnung für ausgewählte Quellen, unabhängige Prüfung nachgewiesener Rezepte, individuelle anklickbare Paketziele. Bestehende geprüfte Schreibaktion wird wiederverwendet.
- Kontoweite Vorschautabellen sind aus dem normalen Startbereich entfernt; Fachansichten über Navigation erhalten. Mobile Portierung und Geräteabnahme offen.

## 0.1.118

- Desktop-Startseite: leere Projektfläche und Ressourcenleiste entfernt; kompakter Projekt-Einstieg, keine leere Teamtabelle. Alle geladenen Einträge statt Vierer-Vorschau, besser lesbare Tabellen.
- Eigene Paketstände werden direkt auf der Startseite einmal je Sitzung/Kontext für bis zu acht ungeprüfte oder veraltete Rezepte automatisch geprüft. Manueller erneuter Vergleich und Abbruch bleiben direkt erreichbar. Ergebnisse erscheinen einzeln, keine produktive Mutation.
- Projektübergreifende Statusaggregation und vollständiger Mockup-Abgleich weiterhin offen.

## 0.1.117

- Desktop-Projektmenü: bisherige Ressourcenaktionen bleiben direkt erreichbar; globale Projektübersicht und Bearbeiten ergänzen das Menü. Legacy-Owner-Profile öffnen wieder die vorhandene Repository-Navigation.
- Regression für Rückkehr zu Alle Projekte auf die neue Startseite aktualisiert; bestehende Ressourcenaktionstests bleiben erhalten. Update-Freigabe unverändert.

## 0.1.116

- Desktop: vollständige helle/dunkle Qt-Palette mit konsistenter Fusion-Darstellung, explizit kontrastierenden Dashboard-Tabellen, Überschriften, Aktionsbuttons und Statusfarben. Farbwechsel ohne Neuladen der Paketdaten.
- Android: QML-Syntaxfehler der GitHub-Kachel behoben.
- Kontrast-/Theme-Wechsel-Regressionsprüfung ergänzt; visuelle Geräteabnahme offen.

## 0.1.115

- Paketziele zeigen ihren individuellen PPA-/Ubuntu-Status, auch bei gemischten Buildfehlern und verfügbaren Updates. Projektwechsel auf dem Desktop direkt, mobile GitHub-Kachel öffnet eigene öffentliche und private Repositories.
- Desktop-Navigationsleiste und Projektkacheln sowie mobile Projektnavigation an die ausgewählten Mockups angenähert. Native visuelle Abnahme bleibt offen.
- Öffentliche Live-Diagnose: 6 Rezepte, 14 Ziele, 6 aktuell, 5 aktualisierbar, 1 Buildfehler, 2 nicht vollständig nachweisbar. Kein Build ausgelöst.

## 0.1.114

- Android-Regression: Testfixture für bestehende Beobachtungs-/Fehlerbehandlung an den neuen Zuordnungs-Kontext angepasst; gezielte Prüfung des PPA-Zielvertrags ergänzt.
- Separater öffentlicher, rein lesender Paketdiagnose-Workflow verwendet den produktiven Vergleichsadapter mit tatsächlichem Launchpad-Rezeptbestand. Kein Pflicht-Gate und kein Schreibzugriff.

## 0.1.113

- Ausgewählte PPAs begrenzen die Projektrezeptliste auf exakte Archive. Abweichende Rezeptziele werden mit Grund gemeldet. Die projektbezogene Prüfung beginnt mit einem frischen Vergleich und prüft das beobachtete Ziel erneut, bevor eine Aktualisierung möglich ist.
- Android: direkte GitHub-/Launchpad-Wechsel im Projekt; scrollbarer Projektdialog auch auf kleineren Displays.
- PPA-only-Projekte auf Desktop öffnen das eindeutige PPA direkt. Einzelne Ubuntu-Serien weiterhin in vorhandener Zielansicht auswählbar.
- Realer Status und Mockup-Abnahme weiterhin nicht bestätigt.

## 0.1.112

- Projektprofile speichern jetzt explizite eigene Launchpad-Rezeptreferenzen; Projektöffnung verwendet diese direkt, GitHub-Übersicht bleibt separat erreichbar.
- Projektdialoge bieten Rezept- und PPA-Auswahl aus beobachteten Ressourcen. Desktop lädt zusätzlich eigene PPAs ohne Rezepte.
- Fix: Desktop-Rezept-Sammelprüfung liest keine GitHub-Zuordnung mit leerem Repository mehr.
- PPA-Auswahl ist Ressourcen-Navigation, noch kein Filter auf einzelne Ubuntu-Zielserien; Live-/Geräteabnahme offen.

## 0.1.111

- Projektseiten: Statuszähler aus den tatsächlich geladenen Repository-Ergebnissen, erneute automatische Prüfung beim Blättern, synchronisierte Projektwahl. Desktop zeigt bestätigte aktuelle Pakete grün und Buildfehler rot; Importgleichheit bleibt separat.
- APK-Packliste enthält repository_preferences; Modul wird beim mobilen Start importiert.
- Keine Behauptung realer Paketstände oder bestandener Geräteabnahme.

## 0.1.110

- Projektwahl auf Android vor den kontoweiten Übersichten. Projektpaketliste bietet direkten Einstieg in Bearbeiten und Projektressourcen.
- Windows/Linux/Android: explizite, begrenzte mehrseitige GitHub-Inventarliste im Projektdialog; geladene Repositories per Haken auswählen, ohne Paketprüfungen für das ganze Konto.
- Nachweislich bestätigte öffentliche Importzuordnung wird in den vorhandenen kontobezogenen Einstellungen wiederverwendet; jeder Vergleich prüft weiterhin die aktuellen Rezept-/Importreferenzen.
- Nicht verifiziert: reale Paket-Provenienz, vollständige visuelle und Geräteabnahme.

## 0.1.109

- Projektkacheln direkt auf der Startseite; Öffnen führt zur Paketliste der ausgewählten Repositories und startet eine begrenzte automatische Prüfung.
- Exakte Projektmitgliedschaften werden direkt gelesen statt nachträglich eine beliebige Kontoseite zu filtern. Einzelne Lesefehler erscheinen im Seitenhinweis.
- Projektdialog bietet Mehrfachauswahl aus bereits geladenen GitHub-Repositories; manuelle Ergänzungen bleiben möglich.
- Bestehende Paket-/Sammelaktionen bleiben erhalten. Vollständige Kontopagination im Auswahldialog, dauerhafte Rezeptzielzuordnungen und Live-Abnahme stehen noch aus.

## 0.1.108

- Paketprüfung beginnt bei tatsächlich vorhandenen eigenen Rezeptreferenzen statt geratenen Importpfaden. Bis zu drei Rezepte desselben eindeutig zugeordneten Imports werden direkt mit ihren eigenen Zielserien geprüft; mehrdeutige Zuordnungen bleiben auswählbar.
- HTTP-Fehler nach erfolgreich ermitteltem GitHub- und Launchpad-Commit lassen den Importnachweis stehen; unvollständiger Paketstatus bleibt ohne Schreibfreigabe. Der konkrete Lesefehler steht direkt am Ziel.

## 0.1.107

- Android-Dashboard: eigene GitHub-Repositories wieder als direkt auswählbare Zeilen, inklusive freigegebener privater Repositories. Geladene Liste erweiterbar; Alle öffnet die authentifizierte eigene Sammlung. Öffentlicher Einstieg bleibt separat verfügbar.
- Paketliste zeigt Importgleichheit, GitHub- und Launchpad-Commit sowie gebauten Commit/PPA-Version separat. Ein grüner Import-Haken bestätigt ausschließlich den Import, nicht das gebaute Paket.

## 0.1.106

- Android: Beim Öffnen einer persönlichen oder Team-Paketliste werden bis zu drei noch prüfbedürftige Einträge automatisch gelesen. Bestehende bestätigte Cache-Zustände bleiben erhalten; Wiederöffnung innerhalb von 15 Minuten löst im selben Bereich keine weitere automatische Runde aus.
- Automatische Einstiegsprüfung unter den weiteren Optionen abschaltbar. Manuelle Seitenprüfung weiterhin verfügbar; kein automatischer Kontoscan.

## 0.1.105

- Gemeinsame Paketprüfung: auch bei laufendem Build oder fehlendem Git-Import die beobachtete PPA-Quellversion auslesen, ohne Quellarchive herunterzuladen. Nicht nachgewiesene Rezeptzuordnung ausdrücklich markieren.
- Eine bestätigte Quellversion und ein bereits gelesenes Manifest bleiben bei Fehlern der anschließenden Build-Abfrage sichtbar; kein fälschlicher Status „Aktuell“. Alternativen aus debian/control für alle Zielserien berücksichtigen.

## 0.1.104

- Android: Nach bestätigter Benutzeraktion wird der Paketstand der betroffenen Zeilen einmal gezielt erneut gelesen. Letzte Beobachtung bleibt als veraltet sichtbar; die Auftragmeldung bleibt am Paket. Kein zusätzlicher Schreibauftrag.
- Dashboard markiert betroffene zuvor bestätigte Rezept-/Repository-Zustände bis zur neuen Beobachtung als veraltet.

## 0.1.103

- Android: gewählter GitHub-Bereich bleibt bei eingeklappten Optionen sichtbar; echte Rezeptanzahl auf der Launchpad-Kachel. Aktualisierung des persönlichen Auszugs erhält einen zuvor geladenen größeren Bestand.
- UI-Regression prüft das Öffnen der eingeklappten Optionen und die neuen Schnellfilter. APK-Diagnose unterscheidet Python-Quelltext und Bytecode; zusätzlicher Importnachweis beim nativen Start.

## 0.1.102

- Paketprüfung: konkrete fehlerhafte API-Phase anzeigen; temporäre HTTP-502/503/504-Leseabfrage einmal wiederholen, abbrechbar. Keine automatische Wiederholung von Schreiboperationen.
- Android: Suchfeld vor Verwaltungsoptionen, kompakte Seitenfilter mit tatsächlich geladenen Anzahlen, Details neben der Paketaktion, Build-Historie in Details.

## 0.1.101

- Fehlgeschlagene Paketprüfung behält den letzten bekannten Stand mit Veraltet-Kennzeichnung; Fehler separat am betroffenen Paket, keine alte Schreibfreigabe.
- Verifizierte Rezeptzustände aus dem GitHub-Vergleich werden anhand der tatsächlichen Recipe-ID in der persönlichen Paketübersicht und im bestehenden öffentlichen Cache wiederverwendet.

## 0.1.100

- Android: fehlendes Paketmodul package_overview.py in die APK-Packliste aufgenommen. Die bisherige APK konnte deshalb persönliche Zusammenfassungen und Team-/Rezeptvorschauen nicht auswerten, obwohl Host-Tests bestanden. Direkter Import beim Start und zusätzlicher diagnostischer APK-Inhaltsnachweis.
- Android: zwei kompakte Einstiegskacheln, Übersicht aller vier Statusgruppen, kleinere Repository-Zeilen und sichtbare Statusinformationen vor den Aktionen. Paketprüfung benennt GitHub-Quellstand, Launchpad-Import und PPA-Build ausdrücklich.

## 0.1.99

- Android: Paketstatus als eigenständige sichtbare Zeile, einschließlich ungeprüft, veraltet/aktualisierbar, aktueller Stand und Fehlergrund. Vergleichsfehler am betroffenen Repository statt ausschließlich im Kopfbereich.
- Persönliche öffentliche Launchpad-Rezepte unabhängig von OAuth-Wiederherstellung laden. Persönlicher Paketbereich bleibt sichtbar; Prüfung und erneutes Laden direkt oberhalb der Teambereiche. Keine GitHub-Vorschau unter „Meine Pakete“.

## 0.1.98

- Android-Startseite: eigener Button „GitHub-Repositories · Kontoname“ öffnet direkt die vollständige öffentliche Repository-Liste des persönlichen GitHub-Eigentümers (mit vorhandener Pagination). Kein Team- oder Vorschaufilter, auch ohne wiederhergestellte GitHub-Anmeldung. Private freigegebene Repositories bleiben über die bestehende authentifizierte Bereichsauswahl erreichbar.

## 0.1.97

- Android: Ergebnislisten verwenden eine stabile numerische Modellgröße und separat gebundene Zeilendaten; kein JSON-/ListModel-Zwischenspeicher.
- Windows, Linux und Android: expliziten, abbrechbaren Abruf des persönlichen Rezeptbestands über mehrere Seiten ergänzt; keine automatische Paketprüfung. Teilbestände werden weiterhin gekennzeichnet.

## 0.1.96

- Android: Filter-Leerzustand an die tatsächlichen sichtbaren Daten binden; Regression für bestätigte Aktualisierungsaktion und Zielauswahl.
- Laufender Einzel-Aktualisierungsauftrag auf der Paketkarte sichtbar.
- Dashboard-Zähler auf Windows, Linux und Android berücksichtigen alle geladenen Rezepte statt nur vier Vorschaukarten. Weitere Seiten bleiben gekennzeichnet.

## 0.1.95

- Android: Paketkarten bei Statusänderungen inkrementell aktualisieren statt die gesamte Liste zurückzusetzen; Einzelvergleich zeigt den laufenden Status direkt an der Zeile.
- Bestätigte Updates ausdrücklich kennzeichnen; bei noch nicht geprüftem Rezept/Ziel den nächsten Prüfschritt verständlich benennen. Keine Änderung der Schreibbestätigung.

## 0.1.94

- „Meine Pakete“ führt auf beiden Plattformen direkt zur persönlichen Launchpad-Rezept-Paketliste inklusive Vergleich, Filter, Build-Historie und bestätigter Aktualisierung.
- GitHub bleibt separater Einstieg. Dashboard-Zähler beziehen sich nur auf den eigenen Rezept-Auszug; keine Doppelzählung von GitHub-Repositories und Rezepten.
- Persönliche Rezeptvergleiche nutzen denselben geprüften Owner- und Zielvertrag wie Teamrezepte; persönlicher und Team-Bestand bleiben getrennt.

## 0.1.93

- Persönliche GitHub-Startvorschau umfasst bestätigten eigenen öffentlichen und privaten Zugriff (keine fremden freigegebenen Repositories); private Namen nur im Arbeitsspeicher, keine Änderung des öffentlichen Paketstatus-Caches.
- Team-Auszüge können direkt geladen oder erneut versucht werden. Netzwerkfehler und veraltete Beobachtungen sichtbar.
- 0.1.92 Windows/Linux 358 Tests, Android Host 7+130 Tests und beide APKs erfolgreich. Optische Geräteabnahme bleibt offen.

## 0.1.92

- Mobile: echte Team-Rezeptzeilen im Dashboard, nach Auswahl/Öffnen des Teams wiederverwendet; ein begrenzter Auszug für den konfigurierten Arbeitsbereich. Direkter Einstieg in Paketstatus und Builds.
- Desktop und mobile: Aktualisieren öffnet die gefilterte Paketliste, keine Mutation ohne bisherige Zielbestätigung. Desktop-Prüfen startet den Vergleich des exakt gewählten Repositories.
- 0.1.91 Android-Host erfolgreich, koordinierte Folge-Builds und visuelle Geräteabnahme weiterhin offen.

## 0.1.91

- Android Tablet: adaptive Seitenleiste, Smartphone: Start/Pakete/Builds/Konten, lokale gezeichnete Vektoricons und dezente Statuschips.
- Persönliche Launchpad-PPAs ausdrücklich unabhängig vom Team; jedes Team besitzt eigene Paket-, PPA- und Prüfaktionen. Keine automatischen Schreiboperationen.
- 0.1.90 Android-Host 130/130 und Linux 358/358 Tests erfolgreich; Folgeversion erneut zu prüfen.

## 0.1.90

- Erste Umsetzung der vom Maintainer ausgewählten Dashboard-Mockups: eigenständige native Desktop-Startseite mit kompakten Tabellen und echten Statusauszügen, mobile Startseite mit Provider-Einstiegen, Statuskacheln und kompakten anklickbaren Vorschauzeilen, zweispaltig auf breiten Geräten.
- Persönliche Rezepte und Teamressourcen bleiben getrennt. Originale generische lokale Icons; keine externen Markenassets oder Netzwerk-Icon-Downloads.
- Filterfalle korrigiert: Prüfaktion arbeitet auf offenen Ständen der geladenen Seite, nicht auf dem sichtbaren Statusfilter. Leere Filteransicht kann direkt zurückgesetzt werden.
- Vollständige optische und funktionale Abnahme der Mockups bleibt offen.

## 0.1.89

- Android: echte zuletzt bearbeitete öffentliche GitHub-Repositories und eigene Launchpad-Rezeptnamen als kompakter Auszug auf dem Startbildschirm. Ein begrenzter Lesevorgang pro verifizierter Identität, keine Paketvergleiche oder automatischen Vollscans. Keine privaten Vorschaudaten.
- Android-Host 0.1.88: alle 130 Tests bestanden; QML-Start erfolgreich.

## 0.1.88

- Android: persönliche GitHub- und Launchpad-Ressourcen direkt vom Startbildschirm, unabhängig vom aktiven Team. Teamverwaltung unter Konten, erkannte Teams weiterhin als getrennte Einstiege.
- Desktop und Android: eigene öffentliche GitHub-Repositories separat abrufen und ein exaktes Repository unabhängig von der Pagination öffnen. Kein automatischer Vollscan.
- Android-Sortiertest korrigiert (QML-Modell bereits als Python-Liste).
- 0.1.87 ARM64-Build scheiterte an Maven Central HTTP 429; Desktop-Regressionen 354/354 PASS.

## 0.1.87

- Direkte Einstiege in aktualisierbare und fehlgeschlagene Paketstände des aktiven Arbeitsbereichs; lokale Namenssortierung auf beiden Oberflächen.
- Android-Sammelaktualisierung berücksichtigt die sichtbaren Paketfilter. Originalindex und Rezeptidentität bleiben erhalten.
- QML-Regression prüft abgemeldeten und erneut verbundenen GitHub-Zugang getrennt. Desktop-Aktionsleiste bleibt kompakt.

## 0.1.86

- Paketübersicht: lesbare PPA-/Seriennamen, direkte Rezept-Build-Historie für eindeutig bekannte Ziele; mehrere Ziele bleiben explizit auswählbar.
- Desktop-Test-Fixtures für Arbeitsbereich und Rezeptidentität korrigiert; Windows-Regressionen in 0.1.84/85 waren trotz grünem Workflow fehlgeschlagen.
- Koordinierter Korrekturbuild für Dashboard/Bedienkomfort; Assistenten-Meilenstein bleibt offen.

## 0.1.85

- Direkter persönlicher und Team-Paketeinstieg; Desktop-eigene authentifizierte GitHub-Liste verwendet Owner-Scope, freigegebene Repositories bleiben separat erreichbar.
- Lokale Paketstatus- und Namensfilter auf der geladenen Seite, keine zusätzlichen Provider-Abfragen. Import aktuell ohne Paketnachweis bleibt unbekannt.
- Geprüfte PPA-/Serienziele und nachgewiesene Publikationsversion sowie Prüfzeit in den Paketlisten; Android zeigt bei Teamrezepten ersatzweise das bekannte Daily-Ziel.
- Koordinierter Testbuild; praktische Geräte- und Live-Abnahme sowie weitere Dashboard-/Offline-Verbesserungen offen.

## 0.1.84

- Dauerhafte öffentliche Team-Paketstatus-Beobachtungen mit Prüfzeit; getrennt von persönlichen GitHub-Paketständen.
- Desktop: inkrementelle Team-Paketprüfung direkt in der Liste.
- Android und Desktop: konkrete geprüfte Paketziele für Sammelaktualisierung auswählen; Einzelresultate und unbestätigte Aufträge anzeigen.
- Android-Regressionsfixture aus 0.1.83 korrigiert.

## 0.1.83

- Android: kompakte Team-Paketliste mit Einzel- und inkrementeller Sammelprüfung; Ergebnisse pro Rezept statt pro GitHub-Quelle.
- Desktop: Teampakete direkt über Launchpad-Rezepte prüfen und ausgewählte bestätigte Ziele aktualisieren.
- Fehler bei der Ermittlung der Ubuntu-Serie für Buildanforderungen korrigiert.

## 0.1.82

- Android: direkte getrennte Einstiege für eigene GitHub-Pakete und Launchpad-Teampakete; Teamrezepte unabhängig von einer GitHub-Organisation öffnen.
- Paketstatus ausgewählter Teamrezepte mit bestätigtem GitHub-Import; explizite Aktualisierung trennt persönlichen OAuth-Akteur und Team-Ziel-PPA.

## 0.1.81

- Android erkennt sichtbare GitHub-Organisationen und Launchpad-Teammitgliedschaften automatisch nach der Anmeldung. Erkannte Teams direkt auswählen oder unabhängige Provider-Identitäten verbinden; eingeschränkte Token-Sichtbarkeit wird angezeigt.
- Launchpad-Tab zeigt den gewählten Arbeitsbereich; ungenutzte Zähler und doppelte Team-Einstiege reduziert.

## 0.1.80

- Persönlicher und Team-Arbeitsbereich mit gespeicherter Auswahl und getrennten Provider-Identitäten; Dashboard-Einstiege führen zu den jeweiligen Repository-/PPA-Listen.

## 0.1.79

- Android: persönliche Repositories und PPAs getrennt von GitHub-Organisationen und Launchpad-Teams; technische Repository-Details und Nebenaktionen standardmäßig eingeklappt.
- Windows/Linux/Android: öffentliche Paketstatus-Beobachtungen dauerhaft in SQLite speichern, Prüfzeit anzeigen und offene/veraltete Stände gezielt prüfen. Gespeicherte Anzeigen sind keine bestätigten Schreibziele.
- Android: verständliche Diagnose bei unvollständiger Launchpad-Serverantwort; keine automatische Entfernung gespeicherter Anmeldung.

## 0.1.78

- Windows, Linux und Android: sichtbare Repositories gemeinsam vergleichen; fertige Ergebnisse erscheinen einzeln, Fehler stoppen nicht die Liste. Bereits geprüfte Ziele sind sofort auswählbar; übrige Leseaufträge können abgebrochen werden.
- Begrenzte automatische Launchpad-Rezeptsuche, sichtbarer Vergleichsfortschritt und Abbruch auf Android. Keine unvollständige Prüfung als bestätigter Paketstand ausgeben.

## 0.1.77

- Android: Repository-Auswahl direkt in der Paketliste; eigene Repositories als Standard, alle freigegebenen oder ein gespeichertes Projekt wählbar. Projektfilter auf paginierten GitHub-Ergebnissen; kürzere Überschrift.

## 0.1.76

- Android zeigt in der Kopfzeile und im Fenstertitel dieselbe Produktversion wie Windows/Linux. Commit und technische Buildnummer bleiben für Diagnose und Updateprüfung erhalten.

## 0.1.75

- Android: stabiler Wechsel vom Paketvergleich zum Einrichtungsassistenten und zur Zielauswahl, auch aus gefilterten Repository-Listen. Suchzustand wird im zentralen Fenster zurückgesetzt.
- Regression prüft die vollständige Navigation; gemeinsamer Testbuild für alle Plattformen. Geräte- und Live-Paketabnahme stehen aus.

## 0.1.74

- Direkte Einstiege für Paketaktualisierung und Builds unter Windows/Linux; Android-Startseite mit Paketaufgaben, Projektassistent und PPA-/Build-Auswahl.
- „Paket einrichten“ startet für ein vorhandenes GitHub-Repository den kontextbezogenen Projektassistenten, ohne die Quelle neu anzulegen. Launchpad-Namen editieren, vorhandene Ressourcen prüfen und die fehlenden Schritte einzeln bestätigen. Manuelle Zuordnung bleibt verfügbar.
- Neue Regressionen für Desktop, Mobile und QML. Visuelle Geräteabnahme und der konkrete SuiteOSD-Paketbau bleiben offen. KI-Unterstützung ist geplant, nicht enthalten.

## 0.1.73

- Korrigiert falschen Status „Aktuell“: exakter Commit aus dem veröffentlichten PPA-Quellpaket und zugehörige Binär-Builds statt Datum/Rezeptstatus allein. Historischer Recipe-Checkout als Ersatzevidenz; unbekannter Paketstand bleibt sichtbar.
- Gezielt passende Rezeptreferenzen prüfen, bestätigte Zuordnung wiederverwenden. Android: direkter Einstieg „Pakete aktualisieren“ auf der Startseite, Commit-IDs und PPA-Version sichtbar.
- Windows-Installationsprüfung akzeptiert die tatsächlich beobachteten exakten nativen Qt-Fenstertitelvarianten. Live-Abnahme und neue CI noch offen.

## 0.1.72

- GitHub-Quellstand mit letztem erfolgreichen Launchpad-Recipe-Build je PPA und Ubuntu-Serie vergleichen. Bei Aktualisierungsbedarf grüne Aktion „Aktualisieren“, sonst „Aktuell“ im gekennzeichneten Zeit-/Rezeptvergleich; unbekannte Daten bleiben separat sichtbar.
- Auch bereits importierte neuere Sourcen können einen neuen Paketbau auslösen. Bestehende Packaging-Rezeptanweisungen bleiben unverändert. Importstatus bleibt über App-Neustarts erhalten; bei noch nicht abgeschlossenem Import erneut vergleichen.
- Gemeinsamer Buildstand für Windows, Linux und Android. Live-Abnahme der Zuordnung, des Paketbaus und der installierten Apps steht aus.

## 0.1.71

- Automatische GitHub/Launchpad-Zuordnung berücksichtigt tatsächliche Basis-Repositories und Import-URLs eigener Launchpad-Rezepte, unabhängig vom Rezeptnamen. Mehrere Treffer auswählbar, Teilprüfungen und fehlende Build-Ziele separat dargestellt.
- Kurzzeitiger kontobezogener Rezeptindex; keine automatische Hintergrundsuche. Bestehende geprüfte Aktualisierungsaktionen und manuelle Zuordnungen bleiben erhalten.

## 0.1.70

- Windows- und Linux-Installations-Smokeprüfungen an den neuen sichtbaren Fenstertitel angepasst. Windows-Upgradeprüfung erkennt den historischen Titel alter Baseline-Installer versionsabhängig und prüft unverändert die bestehende QSettings-Identität.
- Koordinierter Buildstand für die Umbenennung; ersetzt den 0.1.69-Zwischenstand.

## 0.1.69

- Einheitlicher sichtbarer Produktname **Launchpad App** unter Windows, Linux und Android: Oberfläche, Einstellungen, Tray, Installer und Launcher. Technische Installationsidentitäten, Paketnamen, bestehende Datenpfade, Signierung und Update-Artefaktverträge bleiben unverändert.
- Neu strukturierte README mit plattformübergreifender Einrichtung, Paketvergleich, Bedienung und ehrlichem Test-/Distributionsstatus; Architektur, Roadmap, API-Vertrag und Android-Parität aktualisiert.
- Keine neue Paketrefresh-Funktion in dieser Version; Publikationsnachweis und dauerhafte Importfortsetzung bleiben offen.

## 0.1.68

- Direkter GitHub/Launchpad-Vergleich je Repository in der Desktop-Tabelle und auf der Android-Karte, mit grünem Aktualisierungsbutton bei bestätigtem Bedarf. Mehrere Ziele werden explizit ausgewählt; fehlende Zuordnung kann eingegeben werden. Importstand und veröffentlichter Paketstand werden nicht gleichgesetzt.

## 0.1.67

- Erste gemeinsame GitHub → Launchpad-Paketaktualisierung: bestätigte Repository-Zuordnung, Rezeptbranch, Git-Import- und Buildstatus prüfen; Import und Rezeptbuild gezielt für ein konfiguriertes PPA-/Ubuntu-Serienziel anfordern. Paketpublikationsnachweis und dauerhafte Fortsetzung noch in Arbeit.
- Versionsanhebungen auf main starten automatisch die vorhandenen Windows-, Linux- und Android-Builds; plattformspezifische Abnahme und sichere Update-Erkennung bleiben unverändert.

## 0.1.66

- Projektressourcen-Menü in allen Ansichten: direkte GitHub-Branches, Actions, Projektkette, Launchpad-Projekt und PPA. Hauptnavigation nutzt eindeutige explizite Projektziele ohne Kontowechsel; mehrere Ziele bleiben auswählbar.

## 0.1.65

- GitHub-Repositories reversibel archivieren und reaktivieren; explizite Bestätigung, erneute Zustandsprüfung, verifizierter API-Readback und keine automatische Wiederholung. Keine Löschoperation.

## 0.1.64

- Aktiven Projektkontext pro Launchpad-Konto speichern, in allen Ansichten über kompakten Projektwechsler erreichbar. Kacheln links/rechts sortieren, Reihenfolge und Auswahl über Neustarts erhalten.

## 0.1.63

- Korrigiert Qt-Testbindung des Löschdialogs; Bestätigungsprüfungen unverändert.

## 0.1.62

- Projektkacheln öffnen für einzelne GitHub-Repositories direkt die vorhandene Projektverwaltung; fremde PPA-Dashboards bieten Build-Details und Logs. Qt-Regressionen für Namenseingabe, Checkbox, endgültige Bestätigung und Abbruch der Repository-Löschung.

## 0.1.61

- Projektprofile unterstützen GitHub-Eigentümergruppen wie owner/*; öffentliche Repositories werden seitenweise geladen. Angemeldete Repository-Liste umfasst auch freigegebene Team-/Collaborator-Repositories. GitHub-Änderungen und Actions verwenden den tatsächlich verbundenen Benutzer statt den Ressourceneigentümer.

## 0.1.60

- Launchpad-Löschvorschau nutzt die dokumentierte numerische Repository-ID und erzwungenen Readback; Vertragstests für Launchpad ergänzt.
- Isolierter Windows-Upgrade-Test: verifizierter Baseline-Download war erfolgreich, Setup-Start hing. CI-only den bereits verifizierten Testinstaller für nichtinteraktive Ausführung freigeben; Produktionsdownload und Windows-Sicherheitsprüfung unverändert.

## 0.1.59

- Repository-Löschung für GitHub und Launchpad mit authentifizierter Vorschau, Checkbox, exakter Namenseingabe und abschließender Bestätigung; Identität vor DELETE erneut prüfen, keine automatische Wiederholung oder clientseitige Kaskade.

## 0.1.58

- Dashboard-Projektkacheln mit frei wählbarem Namen, Logo und expliziten GitHub-Repositories, Launchpad-Projekten sowie PPAs unterschiedlicher Eigentümer. Direkte native Ressourceneinstiege ohne Kontowechsel.

## 0.1.57

- Projektassistent: Weiter zeigt nach Statusprüfung die konkret fehlende Aktion; private Repositories können ohne Launchpad-Abfragen abgeschlossen werden. Einstieg aus der Projektverwaltung übernimmt Repository, Import und ausgewähltes Rezept.

## 0.1.56

- GitHub-Projektverwaltung prüft automatisch zwei typische Launchpad-Importpfade im aktiven Konto; nur eindeutige, durch Import-URL und Rückreferenz bestätigte Zuordnungen werden übernommen. Manuelle Zuordnung bleibt im selben Kontext möglich.

## 0.1.55

- Ubuntu-Serien in der Projektzusammenfassung über die bereits verwendete Launchpad-Rezeptoperation auslesen.

## 0.1.54

- Projektzusammenfassung zeigt bestätigten Rezepttext, Daily-Einstellung, Ziel-PPA und Ubuntu-Serien statt nur lokale Eingaben. Bewusst leere Zielauswahl bleibt bei Aktualisierung und Entwurf erhalten.
- Separat berichteter Windows-Upgrade-Test mit vorhandenem älteren, verifiziertem Installer und Prüfung des automatischen Neustarts; keine neue Freigabebedingung.

## 0.1.53

- Sichtbare Neu-Aktionen für PPAs, Rezepte, Git-Importe und GitHub-Repositories sowie „Projekt neu“ im passenden Kontext.
- Bestehender Projektassistent als fünfstufiger Ablauf mit Statusprüfung, Wiederverwendung vorhandener Ressourcen, Entwurf, Projektanlage, editierbarer Rezeptvorlage, Daily-Option und optionalem ersten Build.

## 0.1.52

- Die beim Kontostart ausgewählte PPA lädt ihre veröffentlichten Pakete automatisch, einmal nach Cache-/Live-Aktualisierung. Explizite Navigation hat Vorrang.

## 0.1.51

- „Jetzt aktualisieren“ lädt und prüft das ausgewählte Update, wartet auf laufende Aufträge, startet das Setup ohne normalen Assistenten und öffnet die App nach erfolgreicher Installation erneut.
- Keine zusätzlichen Anwendungs-Bestätigungen; Windows-Sicherheitsmeldungen und Prüfsummen bleiben aktiv.

## 0.1.50

- Kritischer Startfehler seit 0.1.46 korrigiert: Syntaxfehler in i18n.py verhinderte das Einbinden des Moduls in PyInstaller.
- Vorhandener Windows-Starttest prüft jetzt den exakten Anwendungsfenstertitel einschließlich Version statt irgendeines Fensters.

## 0.1.49

- Englische Vorschau um PPA-Dialoge, Architekturen und Abhängigkeiten, Mehrfachkopien, Projektassistent und zentrale Hilfetexte erweitert.
- Unveränderte Remote-Ziele und Statuswerte; Bestätigungstexte und Auswahlbeschriftungen separat übersetzt.

## 0.1.48

- Reproduzierbarer privater Ubuntu-24.04-amd64-Testbuild als .deb mit Desktop-Starter und App-Icon.
- Separater Linux-CI-Build mit Regression, installiertem Fensterstart und isoliertem Secret-Service-Test; keine Veröffentlichung oder neuen Pflicht-Gates.

## 0.1.47

- Gemeinsamer sicherer Credential-Store für Windows und Linux (Credential Locker bzw. Secret Service).
- Linux-Quellstart und plattformübergreifender Credential-Store-Smoke-Test dokumentiert; keine Klartextablage.

## 0.1.46

- Gespeicherte Spracheinstellung System/Deutsch/Englisch (Vorschau), wirksam nach Neustart.
- Erste Qt-Übersetzung für Hauptnavigation, Einstellungen, Aktionsbeschriftungen und Tabellenköpfe; Detaildialoge und Fehlermeldungen noch nicht vollständig übersetzt.

## 0.1.45

- Einheitliche, eigenständige Vektoricons für alle acht Navigationspunkte, auch bei hoher DPI und im Dunkelmodus.
- GitHub-Vorauswahl nutzt das verbundene Konto nur bei bestätigtem Zugang.

## 0.1.44

- Separate Hauptnavigation für Launchpad Git und GitHub.
- Auswahl und Aktionen bleiben innerhalb des jeweiligen Anbieters; zugehörige Rezepte behalten ihren Ursprung.
- GitHub startet bei bestätigtem Zugang mit den Repositories des verbundenen Kontos, sonst öffentlich.

## 0.1.43

- Kompakte, rasterlose Ergebnistabellen mit linksbündigen Spaltenköpfen und flüssigem Scrollen.
- Lange Zellinhalte vollständig als Tooltip; Projektübersichten behalten mehrzeilige Zeilen.
- Spaltenbreiten und Auswahlzuordnung unverändert, auch nach Ansichtswechsel.

## 0.1.42

- Kompakte PPA-Liste und Laden per einfachem Klick.
- Paketansicht mit eindeutigen Lade-, Fehler- und Leerzuständen.

## 0.1.41

- Eigener app-lokaler HTTP-Cache für öffentliche Launchpad-Abfragen.
- PermissionError mit OS-Fehlernummer und sicherer Bibliotheks-Funktionsangabe diagnostizieren.

## 0.1.40

- Kopfzeile und Anmeldestatus auf Inhaltshöhe begrenzt; Arbeitsbereich nutzt freien Platz.
- Eigenes Update-Zugangsstatussymbol und Links zu GitHub-Berechtigungen und Builds.

## 0.1.39

- Grüne Haken bei bestätigter Launchpad- und GitHub-Anmeldung, neutrale und Warnsymbole bei anderen Zuständen.
- Eigenes Einstellungsfenster statt Kontenblock im Arbeitsbereich.
- Feste Statusleiste, kompakteres Dashboard und klare Fehleranzeige ohne leere Paket-Tabelle.

## 0.1.38

- Konten und Einstellungen einklappbar; Zugangszustände bleiben sichtbar.
- PPA-Verwaltungsmenü und kontextabhängige Haupt-/Nebenaktionen statt mehrerer Schaltflächenleisten.
- Git-Import-Aktionen nur im passenden Launchpad-Kontext.

## 0.1.37

- Fensterposition und Größe beim Start und Wiederherstellen an Bildschirm anpassen.
- Breite Inhaltsleisten können das Hauptfenster nicht mehr unbegrenzt vergrößern.
- Gezielter Fenster-Reset im Desktop-Menü und per --reset-window.

## 0.1.36

- Zugangsprüfung nach Ansichtswechsel fortsetzen und vorgemerkte Update-Suche danach ausführen.

## 0.1.35

- Zentraler GitHub-Verbindungsstatus unabhängig vom Launchpad-Konto und öffentlichen Repository-Filtern.
- Vorhandene gespeicherte Zugänge wiederverwenden; Update-Berechtigungen genauer diagnostizieren.
- Konten global verbinden, prüfen und abmelden.

## 0.1.34

- Installierte Versionsnummer dauerhaft im Hauptfenster und im Updates-Menü sichtbar.
- Versionsbezogene Änderungsinformationen aus dem geprüften Build-Manifest.
- Setup bietet den Start von Launchpad Desktop nach erfolgreicher Installation an.

## 0.1.33

- Integrierter Download und SHA-256-Prüfung privater Testinstaller.
- Separater Installationsklick mit regulärem App-Ende.

## 0.1.32

- Automatische und manuelle Suche nach neueren privaten Windows-Testinstallern.
- Update-Hinweis und Browser-Download.

## 0.1.31

- Anmeldeergebnis unabhängig von Ansichtswechseln anzeigen.

## 0.1.30

- Eigenständiges blau-türkises App-Icon.
- Roadmap für Englisch, Linux und öffentliche Distribution erweitert.

## 0.1.29

- Eigenständiger Windows-x64-Installer und privater CI-Build.

- Mobile: account-level Launchpad navigation, PPA dashboard and details, recipe/build and import drilldowns, exact source-publication chains, and a desktop/mobile parity inventory.

- Mobile: confirmed Launchpad build retry/cancel and GitHub workflow/run commands through shared adapters.

- Mobile: GitHub repository administration and multi-confirmation GitHub/Launchpad repository deletion via shared adapters.

- Mobile: native PPA, architecture, dependency, recipe and Git import administration forms using existing authenticated adapters.

- Mobile: source publication compare/copy/remove and persistent copy history with safe status rechecks.

- Mobile: native project assistant with shared plan inspection and individually confirmed setup/build steps.

- Mobile: persistent language/theme, native project-logo selection and pull-to-refresh; lifecycle-aware opt-in foreground build observation with shared transition tracking.
