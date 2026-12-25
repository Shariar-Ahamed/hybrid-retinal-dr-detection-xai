"""Retinal fundus image quality and Out-of-Distribution (OOD) validation service."""

from __future__ import annotations

from dataclasses import dataclass, field
import io
from pathlib import Path
from typing import Any, Dict, List, Literal, Union

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError


ValidationCategory = Literal["valid", "low_quality", "ood", "invalid"]

# Existing retinal fundus validation thresholds preserved verbatim from app/app.py
MIN_CONTRAST_STD = 12.0
FOREGROUND_GRAY_THRESHOLD = 15
MIN_FOREGROUND_RATIO = 0.15
MIN_RGB_CHANNEL_DIFF = 8.0
MIN_RED_BLUE_RATIO = 1.05
MIN_LAPLACIAN_VAR = 4.0
VALIDATION_RESIZE_DIM = (224, 224)

SUPPORTED_IMAGE_FORMATS = {"PNG", "JPEG", "JPG", "BMP", "TIFF", "WEBP"}


@dataclass
class ImageValidationResult:
    """Structured result from retinal fundus quality and OOD checks."""

    is_valid: bool
    category: ValidationCategory
    reason: str
    passed_checks: List[str] = field(default_factory=list)
    failed_checks: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    thresholds: Dict[str, float] = field(
        default_factory=lambda: {
            "min_contrast_std": MIN_CONTRAST_STD,
            "foreground_gray_threshold": float(FOREGROUND_GRAY_THRESHOLD),
            "min_foreground_ratio": MIN_FOREGROUND_RATIO,
            "min_rgb_channel_diff": MIN_RGB_CHANNEL_DIFF,
            "min_red_blue_ratio": MIN_RED_BLUE_RATIO,
            "min_laplacian_var": MIN_LAPLACIAN_VAR,
        }
    )


