# =============================================================================
#  SIM v2 - Starnodes Image Manager :: runtime bootstrap
#  Downloads and installs everything the app needs:
#    - finds (or installs per-user) Python 3.10+ (AMD ROCm needs exactly 3.12)
#    - creates the virtual environment
#    - installs core dependencies
#    - NVIDIA GPU : PyTorch CUDA 12.8        (auto-detected)
#    - AMD GPU    : PyTorch ROCm 7.2.1       (Radeon / Ryzen AI)
#    - otherwise  : PyTorch CPU build        (works everywhere)
#  Safe to re-run: it repairs / completes a partial installation.
#
#  Usage:  powershell -NoProfile -ExecutionPolicy Bypass -File bootstrap.ps1
#                 [-Mode auto|gpu|amd|cpu|core]
# =============================================================================
param(
    [ValidateSet("auto", "gpu", "amd", "cpu", "core")]
    [string]$Mode = "auto"
)

$ErrorActionPreference = "Stop"
$ProgressPreference    = "SilentlyContinue"   # makes Invoke-WebRequest fast
$AppDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPy   = Join-Path $AppDir ".venv\Scripts\python.exe"
$LogFile  = Join-Path $AppDir "install.log"
$InfoFile = Join-Path $AppDir "install-info.json"

function Log($msg, $color = "Gray") {
    $line = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $msg
    Write-Host $line -ForegroundColor $color
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}
function Fail($msg) {
    Log "ERROR: $msg" "Red"
    Write-Host ""
    Write-Host "Setup could not finish. Details are in install.log next to this script." -ForegroundColor Yellow
    Write-Host "You can simply run the installer again - it will resume where it stopped." -ForegroundColor Yellow
    # keep the console readable for a while, but never block forever
    # (a silent/unattended install must not hang on Read-Host)
    Start-Sleep -Seconds 30
    exit 1
}

Write-Host ""
Write-Host "  ============================================================" -ForegroundColor Cyan
Write-Host "   SIM v2 - Starnodes Image Manager :: first-time setup" -ForegroundColor Cyan
Write-Host "  ============================================================" -ForegroundColor Cyan
Write-Host ""
Log "Setup started (mode: $Mode)" "Cyan"

# ----------------------------------------------------------------- 1. Python
function Test-Python($exe, $argPrefix) {
    try {
        $out = & $exe $argPrefix -c "import sys;print('%d.%d'%sys.version_info[:2]);print(sys.version_info>=(3,10))" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out -match "True") { return ($out | Select-Object -First 1) }
    } catch {}
    return $null
}

function Install-Python312 {
    # Downloads and installs Python 3.12 for the current user (no admin).
    # Returns the path of the new python.exe.
    Log "Downloading Python 3.12 (about 30 MB) ..." "Yellow"
    $pyUrl  = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    $pyInst = Join-Path $env:TEMP "sim2-python-installer.exe"
    try {
        Invoke-WebRequest -Uri $pyUrl -OutFile $pyInst -UseBasicParsing
    } catch { Fail "Could not download Python from python.org. Check your internet connection.`n$_" }
    Log "Installing Python 3.12 for the current user (no admin rights needed) ..."
    $proc = Start-Process -FilePath $pyInst -Wait -PassThru -ArgumentList `
        "/quiet", "InstallAllUsers=0", "PrependPath=0", "Include_test=0", `
        "Include_doc=0", "Include_launcher=1", "AssociateFiles=0", "Shortcuts=0"
    if ($proc.ExitCode -ne 0) { Fail "Python installer exited with code $($proc.ExitCode)." }
    Remove-Item $pyInst -ErrorAction SilentlyContinue
    $exe = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (-not (Test-Path $exe)) { Fail "Python was installed but could not be found at $exe" }
    return $exe
}

$PyExe = $null; $PyArgs = @(); $PyVer = $null
foreach ($cand in @(@("py", "-3"), @("python", ""))) {
    $exe = $cand[0]; $pfx = $cand[1]
    $cmd = Get-Command $exe -ErrorAction SilentlyContinue
    if ($cmd) {
        $v = Test-Python $cmd.Source $pfx
        if ($v) { $PyExe = $cmd.Source; if ($pfx) { $PyArgs = @($pfx) } else { $PyArgs = @() }; $PyVer = $v; break }
    }
}
if (-not $PyExe) {
    Log "No Python 3.10+ found on this PC."
    $PyExe = Install-Python312
    $PyArgs = @(); $PyVer = "3.12"
}
Log "Using Python $PyVer  ($PyExe)" "Green"

