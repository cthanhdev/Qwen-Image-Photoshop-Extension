"""3-zone hardware-aware adaptive resolution planner for Qwen-Image 2.1."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel

from .hardware import HardwareProfile


_MIN_RENDER_DIM = 512
_MULTIPLE = 32
_DRAFT_MIN_DIM = 256
_GLOBAL_OVERVIEW_SKIP_RATIO = 0.70


class ResolutionPlan(BaseModel):
    """Planned crop, draft, and final render dimensions plus upscale guidance."""

    zone: Literal["zone1_pad_to_floor", "zone2_native", "zone3_cap_and_upscale"]
    crop_w: int
    crop_h: int
    draft_w: int
    draft_h: int
    draft_steps: int
    final_w: int
    final_h: int
    final_steps: int
    needs_upscale: bool
    upscale_factor: float
    pad_ratio_adjusted: float
    skip_global_overview: bool


def snap_multiple(value: int, mult: int = 32, minimum: int = 512) -> int:
    """Snap a pixel dimension to the nearest multiple of `mult`, floored at `minimum`."""
    if mult <= 0:
        raise ValueError(f"mult must be positive, got {mult}")
    if minimum < 0:
        raise ValueError(f"minimum must be non-negative, got {minimum}")

    snapped = int(round(value / mult)) * mult
    if minimum > 0:
        min_aligned = math.ceil(minimum / mult) * mult
        return max(min_aligned, snapped)
    return max(mult, snapped)


def _compute_draft_dims(final_w: int, final_h: int, draft_cap: int) -> tuple[int, int]:
    max_side = max(final_w, final_h)
    if max_side <= draft_cap:
        return final_w, final_h

    scale = draft_cap / max_side
    draft_w = min(draft_cap, snap_multiple(int(round(final_w * scale)), _MULTIPLE, _DRAFT_MIN_DIM))
    draft_h = min(draft_cap, snap_multiple(int(round(final_h * scale)), _MULTIPLE, _DRAFT_MIN_DIM))
    return draft_w, draft_h


def plan_resolution(
    mask_w: int,
    mask_h: int,
    doc_w: int,
    doc_h: int,
    profile: HardwareProfile,
    base_padding_ratio: float = 0.35,
    final_steps: int = 8,
    draft_steps: int = 4,
) -> ResolutionPlan:
    """Compute a 3-zone resolution plan respecting multiples of 32 and VRAM caps.

    Zones:
    - zone1_pad_to_floor: Initial padded crop is below 512px on at least one axis;
      context padding expands toward 512px (capped by document bounds).
    - zone2_native: Padded crop lies within [512px, profile.max_render_dim]; renders
      at snapped native crop dimensions with no upscaling.
    - zone3_cap_and_upscale: Padded crop exceeds profile.max_render_dim; downscales
      preserving aspect ratio to fit within the cap and flags tiled AI upscaling.
    """
    if mask_w <= 0 or mask_h <= 0:
        raise ValueError("mask_w and mask_h must be positive integers.")
    if doc_w <= 0 or doc_h <= 0:
        raise ValueError("doc_w and doc_h must be positive integers.")
    if base_padding_ratio < 0:
        raise ValueError("base_padding_ratio must be non-negative.")

    clamped_mask_w = min(mask_w, doc_w)
    clamped_mask_h = min(mask_h, doc_h)
    cap = profile.max_render_dim

    crop_w = min(doc_w, max(clamped_mask_w, int(round(clamped_mask_w * (1.0 + 2.0 * base_padding_ratio)))))
    crop_h = min(doc_h, max(clamped_mask_h, int(round(clamped_mask_h * (1.0 + 2.0 * base_padding_ratio)))))

    was_below_floor = crop_w < _MIN_RENDER_DIM or crop_h < _MIN_RENDER_DIM
    pad_ratio_adjusted = base_padding_ratio

    if was_below_floor:
        crop_w = min(doc_w, max(crop_w, _MIN_RENDER_DIM))
        crop_h = min(doc_h, max(crop_h, _MIN_RENDER_DIM))
        ratio_x = (crop_w - clamped_mask_w) / (2.0 * clamped_mask_w)
        ratio_y = (crop_h - clamped_mask_h) / (2.0 * clamped_mask_h)
        pad_ratio_adjusted = max(base_padding_ratio, ratio_x, ratio_y)

    if max(crop_w, crop_h) > cap:
        zone: Literal["zone1_pad_to_floor", "zone2_native", "zone3_cap_and_upscale"] = (
            "zone3_cap_and_upscale"
        )
        scale = cap / max(crop_w, crop_h)
        final_w = min(cap, snap_multiple(int(round(crop_w * scale)), _MULTIPLE, _MIN_RENDER_DIM))
        final_h = min(cap, snap_multiple(int(round(crop_h * scale)), _MULTIPLE, _MIN_RENDER_DIM))
        needs_upscale = True
        upscale_factor = round(max(crop_w / final_w, crop_h / final_h), 4)
    elif was_below_floor:
        zone = "zone1_pad_to_floor"
        final_w = min(cap, snap_multiple(crop_w, _MULTIPLE, _MIN_RENDER_DIM))
        final_h = min(cap, snap_multiple(crop_h, _MULTIPLE, _MIN_RENDER_DIM))
        needs_upscale = False
        upscale_factor = 1.0
    else:
        zone = "zone2_native"
        final_w = min(cap, snap_multiple(crop_w, _MULTIPLE, _MIN_RENDER_DIM))
        final_h = min(cap, snap_multiple(crop_h, _MULTIPLE, _MIN_RENDER_DIM))
        needs_upscale = False
        upscale_factor = 1.0

    draft_w, draft_h = _compute_draft_dims(final_w, final_h, profile.draft_dim)

    doc_area = doc_w * doc_h
    mask_area_ratio = (clamped_mask_w * clamped_mask_h) / doc_area
    crop_area_ratio = (crop_w * crop_h) / doc_area
    skip_global_overview = (
        mask_area_ratio >= _GLOBAL_OVERVIEW_SKIP_RATIO
        or crop_area_ratio >= _GLOBAL_OVERVIEW_SKIP_RATIO
    )

    return ResolutionPlan(
        zone=zone,
        crop_w=crop_w,
        crop_h=crop_h,
        draft_w=draft_w,
        draft_h=draft_h,
        draft_steps=draft_steps,
        final_w=final_w,
        final_h=final_h,
        final_steps=final_steps,
        needs_upscale=needs_upscale,
        upscale_factor=upscale_factor,
        pad_ratio_adjusted=round(pad_ratio_adjusted, 4),
        skip_global_overview=skip_global_overview,
    )
