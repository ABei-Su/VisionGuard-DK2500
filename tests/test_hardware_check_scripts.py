from pathlib import Path
import importlib.util
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [
    "scripts/check_i2c_devices.py",
    "scripts/check_uart_devices.py",
    "scripts/check_next_hardware_ready.py",
    "scripts/check_usb_topology.py",
]


def _load_script(rel: str):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(path.stem + "_module", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_hardware_check_scripts_import() -> None:
    for rel in SCRIPTS:
        module = _load_script(rel)
        assert hasattr(module, "main")


def test_missing_platform_modules_fail_before_hardware_access(monkeypatch, capsys):
    for dependency, script in [
        ("grp", "scripts/check_next_hardware_ready.py"),
        ("resource", "scripts/visionguard_rc9_stability_test.py"),
    ]:
        with monkeypatch.context() as context:
            context.setitem(sys.modules, dependency, None)
            module = _load_script(script)
            context.setattr(sys, "argv", [script])
            assert module.main() == 1
            assert dependency in capsys.readouterr().err
