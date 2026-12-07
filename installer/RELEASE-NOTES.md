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
- 🤖 **AI captioning built in** — six native Transformers 5.26 models:
  Huihui Qwen3-VL 2B/4B for general captions, CapRL 2B/4B for dense
  descriptions, and SmolVLM2 256M/500M for ultra-fast bulk tagging and
  lightweight captions on low-memory PCs. Includes custom prompts, live
  model-loading and per-image progress, and clear errors
- ⚡ **GPU or CPU** — NVIDIA CUDA 12.8, supported AMD cards via ROCm 7.2.1,
  and automatic CPU fallback; small models need much less VRAM
- 🧹 **Duplicate finder** (perceptual hash), trash & restore, easy housekeeping
- 🏷️ **Auto-tags and NSFW/SFW rating**
- 📤 **Export** with sidecar metadata (or as one zip)
- 🌍 **Multi-language UI**, themes, collections
- 💾 **100% local** — SQLite + local thumbnails, zero telemetry

### 📥 Download

| File | Size | SHA-256 |
|------|------|---------|
| `SIM-v2-Setup-2.0.0.exe` | ~4 MB | `055A0F660F37E11161BC66BC4E582ECC0C192FBA0F185F9029B85565EDA5EBF1` |

### 🚀 Installation

1. Download and run `SIM-v2-Setup-2.0.0.exe`
2. Accept the license, keep "Install AI captioning" checked if you want AI
   features
3. Done — find **SIM v2** in your Start Menu

- Works on **Windows 10/11 64-bit**, no admin rights required
- **No Python installed?** The installer takes care of it automatically
  (installs Python 3.12 for your user account only — nothing system-wide)
- **No NVIDIA GPU?** The installer uses **native ROCm 7.2.1 acceleration** on
  AMD's validated Radeon / Ryzen AI cards and, thanks to PR #5, also attempts
  RX 7900 XT / GRE, RX 7800 XT, RX 7700 XT, RX 7600 / 7600 XT and corresponding
  laptop variants (contributor-tested on RX 7800 XT). Requires Adrenalin driver
  26.2.2+. If the runtime check fails, it automatically installs the CPU build.
  All other systems (older AMD, Intel Arc, no GPU) also use CPU — captioning
  still works, just slower.
- First use downloads only your selected model from Hugging Face: a lightweight
  SmolVLM checkpoint or several GB for a 2B/4B model, stored in `data\models`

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
       PR #5's contributor verified ROCm initialization and FP16 compute on an
       RX 7800 XT; broader AMD coverage and the full installer still benefit
       from beta reports because the development machine has no AMD GPU.
