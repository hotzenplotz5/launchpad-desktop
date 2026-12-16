#!/usr/bin/env bash
# Shared isolated Android Qt build; probe and mobile app are separate packages.
set -euo pipefail
variant="${1:?probe or mobile}"
arch="${2:?wheel architecture}"
abi="${3:?APK ABI}"
case "$variant" in
  probe) app=LaunchpadMobileEvaluation; modules="__init__ project_profiles dashboard_metrics launchpad git_discovery"; files=(main.py Main.qml verified_https.py) ;;
  mobile) app=LaunchpadMobile; modules="__init__ project_profiles dashboard_metrics launchpad git_discovery github_actions recipe_admin operations auth build_management publication_chain repository_links project_overview package_refresh package_overview repository_preferences ppa_admin ppa_build_config actions_commands repository_delete cache copy_workflow project_assistant build_notices ui_state multi_dashboard updates update_download application preflight packaging_draft packaging_templates source_patches quilt_series quilt_review chain_execution repair_tracking deb_inspection"; files=(main.py Main.qml workspace.py remote_views.py mobile_auth.py android_credentials.py admin_forms.py build_monitor.py mobile_updates.py monitor_journal.py background_monitor.py mobile_text.py) ;;
  *) exit 2 ;;
esac
case "$arch/$abi" in aarch64/arm64-v8a|x86_64/x86_64) ;; *) exit 2 ;; esac
repo="$(cd "$(dirname "$0")/.." && pwd)"
stage="$RUNNER_TEMP/mobile-$variant"
wheels="$RUNNER_TEMP/android-wheels"
sudo apt-get update
sudo apt-get install -y --no-install-recommends build-essential autoconf automake libtool libltdl-dev pkg-config zip unzip zlib1g-dev libffi-dev libssl-dev libgl1 libegl1 libxkbcommon0
# The mobile liblzma recipe regenerates its build system with autoreconf,
# which invokes autopoint. The probe does not include that recipe.
if [ "$variant" = mobile ]; then
  sudo apt-get install -y --no-install-recommends autopoint gettext
fi
python -m venv "$RUNNER_TEMP/android-venv"
source "$RUNNER_TEMP/android-venv/bin/activate"
python -m pip install PySide6==6.11.3
python -m pip install -r "$(python -c 'from pathlib import Path; import PySide6; print(Path(PySide6.__file__).parent / "scripts" / "requirements-android.txt")')"
python -m pip install certifi==2026.11.20
if [ "$variant" = mobile ]; then
  LPD_MOBILE_P4A="$RUNNER_TEMP/p4a-mobile" python "$repo/android/probe/configure_deployment.py"
else
  python "$repo/android/probe/configure_deployment.py"
fi
mkdir -p "$wheels" "$stage/launchpad_desktop"
for file in "${files[@]}"; do
  cp "$repo/android/$variant/$file" "$stage/"
done
if [ "$variant" = mobile ]; then
  cp "$repo/android/probe/verified_https.py" "$stage/"
  revision="$(git -C "$repo" rev-parse HEAD)"
  python - "$stage" "$revision" "$abi" <<'PY'
import hashlib, json, os, pathlib, sys
stage = pathlib.Path(sys.argv[1])
info = {"commit": sys.argv[2], "qml_sha256": hashlib.sha256((stage / "Main.qml").read_bytes()).hexdigest(),
        "abi": sys.argv[3], "run_number": int(os.environ.get("GITHUB_RUN_NUMBER", "0"))}
(stage / "build-info.json").write_text(json.dumps(info), encoding="utf-8")
print("Mobile build identity:", info)
PY
fi
cp "$(python -c 'import certifi; print(certifi.where())')" "$stage/ca-bundle.pem"
test -s "$stage/ca-bundle.pem"
for module in $modules; do
  cp "$repo/src/launchpad_desktop/$module.py" "$stage/launchpad_desktop/"
done
for module in pyside6 shiboken6; do
  wheel="$module-6.11.3-6.11.3-cp311-cp311-android_$arch.whl"
  curl --fail --location --retry 2 "https://download.qt.io/official_releases/QtForPython/$module/$wheel" -o "$wheels/$wheel"
done
sha256sum "$wheels/"*.whl
test -d "$ANDROID_HOME/ndk/27.2.12479018"
java -version
sdkmanager --version
if [ ! -x "$ANDROID_HOME/tools/bin/sdkmanager" ]; then
  sdkmanager_path="$(command -v sdkmanager)"
  mkdir -p "$ANDROID_HOME/tools/bin"
  ln -s "$sdkmanager_path" "$ANDROID_HOME/tools/bin/sdkmanager"
