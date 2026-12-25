"""Tests for SDRunner command building, execution, progress parsing, and cancellation."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from backend.app.config import get_settings
from backend.app.hardware import resolve_profile
from backend.app.presets import PresetRegistry
from backend.app.sd_runner import GenerationRequest, SDRunner


def _make_runner(tmp_path: Path) -> tuple[SDRunner, PresetRegistry]:
    settings = get_settings()
    settings = settings.model_copy(
        update={
            "models_dir": tmp_path / "models",
            "upscalers_dir": tmp_path / "models" / "upscalers",
            "sd_bin_dir": tmp_path / "bin",
            "work_dir": tmp_path / "jobs",
        }
    )
    registry = PresetRegistry(settings.presets_dir)
    return SDRunner(settings=settings), registry


def test_build_cli_command_includes_rgba_refs_sigmas_and_profile_flags(tmp_path: Path) -> None:
    runner, registry = _make_runner(tmp_path)
    preset = registry.get_model("qwen-image-2.1-turbo-q4km")
    profile = resolve_profile("ultra_low")

    req = GenerationRequest(
        prompt="a ceramic teacup on wooden desk",
        width=768,
        height=768,
        steps=8,
        seed=42,
        ref_images=[tmp_path / "local.png", tmp_path / "overview.png"],
        output_path=tmp_path / "out.png",
        preserve_rgba=True,
        is_draft=False,
        init_image=tmp_path / "init.png",
        mask_image=tmp_path / "mask.png",
        strength=0.65,
    )

    cmd = runner.build_cli_command(req, preset, profile)

    assert "--diffusion-model" in cmd
    assert "--llm" in cmd
    assert "--llm_vision" in cmd
    assert "--vae" in cmd
    assert "--sigmas" in cmd
    assert preset.sigmas in cmd
    assert "--cfg-scale" in cmd
    assert "1.0" in cmd
    assert "--sampling-method" in cmd
    assert "euler" in cmd
    assert "-s" in cmd and "42" in cmd
    assert "-r" in cmd
    assert cmd.count("-r") == 2
    assert "-i" in cmd
    assert "--mask" in cmd
    assert "--strength" in cmd and "0.65" in cmd
    assert "--diffusion-fa" in cmd
    assert "--offload-to-cpu" in cmd
    assert "--clip-on-cpu" not in cmd
    assert "--vae-tiling" in cmd
    assert "--vae-tile-size" in cmd
    assert cmd[cmd.index("--vae-tile-size") + 1] == "512"
    assert "--mmap" in cmd
    assert "--params-backend" in cmd
    assert cmd[cmd.index("--params-backend") + 1] == "disk"
    assert "--segmented-compute" in cmd
    assert cmd[cmd.index("--segmented-compute") + 1] == "on"
    assert "--model-args" in cmd
    assert "qwen_image_2_1_prefix_cache_type=q8_0" in cmd
    assert "-o" in cmd

    prompt_idx = cmd.index("-p") + 1
    assert cmd[prompt_idx].startswith(preset.rgba_prefix)
    assert cmd[prompt_idx].endswith(preset.rgba_suffix)


def test_build_cli_command_uses_draft_sigmas_and_no_double_rgba_wrap(tmp_path: Path) -> None:
    runner, registry = _make_runner(tmp_path)
    preset = registry.get_model("qwen-image-2.1-turbo-q4km")
    profile = resolve_profile("high")

    already_wrapped = f"{preset.rgba_prefix}glass bottle{preset.rgba_suffix}"
    req = GenerationRequest(
        prompt=already_wrapped,
        width=512,
        height=512,
        steps=4,
        seed=7,
        ref_images=[],
        output_path=tmp_path / "draft.png",
        preserve_rgba=True,
        is_draft=True,
    )

    cmd = runner.build_cli_command(req, preset, profile)
    assert cmd[cmd.index("--sigmas") + 1] == preset.draft_sigmas
    prompt_text = cmd[cmd.index("-p") + 1]
    assert prompt_text.count(preset.rgba_prefix.strip()) == 1
    assert prompt_text.count(preset.rgba_suffix.strip()) == 1
    assert "--clip-on-cpu" not in cmd
    assert "--offload-to-cpu" not in cmd


def test_smart_vae_tiling_disabled_at_or_below_640(tmp_path: Path) -> None:
    runner, registry = _make_runner(tmp_path)
    preset = registry.get_model("qwen-image-2.1-turbo-q4km")
    profile = resolve_profile("ultra_low")
    req = GenerationRequest(
        prompt="studio lamp",
        width=544,
        height=480,
        steps=8,
        seed=5,
        ref_images=[],
        output_path=tmp_path / "small.png",
        is_draft=True,
    )
    cmd = runner.build_cli_command(req, preset, profile)
    assert "--vae-tiling" not in cmd
    assert "--vae-tile-size" not in cmd


def test_build_upscale_command(tmp_path: Path) -> None:
    runner, registry = _make_runner(tmp_path)
    upscaler = registry.get_upscaler("4x-nmkd-siax-200k")
    profile = resolve_profile("ultra_low")

    cmd = runner.build_upscale_command(
        tmp_path / "in.png",
        tmp_path / "up.png",
        upscaler,
        profile,
    )
    assert cmd[1:3] == ["-M", "upscale"]
    assert "--upscale-model" in cmd
    assert "--upscale-tile-size" in cmd
    assert cmd[cmd.index("--upscale-tile-size") + 1] == "128"
    assert "-i" in cmd
    assert "-o" in cmd


def test_run_generation_streams_progress_and_handles_failure(tmp_path: Path) -> None:
    runner, registry = _make_runner(tmp_path)
    preset = registry.get_model("qwen-image-2.1-turbo-q4km")
    profile = resolve_profile("ultra_low")
    req = GenerationRequest(
        prompt="studio lamp",
        width=512,
        height=512,
        steps=4,
        seed=1,
        ref_images=[],
        output_path=tmp_path / "sub" / "out.png",
    )

    fake_proc = MagicMock()
    fake_proc.stdout = iter(["loading model\n", "step 2/4\n", "step 4/4\n"])
    fake_proc.wait.return_value = 0
    fake_proc.poll.return_value = 0

    progress_events: list[tuple[int, int, str]] = []
    with patch("backend.app.sd_runner.subprocess.Popen", return_value=fake_proc):
        out = runner.run_generation(
            "job-1",
            req,
            preset,
            profile,
            on_progress=lambda cur, tot, msg: progress_events.append((cur, tot, msg)),
        )

    assert out == req.output_path
    assert req.output_path.parent.is_dir()
    assert [(e[0], e[1]) for e in progress_events] == [(2, 4), (4, 4)]

    fail_proc = MagicMock()
    fail_proc.stdout = iter(["error: out of memory\n"])
    fail_proc.wait.return_value = 1
    fail_proc.poll.return_value = 1
    with patch("backend.app.sd_runner.subprocess.Popen", return_value=fail_proc):
        with pytest.raises(RuntimeError, match="exited with code 1"):
            runner.run_generation("job-2", req, preset, profile)


def test_cancel_and_free_vram(tmp_path: Path) -> None:
    runner, _ = _make_runner(tmp_path)
    assert runner.cancel("nonexistent") is False

    live_proc = MagicMock()
    live_proc.poll.return_value = None
    live_proc.wait.return_value = -15
    runner._processes["active-job"] = live_proc

    assert runner.cancel("active-job") is True
    live_proc.terminate.assert_called_once()

    server_proc = MagicMock()
    server_proc.poll.return_value = None
    server_proc.wait.return_value = 0
    runner._server_proc = server_proc
    assert runner.free_vram() is True
    server_proc.terminate.assert_called_once()
    assert runner._server_proc is None
