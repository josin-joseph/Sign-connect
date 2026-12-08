"""Independent HTTP inference API for Module 4 static recognition."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .features import FEATURE_COUNT, FEATURE_VERSION
from .predictor import StaticPredictor


AI_ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="Sign Connect ISL Recognition", version="1.0.0")
predictor: StaticPredictor | None = None


class PredictRequest(BaseModel):
    feature_version: str
    features: list[float] = Field(min_length=FEATURE_COUNT, max_length=FEATURE_COUNT)
    timestamp_ms: int = Field(ge=0)


@app.on_event("startup")
def load_model() -> None:
    global predictor
    path = Path(os.getenv("ISL_STATIC_MODEL_PATH", AI_ROOT / "models/static/baseline.joblib"))
    try:
        threshold = os.getenv("ISL_UNKNOWN_THRESHOLD")
        predictor = StaticPredictor(path, float(threshold) if threshold is not None else None)
    except FileNotFoundError:
        predictor = None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ready" if predictor else "model_unavailable", "feature_version": FEATURE_VERSION}


@app.post("/predict")
def predict(request: PredictRequest) -> dict:
    if request.feature_version != FEATURE_VERSION:
        raise HTTPException(status_code=400, detail="Unsupported feature_version")
    if predictor is None:
        raise HTTPException(status_code=503, detail="No trained static model is installed")
    try:
        return predictor.predict(request.features, request.timestamp_ms)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
