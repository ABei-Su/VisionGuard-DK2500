from pathlib import Path
import importlib.util
import sys


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "test_openvino_yolo.py"


def load_script_module():
    spec = importlib.util.spec_from_file_location("test_openvino_yolo_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_openvino_yolo_helpers_import_without_hardware_or_openvino() -> None:
    module = load_script_module()
    assert module.COCO_CLASSES
    assert module.COCO_CLASSES[0] == "person"
    assert module.COCO_CLASSES[1] == "bicycle"
    assert module.COCO_CLASSES[2] == "car"
    assert module.COCO_CLASSES[3] == "motorcycle"
    assert module.display_available
    assert module.letterbox
    assert module.normalize_yolo_output
    assert module.postprocess_yolov8
    assert module.non_max_suppression
    assert module.draw_detections
