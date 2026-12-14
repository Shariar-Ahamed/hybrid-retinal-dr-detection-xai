"""Grad-CAM explainability service for HybridDRPredictor (CNN + CBAM)."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import threading
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image
import torch

from src.models.hybrid_model import HybridDRPredictor
from src.preprocess import DR_CLASS_NAMES


TARGET_LAYER_NAME = "cbam_refined_features (avgpool.input)"


class GradCAMError(RuntimeError):
    """Raised when Grad-CAM activation or gradient extraction fails."""


@dataclass
class GradCAMResult:
    """Structured Grad-CAM output and prediction tensors from a single pass."""

    predicted_grade: int
    predicted_label: str
    confidence: float
    probabilities: Dict[str, float]
    target_class: int
    target_class_label: str
    target_layer: str
    activation_shape: List[int]
    original_width: int
    original_height: int
    overlay_opacity: float
    normalized_heatmap: np.ndarray
    heatmap_rgb: np.ndarray
    overlay_rgb: np.ndarray
    heatmap_data_url: str
    overlay_data_url: str


class GradCAMService:
    """
    Computes Grad-CAM spatial attribution maps on `HybridDRPredictor`.

    Target activation: the CBAM-refined spatial tensor entering `model.avgpool`
    (`feat_out = feat_ca * sa_weights`, shape `(B, C, 7, 7)`). Using
    `torch.autograd.grad(score, activation)` computes exact gradients for the
    target class without mutating shared `param.grad` buffers on cached models.
    """

    @staticmethod
    def _encode_png_data_url(rgb_image: np.ndarray) -> str:
        bgr = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
        success, encoded = cv2.imencode(".png", bgr)
        if not success:
            raise GradCAMError("Failed to encode Grad-CAM PNG output.")
        b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"

    @staticmethod
    def _normalize_cam(cam_2d: np.ndarray) -> np.ndarray:
        cam = np.maximum(cam_2d.astype(np.float32), 0.0)
        max_val = float(cam.max())
        min_val = float(cam.min())
        if max_val - min_val > 1e-8:
            cam = (cam - min_val) / (max_val - min_val)
        elif max_val > 0.0:
            cam = cam / max_val
        else:
            cam = np.zeros_like(cam, dtype=np.float32)
        return np.clip(cam, 0.0, 1.0)

    def generate(
        self,
        model: HybridDRPredictor,
        input_tensor: torch.Tensor,
        original_image: Image.Image,
        overlay_opacity: float = 0.45,
        target_class: Optional[int] = None,
        model_lock: Optional[threading.Lock] = None,
    ) -> GradCAMResult:
        """
        Execute forward + Grad-CAM backward pass in a thread-safe hook context.

        Always removes registered forward hooks in a `finally` block even on
        errors.
        """
        if not isinstance(model, HybridDRPredictor):
            raise GradCAMError("Model must be an instance of HybridDRPredictor.")
        if not hasattr(model, "avgpool"):
            raise GradCAMError("Target pooling layer 'avgpool' not found on model.")
        if not (0.0 <= overlay_opacity <= 1.0):
            raise ValueError("overlay_opacity must be between 0.0 and 1.0.")
        if target_class is not None and target_class not in DR_CLASS_NAMES:
            raise ValueError(
                f"Invalid target_class '{target_class}'. Expected an integer in 0..4."
            )

        rgb_orig = np.array(original_image.convert("RGB"), dtype=np.uint8)
        orig_height, orig_width = rgb_orig.shape[:2]

        captured: Dict[str, torch.Tensor] = {}

        def _capture_cbam_output(_module, inputs, _output):
            if inputs and isinstance(inputs[0], torch.Tensor):
                captured["activation"] = inputs[0]

        def _run_hooked_pass() -> Tuple[torch.Tensor, torch.Tensor]:
            model.eval()
            hook_handle = model.avgpool.register_forward_hook(_capture_cbam_output)
            try:
                with torch.enable_grad():
                    logits = model(input_tensor)
                    if "activation" not in captured:
                        raise GradCAMError(
                            "Failed to capture CBAM activation tensor from avgpool input."
                        )
                    activation = captured["activation"]
                    if activation.ndim != 4:
                        raise GradCAMError(
                            f"Expected 4D spatial activation tensor, got shape {tuple(activation.shape)}."
                        )

                    predicted_idx = int(torch.argmax(logits.detach(), dim=1).item())
                    class_idx = predicted_idx if target_class is None else target_class
                    score = logits[0, class_idx]

                    grads = torch.autograd.grad(
                        outputs=score,
                        inputs=activation,
                        retain_graph=False,
                        create_graph=False,
                    )[0]
                    return logits.detach(), activation.detach(), grads.detach(), predicted_idx, class_idx
            finally:
                hook_handle.remove()

        try:
            if model_lock is not None:
                with model_lock:
                    logits, activation, grads, predicted_idx, class_idx = _run_hooked_pass()
            else:
                logits, activation, grads, predicted_idx, class_idx = _run_hooked_pass()
        except GradCAMError:
            raise
        except Exception as exc:
            raise GradCAMError(f"Grad-CAM generation failed: {exc}") from exc

        probs_tensor = torch.softmax(logits, dim=1).squeeze(0).cpu()
        probs_list = [float(p) for p in probs_tensor.tolist()]
        confidence = round(probs_list[predicted_idx] * 100.0, 2)
        probabilities = {
            DR_CLASS_NAMES[i]: round(probs_list[i] * 100.0, 4)
            for i in range(len(DR_CLASS_NAMES))
        }

        # Standard Grad-CAM spatial weighting: global average pool gradients across H, W
        weights = grads.mean(dim=(2, 3), keepdim=True)
        cam_raw = (weights * activation).sum(dim=1).squeeze(0).cpu().numpy()
        cam_norm = self._normalize_cam(cam_raw)

        # Resize normalized heatmap to match original uploaded fundus image dimensions
        heatmap_resized = cv2.resize(
            cam_norm,
            (orig_width, orig_height),
            interpolation=cv2.INTER_CUBIC,
        )
        heatmap_resized = np.clip(heatmap_resized, 0.0, 1.0)

        heatmap_u8 = np.uint8(255 * heatmap_resized)
        heatmap_bgr = cv2.applyColorMap(heatmap_u8, cv2.COLORMAP_JET)
        heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)

        overlay_rgb = cv2.addWeighted(
            rgb_orig,
            1.0 - float(overlay_opacity),
            heatmap_rgb,
            float(overlay_opacity),
            0,
        )

        heatmap_data_url = self._encode_png_data_url(heatmap_rgb)
        overlay_data_url = self._encode_png_data_url(overlay_rgb)

        return GradCAMResult(
            predicted_grade=predicted_idx,
            predicted_label=DR_CLASS_NAMES[predicted_idx],
            confidence=confidence,
            probabilities=probabilities,
            target_class=class_idx,
            target_class_label=DR_CLASS_NAMES[class_idx],
            target_layer=TARGET_LAYER_NAME,
            activation_shape=[int(d) for d in activation.shape[1:]],
            original_width=orig_width,
            original_height=orig_height,
            overlay_opacity=float(overlay_opacity),
            normalized_heatmap=heatmap_resized,
            heatmap_rgb=heatmap_rgb,
            overlay_rgb=overlay_rgb,
            heatmap_data_url=heatmap_data_url,
            overlay_data_url=overlay_data_url,
        )
