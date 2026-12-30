# Qwen-Image-Photoshop-Extension

Local, 100% offline AI panel for **Adobe Photoshop CC 2015–2025+ (Windows)**, powered by [`leejet/stable-diffusion.cpp`](https://github.com/leejet/stable-diffusion.cpp) and [`unsloth/Qwen-Image-2.1-Turbo-GGUF`](https://huggingface.co/unsloth/Qwen-Image-2.1-Turbo-GGUF) — runs from **4 GB VRAM** laptops to **24 GB+** GPUs.

## Features

- **6 AI Modes**: **Generative Fill** (empty prompt = Auto-Remove), **Generative Expand**, **Global Image Edit**, **Multi-Reference** (up to 10 images), **Text-to-Image**, and mask-free **32-bit RGBA** transparent assets (`Create Asset`).
- **2-Stage Draft → Final HQ**: Preview 3 fast drafts in a fullscreen Before/After window without touching Photoshop layers, then re-render your chosen seed into a non-destructive Layer Group + editable Mask.
- **1:1 Quality up to 2K + Smart `> 2K` Scaling**: Zero-resample 1:1 canvas-snap up to `2048×2048` (`2752×1536`), with 4x ONNX (`4x-UltraSharpV2_Lite`) / RRDBNet upscaling and zero-bleed color/grain blending.
- **Adaptive VRAM Profiles**: `ultra_low` (`<= 6 GB` disk streaming), `mid` (`8–12 GB`), `high` (`16 GB+` warm server), with automatic OOM step-down.
- **Offline & Firewall-Safe**: Per-user CEP sideload (no admin/Marketplace), HTTP + automatic File-Queue IPC fallback, and bundled prompt guide at [`prompts/qwen-image-prompt-engineer/SKILL.md`](prompts/qwen-image-prompt-engineer/SKILL.md).

## Architecture

```mermaid
flowchart LR
    PS["Photoshop (ExtendScript)"] <--> CEP["CEP Panel & Preview"]
    CEP -- "HTTP / File-Queue IPC" --> API["FastAPI Backend"]
    API --> SD["stable-diffusion.cpp (Qwen-Image-2.1-Turbo + 4x Upscalers)"]
```

## Quick Start (Windows)

**Requirements**: Windows 10/11, Photoshop CC 2015–2025+, Git, Python 3.10+ (or `uv`), 4 GB+ VRAM / 16 GB+ RAM, ~25–30 GB SSD.

```powershell
# 1. Clone & set up portable runtime (.venv, .env, cep-config.json)
git clone https://github.com/phicongtai/Qwen-Image-Photoshop-Extension.git
cd Qwen-Image-Photoshop-Extension
powershell -ExecutionPolicy Bypass -File scripts\setup_portable.ps1

# 2. Download binaries, models & upscalers (swap cuda for vulkan/cpu; use --list or --dry-run to inspect)
.venv\Scripts\python.exe scripts\download_assets.py --component sd-cpp,model-q6k,llm,mmproj,vae,upscalers --backend cuda

# 3. Sideload panel into Photoshop (use -Uninstall to remove)
powershell -ExecutionPolicy Bypass -File scripts\install_cep_windows.ps1
```

Restart Photoshop, open **Window → Extensions → Qwen Image AI**, and click **Connect** (or run `scripts\start_backend.bat` manually).

## Config & Docker

- **Config**: Edit `.env` (template: [`.env.example`](.env.example)) for custom paths, ports, or hardware profile.
- **Optional Docker Backend** *(32 GB+ RAM / Linux / LAN GPU servers)*:
  ```bash
  cp .env.example .env
  docker compose --env-file .env -f docker/docker-compose.yml up --build
  ```
