#!/usr/bin/env bash
# Verify actual workspace startup; no synthetic account or API mutations.
set -euo pipefail
apk="${1:?mobile APK required}"
aapt="$ANDROID_HOME/build-tools/36.0.0/aapt"
package="$("$aapt" dump badging "$apk" | sed -n "s/^package: name='\([^']*\)'.*/\1/p")"
test -n "$package"
test "$package" != org.launchpadmobileevaluation.launchpadmobileevaluation
adb install -r "$apk"
activity="$(adb shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER "$package" | tr -d '\r' | tail -n 1)"
[[ "$activity" == "$package/"* ]]
adb logcat -c
logs="$(mktemp)"
adb logcat -v brief > "$logs" &
log_pid=$!
trap 'kill "$log_pid" 2>/dev/null || true; rm -f "$logs"' EXIT
adb shell am start -W -n "$activity"
for ((i=0;i<180;i++)); do
    if grep -q 'LPD_AND_MOBILE_TRANSPORT_READY' "$logs" && grep -q 'LPD_AND_MOBILE_WORKSPACE_START_OK' "$logs" && grep -q 'LPD_AND_MOBILE_KEYSTORE_READY' "$logs"; then
        adb shell pidof "$package"
        grep -E 'LPD_AND_MOBILE_(TRANSPORT_READY|WORKSPACE_START_OK|KEYSTORE_READY)' "$logs" | tail -n 10
        echo "Native mobile workspace start, verified transport setup and AndroidKeyStore provider open: PASS" >> "$GITHUB_STEP_SUMMARY"
        exit 0
    fi
    if grep -Eq 'LPD_AND_MOBILE_(INIT_FAILED|KEYSTORE_FAILED)' "$logs"; then break; fi
    sleep 2
done
grep -E 'LPD_AND_MOBILE_|QQmlApplicationEngine|module .* is not installed|FATAL EXCEPTION|ModuleNotFoundError|ImportError|UnsatisfiedLinkError|Traceback' "$logs" | tail -n 60 || true
exit 1
