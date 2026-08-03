from pathlib import Path
import importlib.util
import sys

ROOT = Path(__file__).resolve().parents[1]


def _load_script(rel: str):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(path.stem + "_module", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_status_report_imports() -> None:
    module = _load_script("scripts/visionguard_status_report.py")
    assert module.ROOT == ROOT
    assert hasattr(module, "main")
    assert hasattr(module, "Reporter")
