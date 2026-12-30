"""Environment-backed runtime configuration with zero hardcoded paths."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel


_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _default_cli_bin() -> str:
    return "sd-cli.exe" if os.name == "nt" else "sd-cli"


def _default_server_bin() -> str:
    return "sd-server.exe" if os.name == "nt" else "sd-server"


def _resolve_path(raw: str, base_dir: Path) -> Path:
    candidate = Path(raw).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    return (base_dir / candidate).resolve()


class AppSettings(BaseModel):
    """Runtime settings resolved from environment variables and optional .env."""

    project_root: Path
    backend_host: str = "127.0.0.1"
    backend_port: int = 8765
    models_dir: Path
    upscalers_dir: Path
    sd_bin_dir: Path
    sd_cli_bin: str
    sd_server_bin: str
    ipc_dir: Path
    work_dir: Path
    presets_dir: Path
    hardware_profile: str = "auto"
    default_model_preset: str = "qwen-image-2.1-turbo-q6k"
    default_upscaler_preset: str = "4x-ultrasharp-v2-lite"
    sd_server_idle_unload_sec: int = 60
    enable_vram_safety_cap: bool = False


def get_settings(env_file: Path | None = None) -> AppSettings:
    """Load AppSettings from process environment overridden over .env defaults."""
    project_root = _PROJECT_ROOT
    dotenv_path = env_file if env_file is not None else project_root / ".env"
    file_values: dict[str, str] = {}
    if dotenv_path.is_file():
        raw_values = dotenv_values(dotenv_path)
        file_values = {k: v for k, v in raw_values.items() if k and v is not None}

    def read_str(key: str, default: str) -> str:
        if key in os.environ:
            return os.environ[key]
        if key in file_values:
            return file_values[key]
        return default

    def read_int(key: str, default: int) -> int:
        raw = read_str(key, str(default)).strip()
        try:
            return int(raw)
        except ValueError as exc:
            raise ValueError(f"Invalid integer for environment variable {key}: {raw!r}") from exc

    def read_bool(key: str, default: bool) -> bool:
        raw = read_str(key, "true" if default else "false").strip().lower()
        return raw in ("1", "true", "yes", "on")

    return AppSettings(
        project_root=project_root,
        backend_host=read_str("BACKEND_HOST", "127.0.0.1").strip(),
        backend_port=read_int("BACKEND_PORT", 8765),
        models_dir=_resolve_path(read_str("MODELS_DIR", "models"), project_root),
        upscalers_dir=_resolve_path(read_str("UPSCALERS_DIR", "models/upscalers"), project_root),
        sd_bin_dir=_resolve_path(read_str("SD_BIN_DIR", "bin/stable-diffusion.cpp"), project_root),
        sd_cli_bin=read_str("SD_CLI_BIN", _default_cli_bin()).strip(),
        sd_server_bin=read_str("SD_SERVER_BIN", _default_server_bin()).strip(),
        ipc_dir=_resolve_path(read_str("IPC_DIR", "runtime/ipc"), project_root),
        work_dir=_resolve_path(read_str("WORK_DIR", "runtime/jobs"), project_root),
        presets_dir=_resolve_path(read_str("PRESETS_DIR", "backend/presets"), project_root),
        hardware_profile=read_str("HARDWARE_PROFILE", "auto").strip().lower(),
        default_model_preset=read_str("DEFAULT_MODEL_PRESET", "qwen-image-2.1-turbo-q6k").strip(),
        default_upscaler_preset=read_str("DEFAULT_UPSCALER_PRESET", "4x-ultrasharp-v2-lite").strip(),
        sd_server_idle_unload_sec=read_int("SD_SERVER_IDLE_UNLOAD_SEC", 60),
        enable_vram_safety_cap=read_bool("ENABLE_VRAM_SAFETY_CAP", False),
    )
