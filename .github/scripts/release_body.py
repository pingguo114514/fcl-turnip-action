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
# 顺序即表里的顺序：第一个是不带后缀的默认驱动。
DRIVERS = [
    ("aio", "默认（推荐）", "所有 Adreno：6xx、7xx、710 / 720 / 722、8xx", ""),
    ("a8xx", "A8xx", "Adreno 810 / 812 / 825 / 829 / 830 / 840 / 850（骁龙 8 Elite 系）", "-A8xx"),
    ("710-720-test", "A710 / A720 / A722", "Adreno 710 / 720 / 722", "-710-720-Test"),
    ("8g2-oneui", "8 Gen 2 One UI", "Adreno 740（骁龙 8 Gen 2，新固件）", "-8G2-OneUI"),
    ("regular", "Vanilla", "Adreno 6xx / 7xx（骁龙 8 Gen 3 及更早）", "-Vanilla"),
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
    for variant, label, gpus, suffix in DRIVERS:
        name = f"FCL-{tag}{suffix}.apk"
        path = os.path.join(a.apks, name)
        rep = reports.get(f"report-fcl-{variant}.json")
        why = ""
        if not os.path.isfile(path):
            why = "未构建"
        elif rep is None:
            why = "没有校验报告"
        elif not rep.get("verified"):
            why = "校验未通过"
        elif rep.get("mesa_commit") != githash_full:
            why = f"构建的是 Mesa {str(rep.get('mesa_commit'))[:10]}，不是本次发布的提交"
        elif rep.get("sha256") != sha256(path):
            why = "APK 与校验过的文件不一致"
        if why:
            missing.append((label, why))
            rows.append(f"| **{label}** | {gpus} | ❌ 未发布 | — |")
            print(f"{name}: 未包含（{why}）")
            continue
        size = os.path.getsize(path) / (1024 * 1024)
        assets.append(path)
        rows.append(f"| **{label}** | {gpus} | `{name}` | {size:.1f} MB |")
        print(f"{name}: OK")

    out = []
    w = out.append
    w(f"# FCL Turnip {tag}")
    w("")
    w(f"Mesa **{mesa}** · 提交 [`{githash}`]({MESA_URL}{githash_full})（{commit_date}）· {vulkan}")
    w("")
    w(f"> `{commit_title}`")
    w("")
    w("### 下载")
    w("")
    w("| 驱动 | 适配 GPU | APK | 大小 |")
    w("| :--- | :--- | :--- | :--- |")
    out.extend(rows)
    w("")
    if missing:
        by_reason = {}
        for label, why in missing:
            by_reason.setdefault(why, []).append(label)
        for why, labels in by_reason.items():
            w(f"> ❌ {'、'.join('**' + l + '**' for l in labels)}：{why}。其余 APK 不受影响。")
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
