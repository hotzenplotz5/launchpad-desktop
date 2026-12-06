# Desktop / Android parity (development inventory)

Desktop baseline: 0.1.66. "Implemented" means a mobile code path exists; it does not mean accepted on a real device. Public product APK startup was confirmed at c10a4af. Host tests and Android runs must be reported separately. No production mutations used for testing.

| Function | Android status | Remaining work / evidence |
|---|---|---|
| Shared Python core | Implemented | Extend existing adapters, no duplicate API |
| Projects add/edit/sort/remove | Implemented | Logo picker and full device interaction test pending |
| Project selection/account separation | Implemented | Device interaction test pending |
| GitHub PAT / private and shared repos | Implemented | Real login/device verification pending |
| Launchpad OAuth system browser | Implemented | Real OAuth/device verification pending |
| Android Keystore / restore / logout | Implemented candidate | JNI compilation, actual encryption roundtrip and real restore pending |
| GitHub repos / branches / workflows / runs / jobs / logs | Implemented | Full device navigation pending |
| Launchpad account PPAs / recipes / projects / repositories | Implemented | Host and device regression pending for this slice |
| PPA source/binary lists, dashboard, details, architecture read | Implemented | Filter parity and device tests pending |
| Exact source publication build and binary chain | Implemented | Device tests pending |
| Recipe details/builds, project chain, edit/create/build request | Implemented | Device verification pending |
| Git import details / associated recipes / create/request | Implemented | Device verification pending |
| Build details/logs; retry/cancel | Implemented | Device tests pending |
| PPA create/edit/architecture/dependency changes | Implemented | Native typed forms; device verification pending |
| Package copy/compare/remove, persistent copy status | Implemented | Batch selection, complete comparison details and device verification pending |
| Workflow dispatch/cancel/rerun failed jobs | Implemented | Device verification; mocked command routing only |
| GitHub repository create/description/archive/restore; GitHub and Launchpad delete | Implemented | Shared permission/identity checks and multi-step deletion confirmation; device verification pending |
| Project assistant: inspect, repository/project/import/recipe/build steps | Implemented | Full guided-device flow and template options pending |
| Persistent theme and full localization | Partial | Complete translated labels and appearance |
| Pull to refresh, optimized large lists | Partial | Refresh button and paging exist; gesture and virtualization pending |
| Background notifications, updates, lifecycle | Missing | Android implementation and tests |
| Release/signing/documentation | Pending | No publication authorized |

Update with each implementation slice; acceptance remains separate from implementation.
