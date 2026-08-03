from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def test_record_mock_demo_short_video(tmp_path: Path) -> None:
    output = tmp_path / "short_mock_demo.mp4"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "record_mock_demo.py"),
            "--duration",
            "0.5",
            "--fps",
            "5",
            "--width",
            "640",
            "--height",
            "360",
            "--output",
            str(output),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert output.exists()
    assert output.stat().st_size > 0