class ImageValidationService:
    """
    Validates uploaded retinal fundus images before model inference.

    Reuses the exact clinical quality and retinal OOD thresholds already defined
    in the existing application (`app/app.py` / `app.py`), adding strict input
    decoding checks and structured failure categorization.
    """

    def decode_image(
        self,
        image_input: Union[bytes, bytearray, Image.Image, np.ndarray, Path, str],
    ) -> Image.Image:
        """Convert supported image inputs into an RGB PIL Image or raise ValueError."""
        if image_input is None:
            raise ValueError("No image input provided.")

        if isinstance(image_input, Image.Image):
            try:
                image_input.load()
                if image_input.width <= 0 or image_input.height <= 0:
                    raise ValueError("Image has empty dimensions.")
                return image_input.convert("RGB")
            except Exception as exc:
                raise ValueError(f"Corrupted or unreadable PIL image: {exc}") from exc

        if isinstance(image_input, np.ndarray):
            if image_input.size == 0 or image_input.ndim not in (2, 3):
                raise ValueError(
                    f"Unsupported NumPy image array shape: {getattr(image_input, 'shape', None)}."
                )
            arr = image_input
            if arr.ndim == 3 and arr.shape[2] == 4:
                arr = arr[:, :, :3]
            elif arr.ndim == 3 and arr.shape[2] not in (1, 3):
                raise ValueError(f"Unsupported channel count in image array: {arr.shape[2]}.")
            if arr.ndim == 3 and arr.shape[2] == 1:
                arr = np.repeat(arr, 3, axis=2)
            if np.issubdtype(arr.dtype, np.floating):
                max_val = float(np.nanmax(arr))
                if max_val <= 1.0:
                    arr = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
                else:
                    arr = np.clip(arr, 0, 255).astype(np.uint8)
            elif arr.dtype != np.uint8:
                arr = np.clip(arr, 0, 255).astype(np.uint8)
            return Image.fromarray(arr).convert("RGB")

        if isinstance(image_input, (bytes, bytearray)):
            raw = bytes(image_input)
            if not raw:
                raise ValueError("Uploaded image payload is empty.")
            try:
                with Image.open(io.BytesIO(raw)) as img:
                    fmt = (img.format or "").upper()
                    if fmt and fmt not in SUPPORTED_IMAGE_FORMATS:
                        raise ValueError(
                            f"Unsupported image format '{fmt}'. Supported formats: {sorted(SUPPORTED_IMAGE_FORMATS)}."
                        )
                    img.load()
                    if img.width <= 0 or img.height <= 0:
                        raise ValueError("Decoded image has empty dimensions.")
                    return img.convert("RGB")
            except UnidentifiedImageError as exc:
                raise ValueError("Uploaded file is not a valid or supported image.") from exc
            except ValueError:
                raise
            except Exception as exc:
                raise ValueError(f"Corrupted image data: {exc}") from exc

        if isinstance(image_input, (str, Path)):
            path = Path(image_input)
            if not path.exists() or not path.is_file():
                raise ValueError(f"Image file not found: '{path}'.")
            return self.decode_image(path.read_bytes())

        if hasattr(image_input, "read"):
            raw = image_input.read()
            return self.decode_image(raw)

        raise ValueError(f"Unsupported image input type: {type(image_input).__name__}.")

    def validate(
        self,
        image_input: Union[bytes, bytearray, Image.Image, np.ndarray, Path, str],
    ) -> ImageValidationResult:
        """
        Validate an image and classify it as valid, low_quality, ood, or invalid.
        """
        try:
            pil_rgb = self.decode_image(image_input)
        except ValueError as exc:
            return ImageValidationResult(
                is_valid=False,
                category="invalid",
                reason=str(exc),
                failed_checks=["image_decode"],
            )

        width, height = pil_rgb.size
        img_rgb = np.array(pil_rgb)
        resized = cv2.resize(img_rgb, VALIDATION_RESIZE_DIM)
        gray = cv2.cvtColor(resized, cv2.COLOR_RGB2GRAY)

        passed: List[str] = ["image_decode"]

        # 1. Contrast check (grayscale std)
        img_std = float(np.std(gray))
        if img_std < MIN_CONTRAST_STD:
            return ImageValidationResult(
                is_valid=False,
                category="low_quality",
                reason="Image contrast is too flat to be a clinical retinal fundus photograph.",
                passed_checks=passed,
                failed_checks=["contrast_std"],
                metrics={"width": width, "height": height, "std": round(img_std, 2)},
            )
        passed.append("contrast_std")

        # 2. Foreground / exposure check
        fg_mask = gray > FOREGROUND_GRAY_THRESHOLD
        fg_ratio = float(np.mean(fg_mask))
        if fg_ratio < MIN_FOREGROUND_RATIO:
            return ImageValidationResult(
                is_valid=False,
                category="low_quality",
                reason="Image is predominantly dark/underexposed — retinal field not detected.",
                passed_checks=passed,
                failed_checks=["foreground_ratio"],
                metrics={
                    "width": width,
                    "height": height,
                    "std": round(img_std, 2),
                    "fg_ratio": round(fg_ratio * 100.0, 2),
                },
            )
        passed.append("foreground_ratio")

        # 3. Colorfulness / monochrome OOD check
        fg_pixels = resized[fg_mask]
        r_mean = float(np.mean(fg_pixels[:, 0]))
        g_mean = float(np.mean(fg_pixels[:, 1]))
        b_mean = float(np.mean(fg_pixels[:, 2]))

        channel_diff = float(
            np.mean(np.abs(fg_pixels[:, 0].astype(np.float32) - fg_pixels[:, 1].astype(np.float32)))
            + np.mean(np.abs(fg_pixels[:, 0].astype(np.float32) - fg_pixels[:, 2].astype(np.float32)))
        )
        if channel_diff < MIN_RGB_CHANNEL_DIFF:
            return ImageValidationResult(
                is_valid=False,
                category="ood",
                reason="Grayscale / monochrome image detected. Please upload a color RGB retinal fundus photograph.",
                passed_checks=passed,
                failed_checks=["rgb_channel_diff"],
                metrics={
                    "width": width,
                    "height": height,
                    "std": round(img_std, 2),
                    "fg_ratio": round(fg_ratio * 100.0, 2),
                    "channel_diff": round(channel_diff, 2),
                },
            )
        passed.append("rgb_channel_diff")

        # 4. Retinal warm red/orange spectrum OOD check
        rb_ratio = float(r_mean / (b_mean + 1e-5))
        if r_mean < b_mean * MIN_RED_BLUE_RATIO:
            return ImageValidationResult(
                is_valid=False,
                category="ood",
                reason="Color profile does not match a retinal fundus photograph (expected warm red/orange retinal spectrum).",
                passed_checks=passed,
                failed_checks=["red_blue_ratio"],
                metrics={
                    "width": width,
                    "height": height,
                    "std": round(img_std, 2),
                    "fg_ratio": round(fg_ratio * 100.0, 2),
                    "channel_diff": round(channel_diff, 2),
                    "r_mean": round(r_mean, 2),
                    "g_mean": round(g_mean, 2),
                    "b_mean": round(b_mean, 2),
                    "r_b_ratio": round(rb_ratio, 2),
                },
            )
        passed.append("red_blue_ratio")

        # 5. Focus / sharpness check (Laplacian variance on green channel)
        lap_var = float(cv2.Laplacian(resized[:, :, 1], cv2.CV_64F).var())
        metrics = {
            "width": width,
            "height": height,
            "std": round(img_std, 2),
            "fg_ratio": round(fg_ratio * 100.0, 2),
            "channel_diff": round(channel_diff, 2),
            "r_b_ratio": round(rb_ratio, 2),
            "lap_var": round(lap_var, 2),
        }
        if lap_var < MIN_LAPLACIAN_VAR:
            return ImageValidationResult(
                is_valid=False,
                category="low_quality",
                reason="Image appears severely blurred or out of focus. Please recapture a sharp fundus scan.",
                passed_checks=passed,
                failed_checks=["laplacian_focus"],
                metrics=metrics,
            )
        passed.append("laplacian_focus")

        return ImageValidationResult(
            is_valid=True,
            category="valid",
            reason="Valid color retinal fundus photograph verified.",
            passed_checks=passed,
            failed_checks=[],
            metrics=metrics,
        )
