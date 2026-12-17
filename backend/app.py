from __future__ import annotations

import base64
import io
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool
from torchvision import models

ROOT = Path(__file__).resolve().parent.parent
CHECKPOINT = ROOT / "outputs" / "final_model.pt"
SUMMARY = ROOT / "outputs" / "results_summary.json"
FRONTEND_DIST = ROOT / "frontend" / "dist"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
IMG_SIZE = 224
DEFAULT_TAU = 0.06


class GradCAM:
    """Minimal Grad-CAM using forward/backward hooks."""

    def __init__(self, model: nn.Module, target_layer: nn.Module) -> None:
        self.model = model
        self.acts: torch.Tensor | None = None
        self.grads: torch.Tensor | None = None
        target_layer.register_forward_hook(self._forward)
        target_layer.register_full_backward_hook(self._backward)

    def _forward(self, _m: nn.Module, _i: Any, output: torch.Tensor) -> None:
        self.acts = output.detach()

    def _backward(self, _m: nn.Module, _gi: Any, grad_output: tuple[torch.Tensor, ...]) -> None:
        self.grads = grad_output[0].detach()

    def __call__(self, x: torch.Tensor, class_idx: torch.Tensor) -> np.ndarray:
        self.model.eval()
        self.model.zero_grad(set_to_none=True)
        logits = self.model(x)
        logits.gather(1, class_idx.view(-1, 1)).sum().backward()
        assert self.grads is not None and self.acts is not None
        weights = self.grads.mean(dim=(2, 3), keepdim=True)
        cam = F.relu((weights * self.acts).sum(1))[0]
        cam = F.interpolate(cam[None, None], size=x.shape[2:], mode="bilinear", align_corners=False)[0, 0]
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        return cam.detach().cpu().numpy()


