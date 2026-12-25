# PredictRX Retina — Prediction & Grad-CAM API Contract

## Endpoint

`POST /api/v1/predict`

Executes retinal image upload validation, OOD & image-quality gating, Ben Graham / CLAHE preprocessing, 5-stage ICDR Diabetic Retinopathy inference via `HybridDRPredictor` (`CNN + CBAM`), and spatial Grad-CAM heatmap + overlay generation.

---

## Request (`multipart/form-data`)

| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| `file` | `UploadFile` | Yes | — | Retinal fundus image (`.png`, `.jpg`, `.jpeg`, `.bmp`, `.tif`, `.tiff`, `.webp`), bounded by `PREDICTRX_MAX_UPLOAD_SIZE_MB` (default `20` MB). |
| `model_variant` | `string` | No | Configured default (`efficientnet_b0`) | One of `efficientnet_b0`, `densenet121`, `resnet50`. |
| `use_ben_graham` | `boolean` | No | `true` | Apply Ben Graham local illumination normalization in preprocessing. |
| `include_gradcam` | `boolean` | No | `true` | Compute Grad-CAM heatmap and blended overlay. |
| `overlay_opacity` | `float` | No | `0.45` | Overlay blend factor in `[0.0, 1.0]`. |
| `target_class` | `integer` | No | Predicted grade | Optional ICDR grade (`0..4`) to explain with Grad-CAM instead of the top predicted class. |

---

## ICDR Grade Mapping

| Grade | Label |
|---|---|
| `0` | `No DR` |
| `1` | `Mild` |
| `2` | `Moderate` |
| `3` | `Severe` |
| `4` | `Proliferative DR` |

---

## HTTP Status Codes

| Status | Error Code | Condition |
|---|---|---|
| `200 OK` | — | Image passed quality/OOD gate and model completed inference (plus Grad-CAM when requested). |
| `400 Bad Request` | `unsupported_format`, `empty_upload`, `unsupported_model_variant`, `invalid_image` | Non-image MIME/extension, empty upload, unknown model variant, or undecodable/corrupted bytes. |
| `413 Payload Too Large` | `payload_too_large` | Uploaded file exceeds `max_upload_size_mb`. |
| `422 Unprocessable Content` | `invalid_parameters`, `invalid_dimensions`, `validation_low_quality`, `validation_ood` | Out-of-range form inputs, image below `32x32`, or failed quality / retinal OOD checks. Clinical prediction is blocked. |
| `503 Service Unavailable` | `model_not_ready`, `model_load_failed` | Trained checkpoint missing, incompatible, or failed integrity loading. Never falls back to untrained weights. |
| `500 Internal Server Error` | `gradcam_failed`, `inference_invalid_output`, `internal_error` | Unexpected runtime, numerical, or Grad-CAM error (sanitized; no stack traces or filesystem paths exposed). |

---

## Example Successful Response (`200 OK`)

```json
{
  "analysis_id": "anl_7c9a3f1e2b4d",
  "status": "completed",
  "predicted_grade": 2,
  "predicted_label": "Moderate",
  "confidence": 0.842105,
  "confidence_percentage": 84.21,
  "probabilities": [
    { "grade": 0, "label": "No DR", "probability": 0.0312, "percentage": 3.12 },
    { "grade": 1, "label": "Mild", "probability": 0.0894, "percentage": 8.94 },
    { "grade": 2, "label": "Moderate", "probability": 0.842105, "percentage": 84.21 },
    { "grade": 3, "label": "Severe", "probability": 0.0298, "percentage": 2.98 },
    { "grade": 4, "label": "Proliferative DR", "probability": 0.007495, "percentage": 0.75 }
  ],
  "validation": {
    "is_valid": true,
    "category": "valid",
    "reason": "Valid color retinal fundus photograph verified.",
    "passed_checks": [
      "image_decode",
      "contrast_std",
      "foreground_ratio",
      "rgb_channel_diff",
      "red_blue_ratio",
      "laplacian_focus"
    ],
    "failed_checks": [],
    "metrics": {
      "width": 512,
      "height": 512,
      "std": 42.18,
      "fg_ratio": 68.12,
      "channel_diff": 24.51,
      "r_b_ratio": 1.64,
      "lap_var": 112.4
    },
    "thresholds": {
      "min_contrast_std": 12.0,
      "foreground_gray_threshold": 15.0,
      "min_foreground_ratio": 0.15,
      "min_rgb_channel_diff": 8.0,
      "min_red_blue_ratio": 1.05,
      "min_laplacian_var": 4.0
    }
  },
  "image_dimensions": {
    "width": 512,
    "height": 512
  },
  "gradcam": {
    "target_class": 2,
    "target_class_label": "Moderate",
    "target_layer": "cbam_refined_features (avgpool.input)",
    "activation_shape": [1280, 7, 7],
    "heatmap_dimensions": {
      "width": 512,
      "height": 512
    },
    "overlay_opacity": 0.45,
    "heatmap_data_url": "data:image/png;base64,...",
    "overlay_data_url": "data:image/png;base64,..."
  },
  "model": {
    "variant": "efficientnet_b0",
    "architecture": "HybridDRPredictor (CNN Backbone + CBAM)",
    "device": "cpu",
    "use_ben_graham": true
  },
  "processing_duration_ms": 218.42,
  "warnings": [],
  "clinical_disclaimer": "Decision-support output only. Not a standalone clinical diagnosis; verify findings with a qualified ophthalmologist."
}
```

---

## Example Unsuccessful Responses

### Low-Quality or OOD Rejection (`422 Unprocessable Content`)

```json
{
  "detail": {
    "code": "validation_ood",
    "message": "Color profile does not match a retinal fundus photograph (expected warm red/orange retinal spectrum).",
    "validation": {
      "is_valid": false,
      "category": "ood",
      "reason": "Color profile does not match a retinal fundus photograph (expected warm red/orange retinal spectrum).",
      "passed_checks": ["image_decode", "contrast_std", "foreground_ratio", "rgb_channel_diff"],
      "failed_checks": ["red_blue_ratio"],
      "metrics": {
        "width": 256,
        "height": 256,
        "std": 36.4,
        "fg_ratio": 99.0,
        "channel_diff": 29.1,
        "r_mean": 30.0,
        "g_mean": 140.0,
        "b_mean": 220.0,
        "r_b_ratio": 0.14
      },
      "thresholds": {
        "min_contrast_std": 12.0,
        "foreground_gray_threshold": 15.0,
        "min_foreground_ratio": 0.15,
        "min_rgb_channel_diff": 8.0,
        "min_red_blue_ratio": 1.05,
        "min_laplacian_var": 4.0
      }
    }
  }
}
```

### Missing or Corrupted Model Checkpoint (`503 Service Unavailable`)

```json
{
  "detail": {
    "code": "model_not_ready",
    "message": "Trained model weights for variant 'efficientnet_b0' are unavailable. Clinical prediction cannot be performed.",
    "validation": null
  }
}
```
