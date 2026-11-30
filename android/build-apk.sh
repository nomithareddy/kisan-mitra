#!/usr/bin/env bash
set -euo pipefail

project="$(cd "$(dirname "$0")" && pwd)"
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Library/Android/sdk}}"
tools="$sdk/build-tools/${ANDROID_BUILD_TOOLS_VERSION:-36.0.0}"
platform="$sdk/platforms/android-${ANDROID_PLATFORM:-36}/android.jar"
output="$project/build"
work="$(mktemp -d "$output-work.XXXXXX" 2>/dev/null || mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$output" "$work/classes" "$work/dex"

if [[ -n "${JAVA_HOME:-}" ]]; then
    export PATH="$JAVA_HOME/bin:$PATH"
fi
test -f "$platform"
"$tools/aapt2" compile --dir "$project/res" -o "$work/resources.zip"
"$tools/aapt2" link -I "$platform" --manifest "$project/AndroidManifest.xml" \
    -o "$work/raw.apk" "$work/resources.zip"
javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$platform:$tools/core-lambda-stubs.jar" -d "$work/classes" \
    "$project/src/in/kisanmitra/app/"*.java
jar cf "$work/classes.jar" -C "$work/classes" .
"$tools/d8" --min-api 23 --lib "$platform" --output "$work/dex" "$work/classes.jar"
(cd "$work/dex" && zip -q "$work/raw.apk" classes.dex)
"$tools/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"

debug_key="$output/demo-signing.jks"
if [[ ! -f "$debug_key" ]]; then
    keytool -genkeypair -keystore "$debug_key" -storepass android -keypass android -alias androiddebugkey \
        -dname "CN=Kisan Mitra Demo,O=Kisan Mitra" -keyalg RSA -keysize 2048 -validity 365
fi
"$tools/apksigner" sign --ks "$debug_key" --ks-pass pass:android --key-pass pass:android \
    --out "$output/kisan-mitra.apk" "$work/aligned.apk"
"$tools/apksigner" verify --verbose "$output/kisan-mitra.apk"
printf '%s\n' "$output/kisan-mitra.apk"
