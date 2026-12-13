#!/usr/bin/env bash
# Package one built Turnip driver ZIP into a FoldCraftLauncher driver-plugin APK.
#
#   usage: build_fcl_plugin.sh <driver.zip> <out.apk> <application-id-suffix> [display name]
#
# The driver ZIP is the Android (bionic) one: FCL loads it in-process on the device, so the Wayland
# and Linux builds of the same driver cannot be used. The display name defaults to the name in the
# ZIP's meta.json, which is what an AdrenoTools app would show for the same build.
#
# FCL identifies the plugin by the manifest meta-data (fclPlugin / driver / driver_lib / driver_gpu);
# app/build.gradle.kts fills those in from the environment variables set below.
set -euo pipefail

repo_dir=$(cd "$(dirname "$0")/../.." && pwd)
zip_path=${1:?driver zip}
out_apk=${2:?output apk}
id_suffix=${3:?application id suffix}
display=${4:-}
plugin_dir="$repo_dir/fcl-plugin"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

[ -f "$zip_path" ] || { echo "driver ZIP not found: $zip_path" >&2; exit 1; }

unzip -q "$zip_path" libvulkan_freedreno.so meta.json -d "$work/driver"
[ -f "$work/driver/libvulkan_freedreno.so" ] || {
  echo "$zip_path has no libvulkan_freedreno.so — is it a driver ZIP?" >&2
  exit 1
}

if [ -z "$display" ]; then
  display=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$work/driver/meta.json")
fi
[ -n "$display" ] || { echo "empty driver name" >&2; exit 1; }

# AGP expects jniLibs/<abi>/libvulkan_freedreno.so.
install -D -m 0644 "$work/driver/libvulkan_freedreno.so" \
  "$plugin_dir/app/src/main/jniLibs/arm64-v8a/libvulkan_freedreno.so"

# Resolve the output path against the caller's working directory before the cd below: the workflow
# passes a relative path ("out/Turnip-<tag>.apk") and read it back from the repo root afterwards.
out_dir=$(cd "$(dirname "$out_apk")" 2>/dev/null && pwd || { mkdir -p "$(dirname "$out_apk")" && cd "$(dirname "$out_apk")" && pwd; })
out_apk="$out_dir/$(basename "$out_apk")"

cd "$plugin_dir"
chmod +x gradlew
FCL_DRIVER_NAME="$display" \
FCL_APPLICATION_ID_SUFFIX="$id_suffix" \
FCL_VERSION_NAME="${FCL_VERSION_NAME:-1.0}" \
FCL_VERSION_CODE="${FCL_VERSION_CODE:-1}" \
./gradlew --no-daemon --console=plain assembleRelease

apk="$plugin_dir/app/build/outputs/apk/release/app-release.apk"
if [ ! -f "$apk" ]; then
  # AGP names the file differently when a build type is unsigned; take whatever it produced.
  apk=$(ls "$plugin_dir"/app/build/outputs/apk/release/*.apk 2>/dev/null | head -1 || true)
fi
[ -f "${apk:-}" ] || { echo "APK was not produced under app/build/outputs/apk/release/" >&2; exit 1; }

mkdir -p "$(dirname "$out_apk")"
cp "$apk" "$out_apk"
[ -f "$out_apk" ] || { echo "APK was not written to $out_apk" >&2; exit 1; }
unzip -l "$out_apk" | grep -q 'lib/arm64-v8a/libvulkan_freedreno.so' || {
  echo "APK does not contain the FCL driver library" >&2
  exit 1
}

echo "FCL plugin: $out_apk (driver '$display', package .$id_suffix)"
