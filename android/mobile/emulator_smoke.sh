#!/usr/bin/env bash
# Verify actual startup and local synthetic Keystore persistence; no API mutations.
set -euo pipefail
apk="${1:?mobile APK required}"
aapt="$ANDROID_HOME/build-tools/36.0.0/aapt"
package="$("$aapt" dump badging "$apk" | sed -n "s/^package: name='\([^']*\)'.*/\1/p")"
test -n "$package"
test "$package" != org.launchpadmobileevaluation.launchpadmobileevaluation
baseline_dir="${2:-}"
baseline=""
if [[ -n "$baseline_dir" ]]; then
    for candidate in "$baseline_dir"/LaunchpadMobile-0.1-x86_64-*-signed-test.apk; do
        if [[ -f "$candidate" ]]; then baseline="$candidate"; break; fi
    done
fi
expected_head="$(basename "$apk" | grep -oE '[a-f0-9]{40}')"
expected_version="$("$aapt" dump badging "$apk" | sed -n "s/^package:.* versionCode='\([^']*\)'.*/\1/p")"
if [[ -n "$baseline" ]]; then
    old_version="$("$aapt" dump badging "$baseline" | sed -n "s/^package:.* versionCode='\([^']*\)'.*/\1/p")"
    if [[ ! "$old_version" =~ ^[0-9]+$ || ! "$expected_version" =~ ^[0-9]+$ || "$old_version" -ge "$expected_version" ]]; then
        echo "::warning::Previous APK is not older; in-place upgrade not verified"
        baseline=""
    fi
fi
adb install -r "${baseline:-$apk}"
activity="$(adb shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER "$package" | tr -d '\r' | tail -n 1)"
[[ "$activity" == "$package/"* ]]
logs="$(mktemp)"
log_pid=""
trap 'if [[ -n "$log_pid" ]]; then kill "$log_pid" 2>/dev/null || true; fi; rm -f "$logs"' EXIT

run_phase() {
    local phase="$1" marker="$2" head="$3" version="${4:-}"
    adb shell am force-stop "$package"
    adb shell "run-as $package sh -c 'mkdir -p files; printf $phase > files/lpd-keystore-selftest'"
    adb logcat -c
    : > "$logs"
    adb logcat -b main -b system -b crash -v brief > "$logs" &
    log_pid=$!
    adb shell am start -W -n "$activity"
    for ((i=0;i<180;i++)); do
        if grep -q 'LPD_AND_MOBILE_TRANSPORT_READY' "$logs" && grep -q 'LPD_AND_MOBILE_WORKSPACE_START_OK' "$logs" && grep -q 'LPD_AND_MOBILE_KEYSTORE_READY' "$logs" && grep -q "$marker" "$logs" &&
           grep -Fq "LPD_AND_MOBILE_BUILD $head QML match" "$logs" &&
           { [[ -z "$version" ]] || grep -Fq "LPD_AND_MOBILE_PACKAGE $version match" "$logs"; }; then
            adb shell pidof "$package"
            grep -E 'LPD_ANDROID_(PACKAGE|CLASSLOADER_)|LPD_AND_MOBILE_(BUILD |PACKAGE |CODEC |TRANSPORT_READY|WORKSPACE_START_OK|KEYSTORE_READY|KEYSTORE_WRITTEN|KEYSTORE_RESTORED_AND_REMOVED)' "$logs" | tail -n 20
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

if [[ -n "$baseline" ]]; then
    old_head="$(basename "$baseline" | grep -oE '[a-f0-9]{40}')"
    echo "In-place APK upgrade baseline: $old_head ($old_version); target: $expected_head ($expected_version)"
    run_phase write LPD_AND_MOBILE_KEYSTORE_WRITTEN "$old_head"
    adb shell am force-stop "$package"
    adb install -r "$apk"
    run_phase restore LPD_AND_MOBILE_KEYSTORE_RESTORED_AND_REMOVED "$expected_head" "$expected_version"
    echo "In-place APK upgrade from $old_version to $expected_version; extracted build identity and Keystore restoration: PASS" | tee -a "$GITHUB_STEP_SUMMARY"
else
    echo "In-place APK upgrade: NOT_VERIFIED (no eligible baseline artifact)" | tee -a "$GITHUB_STEP_SUMMARY"
fi
run_phase write LPD_AND_MOBILE_KEYSTORE_WRITTEN "$expected_head" "$expected_version"
# Corrupt only the emulator's extracted QML, not the APK, settings or
# encrypted fixture. Startup must repair it even with matching versionCode.
adb shell am force-stop "$package"
adb shell "run-as $package sh -c 'printf broken > files/app/Main.qml'"
run_phase restore LPD_AND_MOBILE_KEYSTORE_RESTORED_AND_REMOVED "$expected_head" "$expected_version"
echo "Native product startup, verified TLS setup, extracted QML repair, AndroidKeyStore AES/GCM encryption, process restart, restore and local fixture deletion: PASS" | tee -a "$GITHUB_STEP_SUMMARY"
