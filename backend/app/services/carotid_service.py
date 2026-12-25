"""Carotid wall-thickening marker estimated from one retinal photo (separate from the DR model)."""

from __future__ import annotations

import base64
import io
import json
import math
from pathlib import Path
import threading
from typing import Any, Dict, Optional

import numpy as np
from PIL import Image
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models as tv_models
from torchvision import transforms


class CarotidModelNotReadyError(RuntimeError):
    """Raised when the trained carotid checkpoint or its calibration is missing or invalid."""


class _RetinaMultiTask(nn.Module):
    """Must match the training notebook. The `dr` head is loaded but never used here."""

    def __init__(self) -> None:
        super().__init__()
        self.backbone = tv_models.efficientnet_b0(weights=None)
        width = self.backbone.classifier[-1].in_features
        self.backbone.classifier = nn.Identity()
        self.heads = nn.ModuleDict({
            "dr": nn.Sequential(nn.Dropout(0.3), nn.Linear(width, 5)),
            "cimt": nn.Sequential(nn.Dropout(0.3), nn.Linear(width, 1)),
        })

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.heads["cimt"](self.backbone(x))[:, 0]


class CarotidService:
    """Lazy-loads the checkpoint on first use and runs on CPU."""

    def __init__(self, model_dir: Path) -> None:
        self.model_dir = Path(model_dir)
        self._lock = threading.Lock()
        self._model: Optional[_RetinaMultiTask] = None
        self.config: Dict[str, Any] = {}
        self._to_tensor = transforms.Compose([
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])

    def _load(self) -> None:
        if self._model is not None:
            return
        try:
            config = json.loads((self.model_dir / "retina_cimt.json").read_text(encoding="utf-8"))
            if config["backbone"] != "efficientnet_b0":
                raise ValueError("Unexpected backbone in retina_cimt.json.")
            payload = torch.load(self.model_dir / "retina_cimt.pth", map_location="cpu", weights_only=True)
            model = _RetinaMultiTask()
            model.load_state_dict(payload["model"], strict=True)
        except Exception as exc:
            raise CarotidModelNotReadyError(f"Carotid checkpoint could not be loaded: {exc}") from exc
        self.config, self._model = config, model.eval()

    def _preprocess(self, image: Image.Image) -> Image.Image:
        """Same crop, square padding and resize as training (no Ben Graham)."""
        image = image.convert("RGB")
        size = int(self.config["size"])
        mask = np.asarray(image).max(2) > 15
        if mask.mean() > 0.05:
            rows, cols = np.where(mask.any(1))[0], np.where(mask.any(0))[0]
            image = image.crop((int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1))
        side = max(image.size)
        square = Image.new("RGB", (side, side))
        square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
        return square.resize((size, size), Image.BICUBIC)

    def analyse(self, image: Image.Image) -> Dict[str, Any]:
        with self._lock:
            self._load()
            assert self._model is not None
            prepared = self._preprocess(image)
            features: Dict[str, torch.Tensor] = {}

            def keep(_module: nn.Module, _inputs: Any, output: torch.Tensor) -> None:
                features["map"] = output

            hook = self._model.backbone.features.register_forward_hook(keep)
            try:
                with torch.enable_grad():
                    logit = self._model(self._to_tensor(prepared)[None])[0]
                    grad = torch.autograd.grad(logit, features["map"])[0]
            finally:
                hook.remove()
            raw = float(logit.detach())
            cam = F.relu((grad.mean((2, 3), keepdim=True) * features["map"].detach()).sum(1, keepdim=True))

        cal = self.config["image_only"]
        score = 1 / (1 + math.exp(-(cal["intercept"] + cal["coef"][0] * (raw - cal["mean"][0]) / cal["sd"][0])))
        cam = F.interpolate(cam, prepared.size[::-1], mode="bilinear", align_corners=False)[0, 0]
        heat = (cam / (cam.max() + 1e-8)).numpy()[..., None]
        blend = np.asarray(prepared) * (1 - 0.5 * heat) + np.array([255, 60, 0]) * 0.5 * heat
        buffer = io.BytesIO()
        Image.fromarray(blend.astype("uint8")).save(buffer, format="PNG")
        return {
            "score": round(score, 4),
            "threshold": round(float(cal["threshold"]), 4),
            "above_cutoff": score >= cal["threshold"],
            "overlay_data_url": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"),
        }
