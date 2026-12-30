# Qwen-Image-Photoshop-Extension

A 100% local, offline AI studio for **Adobe Photoshop CC 2015–2025+ (Windows)**, powered by [`leejet/stable-diffusion.cpp`](https://github.com/leejet/stable-diffusion.cpp) and [`unsloth/Qwen-Image-2.1-Turbo-GGUF`](https://huggingface.co/unsloth/Qwen-Image-2.1-Turbo-GGUF). Zero cloud uploads, zero subscriptions, zero Adobe Marketplace review — built to run from **4 GB VRAM / 16 GB RAM** laptops up to **24 GB+ VRAM** workstations.

---

## What Makes It Special

- **Universal Offline Photoshop Panel (CC 2015–2025+)**: Sideloaded per-user CEP panel (no admin required) that works even when Photoshop is blocked by a firewall thanks to an automatic **File-Queue IPC** fallback.
- **Runs From 4 GB VRAM Laptops to 24 GB+ Workstations**: Adaptive hardware profiles (`ultra_low`, `mid`, `high`) stream weights directly from disk on low-VRAM GPUs, keep models warm on high-VRAM GPUs, and auto-recover from VRAM OOM by stepping down one tier (`2K → 1.5K → 1K → 0.5K`).
- **2-Stage Draft → Final HQ + Fullscreen Preview Window**: Generates **3 fast draft candidates** without touching your document. Inspect them seamlessly blended onto your real photo in a resizable/fullscreen **Preview Window** (hold `Space` for Before/After), then re-render your favorite seed at full quality into a non-destructive Layer Group + editable Layer Mask.
- **True 1:1 Native Quality up to 2K + Smart `> 2K` Scaling**: Sub-2K masks render at native 1:1 sharpness (`0.5K` / `1K` / `1.5K` / `2K Max` up to `2048×2048` or `2752×1536`) with zero double resampling. Masks larger than 2K automatically split disjoint islands at 1:1 or upscale cleanly via **4x RealPLKSR ONNX** (`4x-UltraSharpV2_Lite`, default) or 4x RRDBNet (`4xLSDIRplus` / `4xNomos8kSC`) paired with Frequency Separation micro-detail restore and 2-band texture matching.
- **Zero-Bleed Seamless Blending**: Leaves untouched pixels 100% intact while automatically matching surrounding lighting, color tone, and real camera grain — with ICC color profile preservation, high-DPI exact alignment, and a `Smooth Edge` ON/OFF toggle.
- **Native 32-bit RGBA Transparency (`Create Asset` Tab)**: Dedicated mask-free tab generates icons, stickers, props, VFX overlays, or subject cutouts with genuine **32-bit RGBA** transparency (hair, glass, glow) from text or 1–10 images — no separate background remover needed.
- **One-Click Retouching & Pro Control**: Auto-captures active Selections or Layer Masks, empty-prompt **Auto-Remove**, **8 Quick Prompts** (`Clean BG`, `Remove Object`, `Expand Image`, `Flyaway Hair`, `Smooth Clothes`, `Hair Along Lines`, `Hair Highlight`, `Hair Ribbons`), up to 10 **Multi-Reference** images, and optional locked-default **Model & Adherence** tuning.
- **Bundled Prompt Guide**: Standalone `Qwen-Image-2.1-Turbo` prompt guide and templates live under [`prompts/qwen-image-prompt-engineer/SKILL.md`](prompts/qwen-image-prompt-engineer/SKILL.md) and [`templates-and-examples.md`](prompts/qwen-image-prompt-engineer/references/templates-and-examples.md) — ready to reference directly or paste into any AI assistant (Gemini, ChatGPT, Claude, etc.).

---

## 6 AI Modes

| Mode | Tab | What It Does |
| :--- | :--- | :--- |
| **Generative Fill** | Edit / Fill | Fills selections or Layer Masks using surrounding canvas context. Leave the prompt empty to **Auto-Remove**. |
| **Generative Expand** | Edit / Fill | Seamlessly outpaints beyond image borders into empty canvas space. |
| **Global Image Edit** | Edit / Fill | Full-image instruction editing with aspect-preserving framing and adjustable edit strength. |
| **Multi-Reference** | Edit / Fill | Combines your canvas/selection with up to **10 extra reference images** (layers or files). |
| **Text-to-Image** | Edit / Fill | Generates new artwork directly into a switchable Photoshop variation Layer Group. |
| **Create Asset** | Create Asset | Mask-free Text or Text+Image generation outputting centered **32-bit RGBA** transparent PNGs. |

---

## How It Works

```mermaid
flowchart TB
    subgraph PS_LAYER["1. Adobe Photoshop (CC 2015-2025+)"]
        DOC["Active Document (Selection / Layer Mask / ICC Profile)"]
        JSX["ExtendScript Host (Export Local Crop, Mask, Overview & Wide Context as 32-bit RGBA)"]
        CEP["ES5 CEP Panel (Edit / Fill & Create Asset)"]
        DOC --> JSX --> CEP
    end

    subgraph IPC_LAYER["2. Resilient Transport"]
        HTTP["Localhost HTTP (Primary)"]
        FIPC["Atomic File-Queue IPC (Firewall Fallback)"]
    end

    CEP --> HTTP
    CEP -. "If blocked" .-> FIPC

    subgraph BACKEND_LAYER["3. Local FastAPI Backend & Inference Engine"]
        PLAN["4-Tier Resolution Planner (0.5K-2K, 1:1 Canvas-Snap, Multi-Island Split)"]
        COND["Dual-View Conditioning (Preserve Scene / Gray Hole, Zipper-Guard, Prompt Boost)"]
        SD["stable-diffusion.cpp + Qwen-Image-2.1-Turbo (Single-GPU Lock, Disk Stream / Warm VRAM, Auto OOM Step-Down)"]
        PLAN --> COND --> SD
    end

    HTTP --> PLAN
    FIPC --> PLAN

    subgraph STAGE1["4. Stage 1: Draft & Fullscreen Review (Zero Canvas Edits)"]
        DRAFTS["3 Fast Drafts (Saved Seeds, Blended onto Wide Context)"]
        PRV["Standalone Preview Window (Hold Space Before/After, Zoom/Pan)"]
        DRAFTS --> PRV
    end

    SD --> DRAFTS

    subgraph STAGE2["5. Stage 2: Seed-Locked Final HQ & Non-Destructive Import"]
        FINAL["Re-render Winning Seed at Full Target Tier"]
        UPSCALE["If >2K: Alpha-Safe 4x RRDBNet Upscale + Seamless Tiled Refine"]
        COMP["Zero-Bleed Compositor (Color & Grain Match, Smooth/Crisp Edge, 32-bit RGBA)"]
        IMPORT["Photoshop Session Layer Group + Editable Layer Mask + Variation Switcher (Exact DPI Anchor)"]
        FINAL --> UPSCALE --> COMP --> IMPORT
    end

    PRV -- "Apply Final HQ (Locked Seed)" --> FINAL
```

1. **Smart Capture inside Photoshop**: When you run an action, the ExtendScript host automatically captures your active **Selection** or **Layer Mask**, a clean **Full-Canvas Overview**, and a **Wide-Context** slice in **32-bit RGBA** (preserving your document's ICC color profile and DPI).
2. **Firewall-Proof Local Transport**: Requests go over localhost HTTP by default (launched on demand by the panel). If local firewall rules block Photoshop loopback networking, it seamlessly falls back to an atomic **File-Queue IPC** folder.
3. **Adaptive Planning & Safe GPU Inference**: The backend picks the optimal native tier (`0.5K`–`2K`) using 1:1 canvas snapping (or splits disjoint `> 2K` mask islands), builds **Preserve Scene** or **Gray Hole** conditioning with optional **Native Prompt Boost**, and runs `stable-diffusion.cpp` under a single-GPU lock with disk streaming on low-VRAM GPUs, warm VRAM on high-VRAM GPUs, and automatic OOM tier step-down.
4. **Stage 1 — Risk-Free Draft Review**: Generates **3 fast candidates** with saved seeds and blends them onto your wide surrounding context so you can compare them in the standalone **Preview Window** (hold `Space` for Before/After, zoom/pan, or go fullscreen) without touching a single Photoshop layer.
5. **Stage 2 — Final HQ & Non-Destructive Import**: Re-renders your chosen seed from scratch at full target quality (running alpha-safe 4x RRDBNet upscaling and seamless tiled refinement only when a contiguous mask exceeds 2K), matches surrounding color tone and camera grain with zero bleed outside your mask, and inserts the result at exact pixel alignment into a per-session Layer Group with an editable Layer Mask and Variation switcher.

---

## Quick Start (Windows Portable)

**Requirements**: Windows 10/11 (64-bit), Photoshop CC 2015–2025+, Git, Python 3.10+ (or [`uv`](https://docs.astral.sh/uv/)), 4 GB+ VRAM / 16 GB+ RAM, ~25–30 GB free SSD space. No CUDA Toolkit or Docker needed.

### 1. Clone & Set Up Runtime

```powershell
git clone https://github.com/phicongtai/Qwen-Image-Photoshop-Extension.git
cd Qwen-Image-Photoshop-Extension
powershell -ExecutionPolicy Bypass -File scripts\setup_portable.ps1
```

Creates `.env` (from [`.env.example`](.env.example)), runtime folders, `.venv`, probes your GPU/VRAM, and generates `cep-extension/cep-config.json`.

### 2. Download Models & Binaries

```powershell
# Preview asset URLs and destinations first (optional)
.venv\Scripts\python.exe scripts\download_assets.py --dry-run --component all --backend cuda

# Download starter bundle (swap cuda for vulkan or cpu if needed)
.venv\Scripts\python.exe scripts\download_assets.py --component sd-cpp,model-q6k,llm,mmproj,vae,upscalers --backend cuda
```

<details>
<summary><strong>Manual / Offline Asset Placement</strong></summary>

Override any URL with `--url-override KEY=URL` or `ASSET_URL_<KEY_UPPER>` in `.env`. Run `python scripts\download_assets.py --list` to view all keys offline.

| Component | Target Folder | Exact Filename | Source |
| :--- | :--- | :--- | :--- |
| `model-q6k` | `models/` | `qwen-image-2.1-turbo-Q6_K.gguf` | [`unsloth/Qwen-Image-2.1-Turbo-GGUF`](https://huggingface.co/unsloth/Qwen-Image-2.1-Turbo-GGUF) |
| `llm` | `models/` | `Qwen3-VL-8B-Instruct-Q4_K_M.gguf` | [`unsloth/Qwen3-VL-8B-Instruct-GGUF`](https://huggingface.co/unsloth/Qwen3-VL-8B-Instruct-GGUF) |
| `mmproj` | `models/` | `mmproj-Qwen3-VL-8B-Instruct-F16.gguf` | [`unsloth/Qwen3-VL-8B-Instruct-GGUF`](https://huggingface.co/unsloth/Qwen3-VL-8B-Instruct-GGUF) (rename `mmproj-F16.gguf`) |
| `vae` | `models/` | `qwen_image_2.1_vae_bf16.safetensors` | [`Comfy-Org/Qwen-Image-2.1`](https://huggingface.co/Comfy-Org/Qwen-Image-2.1) |
| `upscalers` | `models/upscalers/` | `4x-UltraSharpV2_Lite_fp16_op17.onnx` | [`Kim2091/UltraSharpV2`](https://huggingface.co/Kim2091/UltraSharpV2) |
| `upscalers` | `models/upscalers/` | `4xLSDIRplus.safetensors` | [`easygoing0114/AI_upscalers`](https://huggingface.co/easygoing0114/AI_upscalers) |
| `upscalers` | `models/upscalers/` | `4xNomos8kSC.safetensors` | [`Phips/4xNomos8kSC`](https://huggingface.co/Phips/4xNomos8kSC) |
| `sd-cpp` | `bin/stable-diffusion.cpp/` | `sd-cli.exe`, `sd-server.exe` (+ DLLs) | [`leejet/stable-diffusion.cpp` Releases](https://github.com/leejet/stable-diffusion.cpp/releases/latest) |

> For CUDA 12 manual installs, extract both `bin-win-cuda12-x64.zip` and `cudart-sd-bin-win-cu12-x64.zip` into `bin/stable-diffusion.cpp/`.

</details>

### 3. Install Panel into Photoshop

```powershell
# Default: Junction mode (updates apply immediately after git pull)
powershell -ExecutionPolicy Bypass -File scripts\install_cep_windows.ps1
```

Use `-Mode Copy -Force` for a standalone copy, or `-Uninstall` to remove it.

### 4. Open & Run in Photoshop

Restart Photoshop and open **Window → Extensions → Qwen Image AI**. The panel stays **Offline** until you click **Connect** or run an action — then launches the local backend automatically with a live Python console (or run `scripts\start_backend.bat` manually for debugging).

---

## Hardware Tiers & Configuration

| Profile | VRAM Tier | Engine | Behavior |
| :--- | :--- | :--- | :--- |
| `ultra_low` | `<= 6 GB` / CPU | `sd-cli` (on-demand) | Disk streaming + CPU offload + Flash Attention; auto-frees VRAM after each run |
| `mid` | `> 6 GB` to `14 GB` | `sd-cli` (on-demand) | CPU offload + `mmap` + Flash Attention |
| `high` | `> 14 GB` | `sd-server` (warm) | Keeps model warm in VRAM for near-instant iterations |

All paths, ports, and defaults live in `.env` (template: [`.env.example`](.env.example)). You can override **Render Quality** (`Auto`, `2K`, `1.5K`, `1K`, `0.5K`) anytime inside *Mask & Quality*.

**Optional Docker Backend** *(only for 32 GB+ RAM workstations, Linux hosts, or LAN GPU servers — always prefer Windows Portable on 16 GB RAM laptops)*:

```bash
cp .env.example .env
docker compose --env-file .env -f docker/docker-compose.yml up --build
```

> **Clean Repository Scope**: This repository ships only runnable user-facing project files. Personal AI agent and local tooling files (`.agents/`, `AGENTS.md`, `.cursor/`, `.claude/`, `.gemini/`, etc.) are intentionally excluded via `.gitignore`.

---

<details>
<summary><strong>Troubleshooting & Verification Tests</strong></summary>

### Quick Troubleshooting
- **Panel not visible**: Re-run `scripts\install_cep_windows.ps1 -Force` and restart Photoshop completely.
- **Backend stays Offline / firewall blocked**: Check the Python console or run `scripts\start_backend.bat`. After moving the folder or editing `.env`, regenerate config with `scripts\setup_portable.ps1 -SkipInstall -ForceConfig`. If loopback HTTP is blocked, File-Queue IPC (`runtime/ipc/`) takes over automatically.
- **Missing model or `sd-cli`**: Double-check exact filenames in `models/`, `models/upscalers/`, and `bin/stable-diffusion.cpp/`.
- **Low-VRAM speed**: Store models on an NVMe SSD and pick `1K Standard (1024px)` in *Render Quality* when you want faster turnaround on large masks.

### Verification Tests

```powershell
.venv\Scripts\pytest -v backend/tests/
python cep-extension\tests\validate_cep.py
python scripts\tests\validate_packaging.py
```

</details>
