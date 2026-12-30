"""Open JSON registry for diffusion model and ESRGAN upscaler presets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class ModelPreset(BaseModel):
    """Configuration for a diffusion model bundle compatible with stable-diffusion.cpp."""

    id: str
    name: str
    diffusion_model: str
    llm: str
    llm_vision: str
    vae: str
    steps: int
    draft_steps: int
    cfg_scale: float
    sampler: str
    sigmas: str
    draft_sigmas: str
    supports_rgba: bool = False
    rgba_prefix: str = ""
    rgba_suffix: str = ""
    extra_args: list[str] = Field(default_factory=list)


class UpscalerPreset(BaseModel):
    """Configuration for a tiled super-resolution upscaler model."""

    id: str
    name: str
    filename: str
    scale: int
    tile_size: int = 128
    overlap: int = 16
    backend: Literal["sd_cli", "onnx"] = "sd_cli"
    recommended_for: str = ""


class PresetRegistry:
    """Loads model and upscaler presets from JSON files under a directory."""

    def __init__(self, presets_dir: Path) -> None:
        self.presets_dir = Path(presets_dir)
        self._models: dict[str, ModelPreset] = {}
        self._upscalers: dict[str, UpscalerPreset] = {}
        self.reload()

    def reload(self) -> None:
        """Scan `presets_dir` and reload all model and upscaler preset JSON files."""
        self._models.clear()
        self._upscalers.clear()

        if not self.presets_dir.is_dir():
            return

        for json_file in sorted(self.presets_dir.glob("*.json")):
            data = json.loads(json_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if "models" in data and isinstance(data["models"], list):
                    for item in data["models"]:
                        preset = ModelPreset.model_validate(item)
                        self._models[preset.id] = preset
                if "upscalers" in data and isinstance(data["upscalers"], list):
                    for item in data["upscalers"]:
                        preset = UpscalerPreset.model_validate(item)
                        self._upscalers[preset.id] = preset
                if "models" not in data and "upscalers" not in data:
                    self._register_single(data)
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        self._register_single(item)

    def _register_single(self, item: dict[str, object]) -> None:
        if "diffusion_model" in item:
            preset = ModelPreset.model_validate(item)
            self._models[preset.id] = preset
        elif "filename" in item:
            preset = UpscalerPreset.model_validate(item)
            self._upscalers[preset.id] = preset

    def list_models(self) -> list[ModelPreset]:
        """Return all registered diffusion model presets."""
        return list(self._models.values())

    def get_model(self, preset_id: str) -> ModelPreset:
        """Return a model preset by ID or raise KeyError."""
        if preset_id not in self._models:
            available = ", ".join(sorted(self._models)) or "<none>"
            raise KeyError(f"Unknown model preset {preset_id!r}. Available: {available}")
        return self._models[preset_id]

    def list_upscalers(self) -> list[UpscalerPreset]:
        """Return all registered upscaler presets."""
        return list(self._upscalers.values())

    def get_upscaler(self, preset_id: str) -> UpscalerPreset:
        """Return an upscaler preset by ID or raise KeyError."""
        if preset_id not in self._upscalers:
            available = ", ".join(sorted(self._upscalers)) or "<none>"
            raise KeyError(f"Unknown upscaler preset {preset_id!r}. Available: {available}")
        return self._upscalers[preset_id]
