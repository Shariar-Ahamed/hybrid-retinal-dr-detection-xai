"""Model loading and inference service reusing HybridDRPredictor and src.preprocess."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import sys
import threading
from typing import Dict, List, Optional

from PIL import Image
import torch
from torchvision import transforms

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.models.hybrid_model import HybridDRPredictor  # noqa: E402
from src.preprocess import DR_CLASS_NAMES, apply_ben_graham_preprocessing  # noqa: E402


SUPPORTED_VARIANTS = ("efficientnet_b0", "densenet121", "resnet50")


class ModelServiceError(RuntimeError):
    """Base exception for model service failures."""


class UnsupportedModelVariantError(ModelServiceError):
    """Raised when an unsupported model backbone variant is requested."""


class ModelNotReadyError(ModelServiceError):
    """Raised when inference is attempted without a verified loaded checkpoint."""


class ModelLoadError(ModelServiceError):
    """Raised when a model checkpoint cannot be loaded or validated."""


@dataclass
class ModelStatus:
    """Initialization status for a model variant."""

    variant: str
    ready: bool = False
    status: str = "uninitialized"
    checkpoint_path: str = ""
    checkpoint_exists: bool = False
    device: str = "cpu"
    error: Optional[str] = None


@dataclass
class PredictionResult:
    """Structured inference result returned by ModelService.predict."""

    variant: str
    grade: int
    grade_name: str
    confidence: float
    probabilities: Dict[str, float]
    embedding_256d: List[float] = field(default_factory=list)
    device: str = "cpu"
    preprocessing: str = "ben_graham_224"


class ModelService:
    """
    Manages loading, caching, and CPU/CUDA inference for HybridDRPredictor.

    Safety guarantee: never falls back to ImageNet-pretrained or randomly
    initialized classification weights when a trained checkpoint is missing or
    corrupted.
    """

    def __init__(
        self,
        model_dir: Path,
        default_variant: str = "efficientnet_b0",
        device_preference: str = "auto",
    ) -> None:
        self.model_dir = Path(model_dir)
        self.default_variant = default_variant
        self.device_preference = device_preference
        self._validate_variant(default_variant)

        self._device_error: Optional[str] = None
        self.device = self._resolve_device(device_preference)

        self._models: Dict[str, HybridDRPredictor] = {}
        self._model_locks: Dict[str, threading.Lock] = {
            variant: threading.Lock() for variant in SUPPORTED_VARIANTS
        }
        self._statuses: Dict[str, ModelStatus] = {
            variant: self._initial_status(variant) for variant in SUPPORTED_VARIANTS
        }
        self._transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])

    def _validate_variant(self, variant: str) -> None:
        if variant not in SUPPORTED_VARIANTS:
            raise UnsupportedModelVariantError(
                f"Unsupported model variant '{variant}'. Supported variants: {SUPPORTED_VARIANTS}."
            )

    def _resolve_device(self, device_preference: str) -> torch.device:
        if device_preference == "cpu":
            return torch.device("cpu")
        if device_preference == "cuda":
            if not torch.cuda.is_available():
                self._device_error = "CUDA device requested but CUDA is not available on this host."
                return torch.device("cpu")
            return torch.device("cuda")
        if device_preference == "auto":
            is_zerogpu = (
                os.environ.get("SPACES_ZERO_GPU", "").lower() in ("1", "true")
                or "spaces" in sys.modules
            )
            if is_zerogpu:
                return torch.device("cpu")
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._device_error = f"Unsupported device preference '{device_preference}'."
        return torch.device("cpu")

    def checkpoint_path_for(self, variant: str) -> Path:
        self._validate_variant(variant)
        return self.model_dir / f"best_dr_model_{variant}.pth"

    def _initial_status(self, variant: str) -> ModelStatus:
        ckpt_path = self.checkpoint_path_for(variant)
        return ModelStatus(
            variant=variant,
            ready=False,
            status="uninitialized",
            checkpoint_path=str(ckpt_path),
            checkpoint_exists=ckpt_path.exists(),
            device=str(self.device),
            error=self._device_error,
        )

    def load_model(
        self,
        variant: Optional[str] = None,
        force_reload: bool = False,
        raise_on_error: bool = True,
    ) -> bool:
        """
        Load a trained checkpoint for `variant` into memory and cache it.

        Returns True when the model is ready; returns False (or raises when
        `raise_on_error=True`) if the checkpoint is missing or invalid.
        """
        target_variant = variant or self.default_variant
        self._validate_variant(target_variant)

        if self._device_error is not None:
            status = ModelStatus(
                variant=target_variant,
                ready=False,
                status="device_error",
                checkpoint_path=str(self.checkpoint_path_for(target_variant)),
                checkpoint_exists=self.checkpoint_path_for(target_variant).exists(),
                device=str(self.device),
                error=self._device_error,
            )
            self._statuses[target_variant] = status
            if raise_on_error:
                raise ModelLoadError(self._device_error)
            return False

        if not force_reload and target_variant in self._models:
            return True

        ckpt_path = self.checkpoint_path_for(target_variant)
        if not ckpt_path.exists():
            self._models.pop(target_variant, None)
            msg = f"Trained checkpoint not found at '{ckpt_path}'."
            self._statuses[target_variant] = ModelStatus(
                variant=target_variant,
                ready=False,
                status="missing_checkpoint",
                checkpoint_path=str(ckpt_path),
                checkpoint_exists=False,
                device=str(self.device),
                error=msg,
            )
            if raise_on_error:
                raise ModelNotReadyError(msg)
            return False

        try:
            # Critical safety rule: pretrained=False prevents silent fallback to untrained heads.
            model = HybridDRPredictor(
                backbone=target_variant,
                num_classes=5,
                pretrained=False,
            )
            state_dict = torch.load(
                ckpt_path,
                map_location=self.device,
                weights_only=True,
            )
            if not isinstance(state_dict, dict):
                raise ValueError("Checkpoint payload is not a valid PyTorch state_dict mapping.")
            model.load_state_dict(state_dict, strict=True)
            model.to(self.device)
            model.eval()
        except Exception as exc:
            self._models.pop(target_variant, None)
            msg = f"Failed to load checkpoint '{ckpt_path}' for variant '{target_variant}': {exc}"
            self._statuses[target_variant] = ModelStatus(
                variant=target_variant,
                ready=False,
                status="load_error",
                checkpoint_path=str(ckpt_path),
                checkpoint_exists=True,
                device=str(self.device),
                error=msg,
            )
            if raise_on_error:
                raise ModelLoadError(msg) from exc
            return False

        self._models[target_variant] = model
        self._statuses[target_variant] = ModelStatus(
            variant=target_variant,
            ready=True,
            status="ready",
            checkpoint_path=str(ckpt_path),
            checkpoint_exists=True,
            device=str(self.device),
            error=None,
        )
        return True

    def is_ready(self, variant: Optional[str] = None) -> bool:
        target_variant = variant or self.default_variant
        self._validate_variant(target_variant)
        return target_variant in self._models and self._statuses[target_variant].ready

    def get_status(self, variant: Optional[str] = None) -> ModelStatus:
        target_variant = variant or self.default_variant
        self._validate_variant(target_variant)
        status = self._statuses[target_variant]
        status.checkpoint_exists = self.checkpoint_path_for(target_variant).exists()
        return status

    def available_checkpoints(self) -> Dict[str, bool]:
        return {
            variant: self.checkpoint_path_for(variant).exists()
            for variant in SUPPORTED_VARIANTS
        }

    def get_device_info(self) -> Dict[str, object]:
        cuda_available = torch.cuda.is_available()
        device_name = torch.cuda.get_device_name(0) if cuda_available else "CPU"
        return {
            "configured": self.device_preference,
            "resolved": str(self.device),
            "cuda_available": cuda_available,
            "device_name": device_name,
        }

    def get_or_load_model(
        self,
        variant: Optional[str] = None,
        auto_load: bool = True,
    ) -> HybridDRPredictor:
        """Return a cached, checkpoint-verified HybridDRPredictor or raise safely."""
        target_variant = variant or self.default_variant
        self._validate_variant(target_variant)

        if not self.is_ready(target_variant):
            if not auto_load:
                status = self.get_status(target_variant)
                raise ModelNotReadyError(
                    status.error or f"Model '{target_variant}' is not initialized."
                )
            with self._model_locks[target_variant]:
                if not self.is_ready(target_variant):
                    self.load_model(target_variant, raise_on_error=True)

        model = self._models[target_variant]
        model.eval()
        return model

    def get_model_lock(self, variant: Optional[str] = None) -> threading.Lock:
        target_variant = variant or self.default_variant
        self._validate_variant(target_variant)
        return self._model_locks[target_variant]

    def preprocess_for_inference(
        self,
        image: Image.Image,
        use_ben_graham: bool = True,
    ) -> torch.Tensor:
        """Apply existing retinal preprocessing and ImageNet normalization."""
        rgb_image = image.convert("RGB")
        processed = (
            apply_ben_graham_preprocessing(rgb_image, img_size=224)
            if use_ben_graham
            else rgb_image.resize((224, 224))
        )
        return self._transform(processed).unsqueeze(0).to(self.device)

    def predict(
        self,
        image: Image.Image,
        variant: Optional[str] = None,
        use_ben_graham: bool = True,
        auto_load: bool = True,
    ) -> PredictionResult:
        """
        Run 5-stage ICDR inference on a validated PIL Image.

        Raises ModelNotReadyError or ModelLoadError if the requested checkpoint
        is unavailable or invalid. Never emits predictions from uninitialized weights.
        """
        target_variant = variant or self.default_variant
        self._validate_variant(target_variant)

        if not self.is_ready(target_variant):
            if not auto_load:
                status = self.get_status(target_variant)
                raise ModelNotReadyError(
                    status.error or f"Model '{target_variant}' is not initialized."
                )
            self.load_model(target_variant, raise_on_error=True)

        model = self._models[target_variant]
        model.eval()

        try:
            rgb_image = image.convert("RGB")
            processed = (
                apply_ben_graham_preprocessing(rgb_image, img_size=224)
                if use_ben_graham
                else rgb_image.resize((224, 224))
            )
            tensor = self._transform(processed).unsqueeze(0).to(self.device)

            with torch.inference_mode():
                logits, emb_256d = model.forward_with_embedding(tensor)
                probs_tensor = torch.softmax(logits, dim=1).squeeze(0)
                grade_idx = int(torch.argmax(probs_tensor).item())
                probs_list = [float(p) for p in probs_tensor.cpu().tolist()]
                emb_list = [float(v) for v in emb_256d.squeeze(0).cpu().tolist()]

            confidence = round(probs_list[grade_idx] * 100.0, 2)
            probabilities = {
                DR_CLASS_NAMES[idx]: round(probs_list[idx] * 100.0, 4)
                for idx in range(len(DR_CLASS_NAMES))
            }
            return PredictionResult(
                variant=target_variant,
                grade=grade_idx,
                grade_name=DR_CLASS_NAMES[grade_idx],
                confidence=confidence,
                probabilities=probabilities,
                embedding_256d=emb_list,
                device=str(self.device),
                preprocessing="ben_graham_224" if use_ben_graham else "resize_224",
            )
        except ModelServiceError:
            raise
        except Exception as exc:
            raise ModelServiceError(
                f"Inference failed for variant '{target_variant}': {exc}"
            ) from exc
