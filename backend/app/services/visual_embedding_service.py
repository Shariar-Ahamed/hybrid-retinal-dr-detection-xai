"""Deterministic retinal image embedding service built on HybridDRPredictor."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Dict, List, Literal, Optional, Sequence

import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F

from backend.app.services.model_service import ModelService

EmbeddingLayerMode = Literal["cbam_pooled", "penultimate_256d"]

_CBAM_POOLED_DIMS: Dict[str, int] = {
    "efficientnet_b0": 1280,
    "densenet121": 1024,
    "resnet50": 2048,
}


class VisualEmbeddingError(RuntimeError):
    """Raised when retinal visual embedding extraction or validation fails."""


@dataclass(frozen=True)
class VisualEmbeddingFingerprint:
    """Strict compatibility identity for stored vs query visual embeddings."""

    model_variant: str
    embedding_layer: str
    embedding_version: str
    embedding_dim: int
    input_resolution: int
    preprocessing: str
    normalization: str
    checkpoint_fingerprint: str
    fingerprint_hash: str


@dataclass(frozen=True)
class VisualEmbeddingResult:
    """Validated normalized feature embedding and extraction provenance."""

    vector: np.ndarray
    dimension: int
    fingerprint: VisualEmbeddingFingerprint
    device: str


class VisualEmbeddingService:
    """
    Extracts deterministic, L2-normalized retinal visual embeddings using
    the checkpoint-verified `HybridDRPredictor` and `src.preprocess` pipeline.

    Default layer (`cbam_pooled`) extracts the 1280-D (EfficientNet-B0) post-CBAM
    spatial-pooled feature map rather than the 256-D penultimate classifier bottleneck,
    preserving finer lesion and vascular appearance similarity while sharing the exact
    trained weights and Ben Graham 224x224 preprocessing.
    """

    INPUT_RESOLUTION = 224
    EMBEDDING_VERSION = "1.0.0"

    def __init__(
        self,
        model_service: ModelService,
        variant: Optional[str] = None,
        embedding_layer: EmbeddingLayerMode = "cbam_pooled",
        use_ben_graham: bool = True,
    ) -> None:
        if embedding_layer not in ("cbam_pooled", "penultimate_256d"):
            raise ValueError(f"Unsupported embedding_layer '{embedding_layer}'.")
        self.model_service = model_service
        self.variant = variant or model_service.default_variant
        self.model_service._validate_variant(self.variant)
        self.embedding_layer: EmbeddingLayerMode = embedding_layer
        self.use_ben_graham = use_ben_graham
        self._cached_ckpt_hash: Optional[str] = None

    @property
    def expected_dimension(self) -> int:
        if self.embedding_layer == "penultimate_256d":
            return 256
        return _CBAM_POOLED_DIMS[self.variant]

    @property
    def preprocessing_name(self) -> str:
        return "ben_graham_224" if self.use_ben_graham else "resize_224"

    def get_checkpoint_fingerprint(self) -> str:
        """Compute deterministic SHA-256 prefix of the configured checkpoint file."""
        if self._cached_ckpt_hash is not None:
            return self._cached_ckpt_hash
        ckpt_path = self.model_service.checkpoint_path_for(self.variant)
        if not ckpt_path.exists():
            return "missing_checkpoint"
        digest = hashlib.sha256()
        with ckpt_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
        self._cached_ckpt_hash = digest.hexdigest()[:16]
        return self._cached_ckpt_hash

    def get_fingerprint(self) -> VisualEmbeddingFingerprint:
        ckpt_fp = self.get_checkpoint_fingerprint()
        raw_identity = "|".join(
            [
                f"variant={self.variant}",
                f"layer={self.embedding_layer}",
                f"ver={self.EMBEDDING_VERSION}",
                f"dim={self.expected_dimension}",
                f"res={self.INPUT_RESOLUTION}",
                f"prep={self.preprocessing_name}",
                "norm=l2",
                f"ckpt={ckpt_fp}",
            ]
        )
        fp_hash = hashlib.sha256(raw_identity.encode("utf-8")).hexdigest()[:24]
        return VisualEmbeddingFingerprint(
            model_variant=self.variant,
            embedding_layer=self.embedding_layer,
            embedding_version=self.EMBEDDING_VERSION,
            embedding_dim=self.expected_dimension,
            input_resolution=self.INPUT_RESOLUTION,
            preprocessing=self.preprocessing_name,
            normalization="l2",
            checkpoint_fingerprint=ckpt_fp,
            fingerprint_hash=fp_hash,
        )

    def _validate_and_normalize_batch(self, arr: np.ndarray) -> np.ndarray:
        if arr.ndim != 2 or arr.shape[1] != self.expected_dimension:
            raise VisualEmbeddingError(
                f"Invalid embedding shape {arr.shape}; expected (*, {self.expected_dimension})."
            )
        if not np.all(np.isfinite(arr)):
            raise VisualEmbeddingError("Embedding contains NaN or infinite values.")

        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        if np.any(norms <= 1e-8):
            raise VisualEmbeddingError("Embedding vector has zero magnitude and cannot be normalized.")

        return (arr / norms).astype(np.float32)

    def _extract_tensor_embeddings(self, model, batch_tensor: torch.Tensor) -> np.ndarray:
        lock = self.model_service.get_model_lock(self.variant)
        with lock:
            model.eval()
            with torch.inference_mode():
                if self.embedding_layer == "cbam_pooled":
                    feats = model._forward_cbam_pooled(batch_tensor)
                    feats = F.normalize(feats, p=2, dim=1)
                else:
                    feats = model.extract_embedding(batch_tensor, normalize=True)
                raw = feats.detach().cpu().numpy().astype(np.float32)
        return self._validate_and_normalize_batch(raw)

    def embed_preprocessed_tensor(
        self,
        tensor: torch.Tensor,
        auto_load: bool = True,
    ) -> VisualEmbeddingResult:
        """Extract normalized embedding from a tensor already preprocessed for inference."""
        if tensor.ndim != 4 or tensor.shape[0] != 1 or tensor.shape[2:] != (224, 224):
            raise VisualEmbeddingError(
                f"Expected preprocessed tensor shape (1, 3, 224, 224), got {tuple(tensor.shape)}."
            )
        model = self.model_service.get_or_load_model(variant=self.variant, auto_load=auto_load)
        batch_vecs = self._extract_tensor_embeddings(
            model,
            tensor.to(self.model_service.device),
        )
        return VisualEmbeddingResult(
            vector=batch_vecs[0],
            dimension=self.expected_dimension,
            fingerprint=self.get_fingerprint(),
            device=str(self.model_service.device),
        )

    def embed_image(self, image: Image.Image, auto_load: bool = True) -> VisualEmbeddingResult:
        """Validate model readiness, preprocess image, and return normalized embedding."""
        tensor = self.model_service.preprocess_for_inference(
            image,
            use_ben_graham=self.use_ben_graham,
        )
        return self.embed_preprocessed_tensor(tensor, auto_load=auto_load)

    def embed_images_batch(
        self,
        images: Sequence[Image.Image],
        batch_size: int = 16,
        auto_load: bool = True,
    ) -> np.ndarray:
        """Extract normalized `(N, D)` embeddings in bounded batches for indexing."""
        if not images:
            return np.zeros((0, self.expected_dimension), dtype=np.float32)

        model = self.model_service.get_or_load_model(variant=self.variant, auto_load=auto_load)
        outputs: List[np.ndarray] = []
        for start in range(0, len(images), max(1, batch_size)):
            chunk_imgs = images[start : start + max(1, batch_size)]
            tensors = [
                self.model_service.preprocess_for_inference(im, use_ben_graham=self.use_ben_graham)
                for im in chunk_imgs
            ]
            batch_tensor = torch.cat(tensors, dim=0)
            outputs.append(self._extract_tensor_embeddings(model, batch_tensor))
        return np.vstack(outputs).astype(np.float32)
