#!/usr/bin/env python3
"""Check a built Turnip driver zip before it becomes an FCL plugin APK.

The zip is what `build_turnip.sh` plus the workflow's "Rename ZIP" step produce: exactly
`libvulkan_freedreno.so` + `meta.json`, the meta named for this release, and an AArch64 Android
HAL-style driver (it exports HMI). The plugin APK ships the same library, so a zip that fails here
would become an APK that never loads.

Any failed check exits 1. The facts are written to --report as JSON for the release body.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

# Strings the recipe puts into the binary. Presence only: upstream Mesa taking one of these over
# must not fail a build, a recipe that did not land must.
VARIANT_MARKERS = {
    "regular": [],
    "a8xx": ["Adreno (TM) 825", "deck_emu"],
    "710-720-test": ["FD710", "FD720", "FD722"],
    # A boolean in the device table: no string to look for. patches/8g2_oneui.py fails the build if it cannot apply.
    "8g2-oneui": [],
    # The default driver (every Adreno): the A8xx recipe plus the A722 entry (patches/one/one_gpu_gates.py asserts the gates).
    "aio": ["Adreno (TM) 825", "deck_emu", "FD722"],
}
GPU_NAME_RE = re.compile(rb"(?<=\x00)(FD[0-9]{3}|Adreno \(TM\) [0-9X][0-9X-]*|Adreno X[0-9][0-9-]*)(?=\x00)")


class Checks:
    def __init__(self):
        self.items = []

    def check(self, ok, what):
        self.items.append({"ok": bool(ok), "check": what})
        print(("  PASS  " if ok else "  FAIL  ") + what)
        return ok

    @property
    def failed(self):
        return [c["check"] for c in self.items if not c["ok"]]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"{' '.join(cmd)} failed ({r.returncode}): {r.stderr.strip()}")
    return r.stdout


def elf_header_ok(data):
    # ELF magic, 64-bit, little-endian, e_machine 0xB7 (AArch64), as FCL's loader expects.
    return (len(data) >= 20 and data[:4] == b"\x7fELF" and data[4] == 2 and data[5] == 1
            and int.from_bytes(data[18:20], "little") == 0xB7)


def dynamic(readelf, path):
    out = run([readelf, "-d", "-W", path])
    needed = re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", out)
    soname = re.findall(r"\(SONAME\)\s+Library soname: \[([^\]]+)\]", out)
    return needed, (soname[0] if soname else "")


def dyn_syms(readelf, path):
    """[(name, type, bind, ndx)] from the dynamic symbol table."""
    syms = []
    for line in run([readelf, "--dyn-syms", "-W", path]).splitlines():
        if not re.match(r"^\s*\d+:", line):
            continue
        tok = [t for t in line.split() if not (t.startswith("[") and t.endswith("]"))]
        if len(tok) < 8:
            continue
        syms.append((tok[7].split("@")[0], tok[3], tok[4], tok[6]))
    return syms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--variant", required=True)
    ap.add_argument("--expect-name", required=True, help="meta.json name")
    ap.add_argument("--expect-package-version", default="")
    ap.add_argument("--build-report", default="", help="JSON facts from the build to merge in")
    ap.add_argument("--report", required=True)
    ap.add_argument("--readelf", default="readelf")
    a = ap.parse_args()

    report = {}
    if a.build_report:
        with open(a.build_report) as f:
            report = json.load(f)

    zname = os.path.basename(a.zip)
    print(f"== verifying driver zip {zname} (variant {a.variant})")
    c = Checks()
    zdata = open(a.zip, "rb").read()

    with zipfile.ZipFile(a.zip) as z:
        infos = z.infolist()
        entries = sorted(i.filename for i in infos)
        files = {i.filename: z.read(i) for i in infos if not i.is_dir()}
    c.check(zipfile.is_zipfile(a.zip), "is a zip archive")

    expected = ["libvulkan_freedreno.so", "meta.json"]
    c.check(entries == expected, f"zip entries are exactly {expected} (got {entries})")

    so = files.get("libvulkan_freedreno.so", b"")
    c.check(elf_header_ok(so), "libvulkan_freedreno.so is a 64-bit little-endian AArch64 ELF")

    try:
        meta = json.loads(files.get("meta.json", b"{}").decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        meta = {}
        c.check(False, f"meta.json parses ({e})")
    c.check(meta.get("schemaVersion") == 1, "meta.json schemaVersion 1")
    c.check(meta.get("name") == a.expect_name, f"meta.json name == '{a.expect_name}' (got '{meta.get('name')}')")
    c.check(re.fullmatch(r"Vulkan 1\.\d+\.\d+", str(meta.get("driverVersion", ""))) is not None,
            f"meta.json driverVersion looks like 'Vulkan 1.x.y' (got '{meta.get('driverVersion')}')")
    if a.expect_package_version:
        c.check(str(meta.get("packageVersion")) == a.expect_package_version,
                f"meta.json packageVersion == {a.expect_package_version} (got {meta.get('packageVersion')})")

    with tempfile.TemporaryDirectory() as td:
        sop = os.path.join(td, "libvulkan_freedreno.so")
        open(sop, "wb").write(so)
        needed, soname = dynamic(a.readelf, sop)
        syms = dyn_syms(a.readelf, sop)
        versions = run([a.readelf, "-V", "-W", sop])

    defined = {n: (t, b) for n, t, b, ndx in syms if ndx != "UND" and n}
    gpu_names = sorted({m.decode() for m in GPU_NAME_RE.findall(so)})

    print(f"  NEEDED: {' '.join(needed)}")
    print(f"  SONAME: {soname}")
    print(f"  HMI exported: {'HMI' in defined}")
    print(f"  GPU names: {' '.join(gpu_names)}")

    c.check(soname == "libvulkan_freedreno.so", f"SONAME is libvulkan_freedreno.so (got '{soname}')")
    c.check(b"drirc.d" not in so and "libexpat.so.1" not in needed,
            "driconf defaults are built in (no drirc.d path, no libexpat)")
    c.check("libc.so" in needed, "NEEDED has bionic libc.so")
    c.check("libc.so.6" not in needed and "GLIBC_" not in versions, "no glibc (libc.so.6 / GLIBC_ version refs)")
    c.check("HMI" in defined, "exports HMI (Android HAL driver, what FCL loads)")

    if a.variant not in VARIANT_MARKERS:
        print(f"  note: no marker list for variant '{a.variant}'")
    for m in VARIANT_MARKERS.get(a.variant, []):
        c.check(m.encode() in so, f"recipe marker '{m}' is in the binary")

    report.update({
        "platform": "android",
        "variant": a.variant,
        "zip": zname,
        "size": len(zdata),
        "sha256": hashlib.sha256(zdata).hexdigest(),
        "entries": entries,
        "so_size": len(so),
        "meta": meta,
        "needed": needed,
        "soname": soname,
        "exports_hmi": "HMI" in defined,
        "gpu_names": gpu_names,
        "checks": c.items,
        "verified": not c.failed,
    })
    with open(a.report, "w") as f:
        json.dump(report, f, indent=2)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"### {zname}\n\n")
            f.write(f"- NEEDED: `{' '.join(needed)}`\n- GPU names: `{' '.join(gpu_names) or 'none'}`\n")
            f.write(f"- checks: {len(c.items) - len(c.failed)}/{len(c.items)} passed\n\n")

    if c.failed:
        print(f"== {zname}: {len(c.failed)} check(s) FAILED")
        return 1
    print(f"== {zname}: all {len(c.items)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
