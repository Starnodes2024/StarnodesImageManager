# SIM v2 — Starnodes Image Manager

A fast, **local-first media library** for organizing large AI-generation
collections (100k+ files). Index images, videos and audio, browse nested folders,
search prompts, auto-caption images with AI, find duplicates, rate content and
export with metadata — all on your own PC. No cloud library, no accounts, no telemetry.

**Current release: 2.2.0** — expandable folder tree, real folder renaming and
WAV / MP3 / FLAC / OPUS playback.

<img width="1280" height="766" alt="image" src="https://github.com/user-attachments/assets/42fdf7d5-8086-490e-8a4d-64ca665b932b" />


## ✨ Features

- 🖥️ **Real desktop app** — native program window with the otter icon (no
  browser needed). Closing the window stops the app completely; a red Quit
  button and an automatic idle-shutdown cover browser mode too
- 📁 **Expandable folder tree** — open and close subfolders, see recursive media
  counts and browse the largest folders first. No rescan is needed for already
  indexed subfolders
- ✏️ **Real folder renaming** — rename from the top bar or right-click menu. SIM
  updates the folder on disk and every indexed descendant path while preserving
  media IDs and thumbnails. Invalid names, collisions, protected locations,
  active scans and folders with Trash references are rejected
- 🎬 **Video support** — MP4, WebM, MOV, M4V, MKV and AVI with real-frame WebP
  thumbnails, dimensions, search, collections and in-app playback
- 🎵 **Audio support** — WAV, MP3, FLAC and OPUS with generated music-note icons,
  format badges and native playback in the lightbox and Easy Housekeeping
- 🔍 **Instant full-text search** over prompts, captions, tags and model names (SQLite FTS5)
- 🤖 **AI image captioning built in** — Huihui Qwen3-VL 2B/4B for general captions,
  CapRL 2B/4B for dense descriptions, and SmolVLM2 256M/500M for fast bulk
  tagging and lightweight captions. Six choices through native Transformers
  5.26 support. GPU-accelerated on **NVIDIA (CUDA 12.8)** and supported
  **AMD (ROCm 7.2.1)** hardware, with automatic CPU fallback
- ⚡ **Optional SageAttention** for compatible NVIDIA installations, with SDPA
  remaining the default and automatic fallback
- 🏷️ **Auto-tags** and **NSFW/SFW rating** for images; audio and video are not
  sent to image-only AI jobs
- 🧹 **Duplicate finder** (perceptual hash), trash & restore and Easy Housekeeping
- 🗂️ **Collections** and filters for dimensions, size, model and rating
- 🛡️ **Safe folder removal** — remove only the library entry by default, or choose
  permanent disk deletion with exact-path and second confirmations
- 📤 **Export** with sidecar JSON metadata — or everything as one zip
- 🌍 **Multi-language UI**, multiple themes
- 💾 **100% local** — your media library and AI processing stay on your machine

<img width="1280" height="749" alt="image" src="https://github.com/user-attachments/assets/d7f70b6a-2af0-47c4-b740-d2edc73884dd" />


## 📥 Install (Windows 10/11, 64-bit)

Download **`SIM-v2-Setup-2.2.0.exe`** from the
[Releases](https://github.com/Starnodes2024/StarnodesImageManager/releases)
page and run it.

- No admin rights needed (per-user install)
- No Python? The installer sets up Python 3.12 for you automatically
- Picks the right AI runtime for your hardware:
  NVIDIA → CUDA · supported AMD Radeon / Ryzen AI and additional RX 7000 cards
  → ROCm · otherwise → CPU
- Start Menu program group, optional Desktop shortcut and uninstaller included
- Your library lives in `data\` inside the install folder and is kept by default
  when uninstalling; personal data is deleted only if you explicitly choose it

<img width="1045" height="603" alt="SIM v2 settings" src="https://github.com/user-attachments/assets/f05250fe-226d-4c98-b4ff-2c4a03b957e7" />

> **AMD notes:** ROCm needs Adrenalin driver 26.2.2+ and a supported card — AMD
> validates the RX 9070 / 9070 XT / 9060 XT, RX 7900 XTX, PRO W7900, AI PRO
> R9700 and Ryzen AI Max / AI 9 iGPUs. Thanks to PR #5, the installer also
> attempts the RX 7900 XT / GRE, RX 7800 XT, RX 7700 XT, RX 7600 / 7600 XT
> and corresponding laptop M/S variants (the contributor verified an RX 7800
> XT). It automatically falls back to CPU if the GPU runtime check fails.
> Everything else still works via CPU.
>
> **First AI use:** only your selected model is downloaded — a lightweight
> SmolVLM checkpoint or several GB for a 2B/4B model. Models are stored locally
> in `data\models`. The SmolVLM choices are ideal for low-memory machines.
>
> **Media playback:** WAV, MP3, FLAC, OPUS and WebM were verified in Chromium.
> Audio/video playback in the installed app depends on the codecs supported by
> the local WebView2 runtime and the codecs inside each container.

## 🛠️ Run from source (developers)

```bat
git clone https://github.com/Starnodes2024/StarnodesImageManager.git
cd StarnodesImageManager
install.bat        :: asks: full GPU install or core-only
run.bat            :: starts the app on http://127.0.0.1:8420
```

Requires Python 3.10+. Use `install.bat --gpu` / `--core` for non-interactive
installation. The source app uses its own `data` directory; set `SIM_HOME` to
choose another library location.

## 📁 Repository layout

```
sim/                 the application (FastAPI + SQLite + vanilla JS UI)
  audio.py           generated music-note artwork for audio thumbnails
  static/            web UI (HTML/CSS/JS, themes, translations, artwork)
tests/               smoke, real-media, caption-worker and browser regressions
installer/           Windows installer toolchain
  setup.iss          Inno Setup script (stage 1: wizard, files, shortcuts)
  bootstrap.ps1      runtime provisioning (stage 2: Python, torch, GPU detect)
  BUILD.md           full build documentation - learn how the .exe is made
  RELEASE-NOTES.md   release page draft + upload checklist
docs/                feature notes
run.py / run.bat     launcher (dev: SIM_HOME env var selects the library)
```

## 🔨 Build the Windows installer

```bat
installer\build_installer.bat
```

Auto-installs Inno Setup 6 on first run, then compiles `dist\SIM-v2-Setup-*.exe`.
See [installer/BUILD.md](installer/BUILD.md) for the complete walkthrough,
verification results and the current installer SHA-256.

## ⚖️ License

**Proprietary freeware** — free for personal, non-commercial use.
Redistribution, resale and derivative works are **not** permitted without
written permission. See [LICENSE.txt](LICENSE.txt).

Third-party packages and AI models keep their own licenses —
see [THIRD-PARTY-LICENSES.txt](installer/THIRD-PARTY-LICENSES.txt).
AI models are downloaded from their original sources and are not part of
this software.

---

Made by [Starnodes2024](https://github.com/Starnodes2024) 🦦⭐
