#!/usr/bin/env bash
# Shared isolated Android Qt build; probe and mobile app are separate packages.
set -euo pipefail
variant="${1:?probe or mobile}"
arch="${2:?wheel architecture}"
abi="${3:?APK ABI}"
case "$variant" in
  probe) app=LaunchpadMobileEvaluation; modules="__init__ project_profiles dashboard_metrics launchpad git_discovery"; files=(main.py Main.qml verified_https.py) ;;
  mobile) app=LaunchpadMobile; modules="__init__ project_profiles dashboard_metrics launchpad git_discovery github_actions recipe_admin operations auth build_management publication_chain repository_links project_overview ppa_admin ppa_build_config actions_commands repository_delete cache copy_workflow project_assistant build_notices"; files=(main.py Main.qml workspace.py remote_views.py mobile_auth.py android_credentials.py admin_forms.py build_monitor.py) ;;
  *) exit 2 ;;
esac
case "$arch/$abi" in aarch64/arm64-v8a|x86_64/x86_64) ;; *) exit 2 ;; esac
repo="$(cd "$(dirname "$0")/.." && pwd)"
stage="$RUNNER_TEMP/mobile-$variant"
wheels="$RUNNER_TEMP/android-wheels"
sudo apt-get update
sudo apt-get install -y --no-install-recommends build-essential autoconf automake libtool libltdl-dev pkg-config zip unzip zlib1g-dev libffi-dev libssl-dev libgl1 libegl1 libxkbcommon0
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
