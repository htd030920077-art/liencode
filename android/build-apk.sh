#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_JAR:?Set path to Android 35 android.jar}"
: "${BUILD_TOOLS:?Set path to Android 35 build-tools directory}"
: "${KEYSTORE:?Set path to APK signing keystore}"
: "${KEY_ALIAS:?Set keystore alias}"
out="${1:-LienCode.apk}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/classes" "$tmp/dex" "$tmp/gen"
"$BUILD_TOOLS/aapt2" compile --dir app/src/main/res -o "$tmp/res.zip"
sed 's/<manifest /<manifest package="vn.liencode.mobile" /' app/src/main/AndroidManifest.xml > "$tmp/AndroidManifest.xml"
"$BUILD_TOOLS/aapt2" link -I "$ANDROID_JAR" --manifest "$tmp/AndroidManifest.xml" --java "$tmp/gen" -o "$tmp/base.apk" "$tmp/res.zip"
javac -source 8 -target 8 -classpath "$ANDROID_JAR" -d "$tmp/classes" $(find app/src/main/java "$tmp/gen" -name '*.java')
"$BUILD_TOOLS/d8" --lib "$ANDROID_JAR" --min-api 26 --output "$tmp/dex" $(find "$tmp/classes" -name '*.class')
(cd "$tmp/dex"; zip -q "$tmp/base.apk" classes.dex)
"$BUILD_TOOLS/zipalign" -f 4 "$tmp/base.apk" "$tmp/aligned.apk"
"$BUILD_TOOLS/apksigner" sign --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" --out "$out" "$tmp/aligned.apk"
"$BUILD_TOOLS/apksigner" verify --verbose "$out"
