"""Tests for the 3-zone hardware-aware resolution planner."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from backend.app.hardware import resolve_profile
from backend.app.planner import plan_resolution, snap_multiple


def test_snap_multiple_aligns_and_enforces_minimum() -> None:
    assert snap_multiple(100) == 512
    assert snap_multiple(512) == 512
    assert snap_multiple(520) == 512
    assert snap_multiple(530) == 544
    assert snap_multiple(1000) == 992
    assert snap_multiple(1024) == 1024
    assert snap_multiple(260, mult=32, minimum=256) == 256
    assert snap_multiple(280, mult=32, minimum=256) == 288

    with pytest.raises(ValueError):
        snap_multiple(512, mult=0)


def test_zone1_pad_to_floor() -> None:
    profile = resolve_profile("ultra_low")
    plan = plan_resolution(mask_w=120, mask_h=150, doc_w=2000, doc_h=2000, profile=profile)

    assert plan.zone == "zone1_pad_to_floor"
    assert plan.crop_w >= 512
    assert plan.crop_h >= 512
    assert plan.final_w == 512
    assert plan.final_h == 512
    assert plan.draft_w == 512
    assert plan.draft_h == 512
    assert plan.needs_upscale is False
    assert plan.upscale_factor == 1.0
    assert plan.pad_ratio_adjusted > 0.35
    assert plan.skip_global_overview is False


def test_zone1_caps_crop_at_small_document_bounds() -> None:
    profile = resolve_profile("ultra_low")
    plan = plan_resolution(mask_w=100, mask_h=100, doc_w=384, doc_h=384, profile=profile)

    assert plan.zone == "zone1_pad_to_floor"
    assert plan.crop_w == 384
    assert plan.crop_h == 384
    assert plan.final_w == 512
    assert plan.final_h == 512
    assert plan.skip_global_overview is True


def test_zone2_native_exact_multiple_of_32() -> None:
    profile = resolve_profile("mid")
    plan = plan_resolution(mask_w=600, mask_h=500, doc_w=3000, doc_h=3000, profile=profile)

    assert plan.zone == "zone2_native"
    assert plan.needs_upscale is False
    assert plan.upscale_factor == 1.0
    assert plan.final_w % 32 == 0
    assert plan.final_h % 32 == 0
    assert 512 <= plan.final_w <= profile.max_render_dim
    assert 512 <= plan.final_h <= profile.max_render_dim
    assert max(plan.draft_w, plan.draft_h) <= profile.draft_dim
    assert plan.draft_w % 32 == 0
    assert plan.draft_h % 32 == 0


def test_zone3_cap_and_upscale_respects_hardware_tier() -> None:
    low_plan = plan_resolution(
        mask_w=1800,
        mask_h=1200,
        doc_w=4000,
        doc_h=3000,
        profile=resolve_profile("ultra_low"),
    )
    high_plan = plan_resolution(
        mask_w=1800,
        mask_h=1200,
        doc_w=4000,
        doc_h=3000,
        profile=resolve_profile("high"),
    )

    assert low_plan.zone == "zone3_cap_and_upscale"
    assert low_plan.needs_upscale is True
    assert max(low_plan.final_w, low_plan.final_h) <= 1024
    assert low_plan.final_w % 32 == 0
    assert low_plan.final_h % 32 == 0
    assert low_plan.upscale_factor > 1.0

    assert high_plan.zone == "zone3_cap_and_upscale"
    assert max(high_plan.final_w, high_plan.final_h) <= 2048
    assert high_plan.upscale_factor < low_plan.upscale_factor


def test_skip_global_overview_when_mask_covers_70_percent() -> None:
    profile = resolve_profile("high")
    large = plan_resolution(mask_w=900, mask_h=800, doc_w=1000, doc_h=1000, profile=profile)
    small = plan_resolution(
        mask_w=300,
        mask_h=300,
        doc_w=2000,
        doc_h=2000,
        profile=profile,
        base_padding_ratio=0.35,
    )

    assert large.skip_global_overview is True
    assert small.skip_global_overview is False


def test_plan_resolution_rejects_non_positive_dims() -> None:
    profile = resolve_profile("ultra_low")
    with pytest.raises(ValueError):
        plan_resolution(0, 100, 1000, 1000, profile)
    with pytest.raises(ValueError):
        plan_resolution(100, 100, 0, 1000, profile)
