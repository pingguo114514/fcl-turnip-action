<p align="center">
  <img src="logo.png" alt="Banners-Turnip" width="600"/>
</p>

# Banners-Turnip
[![Discord](https://img.shields.io/badge/Discord-Join%20Server-5865F2?logo=discord&logoColor=white)](https://discord.gg/n8S4G2WZQ4)


> Automated, bleeding-edge builds of the [Mesa Turnip](https://docs.mesa3d.org/drivers/freedreno.html) Vulkan driver, compiled directly from the latest upstream Mesa commits and published as [FoldCraftLauncher](https://github.com/FCL-Team/FoldCraftLauncher) driver-plugin APKs.

[![Build Turnip (Combined)](https://github.com/The412Banner/Banners-Turnip/actions/workflows/turnip_build_combined.yml/badge.svg?branch=A8xx)](https://github.com/The412Banner/Banners-Turnip/actions/workflows/turnip_build_combined.yml)
[![Latest Release](https://img.shields.io/github/v/release/The412Banner/Banners-Turnip?label=latest%20release&color=blue)](https://github.com/The412Banner/Banners-Turnip/releases/latest)

---

## What Is This?

[Turnip](https://docs.mesa3d.org/drivers/freedreno.html) is the open-source Mesa Vulkan driver for Qualcomm Adreno GPUs — developed as part of the [Mesa](https://gitlab.freedesktop.org/mesa/mesa) project and maintained by the Freedreno community. Unlike the proprietary Qualcomm driver, Turnip is fully open-source and often ships fixes and feature support ahead of official Qualcomm releases.

This repo builds Turnip straight from the latest commit on `mesa/main` — no waiting for official Mesa releases. Builds are started by hand: **Actions → Build Turnip (Combined) → Run workflow** builds the current `mesa/main` HEAD (or a commit you pass in), compiles one driver per GPU family and packs each of them into a **FoldCraftLauncher driver-plugin APK**. Nothing runs on a schedule, so nothing is published unless you ask for it.

### Why APKs

FCL does not install a driver, it loads one: the plugin APK holds the driver `.so` plus a few manifest keys, and FCL hands the game process the directory to load it from. Nothing on the device is replaced, no root is needed, and uninstalling the APK removes the driver.

| manifest key | what FCL does with it |
| :--- | :--- |
| `fclPlugin` | marks the package as a driver plugin |
| `driver` | the name listed under *版本设置 → 驱动* |
| `driver_lib` | the library FCL loads out of the plugin (`libvulkan_freedreno.so`) |
| `driver_gpu` | the GPU family it applies to (`adreno`); any other GPU keeps the system driver |

FCL passes the extracted native library directory as `DRIVER_PATH`, a linker hook intercepts the Vulkan loader's `android_dlopen_ext` and loads `driver_lib` from it, and the pre-launch Vulkan check falls back to the system driver — with a message — if the driver cannot initialise. Because the game loads the library in-process, the APK carries the **bionic AArch64** build of the driver; the glibc and Wayland builds of the same commit would not load there and are not built at all.

---

## Driver Variants & Downloads

Each release ships one APK per driver, all built from the same Mesa commit and patches:

| Driver | GPUs | APK |
| :--- | :--- | :--- |
| **Standard** | Adreno 6xx / 7xx (Snapdragon 8 Gen 3 and older) | `FCL-<tag>.apk` |
| **A8xx** (experimental) | Adreno 810 / 812 / 825 / 829 / 830 / 840 / 850 (Snapdragon 8 Elite series) | `FCL-<tag>-A8xx.apk` |
| **A710 / A720 / A722** (experimental) | Adreno 710 / 720 / 722 | `FCL-<tag>-710-720-Test.apk` |
| **8 Gen 2 One UI** | Adreno 740 (Snapdragon 8 Gen 2) whose UI glitches with Standard, e.g. Samsung One UI | `FCL-<tag>-8G2-OneUI.apk` |
| **Banners-AIO** (all SoC) | Every Adreno: 6xx, 7xx, 710 / 720 / 722, 8xx (including the Adreno 850) | `FCL-<tag>-Banners-AIO.apk` |

- **Several plugins, one launcher.** Each APK has its own application ID (`com.mio.plugin.renderer.<variant>`), so they install side by side and you pick one per game in FCL.
- **Banners-AIO:** the A8xx recipe plus the A722 entry in one driver, every change gated to the GPUs it is for. If you do not know which one to take, take this one. FCL lists it as `Banners-AIO (all SoC) <tag>`.
- **BCn emulation: turn it off.** These drivers read the BCn-compressed textures PC games use directly on the GPU, so an app's *BCn emulation* setting only adds work. FCL does not expose that setting; AdrenoTools apps do.
- CI checks every APK before it is attached: it must contain an AArch64 bionic `libvulkan_freedreno.so`, name that library in its manifest, and carry this release's driver name. If one variant fails, the release still ships the others and its notes name the missing one.

[**Download latest →**](https://github.com/The412Banner/Banners-Turnip/releases/latest)

### Fixes in every driver

Two bugs in Turnip's Adreno (KGSL) code were found here and carried as patches in every build until Mesa fixed them. Both landed in Mesa `main` on 2026-10-08 in [MR 44838](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/44838), so every driver built since has them from Mesa itself, and [`apply_common.sh`](patches/common/apply_common.sh) fails the build if a Mesa without them is ever used. Notes on both: [`patches/common/SOURCE`](patches/common/SOURCE). Max's WinNative series (mesh shaders, wave32, A8xx hang fixes) is [A8xx only](#a8xx--experimental).

| Fix (now in Mesa) | What was wrong | What it changes |
| :--- | :--- | :--- |
| *DirectX 12 no longer waits on the GPU every frame* ([e984ef29](https://gitlab.freedesktop.org/mesa/mesa/-/commit/e984ef29), credited to The412Banner) | A quick "has the GPU finished yet?" check was sent to the kernel as a wait with a zero time limit, and the Adreno kernel driver reads zero as "wait forever". VKD3D-Proton makes that check on every frame, so the CPU and GPU took turns instead of working at the same time. | The check now reads the GPU's last finished job and answers at once. On an Adreno 750, a DirectX 12 demo went from 378 to 1422 fps. [Full report](docs/KGSL_ZERO_TIMEOUT_POLL.md). |
| *No crash when a frame waits on two kinds of sync* ([1da50a1b](https://gitlab.freedesktop.org/mesa/mesa/-/commit/1da50a1b)) | When a submit waited on a GPU timestamp and a sync file together, the driver converted the wrong one and crashed. Cemu does that on every frame, so it crashed on its first frame. | The timestamp side is turned into the sync file and merged correctly. Proven with Cemu, RPCS3 and Dolphin in DroidDeck. |

One Mesa fix is applied here before Mesa merges it:

| Fix (Mesa MR, not merged yet) | What was wrong | What it changes |
| :--- | :--- | :--- |
| *Adreno 8xx VPC cache sizes* ([MR 46551](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/46551), Artem Peshkov) | Mesa [`d6007622`](https://gitlab.freedesktop.org/mesa/mesa/-/commit/d60076223315ef8e75144e89a0177ad04ad850ab) (2026-11-19) moved the A8xx VPC cache sizes into three groups and two values came out wrong: `65 * 1024` instead of `64 * 1024` (large group: A830 / A831 / A840 / X2) and `48 * 102` instead of `48 * 1024` (medium group: A829). The MR reports a GPU hang in every app on an Adreno 840 from the first one. | [`mr46551_vpc_typos.py`](patches/common/mr46551_vpc_typos.py) corrects both in every driver; once Mesa has the MR it only checks the values. |

Two game fixes are added here and are not in Mesa yet:

| Fix (this repo) | What was wrong | What it changes |
| :--- | :--- | :--- |
| *MIO: Memories in Orbit draws its whole level on Adreno 7xx* (since 22ed1e9e) | MIO reads its 650 MB level geometry through storage buffers of 512 MiB and 138 MiB. Turnip caps a storage buffer at 128 MiB on A7xx, so most of the level read back as empty: no floor, flat fog-coloured slabs. A8xx allows 2 GiB, so only 8 Elite devices worked. | Every driver turns on Mesa's `tu_enable_ssbo_emulation` for `mio.exe`. Proven on an Adreno 750 with the same save (on, off, and forced off). With other Turnip builds from after 2026-06-10, set `tu_enable_ssbo_emulation=true` yourself. [Full report](docs/MIO_A7XX_SSBO_LIMIT.md). |
| *UNCHARTED: Legacy of Thieves Collection on Adreno 7xx* | The game needs `tu_enable_ssbo_emulation` on A7xx (user report on an Adreno 750: the same driver with the variable set by hand fixed it). | Every driver turns on `tu_enable_ssbo_emulation` for `u4.exe`, `tll.exe`, `u4-l.exe` and `tll-l.exe`. With other Turnip builds from after 2026-06-10, set `tu_enable_ssbo_emulation=true` yourself. |

### A6xx / A7xx — Standard

Mesa `main` (which now carries [both fixes found here](#fixes-in-every-driver)), with no GPU-specific patches. No mesh shaders or wave32: on A7xx those can steer DirectX 12 games onto slower emulated paths, so they stay on the A8xx driver. Compatible with Adreno 600–700 series GPUs (Snapdragon 600–800 series, including 7 Gen and 8 Gen 1–3).

### 8 Gen 2 One UI

Standard plus [`8g2_oneui.py`](patches/8g2_oneui.py), which turns on `enable_tp_ubwc_flag_hint` for the Adreno 740. That setting has to match between every driver on the device, or scaled copies come out corrupted. Mesa leaves it off to match the older system driver most 8 Gen 2 devices ship. Newer firmware such as recent Samsung One UI turns it on, so with the Standard driver the phone's UI glitches or flickers. Use this driver only if you see that; on other 8 Gen 2 devices it causes the same glitch. Other GPUs are unaffected.

### A710 / A720 / A722 — Experimental / Work in Progress

Injects hardware-specific GPU entries and magic registers for Adreno 710, 720, and 722 on top of Mesa `main` via [`a710-720.py`](patches/a710-720.py) — based on community research by [Vauzi-17](https://github.com/Vauzi-17/710). No upstream Mesa support exists for these GPUs yet. Early results are promising. Recommended: force sysmem mode via `TU_DEBUG=sysmem` until GMEM is confirmed stable.

### A8xx — Experimental

Targets Adreno 800-series (Snapdragon 8 Elite series — A810, A812, A825, A829, A830, A840, A850). Built from Mesa `main` (which now carries [both fixes found here](#fixes-in-every-driver)) and the following on top — the same recipe the A8xx APK uses, and the same one Banners-AIO inherits for its A8xx parts. Max's WinNative series ([`patches/a8xx-winnative/`](patches/a8xx-winnative), from [WinNative-Emu/Drivers](https://github.com/WinNative-Emu/Drivers)) is applied by `apply_common.sh` for this driver only:

| Patch | What it does |
| :--- | :--- |
| [`a8xx_gen8.patch`](patches/a8xx_gen8.patch) | 11 commits from whitebelyash's [`turnip/gen8`](https://github.com/whitebelyash/mesa-unified) stack (as shipped in tu_v29 / StevenMXZ v33): A8xx GPU configs, UBWC gralloc detection, `disable_gmem` GPU property, Steam Deck spoof (`TU_DEBUG=deck_emu`), A810 fixes. Rebased 2026-11-20 onto Mesa's VPC cache groups ([`d6007622`](https://gitlab.freedesktop.org/mesa/mesa/-/commit/d60076223315ef8e75144e89a0177ad04ad850ab)): the A810 / A812 / A825 / A829 entries take their VPC cache sizes from Mesa's groups (small / large / medium) instead of the per-GPU values the stack set; every other value is the stack's |
| [`a825_entry.py`](patches/a825_entry.py) | The Adreno 825 entry (whitebelyash's "enable A825" with DVD's cache settings and offsets, until 2026-11-26 part of the patch above). Added only while Mesa has no A825; once Mesa has its own ([MR 46716](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/46716)) the driver uses Mesa's, and the build does not clash with it |
| [`a850.py`](patches/a850.py) | The Adreno 850 (chip ID `0x44051431`, shared with Banners-AIO): its own device entry (the 3-slice A840 entry with the register values the Qualcomm driver writes on the A850), draw index / base vertex / base instance from vertex-shader input registers as the Qualcomm driver does, no category-4 repeat (*misakayuuki*), and the Droid-Deck/Drivers A850 shader fixes (*DeadmanDog*, Droid-Deck/Drivers#42; *maxjivi05*, Droid-Deck/Drivers#49). Tested on a REDMAGIC 12 Pro. |
| [`a8xx_shared_mem.py`](patches/a8xx_shared_mem.py) | `cs_shared_mem_size` 32 KiB → 64 KiB on every device entry |
| [`a8xx_no_double_threadsize.py`](patches/a8xx_no_double_threadsize.py) | Keeps Mesa's `supports_double_threadsize = False` for A8xx. The gen8 stack's "update a8xx family configs" commit turns it on, and subgroup math in compute shaders then gives wrong results on an Adreno 830 (660 of 660 conformance tests); with Mesa's value they pass and speed is unchanged. Found 2026-11-05 by leaving each gen8 commit out in turn ([report](docs/A8XX_DOUBLE_THREADSIZE.md)). |
| [`a8xx-winnative/0001`](patches/a8xx-winnative/0001-tu-Emulate-VK_EXT_mesh_shader-with-compute.patch), [`0002`](patches/a8xx-winnative/0002-tu-ir3-Support-a-required-subgroup-size-of-half-a-wa.patch) — *DirectX 12 Ultimate: mesh shaders + wave32* | Turnip has no `VK_EXT_mesh_shader`, so VKD3D-Proton can't offer DX12 mesh shaders, and it rejects `WaveSize(32)` shaders on A8xx's 64-wide waves. Games that need them (FINAL FANTASY VII REBIRTH, Alan Wake 2) render wrong or not at all. Task and mesh shaders run as compute into a ring that a generated vertex shader draws; render passes with mesh draws use sysmem. (Upstream it would also switch on for A7xx; this repo builds it into the A8xx driver only.) A required subgroup size of 32 works on A8xx (each half-wave is a subgroup). From Max (MaxsTechReview) in [WinNative-Emu/Drivers](https://github.com/WinNative-Emu/Drivers). |
| [`a8xx-winnative/0003`](patches/a8xx-winnative/0003-ir3-Sanitize-cube-map-directions-on-A8XX.patch), [`0004`](patches/a8xx-winnative/0004-tu-Invalidate-bindless-descriptors-through-the-A8XX-.patch), [`0005`](patches/a8xx-winnative/0005-tu-kgsl-Fetch-A8XX-command-streams-through-a-virtual.patch) — *A8xx GPU hangs* | Three Adreno 8xx hangs found in FINAL FANTASY VII REBIRTH: a cube-map lookup with an empty direction, stale bindless descriptors, and freeing command memory. Each fix only takes effect on Adreno 8xx; older GPUs are unchanged. Max's IB cache (0006) is left out: it broke the driver on some Adreno 840s. From Max, as above. |
| [`a8xx-dd/0006`](patches/a8xx-dd/0006-ir3-shuffle-broadcast.patch) — *from DroidDeck's Turnip* | A fix from [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) (Nikolay Nadorichev, maxjivi05): subgroup shuffles with a broadcast index no longer loop once per invocation. Their second fix (descriptor sets stay aligned after `vkResetDescriptorPool`, invisible UI in Detroit: Become Human) was dropped on 2026-11-20 because Mesa fixes the same bug since [`cd38201`](https://gitlab.freedesktop.org/mesa/mesa/-/commit/cd38201df6d9139ceeeb02e2fd0edd873de4ea10) (Danylo Piliaiev, MR 46498), so every driver has it. See [SOURCE](patches/a8xx-dd/SOURCE). |

Tips: `TU_DEBUG=sysmem` if an A830 looks glitchy; `TU_DEBUG=deck_emu` if a game won't start. **Use at your own risk.**

### Banners-AIO — one driver for every Adreno

The A8xx recipe above plus the A722 entry, in one driver that runs on every Adreno GPU. [`one_gpu_gates.py`](patches/one/one_gpu_gates.py) keeps the A8xx-wide changes on A8xx chips only, so every other GPU behaves like its own driver here, and compute shared memory stays 32 KiB on every GPU. [`one_fixes.py`](patches/one/one_fixes.py) adds fixes that each reach only the GPUs they are for; several come unchanged from [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers), with their authors listed in [`patches/one/dd/SOURCE.md`](patches/one/dd/SOURCE.md). The recipe was tested on an Adreno 830, 750 and 722 before it joined the hourly builds.

---

## Workflows

| Workflow | Trigger | What it builds |
| :--- | :--- | :--- |
| **Build Turnip (Combined)** | Manual (`workflow_dispatch`) | All five drivers from one Mesa commit: the Android/bionic build of each is verified, packaged into its FCL plugin APK, verified again, and published as a single tagged release. Set `dry_run` to build and verify without publishing, or pass `mesa_commit` to build something other than the current `mesa/main` HEAD |

---

## Installation

1. Download the APK for your GPU from the [latest release](https://github.com/The412Banner/Banners-Turnip/releases/latest) and install it. Android asks to allow installs from this source; the package is a plugin and opens no game by itself.
2. Open FCL → **版本设置 → 驱动** and select the driver. It is listed under the name on its APK, e.g. `Banners-AIO (all SoC) v27.0.0-20261212-r2`.
3. Launch a game with Vulkan. FCL checks the driver before launch and falls back to the system driver, with a message, if it cannot initialise.

To remove a driver, uninstall its APK.

---

## Release Tags

Tags follow the format `v{mesa-version}-{YYYYMMDD}`:

| Tag | Meaning |
| :--- | :--- |
| `v26.2.0-20260427` | First build of the day |
| `v26.2.0-20260427-r2` | Second build of the same day |
| `v26.2.0-20260427-r3` | Third build of the same day |

The `-r` counter starts fresh each day. Multiple builds on the same day happen when Mesa receives more than one commit within 24 hours — each new upstream commit triggers a new build.

---

## Forking / Self-Hosting

You can fork this repo and get fully automated builds running with minimal setup — no custom secrets or external accounts required. All CI uses the built-in `GITHUB_TOKEN`.

**After forking:**

1. **Enable Actions** — GitHub disables Actions on forks by default. Go to **Settings → Actions → General** and set it to *Allow all actions*.

2. **Enable write permissions for Actions** — Under **Settings → Actions → General → Workflow permissions**, select *Read and write permissions*. The release job needs it to create releases.

3. **Keep the branch named `A8xx`** — the badge and release flows assume it.

4. **Update cosmetic repo references** *(optional)* — patch links in release notes and `"author"` in `meta.json` name the original repo; search for `The412Banner` in `.github/` and `build_turnip.sh`.

5. **Run a build** — **Build Turnip (Combined)** → *Run workflow*. It builds the current `mesa/main` HEAD, or the 40-hex commit you pass in, and publishes the release; `dry_run` builds and verifies without publishing.

Nothing runs on a schedule, so run it whenever you want a fresh driver.

---

## Credits

This project wouldn't exist without the hard work and dedication of these community members. A huge thank you to each of them for sharing their knowledge, publishing their work openly, and being available to help — they're the reason any of this is possible.

| | |
| :--- | :--- |
| [**Mesa / Freedreno**](https://gitlab.freedesktop.org/mesa/mesa) | The open-source project that Turnip is part of — without Mesa and the Freedreno community's ongoing development, none of this exists. |
| [**whitebelyash**](https://github.com/whitebelyash) | Author of the [mesa-tu8](https://github.com/whitebelyash/mesa-tu8) A8xx patchset — the foundation of our A8xx driver variant. His research into A810/A825/A829/A830 GPU enablement, KGSL support, and UBWC fixes made Snapdragon 8 Elite Turnip support possible. |
| [**Vauzi**](https://github.com/Vauzi-17) | Author of the [A710/A720/A722 GPU enablement work](https://github.com/Vauzi-17/710) — hardware-specific magic registers, tuned GPU properties, and chip ID research that our experimental 710/720/722 test build is built on. |
| [**bylaws**](https://github.com/bylaws) | Creator of [libadrenotools](https://github.com/bylaws/libadrenotools) — the driver loading framework that makes all of this usable on Android without root. |
| [**Kimchi**](https://github.com/K11MCH1) | Maintainer of [AdrenoToolsDrivers](https://github.com/K11MCH1/AdrenoToolsDrivers) — one of the most well-established and trusted custom driver repositories in the Android GPU community, built on top of libadrenotools. |
| [**FCL-Team**](https://github.com/FCL-Team/FoldCraftLauncher) | FoldCraftLauncher and its [driver-plugin template](https://github.com/FCL-Team/FCLDriverPlugin): the plugin contract and the loading path every APK here is built against. |
| [**Droid-Deck/Drivers**](https://github.com/Droid-Deck/Drivers) | Fixes used unchanged in Banners-AIO, with permission: K11MCH1 (render-pass flush, 32-bit SSBO offset wrap), Charles DuBose (process memory budget), Leb-Sun (IMapper5 gralloc, UBWC swapchain), Gustash (A8xx LRZ reset), airidosas252 (A8xx 1 GiB buffers), misakayuuki (A845/A850 category-4 repeat). Details in [`patches/one/dd/SOURCE.md`](patches/one/dd/SOURCE.md). |
| [**StevenMXZ**](https://github.com/StevenMXZ) | For his ongoing Turnip builds and releases that the community relies on, and for making his work openly available for others to build upon. |

Also thanks to anyone I forgot and not listed — the Android GPU community is full of people whose contributions quietly make things work, and they deserve recognition too.

---

<sub>☕ [Support on Ko-fi](https://ko-fi.com/the412banner)</sub>


## Community

Join our Discord: https://discord.gg/n8S4G2WZQ4
