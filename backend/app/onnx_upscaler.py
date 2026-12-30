"""Tiled ONNX super-resolution upscaler engine (DirectML / CUDA / CPU)."""

from __future__ import annotations

import gc
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image

from .image_pipeline import _axis_spans, _cosine_ramp_1d

_PROVIDER_PRIORITY = (
    "DmlExecutionProvider",
    "CUDAExecutionProvider",
    "CPUExecutionProvider",
)


def select_onnx_providers(available: list[str] | None = None) -> list[str]:
    """Return ordered execution providers filtered to those available at runtime."""
    if available is None:
        import onnxruntime as ort

        available = list(ort.get_available_providers())
    selected = [p for p in _PROVIDER_PRIORITY if p in available]
    return selected if selected else list(available)


def _create_session(model_path: Path) -> Any:
    """Create an ONNX Runtime InferenceSession preferring GPU providers."""
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise RuntimeError(
            "onnxruntime is not installed. Install `onnxruntime-directml` (Windows) "
            "or `onnxruntime` (Linux/macOS) to use ONNX upscalers."
        ) from exc

    providers = select_onnx_providers(list(ort.get_available_providers()))
    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(str(model_path), sess_options=opts, providers=providers)


def run_onnx_upscale(
    input_path: Path,
    output_path: Path,
    model_path: Path,
    scale: int = 4,
    tile_size: int = 256,
    overlap: int = 16,
    is_cancelled: Callable[[], bool] | None = None,
    session_factory: Callable[[Path], Any] | None = None,
) -> Path:
    """Run tiled cosine-blended ONNX RGB upscaling and save PNG to `output_path`."""
    in_path = Path(input_path)
    out_path = Path(output_path)
    mdl_path = Path(model_path)
    if not mdl_path.is_file():
        raise FileNotFoundError(f"ONNX upscaler model not found: {mdl_path}")

    with Image.open(in_path) as src_img:
        rgb_u8 = np.array(src_img.convert("RGB"), dtype=np.uint8)

    h, w = rgb_u8.shape[:2]
    sc = max(1, int(scale))
    ts = max(32, int(tile_size))
    ov = max(0, min(ts // 2, int(overlap)))

    out_h = h * sc
    out_w = w * sc
    img_f = rgb_u8.astype(np.float32) / 255.0

    xs = _axis_spans(w, ts, ov)
    ys = _axis_spans(h, ts, ov)

    acc_rgb = np.zeros((out_h, out_w, 3), dtype=np.float64)
    acc_w = np.zeros((out_h, out_w), dtype=np.float64)

    factory = session_factory if session_factory is not None else _create_session
    sess = None
    try:
        sess = factory(mdl_path)
        in_meta = sess.get_inputs()[0]
        in_name = in_meta.name
        in_type_str = str(getattr(in_meta, "type", "tensor(float)")).lower()
        np_dtype = np.float16 if "float16" in in_type_str else np.float32

        for y1, y2 in ys:
            for x1, x2 in xs:
                if is_cancelled is not None and is_cancelled():
                    raise RuntimeError("ONNX upscale cancelled.")

                tile_hwc = img_f[y1:y2, x1:x2]
                inp = np.transpose(tile_hwc, (2, 0, 1))[None, ...].astype(np_dtype, copy=False)
                raw_out = sess.run(None, {in_name: inp})[0]
                if raw_out.ndim == 4:
                    raw_out = raw_out[0]
                tile_out = np.transpose(raw_out, (1, 2, 0)).astype(np.float32, copy=False)
                tile_out = np.nan_to_num(tile_out, nan=0.0, posinf=1.0, neginf=0.0)
                tile_out = np.clip(tile_out, 0.0, 1.0)

                ox1, oy1, ox2, oy2 = x1 * sc, y1 * sc, x2 * sc, y2 * sc
                exp_h, exp_w = oy2 - oy1, ox2 - ox1
                if tile_out.shape[0] != exp_h or tile_out.shape[1] != exp_w:
                    raise RuntimeError(
                        f"ONNX upscaler output shape mismatch: expected ({exp_h}, {exp_w}), "
                        f"got {tile_out.shape[:2]}"
                    )

                wx = _cosine_ramp_1d(exp_w, x1 > 0, x2 < w, ov * sc)
                wy = _cosine_ramp_1d(exp_h, y1 > 0, y2 < h, ov * sc)
                w2d = wy[:, None] * wx[None, :]
                acc_rgb[oy1:oy2, ox1:ox2] += tile_out.astype(np.float64) * w2d[:, :, None]
                acc_w[oy1:oy2, ox1:ox2] += w2d
    finally:
        sess = None
        gc.collect()

    safe_w = np.where(acc_w > 0.0, acc_w, 1.0)
    merged = np.clip(acc_rgb / safe_w[:, :, None], 0.0, 1.0)
    out_u8 = np.round(merged * 255.0).astype(np.uint8)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out_u8, mode="RGB").save(out_path, format="PNG")
    return out_path
