from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visionguard.lidar.mock_lidar import generate_mock_scan, summarize_scan
from visionguard.lidar.tmini_plus import TMiniPlusLidar


def test_mock_lidar_generates_scan_and_summary() -> None:
    scan = generate_mock_scan("front_obstacle", elapsed_s=1.0)
    summary = summarize_scan(scan)
    assert len(scan.points) >= 360
    assert summary.valid_points > 0
    assert summary.nearest_distance_m is not None
    assert summary.front_min_m is not None
    assert summary.nearest_distance_m <= summary.front_min_m + 0.5


def test_tmini_plus_mock_read_scan() -> None:
    lidar = TMiniPlusLidar(mode="mock", scenario="rear_approaching")
    lidar.open()
    scan = lidar.read_scan()
    summary = lidar.summarize_scan(scan)
    assert lidar.is_open()
    assert summary.rear_min_m is not None
    lidar.close()



def test_lidar_cross_zero_front_sector() -> None:
    from visionguard.lidar.types import LidarPoint, LidarScan
    scan = LidarScan(timestamp=1.0, points=[LidarPoint(350.0, 0.8, 90, True), LidarPoint(10.0, 1.1, 90, True), LidarPoint(90.0, 5.0, 90, True)])
    summary = summarize_scan(scan)
    assert summary.front_min_m == 0.8
    assert summary.nearest_zone == "front"


def test_lidar_angle_offset_affects_nearest_zone() -> None:
    from visionguard.lidar.types import LidarPoint, LidarScan
    scan = LidarScan(timestamp=1.0, points=[LidarPoint(0.0, 0.7, 90, True), LidarPoint(90.0, 5.0, 90, True)])
    summary = summarize_scan(scan, angle_offset_deg=90.0)
    assert summary.nearest_zone == "left"
    assert summary.left_min_m == 0.7


def test_invalid_and_noisy_points_are_filtered() -> None:
    from math import inf, nan
    from visionguard.lidar.types import LidarPoint, LidarScan
    scan = LidarScan(timestamp=1.0, points=[LidarPoint(0, -1.0, 90, True), LidarPoint(1, nan, 90, True), LidarPoint(2, inf, 90, True), LidarPoint(3, 99.0, 90, True), LidarPoint(4, 1.2, 90, True)])
    summary = summarize_scan(scan, max_distance_m=12.0)
    assert summary.valid_points == 1
    assert summary.invalid_points == 4
    assert summary.nearest_distance_m == 1.2


def test_noisy_and_partial_occlusion_do_not_crash() -> None:
    for scenario in ("noisy_lidar", "partial_occlusion", "close_all_around"):
        scan = generate_mock_scan(scenario, elapsed_s=2.0, seed=42)
        summary = summarize_scan(scan)
        assert summary.valid_points >= 0
        assert 0.0 <= summary.coverage_ratio <= 1.0
