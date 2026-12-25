# Project Progress

> Tracks current project state, recent milestones, and immediate next steps.
> Read on demand. Keep entries brief and prune obsolete items.

## Current State

- Architecture, technical constraints, 3-zone adaptive resolution/upscaling, 2-stage Draft→Seed-Locked Final HQ workflow, Dual-View Context + 5-Layer Zero-Bleed Compositing, End-to-End 32-bit RGBA Transparency Preservation, and Native Portable + Optional Docker packaging fully defined (`DEC-004` through `DEC-013`).
- Ready to begin Phase 1 implementation (Backend core + `stable-diffusion.cpp` integration + `.env.example`).

## Completed Milestones

- [x] Established universal `AGENTS.md` with strict zero-hardcode/portability rules and workflow guardrails.
- [x] Initialized `.agents/memory/` (`project-overview.md`, `decisions.md`, `progress.md`) and baseline `.gitignore`.
- [x] Completed full architectural discovery & design interview covering CEP compatibility (CC 2015–2025+), offline/firewall resilience, 4 GB–24 GB+ VRAM hardware profiles, 5 unified AI modes, Python Local Backend, and open Model Preset architecture.
- [x] Researched Qwen-Image-2.1-Turbo native resolution constraints (multiple of 32, 512px floor, 2048px/2752px max) and `stable-diffusion.cpp` native tiled ESRGAN upscaling; finalized 3-zone Hardware-Aware resizing + 2-stage 3-Draft Preview → Seed-Locked Final HQ Re-render workflow.
- [x] Designed Dual-View Context pipeline (Full-Canvas Overview + Local Masked Crop via `stable-diffusion.cpp` multi-reference `-r` + `f16` prefix cache), 5-Layer Zero-Bleed compositing (integer coordinates, strict inward feather, Delta-LAB exterior-ring color calibration, grain match), and End-to-End 32-bit RGBA transparency preservation (native Qwen-Image-2.1 RGBA + alpha-safe ESRGAN upscaling).
- [x] Evaluated Docker vs. Native Windows packaging; finalized Native Windows Portable (auto-launched by CEP Panel) as primary runtime plus optional `docker/` support for high-RAM/LAN GPU servers.

## Next Steps

- [ ] Phase 1: Scaffold `backend/`, `.env.example`, portable setup script, Qwen-Image-2.1-Turbo & ESRGAN upscaler presets, hardware profiler, 3-zone resolution planner, and `stable-diffusion.cpp` runner; validate end-to-end performance on Low-VRAM profile.
- [ ] Phase 2: Implement Dual-View crop + 5-layer zero-bleed compositing pipeline and ES5 CEP Extension (`cep-extension/`) with backend auto-launch, 3-Draft preview cards, Seed-Locked Final HQ trigger, HTTP + File-IPC fallback, and 1-click Windows sideload installer.
- [ ] Phase 3: Complete all 5 AI modes (including Generative Expand, Global Edit, Multi-Reference, Text-to-Image), Advanced Drawer controls, optional `docker/` files, and documentation.
