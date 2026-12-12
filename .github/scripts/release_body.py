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
    ("regular", "Standard", "Adreno 6xx / 7xx（骁龙 8 Gen 3 及更早）", "",
     "纯 Mesa main，不带 GPU 专属补丁。除了 8 Elite 和 710/720/722 之外的设备都先用它。"),
    ("a8xx", "A8xx", "Adreno 810 / 812 / 825 / 829 / 830 / 840 / 850（骁龙 8 Elite 系）", "-A8xx",
     "turnip/gen8 的 A8xx 协议栈，加上 mesh shader / wave32 模拟和 A8xx 的修 hang 补丁。实验性。"),
    ("710-720-test", "A710 / A720 / A722", "Adreno 710 / 720 / 722", "-710-720-Test",
     "上游还没支持的 GPU，用硬件抓出来的寄存器值补上。未在真机验证 —— 花屏就试 `TU_DEBUG=sysmem`。"),
    ("8g2-oneui", "8 Gen 2 One UI", "Adreno 740（骁龙 8 Gen 2，新固件）", "-8G2-OneUI",
     "只给用 Standard 时系统 UI 花屏、闪烁的 8 Gen 2 设备（如三星 One UI）；其它 8 Gen 2 用它会反而出现这个毛病。"),
    ("aio", "AIO", "所有 Adreno：6xx、7xx、710 / 720 / 722、8xx", "-AIO",
     "A8xx 配方 + A722 条目合成的一个驱动，每项改动只对自己那档 GPU 生效。任何 Adreno 装这一个就行。"),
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
    w("每个 APK 是一个 FoldCraftLauncher 驱动插件，里面是这个仓库为某一档 GPU 编的 Turnip。"
      "装好后在 FCL 的「版本设置 → 驱动」里选中它即可；由 `fcl-turnip-action` 从 `mesa/main` 构建。")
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

    w("### 安装")
    w("")
    w("1. 下载对应 GPU 的 APK 安装。系统会提示允许安装未知来源；它是插件，不会自己启动游戏。")
    w(f"2. 在 FCL 打开「版本设置 → 驱动」并选中该驱动，列表里的名字就是 APK 里的驱动名，例如 `AIO (all SoC) {tag}`。")
    w("3. 用 Vulkan 启动游戏。驱动初始化失败时，FCL 会回落系统驱动并给出提示。")
    w("")
    w("### 选哪个")
    w("")
    w("- **AIO** — 一个 APK 覆盖所有 Adreno。每档 GPU 只套用属于自己的改动（A8xx 的配方只在 A8xx 芯片上"
      "生效，A722 的寄存器只在 A722 上生效）。不确定就用它。")
    for _v, label, _g, _s, note in DRIVERS:
        if label == "AIO":
            continue
        w(f"- **{label}** — {note}")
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
