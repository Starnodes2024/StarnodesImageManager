# SIM v2 — Starnodes Image Manager 2.0.0

*Draft for the GitHub release page. Everything below the line is ready to paste
into the release description; the checklist at the bottom is for you.*

---

## 🦦 SIM v2 — your local AI image library

A fast, local-first manager for large AI-generation collections (100k+ images):
index folders, search prompts and captions, auto-caption with AI, find
duplicates, rate NSFW/SFW, export with metadata — all on your own machine.

### ✨ Highlights

- 🖥️ **Real desktop app** — native program window (no browser needed), closing
  the window quits the app. Start Menu program group incl. uninstaller, which
  optionally removes your library only if you explicitly say yes
- 🔍 **Instant full-text search** over prompts, captions, tags and model names
- 🤖 **AI captioning built in** — Florence-2 on your NVIDIA GPU (CUDA 12.8),
  automatic CPU fallback. No cloud, no API keys, your images never leave your PC
- 🧹 **Duplicate finder** (perceptual hash), trash & restore, easy housekeeping
- 🏷️ **Auto-tags and NSFW/SFW rating**
- 📤 **Export** with sidecar metadata (or as one zip)
- 🌍 **Multi-language UI**, themes, collections
- 💾 **100% local** — SQLite + local thumbnails, zero telemetry

### 📥 Download

| File | Size | SHA-256 |
|------|------|---------|
| `SIM-v2-Setup-2.0.0.exe` | ~4 MB | `ECE5502A80BD06D280BDA591D223CB3032C89EA5E99F4FBC0501D1BF8AE7D175` |

### 🚀 Installation

1. Download and run `SIM-v2-Setup-2.0.0.exe`
2. Accept the license, keep "Install AI captioning" checked if you want AI
   features
3. Done — find **SIM v2** in your Start Menu

- Works on **Windows 10/11 64-bit**, no admin rights required
- **No Python installed?** The installer takes care of it automatically
  (installs Python 3.12 for your user account only — nothing system-wide)
- **No NVIDIA GPU?** AMD users with a supported Radeon card (RX 9070 / 9070 XT /
  9060 XT, RX 7900 XTX, PRO W7900, AI PRO R9700) or a Ryzen AI Max / AI 9 APU
  get **native GPU acceleration via ROCm 7.2.1** — the installer uses AMD's
  official PyTorch wheels automatically (requires Adrenalin driver 26.2.2+).
  All other systems (older AMD, Intel Arc, no GPU) use the CPU build of
  PyTorch — captioning still works, just slower.
- First AI captioning run downloads the model once (~1.5 GB from Hugging Face)

Your library lives in a `data` folder inside the installation directory.
Uninstalling never deletes it.

### ⚖️ License

Proprietary freeware — free for personal, non-commercial use. Redistribution
or resale is not permitted (see `LICENSE.txt` in the installer). Third-party
components and AI models keep their own licenses (`THIRD-PARTY-LICENSES.txt`).

---

## ✅ Upload checklist (for the maintainer)

1. [ ] Create the repo (e.g. `github.com/Starnodes2024/SIM-v2`) — **private**
       if the source should stay closed; the release can still be public-facing
       via a separate public repo that only holds the setup .exe
2. [ ] Push the code (remember: source visibility = people can read it;
       the license forbids copying, but visibility is your choice)
3. [ ] Create a new release: tag `v2.0.0`, title `SIM v2 — Starnodes Image Manager 2.0.0`
4. [ ] Paste the description above (everything between the dashes)
5. [ ] Attach `dist/SIM-v2-Setup-2.0.0.exe`
6. [ ] Optional but recommended: attach `SHA256SUMS.txt` with the hash above
7. [ ] Optional: get a code-signing certificate later — unsigned installers
       show a SmartScreen warning ("publisher unknown") on first download.
       Free alternatives: SignPath for OSS, or just document the SHA-256 hash
       so users can verify the file themselves
8. [ ] Before publishing: do one manual install on a machine/VM and run one
       AI caption job (verifies the multi-GB CUDA download path end to end).
       The AMD/ROCm path was build-tested and URL-verified only (no AMD GPU
       on the dev machine) — if you know an AMD user, a beta test is gold.
