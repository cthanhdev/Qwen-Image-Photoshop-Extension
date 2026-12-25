<#
.SYNOPSIS
    Prepares a self-contained Native Windows Portable environment for Qwen-Image-Photoshop-Extension.
.DESCRIPTION
    Resolves the repository root dynamically, creates an isolated Python virtual environment
    (preferring `uv` when available, otherwise falling back to `python -m venv`), installs
    backend dependencies, initializes `.env` from `.env.example`, creates runtime directories,
    probes GPU/VRAM to recommend a Hardware Profile, and writes untracked
    `cep-extension/cep-config.json` with dynamically resolved paths.
.NOTES
    Windows PowerShell 5.1+ compatible. No administrator privileges required.
#>
[CmdletBinding()]
param(
    [switch]$SkipInstall,
    [switch]$ForceConfig
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Read-DotEnv {
    param([string]$Path)
    $values = @{}
    if (-not (Test-Path -LiteralPath $Path)) {
        return $values
    }
    foreach ($rawLine in Get-Content -LiteralPath $Path -Encoding UTF8) {
        $line = $rawLine.Trim()
        if ($line.Length -eq 0 -or $line.StartsWith("#")) {
            continue
        }
        $eqIndex = $line.IndexOf("=")
        if ($eqIndex -lt 1) {
            continue
        }
        $key = $line.Substring(0, $eqIndex).Trim()
        $val = $line.Substring($eqIndex + 1).Trim()
        if (($val.StartsWith('"') -and $val.EndsWith('"')) -or ($val.StartsWith("'") -and $val.EndsWith("'"))) {
            if ($val.Length -ge 2) {
                $val = $val.Substring(1, $val.Length - 2)
            }
        }
        $values[$key] = $val
    }
    return $values
}

function Get-ConfigValue {
    param(
        [hashtable]$EnvMap,
        [string]$Key,
        [string]$Default
    )
    $procVal = [System.Environment]::GetEnvironmentVariable($Key)
    if (-not [string]::IsNullOrWhiteSpace($procVal)) {
        return $procVal.Trim()
    }
    if ($EnvMap.ContainsKey($Key) -and -not [string]::IsNullOrWhiteSpace($EnvMap[$Key])) {
        return $EnvMap[$Key].Trim()
    }
    return $Default
}

function Resolve-ProjectPath {
    param(
        [string]$BaseRoot,
        [string]$Value
    )
    if ([System.IO.Path]::IsPathRooted($Value)) {
        return [System.IO.Path]::GetFullPath($Value)
    }
    return [System.IO.Path]::GetFullPath((Join-Path $BaseRoot $Value))
}

function ConvertTo-SlashPath {
    param([string]$Value)
    return ($Value -replace "\\", "/")
}

function ConvertTo-BoolValue {
    param([string]$Value, [bool]$Default = $true)
    if ([string]::IsNullOrWhiteSpace($Value)) {
        return $Default
    }
    switch ($Value.Trim().ToLowerInvariant()) {
        "1"     { return $true }
        "true"  { return $true }
        "yes"   { return $true }
        "on"    { return $true }
        "0"     { return $false }
        "false" { return $false }
        "no"    { return $false }
        "off"   { return $false }
        default { return $Default }
    }
}

function Get-HardwareRecommendation {
    $gpuName = "CPU Only (no NVIDIA GPU detected)"
    $vramMb = 0
    $ramMb = 0
    $backendType = "cpu"

    try {
        $cs = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop
        if ($null -ne $cs -and $cs.TotalPhysicalMemory -gt 0) {
            $ramMb = [int][Math]::Round($cs.TotalPhysicalMemory / 1MB)
        }
    } catch {
        $ramMb = 0
    }

    $nvidiaSmi = Get-Command "nvidia-smi" -ErrorAction SilentlyContinue
    if ($null -ne $nvidiaSmi) {
        try {
            $smiOut = & $nvidiaSmi.Source --query-gpu=name,memory.total --format=csv,noheader,nounits 2>$null
            if ($LASTEXITCODE -eq 0 -and $smiOut) {
                $firstLine = ($smiOut | Select-Object -First 1).ToString().Trim()
                $parts = $firstLine.Split(",")
                if ($parts.Length -ge 2) {
                    $gpuName = $parts[0].Trim()
                    $parsedVram = 0
                    if ([int]::TryParse($parts[1].Trim(), [ref]$parsedVram)) {
                        $vramMb = $parsedVram
                        $backendType = "cuda"
                    }
                }
            }
        } catch {
            # Fall through to WMI probe.
        }
    }

    if ($backendType -eq "cpu") {
        try {
            $adapters = Get-CimInstance -ClassName Win32_VideoController -ErrorAction Stop | Where-Object { $_.Name }
            $bestAdapter = $null
            $bestBytes = [int64]0
            foreach ($adapter in $adapters) {
                $bytes = [int64]0
                if ($null -ne $adapter.AdapterRAM) {
                    $bytes = [int64]$adapter.AdapterRAM
                }
                if ($bytes -ge $bestBytes) {
                    $bestBytes = $bytes
                    $bestAdapter = $adapter
                }
            }
            if ($null -ne $bestAdapter) {
                $gpuName = $bestAdapter.Name.ToString().Trim()
                if ($bestBytes -gt 0) {
                    $vramMb = [int][Math]::Round($bestBytes / 1MB)
                    $backendType = "vulkan"
                }
            }
        } catch {
            # Keep CPU fallback.
        }
    }

    if ($vramMb -gt 14336) {
        $profile = "high"
        $engine = "sd-server (warm)"
        $maxDim = 2048
    } elseif ($vramMb -gt 6144) {
        $profile = "mid"
        $engine = "sd-cli (on-demand)"
        $maxDim = 1536
    } else {
        $profile = "ultra_low"
        $engine = "sd-cli (on-demand)"
        $maxDim = 1024
    }

    return [PSCustomObject]@{
        GpuName     = $gpuName
        VramMb      = $vramMb
        RamMb       = $ramMb
        BackendType = $backendType
        Profile     = $profile
        Engine      = $engine
        MaxDim      = $maxDim
    }
}

$ProjectRoot = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
Write-Host "=== Qwen-Image-Photoshop-Extension Portable Setup ===" -ForegroundColor Cyan
Write-Host "Project root: $ProjectRoot"

# 1. Initialize .env from .env.example if missing
$EnvExamplePath = Join-Path $ProjectRoot ".env.example"
$EnvPath = Join-Path $ProjectRoot ".env"
if (-not (Test-Path -LiteralPath $EnvPath)) {
    if (Test-Path -LiteralPath $EnvExamplePath) {
        Copy-Item -LiteralPath $EnvExamplePath -Destination $EnvPath
        Write-Host "[OK] Created .env from .env.example" -ForegroundColor Green
    } else {
        Write-Warning ".env.example not found; proceeding with default configuration values."
    }
} else {
    Write-Host "[OK] Existing .env preserved" -ForegroundColor Green
}

$EnvMap = Read-DotEnv -Path $EnvPath

# 2. Resolve configured paths
$BackendHost = Get-ConfigValue -EnvMap $EnvMap -Key "BACKEND_HOST" -Default "127.0.0.1"
$BackendPortRaw = Get-ConfigValue -EnvMap $EnvMap -Key "BACKEND_PORT" -Default "8765"
$BackendPort = 8765
if (-not [int]::TryParse($BackendPortRaw, [ref]$BackendPort)) {
    Write-Warning "Invalid BACKEND_PORT '$BackendPortRaw'; falling back to 8765."
    $BackendPort = 8765
}
$AutoLaunchRaw = Get-ConfigValue -EnvMap $EnvMap -Key "AUTO_LAUNCH_BACKEND" -Default "true"
$AutoLaunch = ConvertTo-BoolValue -Value $AutoLaunchRaw -Default $true

$ModelsDir = Resolve-ProjectPath -BaseRoot $ProjectRoot -Value (Get-ConfigValue -EnvMap $EnvMap -Key "MODELS_DIR" -Default "models")
$UpscalersDir = Resolve-ProjectPath -BaseRoot $ProjectRoot -Value (Get-ConfigValue -EnvMap $EnvMap -Key "UPSCALERS_DIR" -Default "models/upscalers")
$SdBinDir = Resolve-ProjectPath -BaseRoot $ProjectRoot -Value (Get-ConfigValue -EnvMap $EnvMap -Key "SD_BIN_DIR" -Default "bin/stable-diffusion.cpp")
$IpcDir = Resolve-ProjectPath -BaseRoot $ProjectRoot -Value (Get-ConfigValue -EnvMap $EnvMap -Key "IPC_DIR" -Default "runtime/ipc")
$WorkDir = Resolve-ProjectPath -BaseRoot $ProjectRoot -Value (Get-ConfigValue -EnvMap $EnvMap -Key "WORK_DIR" -Default "runtime/jobs")

# 3. Create required runtime directories
$DirsToCreate = @(
    $ModelsDir,
    $UpscalersDir,
    $SdBinDir,
    $IpcDir,
    (Join-Path $IpcDir "requests"),
    (Join-Path $IpcDir "responses"),
    (Join-Path $IpcDir "progress"),
    $WorkDir
)
foreach ($dirPath in $DirsToCreate) {
    if (-not (Test-Path -LiteralPath $dirPath)) {
        New-Item -ItemType Directory -Path $dirPath -Force | Out-Null
    }
}
Write-Host "[OK] Runtime directories ready (models, upscalers, bin, ipc, jobs)" -ForegroundColor Green

# 4. Create isolated Python virtual environment and install dependencies
$VenvDir = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$RequirementsPath = Join-Path $ProjectRoot "backend\requirements.txt"
$UvCmd = Get-Command "uv" -ErrorAction SilentlyContinue

if (-not $SkipInstall) {
    if (-not (Test-Path -LiteralPath $VenvPython)) {
        if ($null -ne $UvCmd) {
            Write-Host "Creating virtual environment using uv..." -ForegroundColor Yellow
            & $UvCmd.Source venv $VenvDir
            if ($LASTEXITCODE -ne 0) {
                throw "Failed to create virtual environment with uv (exit code $LASTEXITCODE)."
            }
        } else {
            $SysPython = Get-Command "python" -ErrorAction SilentlyContinue
            if ($null -ne $SysPython) {
                Write-Host "Creating virtual environment using python -m venv..." -ForegroundColor Yellow
                & $SysPython.Source -m venv $VenvDir
            } else {
                $PyLauncher = Get-Command "py" -ErrorAction SilentlyContinue
                if ($null -ne $PyLauncher) {
                    Write-Host "Creating virtual environment using py -3 -m venv..." -ForegroundColor Yellow
                    & $PyLauncher.Source -3 -m venv $VenvDir
                } else {
                    throw "Neither uv nor Python was found on PATH. Install Python 3.10+ or uv and re-run setup."
                }
            }
            if ($LASTEXITCODE -ne 0) {
                throw "Failed to create virtual environment (exit code $LASTEXITCODE)."
            }
        }
        Write-Host "[OK] Virtual environment created at .venv" -ForegroundColor Green
    } else {
        Write-Host "[OK] Virtual environment already exists at .venv" -ForegroundColor Green
    }

    if (Test-Path -LiteralPath $RequirementsPath) {
        if ($null -ne $UvCmd) {
            Write-Host "Installing backend dependencies using uv pip..." -ForegroundColor Yellow
            & $UvCmd.Source pip install --python $VenvPython -r $RequirementsPath
        } else {
            Write-Host "Installing backend dependencies using pip..." -ForegroundColor Yellow
            & $VenvPython -m pip install --upgrade pip
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "pip upgrade returned exit code $LASTEXITCODE; continuing with existing pip."
            }
            & $VenvPython -m pip install -r $RequirementsPath
        }
        if ($LASTEXITCODE -ne 0) {
            throw "Dependency installation failed (exit code $LASTEXITCODE)."
        }
        Write-Host "[OK] Backend dependencies installed" -ForegroundColor Green
    } else {
        Write-Warning "backend/requirements.txt not found; skipping dependency installation."
    }
} else {
    Write-Host "[SKIP] Dependency installation skipped (-SkipInstall)" -ForegroundColor DarkYellow
}

