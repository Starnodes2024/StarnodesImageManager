# SIM v2 — Starnodes Image Manager 2.2.0

## 🦦 SIM v2 — your local AI image, video and audio library

A fast, local-first manager for large AI-generation collections: index media,
browse a real folder tree, search prompts and captions, auto-caption images with
AI, find duplicates, rate NSFW/SFW, export with metadata — all on your own machine.

### ✨ New in 2.2.0

- 📁 **Expandable folder tree** — roots begin collapsed, subfolders open on demand,
  and every level is sorted by recursive media count, largest first. Existing
  indexed subfolders appear without a migration or rescan.
- ✏️ **Real folder renaming** — use the top-bar button or right-click any folder.
  SIM validates the Windows name, renames the folder on disk, and updates every
  descendant and media path while preserving IDs and thumbnails. Collisions,
  protected locations, active scans and folders with Trash references are refused.
- 🎵 **Audio support** — WAV, MP3, FLAC and OPUS files receive generated WebP
  music-note icons, recognizable format badges and filenames. Play them in the
  lightbox or Easy Housekeeping with native audio controls and byte-range seeking.
- 🧹 **Housekeeping playback fix** — rapid Keep clicks no longer skip entries or
  interrupt the next item's playback. Closing either player stops and clears it.
- ✅ **Expanded real-media tests** — all four audio formats and video are exercised
  in Chromium; nested renames, path remapping, thumbnail preservation and removal
  safeguards are covered by backend regressions.

### 🌟 More highlights

- 🖥️ **Real desktop app** — native program window, Start Menu program group and
  uninstaller; closing the window quits the app and its local server
- 🎬 **Video support** — MP4, WebM, MOV, M4V, MKV and AVI with real-frame thumbnails
- 🔍 **Instant full-text search** over prompts, captions, tags and model names
- 🤖 **Six native Transformers 5.26 caption models** — Huihui Qwen3-VL 2B/4B,
  CapRL 2B/4B, and SmolVLM2 256M/500M for lightweight bulk tagging
- 🎮 **GPU or CPU** — pinned NVIDIA CUDA 12.8 runtime, supported AMD cards via
  ROCm 7.2.1, and automatic CPU fallback
- ⚡ **Optional SageAttention** for compatible NVIDIA installations, with SDPA fallback
- 🛡️ **Safe Remove Folder choices** — library-only by default, or permanent deletion
  after exact-path and second confirmations
- 🧹 **Duplicate finder**, trash & restore, housekeeping, auto-tags and NSFW/SFW
- 📤 **Export** with sidecar metadata or as one zip
- 🌍 **Multi-language UI**, themes and collections
- 💾 **100% local** — SQLite, local thumbnails and models, zero telemetry

### 📥 Download

| File | Size | SHA-256 |
|------|------|---------|
| `SIM-v2-Setup-2.2.0.exe` | 4,071,691 bytes (~3.88 MiB) | `CB319D1095F8C23DF91868E3DE3FDFC5AEF6EEA81F0D3FAE69E73C0A4149EB85` |

### 🚀 Installation

1. Download and run `SIM-v2-Setup-2.2.0.exe`.
2. Accept the license and keep **Install AI captioning** checked if you want AI
   features.
3. Start **SIM v2** from the Start Menu or Desktop shortcut.

- Works on **Windows 10/11 64-bit**, with no admin rights required.
- **No Python installed?** The installer downloads Python 3.12 for your user
  account only.
- **NVIDIA:** pinned torch 2.11.0 / torchvision 0.26.0 with CUDA 12.8.
- **AMD:** native ROCm 7.2.1 on supported Radeon / Ryzen AI hardware, including
  the expanded RX 7000 detection contributed in PR #5. Requires Adrenalin
  26.2.2+. A failed runtime check falls back to CPU automatically.
- **Intel, older AMD or no GPU:** CPU captioning still works, just more slowly.
- The selected AI model downloads from Hugging Face only on first caption use
  and is stored in `data\models`.

Your library lives in `data` inside the installation directory. Uninstalling
keeps it by default and asks explicitly before deleting personal data.

### ⚖️ License

Proprietary freeware — free for personal, non-commercial use. Redistribution
or resale is not permitted; see `LICENSE.txt`. Third-party components and AI
models retain their own licenses. The installer includes
`THIRD-PARTY-LICENSES.txt`, the FFmpeg GPL-3.0 text and source directions, and
the imageio-ffmpeg, SageAttention and Triton licenses.

### ✅ Verification and known limits

- Python compilation, JavaScript syntax and all ten language JSON files passed.
- Backend regressions passed for all four audio formats, video, nested real-disk
  renames, path remapping, thumbnail preservation and safe folder removal.
- Chromium end-to-end tests passed for tree expansion/counts, both rename entry
  points, real WAV/MP3/FLAC/OPUS/WebM playback, Housekeeping and folder changes:
  zero console, page or HTTP errors and no horizontal overflow at 1440 × 900.
- PowerShell 5.1 syntax checking and Inno Setup 6.7.4 compilation passed.
- Earlier real NVIDIA CUDA caption tests passed with SDPA and SageAttention; no
  new model inference or Sage speed benchmark was run for 2.2.0.
- The complete 2.2.0 installer download path has not been run end to end. Test
  one installation before publishing broadly.
- AMD hardware was not available for local testing. CapRL 4B remains untested.
  Audio/video playback depends on codecs supported by the local WebView2 runtime;
  the four audio formats and WebM were verified in Chromium, not every WebView2
  installation or every possible codec inside the supported containers.

---

## Maintainer upload checklist

1. [ ] Upload the synchronized source files to
      `github.com/Starnodes2024/StarnodesImageManager`.
2. [ ] Create release tag `v2.2.0`, titled
      `SIM v2 — Starnodes Image Manager 2.2.0`.
3. [ ] Paste the release description above and attach
      `dist/SIM-v2-Setup-2.2.0.exe` plus `SHA256SUMS.txt`.
4. [ ] Before publishing, run one full installation, expand/rename a nested folder,
      play an audio file and run one caption job.
5. [ ] Optional: add a code-signing certificate later. Until then, Windows
      SmartScreen may show an unknown-publisher warning; publishing the SHA-256
      lets users verify the download themselves.
