# How the SIM v2 Windows installer is built

This document explains **exactly** how `dist/SIM-v2-Setup-2.2.0.exe` is created —
written for learning, not just for rebuilding. Read it top to bottom once and
you'll understand the whole pipeline.

---

## The big idea: a "web installer"

The setup .exe is only ~4 MB. It does **not** contain Python, PyTorch or the AI
models (that would be 7+ GB). Instead it's a two-stage design:

```
SIM-v2-Setup-2.2.0.exe          bootstrap.ps1 (runs at install time)
┌──────────────────────────┐    ┌───────────────────────────────────────┐
│ 1. Shows license (EULA)  │    │ 5. Finds Python 3.10+ (or downloads   │
│ 2. Lets you pick options │ -> │    and installs Python 3.12 per-user) │
│ 3. Copies the app files  │    │ 6. Detects GPU (NVIDIA / AMD)         │
│ 4. Creates shortcuts     │    │ 7. Creates .venv, pip-installs deps:  │
│    (Start Menu/Desktop)  │    │    - NVIDIA  -> torch CUDA 12.8       │
└──────────────────────────┘    │    - AMD     -> torch ROCm 7.2.1      │
   built by Inno Setup          │    - otherwise-> torch CPU build      │
                                │    - self-check: falls back to CPU    │
                                └───────────────────────────────────────┘
```

Stage 1 is a **compiled Inno Setup script** (`setup.iss`).
Stage 2 is a **PowerShell script** (`bootstrap.ps1`) that the installer runs
automatically after copying files.

---

## The files and what each one does

| File | Purpose |
|------|---------|
| `setup.iss` | Inno Setup script — the installer "source code" |
| `bootstrap.ps1` | Downloads & installs Python + dependencies at install time |
| `launch.vbs` | Starts the app without a console window (double-click friendly) |
| `desktop.py` | Native desktop window (pywebview/WebView2) - closing the window stops the server; falls back to browser mode if pywebview is missing |
| `make_artwork.py` | One-off generator: builds wizard images + icon from the app's assets |
| `LICENSE.txt` | Proprietary EULA, shown on the license page of the wizard |
| `THIRD-PARTY-LICENSES.txt` | Shown after the license page (third-party credits) |
| `wizard.bmp` (164×314) | Left panel artwork in the wizard (generated) |
| `wizard-small.bmp` (55×55) | Small header icon in the wizard (generated) |
| `sim.ico` | App icon: setup exe, shortcuts, Add/Remove Programs entry |
| `build_installer.bat` | One-click build: finds (or installs) Inno Setup, compiles |

---

## Stage 1 — `setup.iss` (Inno Setup)