fi
"$ANDROID_HOME/tools/bin/sdkmanager" --version
cd "$stage"
pyside6-android-deploy --force --verbose --keep-deployment-files --name "$app" \
  --wheel-pyside "$wheels/pyside6-6.11.3-6.11.3-cp311-cp311-android_$arch.whl" \
  --wheel-shiboken "$wheels/shiboken6-6.11.3-6.11.3-cp311-cp311-android_$arch.whl" \
  --sdk-path "$ANDROID_HOME" --ndk-path "$ANDROID_HOME/ndk/27.2.12479018" \
  --extra-modules Quick,QuickControls2,Qml,Network
apk="$app-0.1-$abi-debug.apk"
test -s "$apk"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$apk"
unzip -Z1 "$apk" | grep -Fx "lib/$abi/libpython3.11.so"
"$ANDROID_HOME/build-tools/36.0.0/aapt" dump permissions "$apk" | grep -F android.permission.INTERNET
sha256sum "$apk"

if [ "$variant" = mobile ]; then
  # Inspect the final package, not just the staging tree. Diagnostic only;
  # report a mismatch explicitly without adding a separate CI approval gate.
  python - "$apk" "$stage" <<'PY'
import hashlib, io, json, pathlib, sys, tarfile, zipfile
apk, stage = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
try:
    expected = json.loads((stage / "build-info.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(apk) as archive:
        with tarfile.open(fileobj=io.BytesIO(archive.read("assets/private.tar")), mode="r:*") as payload:
            def read(name):
                matches = [m for m in payload.getmembers()
                           if m.isfile() and pathlib.PurePosixPath(m.name).name == name]
                if len(matches) != 1:
                    raise ValueError(f"{name}: {len(matches)} entries")
                return payload.extractfile(matches[0]).read()
            packaged = json.loads(read("build-info.json"))
            digest = hashlib.sha256(read("Main.qml")).hexdigest()
            # p4a may ship compiled Python bytecode instead of source.
            names = [pathlib.PurePosixPath(m.name) for m in payload.getmembers() if m.isfile()]
            overview = [p for p in names if "launchpad_desktop" in p.parts and
                        (p.name == "package_overview.py" or
                         (p.name.startswith("package_overview.") and p.suffix == ".pyc"))]
            if any(p.name == "package_overview.py" for p in overview):
                if read("package_overview.py") == (stage / "launchpad_desktop/package_overview.py").read_bytes():
                    print("Mobile APK package_overview.py MATCH")
                else:
                    print("::warning::Mobile APK package_overview.py MISMATCH")
            elif overview:
                print("Mobile APK package_overview bytecode PRESENT; import verified separately at runtime")
            else:
                print("::warning::Mobile APK package_overview NOT_FOUND in private.tar")
    if packaged != expected or digest != expected["qml_sha256"]:
        print("::warning::Mobile APK payload identity MISMATCH")
    else:
        print("Mobile APK payload identity MATCH:", packaged["commit"], digest)
except (OSError, KeyError, ValueError, tarfile.TarError, zipfile.BadZipFile) as exc:
    print("::warning::Mobile APK payload identity NOT_VERIFIED:", type(exc).__name__, str(exc))
PY
  "$ANDROID_HOME/build-tools/36.0.0/apksigner" verify --print-certs "$apk"
  badging_all="$("$ANDROID_HOME/build-tools/36.0.0/aapt" dump badging "$apk")"
  badging="$(printf '%s\n' "$badging_all" | sed -n '1p')"
  printf '%s\n' "$badging"
  if [[ "$badging_all" == *"application-label:'Launchpad App'"* ]]; then
    echo "Mobile APK display name MATCH: Launchpad App"
  else
    echo "::warning::Mobile APK display name NOT_VERIFIED"
  fi
  if [[ "${GITHUB_RUN_NUMBER:-0}" =~ ^[1-9][0-9]*$ ]]; then
    expected_code=$((100000 + GITHUB_RUN_NUMBER))
    if [[ "$badging" == *"versionCode='$expected_code'"* ]]; then
      echo "Mobile APK versionCode MATCH: $expected_code"
    else
      echo "::warning::Mobile APK versionCode MISMATCH: expected $expected_code"
    fi
  fi
  mv "$apk" "$app-0.1-$abi-$revision-debug.apk"
fi
