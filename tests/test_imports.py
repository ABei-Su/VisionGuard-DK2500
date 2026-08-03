from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_imports() -> None:
    import visionguard
    from visionguard.camera.usb_camera import USBCamera, open_configured_cameras
    from visionguard.config import load_config
    from visionguard.fusion.risk_fusion import RiskFusion
    from visionguard.fusion.ttc import compute_ttc, estimate_relative_speed
    from visionguard.hud.hud_display import HUDDisplay
    from visionguard.imu.bno080 import BNO080
    from visionguard.radar.ld2410b import LD2410B
    from visionguard.tof.sdam_tof import SDAMToF, crc16_modbus
    from visionguard.types import CameraFrame, Detection, ImuData, RadarData, SystemState, TofData, VoiceCommand
    from visionguard.voice.voice_module import VoiceModule
    from visionguard.yolo.openvino_yolo import OpenVINOYOLO

    config = load_config()
    assert visionguard.__version__
    assert USBCamera("front_main", config["cameras"]["front_main"], mock=True)
    assert open_configured_cameras
    assert BNO080(config["imu"], mock=True)
    assert SDAMToF(config["tof"], mock=True)
    assert LD2410B(config["radar"], mock=True)
    assert VoiceModule(config["voice"], mock=True)
    assert OpenVINOYOLO(config["yolo"], mock=True)
    assert RiskFusion(config["fusion"])
    assert HUDDisplay(config["hud"], mock=True)
    assert crc16_modbus(b"123456789") == 0x4B37
    assert estimate_relative_speed(2.0, 1.0, 0.5) == 2.0
    assert compute_ttc(4.0, 2.0) == 2.0
    assert CameraFrame and ImuData and TofData and RadarData and VoiceCommand and Detection and SystemState
