#!/usr/bin/env bash
# Real emulator smoke: no accounts, no credentials and no API writes.
set -euo pipefail
apk="${1:?x86_64 evaluation APK required}"
aapt="$ANDROID_HOME/build-tools/36.0.0/aapt"
package="$("$aapt" dump badging "$apk" | sed -n "s/^package: name='\([^']*\)'.*/\1/p")"
test -n "$package"
adb install -r "$apk"
activity="$(adb shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER "$package" | tr -d '\r' | tail -n 1)"
[[ "$activity" == "$package/"* ]]
adb logcat -c
logs="$(mktemp)"
adb logcat -v brief > "$logs" &
log_pid=$!
trap 'kill "$log_pid" 2>/dev/null || true; rm -f "$logs"' EXIT
adb shell am start -W -n "$activity"
# Markers are emitted only after the actual runtime assertions have passed.
for ((i=0;i<120;i++)); do
    if grep -Eq 'LPD_AND_(ENV|CORE)_FAILED|LPD_AND_CA_ASSET_MISSING' "$logs"; then
        break
    fi
    if grep -q 'LPD_AND_QML_START_OK' "$logs" && grep -q 'LPD_AND_CORE_SQLITE_TLS_OK' "$logs"; then
        if grep -q 'LPD_AND_GITHUB_READ_OK' "$logs" && grep -q 'LPD_AND_LAUNCHPAD_READ_OK' "$logs"; then
            adb shell pidof "$package"
            grep -E 'LPD_AND_(QML_START_OK|CORE_SQLITE_TLS_OK|GITHUB_READ_OK|LAUNCHPAD_READ_OK)' "$logs" | tail -n 10
            echo "Native emulator startup, shared core, SQLite, TLS context and both API reads: PASS" >> "$GITHUB_STEP_SUMMARY"
            exit 0
        fi
        if grep -Eq 'LPD_AND_GITHUB_READ_(OK|FAILED)' "$logs" && grep -Eq 'LPD_AND_LAUNCHPAD_READ_(OK|FAILED)' "$logs"; then
            break
        fi
    fi
    sleep 2
done
# Only diagnostic markers and selected startup errors, not arbitrary system logs.
grep -E 'LPD_AND_|QQmlApplicationEngine|module .* is not installed|FATAL EXCEPTION|ModuleNotFoundError|ImportError|UnsatisfiedLinkError|FileNotFoundError|Traceback|PermissionError|SSLError|RuntimeError' "$logs" | tail -n 60 || true
if grep -q 'LPD_AND_QML_START_OK' "$logs"; then
    echo "Native QML startup: PASS" >> "$GITHUB_STEP_SUMMARY"
    for service in GITHUB LAUNCHPAD; do
        if grep -q "LPD_AND_${service}_READ_OK" "$logs"; then
            echo "$service read: PASS" >> "$GITHUB_STEP_SUMMARY"
        else
            echo "$service read: FAIL or missing" >> "$GITHUB_STEP_SUMMARY"
        fi
    done
else
    echo "Native QML startup: FAIL or missing; API not verified" >> "$GITHUB_STEP_SUMMARY"
fi
exit 1
