from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_tmini_plus_imports() -> None:
    from visionguard.lidar.tmini_plus import TMiniPlusLidar
    from visionguard.lidar.types import LidarPoint, LidarScan, LidarSectorSummary

    assert TMiniPlusLidar is not None
    assert LidarPoint is not None
    assert LidarScan is not None
    assert LidarSectorSummary is not None