[Inno Setup](https://jrsoftware.org/isinfo.php) is the industry-standard free
installer compiler for Windows. You write a `.iss` script and compile it with
`ISCC.exe` into a single `setup.exe`.

Key decisions in our script, section by section:

### `[Setup]` — metadata and behavior
```iss
AppId={{B7E2A1C4-...}                     ; a fixed GUID: Windows uses it to
                                          ; recognize "the same app" across
                                          ; upgrades and uninstalls. Never change it.
DefaultDirName={localappdata}\Programs\SIM v2
PrivilegesRequired=lowest                 ; per-user install -> no admin prompt
LicenseFile=LICENSE.txt                   ; forces the "I accept" page
SetupIconFile=sim.ico                     ; icon of the setup .exe itself
WizardImageFile=wizard.bmp                ; branding: left panel artwork
WizardSmallImageFile=wizard-small.bmp     ; branding: top-right icon
Compression=lzma2/ultra64                 ; best compression -> small exe
ArchitecturesAllowed=x64compatible        ; 64-bit Windows only
```
`PrivilegesRequired=lowest` is what makes the installer work **without admin
rights**: everything goes into `%LOCALAPPDATA%`, which the user owns.

### `[Tasks]` — user choices
```iss
Name: "desktopicon"; ...                  ; optional desktop shortcut
Name: "ai"; ...                           ; optional AI captioning stack
```
Tasks are checkboxes in the wizard. The `[Run]` section keys off them.

### `[Files]` — what gets copied
```iss
Source: "..\sim\*"; DestDir: "{app}\sim"; Excludes: "__pycache__\*,*.pyc"
Source: "..\run.py"; DestDir: "{app}"
...
```
`{app}` is the install folder the user picked. `__pycache__` is excluded —
shipping bytecode caches would only cause stale-code bugs.

### `[Icons]` — shortcuts and the Start Menu group
```iss
Name: "{group}\SIM v2"; Filename: "wscript.exe";
Parameters: """{app}\launch.vbs"""; IconFilename: "{app}\sim.ico"; Tasks: startmenu
Name: "{group}\Uninstall SIM v2"; Filename: "{uninstallexe}"; Tasks: startmenu
```
`{group}` creates a real **Start Menu program group** (`Start Menu ▸ Programs ▸
SIM v2`) containing the app, a debug-console variant and the uninstaller —
like any classic Windows program. The `startmenu` task is a wizard checkbox
(default on); `desktopicon` controls the desktop shortcut.

Note the trick: the app shortcut doesn't point at Python directly. It runs
`wscript.exe` (the Windows script host) with `launch.vbs`, which starts
`pythonw.exe desktop.py` **with no console window** — that's what makes it feel
like a native app. `IconFilename` gives the shortcut the otter icon instead of
the generic script icon. A second shortcut, "SIM v2 (Debug Console)", runs the
console version for troubleshooting.

### The desktop window — `desktop.py`
pywebview wraps the local web UI in a real program window (Windows WebView2):
the FastAPI/uvicorn server runs in a daemon background thread, the window
shows `http://127.0.0.1:8420`, and when the user closes the window the process
exits — **closing the window = app quits**. Three details matter:
- a `SetCurrentProcessExplicitAppUserModelID` call gives the window its own
  taskbar identity (otter icon, not "pythonw")
- if an instance is already running, a second launch just opens another window
  and closing it does NOT kill the first instance's server
- the UI also has a red **Quit** button (`/api/shutdown`) and a **heartbeat
  watchdog** (`/api/heartbeat` every 5 s; no heartbeat for 240 s + no running
  job = server stops) so even browser mode never leaves zombie processes

**Windowless-mode pitfalls (learned the hard way):** under `pythonw.exe` the
process has no console and its stdout/stderr handles are invalid — a `print()`
or logging write can kill it silently. `run.py` therefore redirects both
streams to `app.log` when it detects pythonw, shows a message box on fatal
errors (never die silently), and opens the browser only once the server
actually answers (a fixed `sleep`-then-open races uvicorn startup and shows
ERR_CONNECTION_REFUSED on slower machines).

### `[Run]` — what happens right after files are copied
```iss
Filename: "powershell.exe";
Parameters: "... -File ""{app}\bootstrap.ps1"" -Mode auto";
Flags: waituntilterminated; Tasks: ai
```
This is the bridge to stage 2: after copying, the installer launches
`bootstrap.ps1` in a visible console (so the user sees download progress) and
waits for it. `-Mode auto` means "detect GPU, pick the right PyTorch".

### `[UninstallDelete]` — cleanup on uninstall
```iss
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\sim\__pycache__"
```
Inno's uninstaller only removes files **it** installed. The `.venv` is created
later by the bootstrap, so we list it here explicitly. The user's library in
`{app}\data` is deliberately **not** listed — uninstalling never deletes data
automatically. Instead, a small `[Code]` procedure
(`CurUninstallStepChanged(usPostUninstall)`) asks the user with a Yes/No
dialog whether their personal data should be deleted too; the default button
is **No**, and in silent uninstalls the prompt is suppressed and data is kept.

---

## Stage 2 — `bootstrap.ps1` (PowerShell, runs on the user's PC)

Written for **Windows PowerShell 5.1** (what every Windows 10/11 ships) — no
modern syntax like ternary operators, which only exist in PowerShell 7.

The flow:

1. **Find Python.** Tries `py -3` (the Python launcher) and `python` on PATH,
   checks version ≥ 3.10 by actually running a tiny version-check command.
2. **No Python?** Downloads the official `python-3.12.10-amd64.exe` from
   python.org and installs it **per-user, silently**:
   ```
   python-3.12.10-amd64.exe /quiet InstallAllUsers=0 PrependPath=0 ...
   ```
   `InstallAllUsers=0` is the key — it installs into `%LOCALAPPDATA%` and needs
   no admin rights. We then use the known install path directly.
3. **Detect the GPU.** Asks WMI (`Win32_VideoController`) for the graphics
   card names. Three outcomes:
   - NVIDIA (NVIDIA/GeForce/RTX/GTX/Quadro) → **CUDA mode**
   - AMD card with ROCm wheels: AMD's validated list (RX 9070 / 9070 XT /
     9060 XT, RX 7900 XTX, PRO W7900, AI PRO R9700, Ryzen AI iGPUs 890M/880M/
     8050S/8060S) plus the rest of the RX 7000 family (RX 7900 XT / GRE,
     RX 7800 XT, RX 7700 XT, RX 7600 / 7600 XT and laptop M/S variants),
     contributed in PR #5 → **ROCm mode**
   - anything else (older AMD, Intel, none) → **CPU mode**
   (WMI works even when `nvidia-smi` is not on PATH — verified on the dev
   machine, an RTX 5090 Laptop.)