# 5. Probe GPU / VRAM / RAM and print recommended profile
$Hw = Get-HardwareRecommendation
Write-Host ""
Write-Host "--- Hardware Probe ---" -ForegroundColor Cyan
Write-Host "GPU Detected : $($Hw.GpuName)"
Write-Host "VRAM         : $($Hw.VramMb) MB"
Write-Host "System RAM   : $($Hw.RamMb) MB"
Write-Host "Backend Type : $($Hw.BackendType)"
Write-Host "Recommended  : $($Hw.Profile) ($($Hw.Engine), safe VRAM cap $($Hw.MaxDim)px opt-in)" -ForegroundColor Green
Write-Host "Resolution   : Mask-driven 4-tier up to Model 2K Max (2048-2752px)" -ForegroundColor Cyan

# 6. Generate untracked cep-extension/cep-config.json with resolved paths
$CepDir = Join-Path $ProjectRoot "cep-extension"
$CepConfigPath = Join-Path $CepDir "cep-config.json"
if (-not (Test-Path -LiteralPath $CepDir)) {
    New-Item -ItemType Directory -Path $CepDir -Force | Out-Null
}

$ResolvedPython = "python"
if (Test-Path -LiteralPath $VenvPython) {
    $ResolvedPython = ConvertTo-SlashPath -Value $VenvPython
}

