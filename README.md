# Qwen-Image-Photoshop-Extension

A 100% local, offline Adobe Photoshop extension bringing Generative Fill, Generative Expand, Global Image Edit, Multi-Reference Editing, and Text-to-Image workflows powered by [`leejet/stable-diffusion.cpp`](https://github.com/leejet/stable-diffusion.cpp) and [`unsloth/Qwen-Image-2.1-Turbo-GGUF`](https://huggingface.co/unsloth/Qwen-Image-2.1-Turbo-GGUF).

Designed to run cleanly on **Adobe Photoshop CC 2015 through 2025+ (Windows)** via a sideloaded ES5 CEP panel with zero Adobe Marketplace review, zero cloud dependency, and resilient fallback for firewall-restricted installations.

---

## Key Features

- **Offline CEP Panel (CC 2015–2025+)**: Strict ES5 JavaScript + ExtendScript (`.jsx`) targeting CSXS 6.0+. Installs per-user via `PlayerDebugMode=1` with no Creative Cloud or Marketplace dependency.
- **Dual IPC Transport**: Primary localhost HTTP (`XMLHttpRequest`) with automatic atomic File-Queue IPC fallback when firewall rules block Photoshop loopback networking.
- **Hardware-Aware 3-Zone Adaptive Resolution**: Enforces multiple-of-32 dimensions with a `512px` floor and VRAM-tiered max cap (`ultra_low`, `mid`, `high`).
- **Built-in Alpha-Safe Tiled ESRGAN Upscaling**: Automatically invokes `stable-diffusion.cpp` tiled ESRGAN (`--upscale-model`, `--upscale-tile-size 128`) whenever a masked crop exceeds the hardware cap, dilating RGB into transparent edges and upscaling alpha separately to prevent halos.
- **2-Stage Generation Workflow**: Generates **3 fast Draft Previews** with saved seeds without modifying the Photoshop document; selecting a winner triggers a **seed-locked Final HQ re-render** at full target resolution and 8 Turbo steps before non-destructive insertion.
- **Dual-View Context & 5-Layer Zero-Bleed Compositing**: Sends both a clean full-canvas overview and the local padded crop with spatial hints, then aligns output using integer coordinates, strict inward-only feathering, exterior-ring Delta-LAB color calibration, optional luminance grain matching, and editable Photoshop Layer Masks.
- **End-to-End 32-bit RGBA Transparency**: Preserves native alpha channels across export, inference (using Qwen-Image-2.1 native RGBA directives), upscaling, color calibration, compositing, and re-import.
- **Native Portable Runtime + Optional Docker**: Self-contained Windows portable Python/`uv` setup auto-launched by the panel with zero WSL2 RAM tax, plus optional `docker/` files for 32 GB+ RAM hosts, Linux workstations, or LAN GPU servers.

---

## Architecture Overview

```mermaid
flowchart LR
    PS["Adobe Photoshop (CC 2015-2025+)"] --> JSX["ExtendScript Host (host/main.jsx)"]
    JSX --> CEP["ES5 CEP Panel (cep-extension/client)"]
    CEP -- "Primary: HTTP (BACKEND_HOST:BACKEND_PORT)" --> API["FastAPI Backend (backend/app/main.py)"]
    CEP -- "Fallback: Atomic File-Queue IPC" --> IPC["File-Queue IPC Watcher (IPC_DIR)"]
    IPC --> API
    API --> HW["Hardware Profiler & 3-Zone Planner"]
    API --> PIPE["Dual-View RGBA Zero-Bleed Pipeline"]
    API --> SD["SDRunner (sd-cli / sd-server)"]
    SD --> BIN["stable-diffusion.cpp + GGUF Models + ESRGAN"]
    PIPE -- "32-bit RGBA PNG + Integer BBox" --> JSX
```

---

## Quick Start (Windows Native Portable)

### 1. Clone and Run Portable Setup

No system CUDA Toolkit, Docker Desktop, or administrator privileges are required. Setup prefers `uv` if installed and falls back cleanly to `python -m venv .venv`.

```powershell
git clone https://github.com/phicongtai/Qwen-Image-Photoshop-Extension.git
cd Qwen-Image-Photoshop-Extension
powershell -ExecutionPolicy Bypass -File scripts\setup_portable.ps1
```

What `setup_portable.ps1` does:
1. Copies `.env.example` to `.env` if not already present.
2. Creates runtime directories (`models/`, `models/upscalers/`, `bin/stable-diffusion.cpp/`, `runtime/ipc/`, `runtime/jobs/`).
3. Creates `.venv` and installs `backend/requirements.txt`.
4. Probes GPU/VRAM and prints the recommended Hardware Profile (`ultra_low`, `mid`, or `high`).
5. Generates untracked `cep-extension/cep-config.json` with dynamically resolved paths and ports.

### 2. Download or Place Assets

Use the optional CLI helper (nothing downloads automatically; runtime stays 100% offline):

```powershell
# Preview planned downloads without touching the network
.venv\Scripts\python.exe scripts\download_assets.py --dry-run --component all --backend cuda

# Download recommended starter set (replace --backend with vulkan or cpu if needed)
.venv\Scripts\python.exe scripts\download_assets.py --component sd-cpp,model-q4km,llm,mmproj,vae,upscalers --backend cuda
```

See the [Asset Manifest & Manual Placement](#optional-asset-downloader--manual-placement) table below for offline placement.

### 3. Sideload the Offline CEP Panel into Photoshop

```powershell
# Default: Junction mode (recommended for easy updates)
powershell -ExecutionPolicy Bypass -File scripts\install_cep_windows.ps1

# Optional: Copy mode, force replace, or uninstall
powershell -ExecutionPolicy Bypass -File scripts\install_cep_windows.ps1 -Mode Copy -Force
powershell -ExecutionPolicy Bypass -File scripts\install_cep_windows.ps1 -Uninstall
```

Restart Adobe Photoshop and open **Window -> Extensions -> Qwen Image**. The panel automatically launches the local backend in the background when `AUTO_LAUNCH_BACKEND=true`. To run the backend manually for debugging:

```bat
scripts\start_backend.bat
```

---

## Optional Asset Downloader & Manual Placement

Override any asset URL via `ASSET_URL_<KEY_UPPER>` in `.env` or `--url-override KEY=URL`.

| Component Flag | Manifest Key | Target Directory (`.env` key) | Filename | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `model-q4km` | `model_q4km` | `models/` (`MODELS_DIR`) | `qwen-image-2.1-turbo-Q4_K_M.gguf` | Flagship DiT denoiser (balanced quality/VRAM) |
| `model-q3kxl` | `model_q3kxl` | `models/` (`MODELS_DIR`) | `qwen-image-2.1-turbo-Q3_K_XL.gguf` | Compact DiT denoiser for ultra-low VRAM |
| `llm` | `llm_q4km` | `models/` (`MODELS_DIR`) | `Qwen3-VL-8B-Instruct-Q4_K_M.gguf` | Multimodal text encoder |
| `mmproj` | `mmproj_f16` | `models/` (`MODELS_DIR`) | `mmproj-Qwen3-VL-8B-Instruct-F16.gguf` | Vision projector for editing and multi-reference |
| `vae` | `vae_bf16` | `models/` (`MODELS_DIR`) | `qwen_image_2.1_vae_bf16.safetensors` | Qwen-Image-2.1 VAE |
| `upscalers` | `upscaler_4x_nmkd_siax_200k` | `models/upscalers/` (`UPSCALERS_DIR`) | `4x_NMKD-Siax_200k.pth` | Default photo-balanced 4x ESRGAN upscaler |
| `upscalers` | `upscaler_realesrgan_x4plus` | `models/upscalers/` (`UPSCALERS_DIR`) | `RealESRGAN_x4plus.pth` | General photographic 4x ESRGAN upscaler |
| `upscalers` | `upscaler_4x_ultrasharp` | `models/upscalers/` (`UPSCALERS_DIR`) | `4x-UltraSharp.pth` | High-detail 4x ESRGAN upscaler |
| `upscalers` | `upscaler_realesrgan_x2plus` | `models/upscalers/` (`UPSCALERS_DIR`) | `RealESRGAN_x2plus.pth` | Lightweight 2x ESRGAN upscaler |
| `sd-cpp` | `sd_cpp_cuda` / `vulkan` / `cpu` | `bin/stable-diffusion.cpp/` (`SD_BIN_DIR`) | `sd-cli(.exe)`, `sd-server(.exe)` | `stable-diffusion.cpp` inference & upscale binaries |

List all manifest entries without network access:

```powershell
python scripts\download_assets.py --list
```

---

## Hardware Profile Tuning

Set `HARDWARE_PROFILE=auto` in `.env` (default) to detect GPU/VRAM automatically, or pin a specific tier. **Hardware profiles control engine mode and memory/offload flags ONLY — by default, render resolution is 100% mask-driven up to Qwen-Image 2.1's native 2K ceiling (`2048×2048` / `2752×1536`).**

| Profile | VRAM Tier | Engine Mode | Draft Tier | Recommended Safe Dim (Opt-in Cap) | Default Flags | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ultra_low` | `<= 6 GB` (or CPU fallback) | `sd-cli` (on-demand) | `0.5K` | `1024px` | `--diffusion-fa --offload-to-cpu --clip-on-cpu --vae-tiling` | Releases VRAM after each run; warns before rendering `> 1024px` |
| `mid` | `> 6 GB` to `14 GB` | `sd-cli` (on-demand) | `0.5K` | `1536px` | `--diffusion-fa --offload-to-cpu --vae-tiling` | Balanced memory flags; warns before rendering `> 1536px` |
| `high` | `> 14 GB` (16–24 GB+) | `sd-server` (warm) | `0.5K` | `2048px` | `--diffusion-fa` | Keeps model warm with configurable `SD_SERVER_IDLE_UNLOAD_SEC` |

To enforce the hardware-recommended ceiling when working on low-VRAM GPUs, toggle **VRAM Safety Cap (Opt-in)** in the panel's Advanced Drawer or set `ENABLE_VRAM_SAFETY_CAP=true` in `.env`.

### Mask-Driven 4-Tier Native Resolution Rules

All dimensions align to **multiples of 32**. When rendering, the planner selects the smallest native tier that fits the padded mask crop, then **Lanczos-downscales** back to exact mask pixels (no AI upscaling). Only crops **exceeding the model's native `2K` tier** trigger tiled ESRGAN upscaling.

| Aspect Ratio | `0.5K` (Floor / Draft) | `1K` | `1.5K` | `2K` (**Model Native Max**) |
| :--- | :---: | :---: | :---: | :---: |
| **1:1** | `512 × 512` | `1024 × 1024` | `1536 × 1536` | **`2048 × 2048`** |
| **4:3** / **3:4** | `576 × 448` / `448 × 576` | `1184 × 896` / `896 × 1184` | `1792 × 1344` / `1344 × 1792` | **`2400 × 1792`** / **`1792 × 2400`** |
| **3:2** / **2:3** | `608 × 416` / `416 × 608` | `1248 × 832` / `832 × 1248` | `1888 × 1248` / `1248 × 1888` | **`2528 × 1696`** / **`1696 × 2528`** |
| **16:9** / **9:16** | `640 × 384` / `384 × 640` | `1376 × 768` / `768 × 1376` | `2048 × 1152` / `1152 × 2048` | **`2752 × 1536`** / **`1536 × 2752`** |

1. **Below `0.5K`**: Expands context padding toward `512px` floor (bounded by document size) and renders at `0.5K` (`downscale_fit` if smaller, no upscaling).
2. **Between tiers (`0.5K` → `1K` → `1.5K` → `2K`)**: Rounds **up** to the next higher native tier and **Lanczos-downscales** cleanly to exact crop pixels (no upscaling).
3. **At `2K` Max**: Renders at `2K` native (1:1 or downscale fit, no upscaling).
4. **Above `2K` Max**: Renders at `2K` native, then runs built-in alpha-safe tiled ESRGAN upscaling + Lanczos fit back to exact Photoshop mask pixels.

---

## AI Modes & 2-Stage Workflow

All 5 modes run on one unified backend pipeline:

| Mode | Trigger / Input | Behavior |
| :--- | :--- | :--- |
| **Generative Fill** | Active selection + prompt | Dual-View Context (local crop + clean overview unless mask >= 70% of canvas) with 5-layer zero-bleed compositing |
| **Generative Expand** | Selection extending onto empty canvas / outpaint | Extends canvas content outward while automatically disabling transparent-background mode |
| **Global Image Edit** | No selection + existing layer + prompt | Full-image instruction editing with optional RGBA preservation |
| **Multi-Reference Editing** | Prompt + reference layers/files tray | Combines up to multiple reference images via Qwen-Image-2.1 multi-reference conditioning |
| **Text-to-Image + Variations** | Empty canvas or explicit mode + prompt | Synthesizes new compositions and manages multiple variations inside a single Layer Group |

### 2-Stage Generation Flow

1. **Stage 1 — Generate 3 Drafts**: Renders 3 fast draft previews (`512px` class, reduced steps) with distinct saved seeds in the panel without touching your Photoshop layer stack.
2. **Stage 2 — Render Final HQ**: Click the best draft candidate and press **Render Final HQ**. The backend re-renders from scratch using that locked seed at full target resolution and full 8 Turbo steps (`cfg=1.0`, `euler`), runs automatic tiled ESRGAN upscaling if Zone 3, applies zero-bleed compositing, and inserts the result into `[Qwen AI] <prompt>` Layer Group with an editable Layer Mask and Variation switcher.

*(Advanced Drawer optionally exposes `Strict Layout Lock`, model/upscaler presets, hardware profile override, padding %, feather px, Delta-LAB/edge blend mode, grain match, `Lock Original Alpha`, `Free VRAM Now`, and `Stop Backend`.)*

---

## Optional Docker Deployment

> **Note on WSL2 / Docker Desktop Trade-offs**: On 16 GB RAM / 4–6 GB VRAM Windows laptops, Docker Desktop + WSL2 consumes 2–4 GB of extra RAM and significantly slows NTFS `mmap` model loading. Use the **Native Windows Portable** setup for primary laptop usage. Docker is provided strictly as an **optional** backend deployment for 32 GB+ RAM workstations, Linux hosts, or dedicated LAN GPU servers. The CEP panel always runs natively inside Photoshop and skips local auto-launch when a remote/Docker backend is reachable.

```bash
cp .env.example .env
docker compose --env-file .env -f docker/docker-compose.yml up --build
```

All paths (`MODELS_DIR`, `UPSCALERS_DIR`, `IPC_DIR`, `WORK_DIR`, `PRESETS_DIR`), bind address (`BACKEND_HOST`, `BACKEND_PORT`), and GPU tuning (`HARDWARE_PROFILE`, `NVIDIA_GPU_COUNT`) are parameterized through `.env`.

---

## Verification & Testing

```powershell
# Backend unit and integration tests (after setup_portable.ps1)
.venv\Scripts\pytest -v backend/tests/

# CEP Extension validator (strict ES5 check, XML, DOM IDs, zero-hardcode)
python cep-extension\tests\validate_cep.py

# Packaging, PowerShell AST, Dockerfile/Compose, and zero-hardcode validator
python scripts\tests\validate_packaging.py
```

---

## Configuration & Portability

- Every environment-dependent setting is externalized via `.env` (committed template: `.env.example`).
- No absolute paths, hardcoded IP addresses, machine specs, usernames, or secrets are stored in source files, scripts, or presets.
- Key environment variables: `BACKEND_HOST`, `BACKEND_PORT`, `MODELS_DIR`, `UPSCALERS_DIR`, `SD_BIN_DIR`, `SD_CLI_BIN`, `SD_SERVER_BIN`, `IPC_DIR`, `WORK_DIR`, `PRESETS_DIR`, `HARDWARE_PROFILE`, `DEFAULT_MODEL_PRESET`, `DEFAULT_UPSCALER_PRESET`, `SD_SERVER_IDLE_UNLOAD_SEC`, `AUTO_LAUNCH_BACKEND`.
- `cep-extension/cep-config.json` and `.env` are generated locally and remain untracked by Git.