# ----------------------------------------------------------------- 2. GPUs
function Get-GpuNames {
    try {
        $gpus = Get-CimInstance Win32_VideoController -ErrorAction Stop
        return @($gpus | ForEach-Object { $_.Name })
    } catch { return @() }
}

# AMD GPUs validated by the official "AMD Software: PyTorch on Windows"
# (ROCm 7.2.1) release: RX 9070 / 9070 XT / 9060 XT, RX 7900 XTX, PRO W7900,
# AI PRO R9700, plus Ryzen AI Max / AI 9 iGPUs (Radeon 890M / 880M / 8050S /
# 8060S).
# The same wheel bundle also ships kernels for the RDNA3 / RDNA4 families
# (gfx1100 / gfx1101 / gfx1102 / gfx115x / gfx120x), so the RX 7000 cards AMD
# left off that list are attempted too: RX 7900 XT / GRE, RX 7800 XT,
# RX 7700 XT, RX 7600 / 7600 XT and the corresponding laptop M/S parts.
# The runtime self-check still decides: a refused card gets the CPU build.
# Expanded RX 7000 detection contributed in PR #5 by @aksugat.
$AmdSupportedPattern = "RX 9070|RX 9060 XT|RX 7[6-9]\d0|W7900|R9700|890M|880M|8050S|8060S"

$gpuNames  = Get-GpuNames
$nvidiaGpu = $null; $amdGpu = $null; $amdUnsupported = $null
foreach ($n in $gpuNames) {
    if (-not $nvidiaGpu -and $n -match "NVIDIA|GeForce|RTX|GTX|Quadro") { $nvidiaGpu = $n }
    if ($n -match "Radeon|AMD") {
        if ($n -match $AmdSupportedPattern) { if (-not $amdGpu) { $amdGpu = $n } }
        else { if (-not $amdUnsupported) { $amdUnsupported = $n } }
    }
}
if (-not $nvidiaGpu -and (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {
    $nvidiaGpu = "NVIDIA (nvidia-smi)"
}

if ($Mode -eq "auto") {
    if ($nvidiaGpu)   { $Mode = "gpu" }
    elseif ($amdGpu)  { $Mode = "amd" }
    else              { $Mode = "cpu" }
}
if ($nvidiaGpu) { Log "NVIDIA GPU detected: $nvidiaGpu" "Green" }
if ($amdGpu)    { Log "AMD GPU detected (ROCm-supported): $amdGpu" "Green" }
if ($amdUnsupported -and $Mode -ne "amd") {
    Log "AMD GPU found ($amdUnsupported) but it is not on AMD's ROCm/PyTorch support list - using CPU mode." "Yellow"
}
if (-not $nvidiaGpu -and -not $amdGpu -and -not $amdUnsupported) {
    Log "No NVIDIA/AMD GPU detected - CPU mode available." "Yellow"
}

# AMD's ROCm wheels are built for Python 3.12 ONLY (cp312) - enforce it here.
if ($Mode -eq "amd" -and $PyVer -ne "3.12" -and -not (Test-Path $VenvPy)) {
    Log "AMD ROCm requires Python 3.12 exactly (found $PyVer) - installing 3.12 alongside ..." "Yellow"
    $PyExe = Install-Python312
    $PyArgs = @(); $PyVer = "3.12"
}

# ----------------------------------------------------------------- 3. venv
if (-not (Test-Path $VenvPy)) {
    Log "Creating virtual environment ..."
    & $PyExe @PyArgs -m venv (Join-Path $AppDir ".venv")
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VenvPy)) { Fail "Could not create the virtual environment." }
} else {
    Log "Virtual environment already exists - reusing it."
}

function Pip($pipArgs, $what) {
    Log "Installing $what ..."
    & $VenvPy -m pip install --disable-pip-version-check @pipArgs
    if ($LASTEXITCODE -ne 0) { Fail "pip failed while installing $what (see output above)." }
}

