# SIM v2 — Starnodes Image Manager

A fast, **local-first** image library for organizing large AI-generation
collections (100k+ images). Index folders, search prompts, auto-caption with
AI, find duplicates, rate content, export with metadata — all on your own PC.
No cloud, no accounts, no telemetry.

<img src="sim/static/assets/app-icon-512.png" width="128" alt="SIM v2 mascot">

## ✨ Features

- 🖥️ **Real desktop app** — native program window with the otter icon (no
  browser needed). Closing the window stops the app completely; a red Quit
  button and an automatic idle-shutdown cover browser mode too
- 🔍 **Instant full-text search** over prompts, captions, tags, model names (SQLite FTS5)
- 🤖 **AI captioning built in** — Huihui Qwen3-VL 2B/4B for general captions,
  CapRL 2B/4B for dense descriptions, and SmolVLM2 256M/500M for fast bulk
  tagging and lightweight captions. Six choices through native Transformers
  5.26 support. GPU-accelerated on **NVIDIA (CUDA 12.8)** and supported
  **AMD (ROCm 7.2.1)** hardware, with automatic CPU fallback
- 🏷️ **Auto-tags** and **NSFW/SFW rating**
- 🧹 **Duplicate finder** (perceptual hash), trash & restore, easy housekeeping
- 🗂️ **Collections**, folder tree with subfolder support, filters for
  dimensions/size/model/rating
- 📤 **Export** with sidecar JSON metadata — or everything as one zip
- 🌍 **Multi-language UI**, multiple themes
- 💾 **100% local** — your images never leave your machine
<img width="1054" height="609" alt="image" src="https://github.com/user-attachments/assets/cca41b3d-4ed0-4758-99ba-7e73c6463268" />

## 📥 Install (Windows 10/11, 64-bit)

Download **`SIM-v2-Setup-2.0.0.exe`** from the
[Releases](https://github.com/Starnodes2024/StarnodesImageManager/releases)
page and run it.

- No admin rights needed (per-user install)
- No Python? The installer sets up Python 3.12 for you automatically
- Picks the right AI runtime for your hardware:
  NVIDIA → CUDA · AMD Radeon RDNA3+ / Ryzen AI → ROCm · otherwise → CPU
  NVIDIA → CUDA · supported AMD Radeon / Ryzen AI and additional RX 7000 cards
  → ROCm · otherwise → CPU
- Your library lives in `data\` inside the install folder and survives
  uninstalls
<img width="1045" height="603" alt="image" src="https://github.com/user-attachments/assets/f05250fe-226d-4c98-b4ff-2c4a03b957e7" />

> **AMD notes:** ROCm needs Adrenalin driver 26.2.2+ and a supported card — AMD
> validates the RX 9070 / 9070 XT / 9060 XT, RX 7900 XTX, PRO W7900, AI PRO
> R9700 and Ryzen AI Max / AI 9 iGPUs. The installer also attempts the rest of
> the RX 7000 line AMD left off that list (RX 7900 XT / GRE, RX 7800 XT,
> RX 7700 XT, RX 7600 / 7600 XT and the laptop M/S parts — verified on an
> RX 7800 XT) and falls back to the CPU build automatically if the GPU check
> fails. Everything else still works via CPU.
> First AI caption run downloads the model once (~1.5 GB).
> R9700 and Ryzen AI Max / AI 9 iGPUs. Thanks to PR #5, the installer also
> attempts the RX 7900 XT / GRE, RX 7800 XT, RX 7700 XT, RX 7600 / 7600 XT
> and corresponding laptop M/S variants (the contributor verified an RX 7800
> XT). It automatically falls back to CPU if the GPU runtime check fails.
> Everything else still works via CPU.
> First use downloads only your selected model: a lightweight SmolVLM
> checkpoint or several GB for a 2B/4B model. Models are stored locally in
> `data\models`. The SmolVLM choices are ideal for low-memory machines.

## 🛠️ Run from source (developers)

```bat
git clone https://github.com/Starnodes2024/StarnodesImageManager.git
cd StarnodesImageManager
install.bat        :: asks: full GPU install or core-only
run.bat            :: starts the app on http://127.0.0.1:8420
```

Requires Python 3.10+. `install.bat --gpu` / `--core` for non-interactive use.

## 📁 Repository layout

```
sim/                 the application (FastAPI + SQLite + vanilla JS UI)
  static/            web UI (HTML/CSS/JS, themes, translations, artwork)
tests/               smoke test: python tests\test_smoke.py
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
See [installer/BUILD.md](installer/BUILD.md) for the complete walkthrough.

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
