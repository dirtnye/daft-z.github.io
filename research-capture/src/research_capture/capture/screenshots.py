from __future__ import annotations
import base64
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


class ScreenshotDaemon(threading.Thread):
    def __init__(self, interval_seconds: int, output_dir: Path):
        super().__init__(daemon=True)
        self.interval = interval_seconds
        self.output_dir = output_dir
        self._stop_event = threading.Event()

    def run(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        while not self._stop_event.is_set():
            self._capture()
            self._prune()
            self._stop_event.wait(self.interval)

    def stop(self) -> None:
        self._stop_event.set()

    def _capture(self) -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.output_dir / f"{ts}.png"
        try:
            subprocess.run(
                ["screencapture", "-x", str(path)],
                check=True,
                capture_output=True,
                timeout=10,
            )
        except Exception:
            pass

    def _prune(self) -> None:
        cutoff = datetime.now() - timedelta(hours=2)
        for f in self.output_dir.glob("*.png"):
            try:
                ts = datetime.strptime(f.stem, "%Y%m%d_%H%M%S")
                if ts < cutoff:
                    f.unlink(missing_ok=True)
            except ValueError:
                pass


def get_screenshots_for_window(
    output_dir: Path,
    since_dt: datetime,
    until_dt: datetime,
    max_count: int = 10,
) -> list[Path]:
    results = []
    for f in sorted(output_dir.glob("*.png")):
        try:
            ts = datetime.strptime(f.stem, "%Y%m%d_%H%M%S")
            ts = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts
        except ValueError:
            continue
        _since = since_dt.replace(tzinfo=timezone.utc) if since_dt.tzinfo is None else since_dt
        _until = until_dt.replace(tzinfo=timezone.utc) if until_dt.tzinfo is None else until_dt
        if _since <= ts <= _until:
            results.append(f)
    return results[-max_count:]


def screenshot_to_base64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()