4. **Create the venv** in the install folder and `pip install -r requirements.txt`.
5. **PyTorch, right flavor:**
   - NVIDIA → `pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128`.
     These exact CUDA 12.8 versions match the versions used by the real GPU
     tests. `--index-url`, not `--extra-index-url`, is required so pip cannot
     silently select the CPU wheel from PyPI. `torchvision` is required by
     Qwen3-VL's image/video processor, so it is installed explicitly.
   - supported AMD → **official AMD ROCm 7.2.1 wheels** from
     `repo.radeon.com/rocm/windows/rocm-rel-7.2.1/`: first the four ROCm SDK
     packages, then `torch-2.9.1+rocm7.2.1` + `torchvision` (exact wheel URLs,
     per AMD's "PyTorch on Windows" documentation). Two gotchas handled:
     - these wheels are **cp312 only**, so AMD mode installs Python 3.12 even
       if the PC has e.g. 3.13 already
     - they need **Adrenalin driver 26.2.2+** — the bootstrap warns about this
   - otherwise → matching `torch` + `torchvision` from `... /whl/cpu`
6. **Caption dependencies are pinned and self-checked.** The installer selects
   `transformers==5.26.0`, with native `Qwen3VLForConditionalGeneration` and
   `SmolVLMForConditionalGeneration` support for all six checkpoints. Florence
   and its `trust_remote_code` dependency are removed entirely. The loader uses
   PyTorch SDPA by default (no separate FlashAttention install), BF16 where
   supported, FP16 on other GPUs and FP32 on CPU. Qwen uses a 768 × 768
   total-pixel processor budget; all incoming images are also thumbnail-capped
   for speed. SmolVLM additionally requires `num2words` (and its `docopt`
   dependency), which the bootstrap installs and import-checks. SmolVLM2's chat
   template has no system role, so the loader combines the system and user
   instructions in its user turn rather than silently losing the custom prompt.
   After a GPU install the bootstrap also runs
   `import torch; torch.cuda.is_available()` (on ROCm the HIP layer exposes the
   same `torch.cuda` API, so **the app code needs zero changes** — the same check
   and the same `model.to("cuda")` work on both vendors). If the GPU check fails
   (e.g. too-old driver), it force-reinstalls the CPU build.
7. **SageAttention is optional, checked and non-fatal.** Only a working NVIDIA
   CUDA 12.8 installation with venv Python 3.12 and compute capability 7.5 or
   newer enters this path. The bootstrap downloads SageAttention 2.2.0 from
   `woct0rdho/SageAttention` release `v2.2.0-windows.post6`, using the
   `cp310-abi3-win_amd64` wheel marked for torch 2.10 and higher. Before pip sees
   it, the file must match SHA-256
   `103E06DF49486DAA87C3338BF2490ADA2B074DA1422F2B90566A8F2F81A6B76E`.
   It then installs that local wheel plus `triton-windows==3.6.0.post26` and
   executes a small real FP16 CUDA attention kernel. Download, hash, pip or
   kernel failure only logs a warning and leaves SDPA active; setup does not
   fail, torch is never downgraded, and AMD/CPU/other-Python installs skip the
   path entirely. The user enables Sage in Settings; SDPA remains the default,
   and the app validates the kernel again and falls back safely if necessary.
8. **Video and audio support is self-contained.** `requirements.txt` pins
   `imageio-ffmpeg==0.8.2`, which supplies the FFmpeg executable used to probe
   video dimensions and extract a real frame near one second (retrying at zero).
   No separate FFmpeg installation is required. The bundled executable and its
   GPL-3.0 license/source directions are included in the installer. Videos use
   real-frame WebP thumbnails; WAV, MP3, FLAC and OPUS use scalable music-note
   artwork drawn locally with Pillow in `sim/audio.py`. Both use byte-range
   playback and native media controls. AI captioning and NSFW classification
   remain image-only. Playback still depends on local WebView2 codecs.
9. **The folder tree and rename are application code, not installer steps.**
   `app.js` builds the tree from the existing `folders` rows, calculates recursive
   media totals, sorts each level largest-first and starts roots collapsed. The
   rename API validates one Windows folder name, rejects links, protected roots,
   collisions, active scans and Trash references, then renames on disk and updates
   every descendant folder/media path in SQLite. Media IDs and cached thumbnails
   stay unchanged. A database failure rolls back the disk rename; Housekeeping
   undo-journal paths are refreshed afterward.
10. **Removal and refresh safeguards remain explicit.** Folder removal defaults
    to library-only. Permanent disk deletion requires an exact full-path
    confirmation, a second UI confirmation, protected-location checks and no
    active overlapping scan. Disk deletion happens before database deletion so
    a filesystem error leaves the library record intact. Large deletes are
    chunked at 500 IDs. Fresh grid totals, immediate post-import refreshes and
    changed-file thumbnail regeneration fix the stale UI behavior.
11. Writes `install-info.json` (including `sageAttention`, the selected mode and
    torch flavor) and `install.log` (full transcript) next to the app.

The six selectable models are `huihui-ai/Huihui-Qwen3-VL-2B-Instruct-abliterated`
(default), its 4B counterpart, `internlm/CapRL-Qwen3VL-2B`,
`internlm/CapRL-Qwen3VL-4B`, `HuggingFaceTB/SmolVLM2-256M-Video-Instruct`,
and `HuggingFaceTB/SmolVLM2-500M-Video-Instruct`. The SmolVLM choices target
fast bulk tagging and lightweight captions on low-memory machines. Models
download from Hugging Face only on first caption use, not during setup.
`sim/config.py` sets `HF_HOME` to `<install>\data\models`, keeping caches beside
the user's library. Existing Florence/Qwen2.5 settings are automatically
mapped to the new models.

The script is **idempotent**: if anything fails halfway (laptop lid closed,
wifi dropped), running the installer again just resumes — existing venv and
packages are reused. Rerunning this version also repairs older installations:
it adds missing torchvision and replaces the incompatible Transformers 4.51.3
pin without touching the user's library.

### Failure behavior (small but important)
On error it logs, prints a friendly message and waits 30 seconds instead of
`Read-Host` — because during a *silent* install there is nobody to press Enter,
and a hidden `Read-Host` would hang the installer forever.

---

## The artwork — `make_artwork.py`

Pillow script that reuses the app's own assets (`sim/static/assets/`):

- `sim.ico` — a copy of the app's existing `favicon.ico` (already contains
  16/32/48/64/256 px sizes, exactly what Windows wants)
