#!/usr/bin/env bash
# Verify actual startup and local synthetic Keystore persistence; no API mutations.
set -euo pipefail
apk="${1:?mobile APK required}"
aapt="$ANDROID_HOME/build-tools/36.0.0/aapt"
package="$("$aapt" dump badging "$apk" | sed -n "s/^package: name='\([^']*\)'.*/\1/p")"
test -n "$package"
test "$package" != org.launchpadmobileevaluation.launchpadmobileevaluation
adb install -r "$apk"
activity="$(adb shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER "$package" | tr -d '\r' | tail -n 1)"
[[ "$activity" == "$package/"* ]]
logs="$(mktemp)"
log_pid=""
trap 'if [[ -n "$log_pid" ]]; then kill "$log_pid" 2>/dev/null || true; fi; rm -f "$logs"' EXIT

run_phase() {
    local phase="$1" marker="$2"
    adb shell am force-stop "$package"
    adb shell "run-as $package sh -c 'mkdir -p files; printf $phase > files/lpd-keystore-selftest'"
    adb logcat -c
    : > "$logs"
    adb logcat -b main -b system -b crash -v brief > "$logs" &
    log_pid=$!
    adb shell am start -W -n "$activity"
    for ((i=0;i<180;i++)); do
        if grep -q 'LPD_AND_MOBILE_TRANSPORT_READY' "$logs" && grep -q 'LPD_AND_MOBILE_WORKSPACE_START_OK' "$logs" && grep -q 'LPD_AND_MOBILE_KEYSTORE_READY' "$logs" && grep -q "$marker" "$logs"; then
            adb shell pidof "$package"
            grep -E 'LPD_AND_MOBILE_(TRANSPORT_READY|WORKSPACE_START_OK|KEYSTORE_READY|KEYSTORE_WRITTEN|KEYSTORE_RESTORED_AND_REMOVED)' "$logs" | tail -n 10
            kill "$log_pid" 2>/dev/null || true
            wait "$log_pid" 2>/dev/null || true
            log_pid=""
            return 0
        fi
        if grep -Eq 'LPD_AND_MOBILE_(INIT_FAILED|KEYSTORE_FAILED)|Fatal signal (6|11).*qtMainLoopThrea' "$logs"; then break; fi
        sleep 2
    done
    echo "Android startup/Keystore phase $phase failed; collect bounded emulator-only diagnostics"
    adb shell pidof "$package" || true
    adb shell dumpsys activity activities | grep -E "mResumedActivity|topResumedActivity|$package" | tail -n 12 || true
    adb logcat -d -b main -b system -b crash -v brief >> "$logs" || true
    grep -Ei 'LPD_AND_MOBILE_|QQmlApplicationEngine|module .* is not installed|FATAL EXCEPTION|Fatal signal|SIGSEGV|SIGABRT|backtrace:|#[0-9]{2} pc|LPD_ANDROID_|tombstoned|crash_dump|JNI DETECTED ERROR|Abort message|ModuleNotFoundError|ImportError|UnsatisfiedLinkError|Traceback|PythonActivity|python-for-android|qt\.core|QtActivity|linker.*(error|cannot)|ANR in org\.launchpadmobile' "$logs" | tail -n 100 || true
    return 1
}

run_phase write LPD_AND_MOBILE_KEYSTORE_WRITTEN
run_phase restore LPD_AND_MOBILE_KEYSTORE_RESTORED_AND_REMOVED
echo "Native product startup, verified TLS setup, AndroidKeyStore AES/GCM encryption, process restart, restore and local fixture deletion: PASS" >> "$GITHUB_STEP_SUMMARY"