class InferenceService:
    def __init__(self, checkpoint_path: Path = CHECKPOINT) -> None:
        self.lock = threading.Lock()
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        if not checkpoint_path.exists():
            raise FileNotFoundError(f"Model checkpoint not found: {checkpoint_path}")
        ckpt = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
        self.classes: list[str] = list(ckpt["classes"])
        self.mean: list[float] = list(ckpt.get("mean", [0.485, 0.456, 0.406]))
        self.std: list[float] = list(ckpt.get("std", [0.229, 0.224, 0.225]))
        self.final_tag: str = ckpt.get("final_tag", "MobileNetV3 (transfer)")
        self.arch: str = ckpt.get("arch", "mobilenet_v3_small")
        self.img_size: int = int(ckpt.get("img_size", IMG_SIZE))

        if self.arch == "mobilenet_v3_small":
            model = models.mobilenet_v3_small(weights=None)
            model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(self.classes))
            self.cam_layer = model.features[-1]
        else:
            model = nn.Sequential()
            raise ValueError(f"Unsupported checkpoint architecture: {self.arch}")

        model.load_state_dict(ckpt["state_dict"])
        self.model = model.to(self.device).eval()
        self.params_m = round(sum(p.numel() for p in self.model.parameters()) / 1e6, 3)
        self.gradcam: GradCAM | None = GradCAM(self.model, self.cam_layer) if self.arch == "mobilenet_v3_small" else None
        self.tau = DEFAULT_TAU
        if SUMMARY.exists():
            import json

            summary = json.loads(SUMMARY.read_text())
            self.tau = float(summary.get("threshold", {}).get("tau_star_selected_on_val", DEFAULT_TAU))
            self.final_tag = summary.get("final_model_tag", self.final_tag)
        with torch.no_grad():
            self.model(torch.zeros(1, 3, self.img_size, self.img_size, device=self.device))

    def preprocess(self, image: Image.Image) -> torch.Tensor:
        im = image.convert("RGB").resize((self.img_size, self.img_size), Image.Resampling.BILINEAR)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        arr = (arr - np.asarray(self.mean, dtype=np.float32)) / np.asarray(self.std, dtype=np.float32)
        x = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
        return x.to(self.device)

    def _overlay(self, image: Image.Image, cam: np.ndarray) -> str:
        base = np.asarray(image.convert("RGB").resize((self.img_size, self.img_size), Image.Resampling.BILINEAR), dtype=np.float32)
        c = np.clip(cam, 0.0, 1.0)
        r = np.clip(1.5 - np.abs(4.0 * c - 3.0), 0.0, 1.0)
        g = np.clip(1.5 - np.abs(4.0 * c - 2.0), 0.0, 1.0)
        b = np.clip(1.5 - np.abs(4.0 * c - 1.0), 0.0, 1.0)
        heat = np.stack([r, g, b], axis=-1) * 255.0
        overlay = np.clip(0.52 * base + 0.48 * heat, 0, 255).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(overlay).save(buf, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    def predict(self, image: Image.Image, gradcam: bool = True, threshold: float | None = None) -> dict[str, Any]:
        tau = self.tau if threshold is None else max(0.0, min(1.0, float(threshold)))
        with self.lock, torch.set_grad_enabled(gradcam):
            t0 = time.perf_counter()
            x = self.preprocess(image)
            with torch.no_grad():
                logits = self.model(x)
            probs = torch.softmax(logits, dim=1)[0].detach().cpu().numpy()
            pred_idx = int(probs.argmax())
            predict_ms = (time.perf_counter() - t0) * 1000.0
            cam_b64 = None
            gradcam_ms = None
            if gradcam and self.gradcam is not None:
                t1 = time.perf_counter()
                try:
                    cam = self.gradcam(x, torch.tensor([pred_idx], device=self.device))
                    cam_b64 = self._overlay(image, cam)
                except Exception:
                    cam_b64 = None
                gradcam_ms = (time.perf_counter() - t1) * 1000.0

        normal_i = self.classes.index("defect free")
        p_defect = float(1.0 - probs[normal_i])
        decision = "REJECT" if p_defect >= tau else "PASS"
        order = np.argsort(-probs)
        top3 = [
            {"label": self.classes[int(i)], "probability": round(float(probs[int(i)]), 5)}
            for i in order[:3]
        ]
        return {
            "model": self.final_tag,
            "architecture": self.arch,
            "params_m": self.params_m,
            "predicted_class": self.classes[pred_idx],
            "confidence": round(float(probs[pred_idx]), 5),
            "defect_probability": round(p_defect, 5),
            "threshold": round(tau, 4),
            "decision": decision,
            "top_k": top3,
            "latency_ms": round(predict_ms, 2),
            "gradcam_ms": None if gradcam_ms is None else round(gradcam_ms, 2),
            "gradcam_png": cam_b64,
        }


service: InferenceService | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global service
    if service is None:
        service = InferenceService()
    yield


app = FastAPI(
    title="Fabric Defect Detection API",
    version="1.0.0",
    description="Inference API for the selected MobileNetV3-Small fabric defect classifier.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_service() -> InferenceService:
    global service
    if service is None:
        service = InferenceService()
    return service


@app.get("/api/health")
def health() -> dict[str, Any]:
    svc = get_service()
    return {
        "status": "ok",
        "model": svc.final_tag,
        "architecture": svc.arch,
        "params_m": svc.params_m,
        "device": str(svc.device),
        "classes": svc.classes,
        "threshold": svc.tau,
        "checkpoint": str(CHECKPOINT.relative_to(ROOT)),
    }


@app.post("/api/predict")
async def predict(
    file: UploadFile = File(...),
    gradcam: bool = Form(True),
    threshold: float | None = Form(None),
) -> dict[str, Any]:
    if file.content_type and not file.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Please upload an image file (JPG, PNG, WebP...).")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image is too large (maximum 12 MB).")
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            image = im.convert("RGB")
            width, height = image.size
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="Could not decode image. Supported formats: JPG, PNG, WebP, BMP.")

    svc = get_service()
    try:
        result = await run_in_threadpool(svc.predict, image, gradcam, threshold)
    except Exception as exc:  # pragma: no cover - defensive
        raise HTTPException(status_code=500, detail=f"Inference failed: {exc}") from exc
    result["image"] = {"filename": file.filename or "upload", "width": width, "height": height}
    return result


if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
