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
adb logcat -b main -b system -b crash -v brief > "$logs" &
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
echo "Android startup markers not observed; collect bounded emulator-only diagnostics"
adb shell pidof "$package" || true
adb shell dumpsys activity activities | grep -E "mResumedActivity|topResumedActivity|$package" | tail -n 12 || true
adb logcat -d -b main -b system -b crash -v brief >> "$logs" || true
grep -Ei 'LPD_AND_MOBILE_|QQmlApplicationEngine|module .* is not installed|FATAL EXCEPTION|ModuleNotFoundError|ImportError|UnsatisfiedLinkError|Traceback|PythonActivity|python-for-android|qt\.core|QtActivity|linker.*(error|cannot)|ANR in org\.launchpadmobile' "$logs" | tail -n 100 || true
exit 1
