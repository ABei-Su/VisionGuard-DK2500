from __future__ import annotations

from typing import Any, Dict, List


def live_pipeline() -> List[Dict[str, Any]]:
    return [
        stage("raw_sensors", "Raw Sensors", "cameras / LiDAR / H30 / G60 / YOLO runtime", "display only"),
        stage("adapters", "Adapters", "existing RC8/RC9 adapters", "unchanged"),
        stage("async_runtime", "Async Runtime", "latest snapshot cache", "no control side effects"),
        stage("fusion", "Fusion", "existing risk/fusion logic", "unchanged"),
        stage("ui_web", "UI / Web", "product console and dashboard", "display layer"),
        stage("recording_reports", "Recording / Reports", "datasets, screenshots, reports", "truthfulness flags"),
    ]


def dataset_pipeline() -> List[Dict[str, Any]]:
    return [
        stage("capture", "Capture", "RC9/RC10 dataset sessions", "data only"),
        stage("pseudo_label", "Pseudo Label", "YOLO detections", "not human truth review"),
        stage("review", "Human Review", "labels_review.csv", "needs accepted human labels"),
        stage("export", "YOLO Export", "train/val scaffold", "does not train"),
        stage("training", "Training Readiness", "blocked without GT", "custom_model_trained=NO"),
        stage("evaluation", "Eval Readiness", "blocked without GT", "offline evaluation report demo reference"),
    ]


def stage(key: str, title: str, detail: str, truth: str) -> Dict[str, Any]:
    return {"key": key, "title": title, "detail": detail, "truth": truth}

