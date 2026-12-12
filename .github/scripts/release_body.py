#!/usr/bin/env python3
"""Write the release body for a FCL-plugin release and list the APKs to attach.

Inputs:
  --info DIR      release-info/ from the resolve job (tag, Mesa commit, versions, dates)
  --apks DIR      every APK the fcl legs uploaded
  --reports DIR   the verify_fcl_plugin.py report of each leg that got that far
  --out FILE      release body (Markdown)
  --assets FILE   the APK paths to attach, one per line: only APKs whose report says verified,
                  whose sha256 matches the downloaded file and whose Mesa commit is this run's

Exit 1 when not a single APK qualifies: without one there is no release. Anything individually
missing is written into the body instead.
"""
import argparse
import hashlib
import json
import os

MESA_URL = "https://gitlab.freedesktop.org/mesa/mesa/-/commit/"

# variant, label, GPUs, APK name suffix, short note
DRIVERS = [
    ("regular", "Standard", "Adreno 6xx / 7xx (Snapdragon 8 Gen 3 and older)", "",
     "Plain Mesa main, no GPU-specific patches. The safe default for anything that is not an 8 Elite "
     "or an A710/A720/A722."),
    ("a8xx", "A8xx", "Adreno 810 / 812 / 825 / 829 / 830 / 840 / 850 (Snapdragon 8 Elite)", "-A8xx",
     "The turnip/gen8 A8xx stack plus mesh-shader / wave32 emulation and the A8xx hang fixes. Experimental."),
    ("710-720-test", "A710 / A720 / A722", "Adreno 710 / 720 / 722", "-710-720-Test",
     "Hardware-captured registers for GPUs Mesa has no upstream support for yet. Unverified on real "
     "hardware — try `TU_DEBUG=sysmem` if it glitches."),
    ("8g2-oneui", "8 Gen 2 One UI", "Adreno 740 (Snapdragon 8 Gen 2) on newer firmware", "-8G2-OneUI",
     "Only for 8 Gen 2 devices whose UI glitches or flickers with the Standard driver (Samsung One UI). "
     "On other 8 Gen 2 devices it causes that glitch."),
    ("aio", "Banners-AIO", "Every Adreno: 6xx, 7xx, 710 / 720 / 722, 8xx", "-Banners-AIO",
     "The A8xx recipe plus the A722 entry in one driver, every change gated to the GPUs it is for. "
     "One APK for any Adreno."),
]


def read(info, name):
    try:
        with open(os.path.join(info, name)) as f:
            return f.read().strip()
    except OSError:
        return ""


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--info", required=True)
    ap.add_argument("--apks", required=True)
    ap.add_argument("--reports", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--assets", required=True)
    a = ap.parse_args()

    tag = read(a.info, "tag.txt")
    mesa = read(a.info, "mesa_version.txt")
    githash_full = read(a.info, "githash_full.txt")
    githash = read(a.info, "githash.txt")
    commit_date = read(a.info, "commit_date.txt")
    commit_title = read(a.info, "commit_title.txt")
    vulkan = read(a.info, "vulkan_version.txt")

    reports = {}
    if os.path.isdir(a.reports):
        for name in os.listdir(a.reports):
            if name.endswith(".json"):
                try:
                    with open(os.path.join(a.reports, name)) as f:
                        reports[name] = json.load(f)
                except (OSError, ValueError):
                    pass

    assets, rows, missing = [], [], []
    for variant, label, gpus, suffix, _note in DRIVERS:
        name = f"FCL-{tag}{suffix}.apk"
        path = os.path.join(a.apks, name)
        rep = reports.get(f"report-fcl-{variant}.json")
        why = ""
        if not os.path.isfile(path):
            why = "did not build"
        elif rep is None:
            why = "no verification report"
        elif not rep.get("verified"):
            why = "failed verification"
        elif rep.get("mesa_commit") != githash_full:
            why = f"built Mesa {str(rep.get('mesa_commit'))[:10]}, not this release's commit"
        elif rep.get("sha256") != sha256(path):
            why = "APK differs from the verified one"
        if why:
            missing.append((label, why))
            rows.append(f"| **{label}** | {gpus} | ❌ not published | — |")
            print(f"{name}: NOT INCLUDED ({why})")
            continue
        size = os.path.getsize(path) / (1024 * 1024)
        assets.append(path)
        rows.append(f"| **{label}** | {gpus} | `{name}` | {size:.1f} MB |")
        print(f"{name}: OK")

    out = []
    w = out.append
    w(f"# Turnip FCL plugins {tag}")
    w("")
    w(f"Mesa **{mesa}** · commit [`{githash}`]({MESA_URL}{githash_full}) ({commit_date}) · {vulkan}")
    w("")
    w(f"> `{commit_title}`")
    w("")
    w("Each APK is a [FoldCraftLauncher](https://github.com/FCL-Team/FoldCraftLauncher) driver plugin "
      "containing this repo's Turnip build for one GPU family: install it, then pick the driver in FCL "
      "under *版本设置 → 驱动*. Built automatically from `mesa/main`.")
    w("")
    w("### Downloads")
    w("")
    w("| Driver | GPUs | APK | Size |")
    w("| :--- | :--- | :--- | :--- |")
    out.extend(rows)
    w("")
    if missing:
        by_reason = {}
        for label, why in missing:
            by_reason.setdefault(why, []).append(label)
        for why, labels in by_reason.items():
            w(f"> ❌ {', '.join('**' + l + '**' for l in labels)} — {why}. "
              "The APKs above are unaffected.")
        w("")

    w("### Install")
    w("")
    w("1. Download the APK for your GPU and install it. Android asks to allow installs from this "
      "source; the package is a plugin, it does not open a game by itself.")
    w("2. In FCL open *版本设置 → 驱动* and select the driver. It is listed under the name on its "
      f"APK, e.g. `Banners-AIO (all SoC) {tag}`.")
    w("3. Launch a game with Vulkan. FCL checks the driver before launch and falls back to the system "
      "driver, with a message, if it cannot initialise.")
    w("")
    w("### Which one?")
    w("")
    w("- **Banners-AIO** — one APK for every Adreno. Each GPU family keeps its own changes (the A8xx "
      "recipe only on A8xx chips, the A722 registers only on the A722). If you are unsure, take this.")
    for _v, label, _g, _s, note in DRIVERS:
        if label == "Banners-AIO":
            continue
        w(f"- **{label}** — {note}")
    w("")
    w("### Notes")
    w("")
    w("- **Turn BCn emulation off** in the app's settings: these drivers read BCn-compressed textures "
      "on the GPU, so the setting only adds work.")
    w("- Tips: `TU_DEBUG=sysmem` if an A8xx or A710/A720/A722 looks glitchy; `TU_DEBUG=deck_emu` if a "
      "game will not start.")
    w("- The APK carries a stripped AArch64 bionic `libvulkan_freedreno.so` built by this repo. No "
      "root, no system driver is replaced.")
    w("")

    with open(a.out, "w") as f:
        f.write("\n".join(out))

    if not assets:
        return 1
    with open(a.assets, "w") as f:
        f.write("".join(p + "\n" for p in assets))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
