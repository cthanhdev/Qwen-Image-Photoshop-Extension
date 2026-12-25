# Project Overview

> Concise baseline memory loaded automatically at session start.
> Keep under ~100 lines. Store only verified, machine-agnostic facts.

## Identity

- **Project Name**: `Qwen-Image-Photoshop-Extension`
- **Status**: End-to-end implementation merged and verified; ready for asset download and live Photoshop inference testing

## Goal

- Build a 100% local, offline Adobe Photoshop extension replicating and extending Photoshop Generative AI workflows using `leejet/stable-diffusion.cpp` and `unsloth/Qwen-Image-2.1-Turbo-GGUF` (plus extensible GGUF presets).
- Support broad legacy-to-modern Photoshop versions on Windows (CC 2015–2025+) via sideloaded CEP with zero Adobe Marketplace review and resilience against firewall-blocked Photoshop installations.
- Extract full model performance across hardware tiers starting from a 4 GB VRAM / 16 GB RAM minimum baseline up to 24 GB+ VRAM workstations.

## Planned Architecture & Tech Stack

- **Photoshop Frontend (`cep-extension/`)**: Thin ES5-compatible CEP Panel (CSXS 6+ for CC 2015–2025+) + ExtendScript (`.jsx`) host for selection extraction, non-destructive Layer Group + Layer Mask output, and Variation switching.
- **Local Backend (`backend/`)**: Python (FastAPI + Pillow/OpenCV/NumPy) managing hardware auto-detection (engine & memory/offload flags), mask-driven 4-tier dynamic resolution planning (`0.5K` / `1K` / `1.5K` / `2K Max` up to `2048x2048` / `2752x1536`, multiples of 32, Lanczos downscale fit for intermediate masks, opt-in VRAM Safety Cap + warning), built-in `stable-diffusion.cpp` alpha-safe tiled ESRGAN upscaling when masks exceed model 2K ceiling, Dual-View context conditioning (Full-Canvas Overview + Local Masked Crop), 5-layer zero-bleed compositing (integer anchoring, inward feathering, Delta-LAB exterior-ring color calibration, optional grain match), end-to-end 32-bit RGBA transparency preservation (leveraging Qwen-Image-2.1 native RGBA), model presets, and `stable-diffusion.cpp` execution (`sd-cli` Low-VRAM On-Demand vs. `sd-server` High-VRAM Warm mode).
- **2-Stage Generation Workflow**: Fast Draft Preview generates 3 low-cost candidates in the panel with saved seeds; user selects the best candidate, and the backend re-renders that locked seed at full model quality (+ automatic tiled AI upscale if mask > cap) before inserting into Photoshop.
- **IPC Bridge**: Localhost HTTP primary transport with automatic File-Queue IPC fallback if local firewall rules block Photoshop loopback networking.
- **Packaging & Runtime**: Self-contained Native Windows Portable setup (local portable Python/`uv` + prebuilt `stable-diffusion.cpp` binaries, auto-launched by the CEP Panel with zero WSL2 RAM tax), plus optional `docker/` (`Dockerfile` + `docker-compose.yml`) for 32 GB+ RAM hosts or dedicated LAN GPU servers.
- **AI Modes (5 unified modes)**: Generative Fill, Generative Expand (Outpainting), Global Image Edit, Multi-Reference Editing, and Text-to-Image + Variations.

## Repository Structure

- `AGENTS.md` — Universal project-wide agent rules (portability, memory protocol, workflow guardrails).
- `.agents/rules/` — Directory reserved for stack/domain rules.
- `.agents/memory/` — Shared Git-tracked project memory (`project-overview.md`, `decisions.md`, `progress.md`).
- `.gitignore` — Universal baseline ignore rules protecting secrets, local configs, and OS/IDE artifacts.

## Configuration & Portability Notes

- Strict zero-hardcode policy: no absolute paths, no hardcoded hosts/ports/URLs, no hardcoded machine specs, no secrets.
- All runtime settings (model paths, `stable-diffusion.cpp` binary path, backend host/port, IPC temp directory, hardware profile) must be externalized via `.env` (documented in `.env.example`) and preset config files.
