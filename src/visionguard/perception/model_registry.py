from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ModelInfo:
    path: Path | None
    labels_path: Path | None = None
    model_kind: str = "COCO_BASELINE"
    custom_loaded: bool = False
    description: str = "COCO BASELINE"


def resolve_model(model_arg: str | None, *, root: str | Path | None = None) -> ModelInfo:
    project_root = Path(root or Path.cwd())
    if model_arg:
        path = Path(model_arg)
        if not path.is_absolute():
            path = project_root / path
        labels = _labels_for(path)
        baseline = _is_coco_baseline(path, project_root)
        return ModelInfo(
            path=path if path.exists() else None,
            labels_path=labels,
            model_kind="COCO_BASELINE" if baseline else "CUSTOM_MODEL",
            custom_loaded=not baseline and path.exists(),
            description="COCO BASELINE" if baseline else "CUSTOM MODEL",
        )

    exact = project_root / "models" / "yolov8n_openvino_model" / "yolov8n.xml"
    candidates = [exact]
    candidates.extend(sorted((project_root / "models").glob("**/*.xml")))
    candidates.extend(sorted((project_root / "models").glob("**/*.onnx")))
    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if candidate.exists():
            return ModelInfo(candidate, _labels_for(candidate), "COCO_BASELINE", False, "COCO BASELINE")
    return ModelInfo(None, None, "MISSING", False, "MODEL MISSING")


def _labels_for(path: Path) -> Path | None:
    for name in ("metadata.yaml", "labels.txt", "classes.txt", "coco.names"):
        candidate = path.parent / name
        if candidate.exists():
            return candidate
    return None


def _is_coco_baseline(path: Path, root: Path) -> bool:
    baseline = (root / "models" / "yolov8n_openvino_model" / "yolov8n.xml").resolve()
    try:
        return path.resolve() == baseline
    except Exception:
        return False