function Install-CpuTorch {
    # Qwen's processor needs torchvision as well as torch. Keep both on the
    # same index and let pip select their matching CUDA/CPU versions.
    Pip @("--force-reinstall", "torch", "torchvision", "--index-url", "https://download.pytorch.org/whl/cpu") "PyTorch + torchvision (CPU)"
    return "cpu"
}

Pip @("--upgrade", "pip") "pip upgrade"

# ----------------------------------------------------------------- 4. core
Pip @("-r", (Join-Path $AppDir "requirements.txt")) "core dependencies"

# ----------------------------------------------------------------- 5. AI stack
$torchFlavor = "none"
$sageStatus = "not-installed"
if ($Mode -ne "core") {
    if ($Mode -eq "gpu") {
        Write-Host ""
        Log "Installing PyTorch with CUDA 12.8 - this is a large download (several GB)." "Yellow"
        Log "Depending on your connection this can take 10-30 minutes. Please keep this window open." "Yellow"
        Pip @("torch==2.11.0", "torchvision==0.26.0", "--index-url", "https://download.pytorch.org/whl/cu128") "PyTorch 2.11.0 + torchvision 0.26.0 (CUDA 12.8)"
        $torchFlavor = "cu128"
        # sanity check: the CUDA wheel must import AND see the GPU; else fall back to CPU
        $chk = & $VenvPy -c "import torch;print('ok' if torch.cuda.is_available() else 'nocuda')" 2>$null
        if ($chk -ne "ok") {
            Log "CUDA check did not pass (old driver?) - falling back to the CPU build of PyTorch." "Yellow"
            $torchFlavor = Install-CpuTorch
        }
    } elseif ($Mode -eq "amd") {
        Write-Host ""
        Log "Installing AMD ROCm 7.2.1 + PyTorch 2.9.1 (official AMD wheels, several GB)." "Yellow"
        Log "NOTE: AMD ROCm on Windows needs Adrenalin driver 26.2.2 or newer." "Yellow"
        Log "If your driver is older, the self-check below fails and we fall back to CPU automatically." "Yellow"
        $rocm = "https://repo.radeon.com/rocm/windows/rocm-rel-7.2.1"
        # official AMD installation: ROCm SDK first, then the torch wheels
        Pip @("--no-cache-dir",
              "$rocm/rocm_sdk_core-7.2.1-py3-none-win_amd64.whl",
              "$rocm/rocm_sdk_devel-7.2.1-py3-none-win_amd64.whl",
              "$rocm/rocm_sdk_libraries_custom-7.2.1-py3-none-win_amd64.whl",
              "$rocm/rocm-7.2.1.tar.gz") "AMD ROCm SDK 7.2.1"
        Pip @("--no-cache-dir",
              "$rocm/torch-2.9.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl",
              "$rocm/torchvision-0.24.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl") "PyTorch 2.9.1 + torchvision (ROCm 7.2.1)"
        $torchFlavor = "rocm7.2.1"
        # ROCm's HIP layer exposes the standard torch.cuda API - the self-check
        # is identical to the NVIDIA one and the app needs no code changes.
        $chk = & $VenvPy -c "import torch;print('ok' if torch.cuda.is_available() else 'nocuda')" 2>$null
        if ($chk -ne "ok") {
            Log "ROCm check did not pass (driver too old or unsupported card) - falling back to CPU." "Yellow"
            $torchFlavor = Install-CpuTorch
        }
    } else {
        Log "Installing PyTorch (CPU build, about 200 MB) - captions will run on your CPU." "Yellow"
        $torchFlavor = Install-CpuTorch
    }
    # Native Qwen3-VL / CapRL / SmolVLM support: no remote code or optional
    # FlashAttention package. Pin the release covered by our real GPU tests.
    Pip @("transformers==5.26.0", "accelerate>=1.0", "num2words>=0.5.14") "native vision-language captioning stack"
    $aiChk = & $VenvPy -c "import torch,torchvision,transformers,num2words;from transformers import AutoProcessor,Qwen3VLForConditionalGeneration,SmolVLMForConditionalGeneration;print('ok',transformers.__version__)" 2>&1
    if ($LASTEXITCODE -ne 0) {
        $aiChk | ForEach-Object { Log "AI self-check: $_" "Red" }
        Fail "The AI captioning dependencies could not be imported."
    }
    Log "AI captioning dependencies verified ($aiChk, $torchFlavor). Models download on first use." "Green"

    # Optional SageAttention: install only the exact Windows wheel tested with
    # Python 3.12 + torch 2.11/CUDA 12.8. AMD, CPU and other Python versions
    # stay on SDPA; no torch downgrade and no mandatory Sage dependency.
    $venvPyVer = & $VenvPy -c "import sys;print('%d.%d'%sys.version_info[:2])"
    if ($torchFlavor -eq "cu128" -and $venvPyVer -eq "3.12") {
        $sageCapable = & $VenvPy -c "import torch;print('ok' if torch.cuda.is_available() and torch.cuda.get_device_capability(0)>=(7,5) else 'no')" 2>$null
        if ($sageCapable -eq "ok") {
            $sageUrl = "https://github.com/woct0rdho/SageAttention/releases/download/v2.2.0-windows.post6/sageattention-2.2.0%2Bcu128torch2.10.0andhigher.post6-cp310-abi3-win_amd64.whl"
            $sageSha = "103E06DF49486DAA87C3338BF2490ADA2B074DA1422F2B90566A8F2F81A6B76E"
            $sageWheel = Join-Path $env:TEMP "sim2-sageattention-2.2.0.win_amd64.whl"
            try {
                Log "Downloading optional SageAttention for this NVIDIA GPU ..." "Yellow"
                Invoke-WebRequest -Uri $sageUrl -OutFile $sageWheel -UseBasicParsing
                $actualSageSha = (Get-FileHash -Path $sageWheel -Algorithm SHA256).Hash
                if ($actualSageSha -ne $sageSha) { throw "SageAttention wheel SHA-256 mismatch" }
                & $VenvPy -m pip install --disable-pip-version-check --no-cache-dir $sageWheel "triton-windows==3.6.0.post26"
                if ($LASTEXITCODE -ne 0) { throw "optional SageAttention pip install failed" }
                $sageChk = & $VenvPy -c "import torch;from sageattention import sageattn;q=torch.randn(1,4,32,64,device='cuda',dtype=torch.float16);o=sageattn(q,q,q);torch.cuda.synchronize();assert torch.isfinite(o).all();print('ok')" 2>&1
                if ($LASTEXITCODE -ne 0 -or $sageChk -notmatch "ok") { throw "SageAttention kernel self-check failed: $sageChk" }
                $sageStatus = "installed-and-kernel-tested"
                Log "SageAttention installed and CUDA kernel verified. Enable it in Settings; SDPA remains the default." "Green"
            } catch {
                $sageStatus = "optional-install-failed-sdpa-active"
                Log "Optional SageAttention was not enabled: $_" "Yellow"
                Log "Setup will continue normally with SDPA attention." "Yellow"
            }
            Remove-Item $sageWheel -ErrorAction SilentlyContinue
        } else {
            $sageStatus = "unsupported-nvidia-gpu-sdpa-active"
            Log "This NVIDIA GPU does not support the tested SageAttention path; SDPA remains active." "Yellow"
        }
    } else {
        $sageStatus = "not-applicable-sdpa-active"
        Log "SageAttention skipped (requires Python 3.12 + NVIDIA CUDA); SDPA remains active."
    }
} else {
    Log "Core install: AI captioning skipped (can be added later by re-running setup)." "Yellow"
}

# ----------------------------------------------------------------- 6. finish
$gpuInfo = ($gpuNames -join "; ")
$info = @{
    app         = "SIM v2 - Starnodes Image Manager"
    installedAt = (Get-Date).ToString("s")
    python      = $PyVer
    mode        = $Mode
    torch       = $torchFlavor
    sageAttention = $sageStatus
    gpu         = $gpuInfo
} | ConvertTo-Json
Set-Content -Path $InfoFile -Value $info -Encoding UTF8

Write-Host ""
Write-Host "  ============================================================" -ForegroundColor Green
Write-Host "   All done! SIM v2 is ready." -ForegroundColor Green
Write-Host "   Start it from the Start Menu or Desktop shortcut." -ForegroundColor Green
Write-Host "  ============================================================" -ForegroundColor Green
Write-Host ""
Log "Setup finished successfully (mode: $Mode, torch: $torchFlavor)" "Green"
exit 0