if ((-not (Test-Path -LiteralPath $CepConfigPath)) -or $ForceConfig) {
    $CepConfig = [ordered]@{
        backendHost      = $BackendHost
        backendPort      = $BackendPort
        ipcDir           = ConvertTo-SlashPath -Value $IpcDir
        projectRoot      = ConvertTo-SlashPath -Value $ProjectRoot
        pythonExecutable = $ResolvedPython
        autoLaunch       = $AutoLaunch
    }
    $JsonContent = $CepConfig | ConvertTo-Json -Depth 4
    $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($CepConfigPath, $JsonContent + [Environment]::NewLine, $Utf8NoBom)
    Write-Host "[OK] Generated untracked cep-extension/cep-config.json" -ForegroundColor Green
} else {
    Write-Host "[OK] Existing cep-extension/cep-config.json preserved (use -ForceConfig to regenerate)" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Setup Complete ===" -ForegroundColor Cyan
Write-Host "Next steps:"
Write-Host "  1. Place or download models & stable-diffusion.cpp binaries (optional helper):"
Write-Host "     .venv\Scripts\python.exe scripts\download_assets.py --dry-run --component all --backend $($Hw.BackendType)"
Write-Host "  2. Sideload the offline CEP panel into Photoshop (Windows):"
Write-Host "     powershell -ExecutionPolicy Bypass -File scripts\install_cep_windows.ps1"
Write-Host "  3. Start Photoshop (auto-launches backend), or launch manually for debugging:"
Write-Host "     scripts\start_backend.bat"