- `wizard.bmp` — 164×314 vertical gradient in the app's brand purple (sampled
  from the app icon) + soft radial glow + the otter mascot centered
- `wizard-small.bmp` — the 512 px app icon scaled to 55×55 on white (the wizard
  header is light, so the transparent PNG is flattened)

Re-run it any time the mascot changes:
```bat
.venv\Scripts\python.exe installer\make_artwork.py
```

---

## Building the .exe

```bat
installer\build_installer.bat
```

What it does:
1. Looks for `ISCC.exe` (Inno's compiler) on PATH, then in the two standard
   install locations.
2. If missing: downloads Inno Setup 6.7.4 from the official GitHub releases
   (`github.com/jrsoftware/issrc/releases`) and installs it **per-user,
   silently** (`/VERYSILENT /CURRENTUSER`) — again, no admin needed.
3. Compiles `setup.iss` → `dist\SIM-v2-Setup-2.2.0.exe`.

Or compile by hand:
```bat
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\setup.iss
```

---

## How it was tested

1. **PowerShell 5.1 parser check:** `PSParser::Tokenize` parsed the final
   2.2.0 bootstrap with zero syntax errors. This matters because PowerShell 7
   syntax can otherwise look fine on a development machine and fail on a user's
   Windows 10/11 PowerShell 5.1.
2. **Inno Setup compilation:** Inno Setup 6.7.4 successfully compiled the final
   script to `dist\SIM-v2-Setup-2.2.0.exe` (4,071,691 bytes), including the new
   `sim/audio.py`, folder-tree UI, safe-rename API and all license files. The
   resulting SHA-256 is
   `CB319D1095F8C23DF91868E3DE3FDFC5AEF6EEA81F0D3FAE69E73C0A4149EB85`.
3. **Media/folder regression test** (`tests/test_media_folders.py`) passed using
   real MP4, WAV, MP3, FLAC and OPUS files generated by the bundled FFmpeg. It
   verified 320 × 240 video dimensions, real-frame and generated audio WebP
   thumbnails, audio/video MIME types and HTTP 206 range responses, changed-file
   thumbnail regeneration, image-only AI jobs and 500+ ID chunking. A nested
   on-disk rename remapped all folder/media paths while preserving IDs and
   thumbnails. Invalid names, collisions, protected roots, Trash references and
   active scans were rejected. Library-only removal, wrong-confirmation rejection,
   exact-path permanent deletion and survival of an outside sentinel also passed.
4. **Other automated regressions:** `tests/test_smoke.py` and
   `tests/test_caption_worker.py` passed. The latter intentionally simulates a
   `torchvision is missing` exception and verifies that the actual error becomes
   visible instead of leaving the caption job queued forever. Python compilation,
   `node --check sim/static/app.js` and all ten language JSON files also passed.
5. **Real Chromium end-to-end test** (`tests/test_browser_ui.py`) passed against
   an in-process uvicorn server, which was stopped afterward. It exercised initial
   collapsed roots, largest-first ordering, recursive counts, nested expand/
   collapse, right-click and top-bar renames, real on-disk path changes, Settings,
   every main view, real WAV/MP3/FLAC/OPUS/WebM playback and player cleanup,
   Housekeeping audio/video, add-folder refresh, both removal choices, fresh totals
   and no-reload updates. Result: zero console errors, zero page errors and zero
   HTTP errors/404s across 149 resources; no horizontal overflow and no top-bar
   overflow at 1440 × 900. Playwright is installed only in the development
   environment and is not a production requirement.
6. **Earlier real CUDA integration tests** on an RTX 5090 Laptop GPU with torch
   2.11.0+cu128, torchvision 0.26.0+cu128 and Transformers 5.26.0 passed during
   2.1.0 development. They were not rerun for this media/UI-only 2.2.0 change:
   - Huihui Qwen3-VL 2B generated a correct first-use detailed caption
     (model ready in 88.2 s, 4.26 GB VRAM).
   - CapRL Qwen3VL 2B generated a correct first-use detailed caption
     (model ready in 88.9 s, 4.26 GB VRAM).
   - Huihui Qwen3-VL 4B generated a correct first-use detailed caption
     (model ready in 146.5 s, 8.93 GB VRAM).
   - Huihui 2B tags mode returned `house, sun, sky, ground` for the synthetic
     test image; its cached model loaded in 8.7 s. A second caption run after
     the shared-loader change also passed (cached load 6.7 s).
   - SmolVLM2 256M completed first-use tagging (22.3 s model load, 0.52 GB
     VRAM) and returned `house, sun, sky, grass`; cached loading took 4.1 s.
   - SmolVLM2 500M generated the accurate caption `A simple house with a brown
     roof and a yellow sun in the sky.` First-use loading took 32.1 s with
     1.04 GB VRAM. Both 256M and 500M returned clean comma-separated tags.
   - The NSFW classifier returned `normal` with 0.9908 confidence on the test
     image using the isolated test library's `HF_HOME`.
   - The final SageAttention run used Huihui Qwen3-VL 2B with `attention: sage`,
     4.26 GB VRAM and produced: `A simple house with a brown roof and red walls
     stands on a green field under a light blue sky with a yellow sun.` This
     verifies a real Sage kernel and model generation, not just an import. A
     causal-mask defect found during testing was fixed by using `is_causal=None`
     with fallback to the module's own setting. No Sage-versus-SDPA speedup was
     measured, so none is claimed.
   To repeat a GPU test:
   ```
   .venv\Scripts\python.exe tests\test_caption_gpu.py huihui-ai/Huihui-Qwen3-VL-2B-Instruct-abliterated caption
   ```
7. **Earlier installer baseline:** the 2.0.0 setup had previously passed a silent
   core-only scratch install, API/UI launch, fresh `<install>\data` creation,
   double-launch and silent uninstall/data-preservation checks. Those installer
   lifecycle steps were **not rerun for 2.2.0**. Neither the core nor the full
   multi-GB 2.2.0 GPU installer download path has been exercised end to end;
   PowerShell syntax, Inno compilation and the application regressions passed.
8. **Remaining hardware/model limits:** CapRL 4B has not been tested on physical
   hardware. The local machine has no AMD GPU; PR #5's contributor reports
   successful ROCm initialization, FP16 rocBLAS matrix multiplication and MIOpen
   convolution on an RX 7800 XT. The expanded detection was regression-tested
   with 16 accepted GPU names and 4 CPU-only names; the runtime self-check remains
   the final hardware safeguard. WAV, MP3, FLAC, OPUS and WebM played in Chromium,
   but audio/video playback still depends on each local WebView2 runtime and the
   codecs inside a container; not every WebView2 installation was tested.

---

## Handy installer commands (for testing)

| Command | Effect |
|---------|--------|
| `SIM-v2-Setup-2.2.0.exe` | normal interactive install |
| `... /VERYSILENT /NORESTART` | unattended install |
| `... /DIR="D:\Apps\SIM"` | custom install folder |
| `... /TASKS="desktopicon"` | preselect tasks (omit `ai` for core-only) |
| `... /LOG="install-trace.txt"` | write the installer's own log |
