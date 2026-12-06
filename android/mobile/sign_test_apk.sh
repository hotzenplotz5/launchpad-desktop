#!/usr/bin/env bash
# Private maintainer test signing; no release upload, no key in the checkout.
set -euo pipefail
apk="${1:?debug APK required}"
test -f "$apk"
signer="${ANDROID_HOME:?}/build-tools/36.0.0/apksigner"
if [[ -z "${LPD_ANDROID_SIGNING_KEY_B64:-}" && -z "${LPD_ANDROID_SIGNING_PASSWORD:-}" ]]; then
  echo "No maintainer signing key configured; ephemeral debug APK (not a reliable update)."
  printf 'apk=%s\n' "$apk" >> "${GITHUB_OUTPUT:?}"
  exit 0
fi
if [[ -z "${LPD_ANDROID_SIGNING_KEY_B64:-}" || -z "${LPD_ANDROID_SIGNING_PASSWORD:-}" ]]; then
  echo "::error::Incomplete maintainer signing configuration; no silent key substitution."
  exit 1
fi
umask 077
scratch="$(mktemp -d "${RUNNER_TEMP:?}/mobile-sign.XXXXXXXX")"
trap 'rm -rf -- "$scratch"' EXIT
printf '%s' "$LPD_ANDROID_SIGNING_KEY_B64" | base64 --decode > "$scratch/key.p12"
unset LPD_ANDROID_SIGNING_KEY_B64
signed="${apk%-debug.apk}-signed-test.apk"
[[ "$signed" != "$apk" ]]
# Already zip-aligned by the Android build. Re-sign the existing APK; no
# manifest or payload edits and no credentials in the command arguments.
"$signer" sign --ks "$scratch/key.p12" --ks-type PKCS12 \
  --ks-key-alias launchpad-mobile \
  --ks-pass env:LPD_ANDROID_SIGNING_PASSWORD \
  --key-pass env:LPD_ANDROID_SIGNING_PASSWORD \
  --out "$scratch/signed.apk" "$apk"
unset LPD_ANDROID_SIGNING_PASSWORD
"$signer" verify --print-certs "$scratch/signed.apk"
mv "$scratch/signed.apk" "$signed"
sha256sum "$signed"
printf 'apk=%s\n' "$signed" >> "${GITHUB_OUTPUT:?}"
echo "Maintainer-signed private test APK. Same key required for future updates."
