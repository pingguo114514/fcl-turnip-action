#!/usr/bin/env python3
"""Verify a FoldCraftLauncher driver-plugin APK and emit a JSON report for the release body.

An APK that fails here must not be published: FCL lists the plugin from its manifest meta-data and
loads the library it names, so a wrong name, a missing library or a non-bionic ELF is a plugin that
either never appears in the launcher list or falls back to the system driver silently.
"""
import argparse
import hashlib
import json
import zipfile

LIB = "lib/arm64-v8a/libvulkan_freedreno.so"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", required=True)
    ap.add_argument("--variant", required=True)
    ap.add_argument("--expect-name", required=True)
    ap.add_argument("--mesa-commit", required=True)
    ap.add_argument("--report", required=True)
    a = ap.parse_args()

    checks = []

    def check(ok, what):
        checks.append({"ok": bool(ok), "check": what})
        print(("  PASS  " if ok else "  FAIL  ") + what)

    data = open(a.apk, "rb").read()
    check(zipfile.is_zipfile(a.apk), "is an APK (ZIP) archive")

    names, manifest, so = [], b"", b""
    with zipfile.ZipFile(a.apk) as z:
        names = z.namelist()
        check(LIB in names, f"contains {LIB}")
        if "AndroidManifest.xml" in names:
            manifest = z.read("AndroidManifest.xml")
        check(bool(manifest), "contains AndroidManifest.xml")
        if LIB in names:
            so = z.read(LIB)

    # The plugin metadata is compiled into the manifest's binary string pool. Checking the string
    # pool catches a build that baked in another variant's name or lost the driver keys entirely.
    check(a.expect_name.encode("utf-8") in manifest
          or a.expect_name.encode("utf-16le") in manifest,
          f"manifest carries the driver name '{a.expect_name}'")
    check(b"libvulkan_freedreno.so" in manifest
          or b"libvulkan_freedreno.so".decode().encode("utf-16le") in manifest,
          "manifest names libvulkan_freedreno.so as the driver library")
    check(b"adreno" in manifest or "adreno".encode("utf-16le") in manifest,
          "manifest targets the adreno GPU family")

    # FCL dlopen()s this file inside the game process: it has to be a bionic AArch64 shared object.
    check(len(so) >= 20 and so[:4] == b"\x7fELF" and so[4] == 2 and so[5] == 1
          and int.from_bytes(so[18:20], "little") == 0xB7,
          "driver library is a 64-bit little-endian AArch64 ELF")
    check(not any(n.startswith("lib/") and not n.startswith("lib/arm64-v8a/") for n in names),
          "ships only arm64-v8a native libraries")

    report = {
        "platform": "fcl",
        "variant": a.variant,
        "apk": a.apk.rsplit("/", 1)[-1],
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "driver_name": a.expect_name,
        "mesa_commit": a.mesa_commit,
        "checks": checks,
        "verified": all(c["ok"] for c in checks),
    }
    with open(a.report, "w") as f:
        json.dump(report, f, indent=2)
    return 0 if report["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
