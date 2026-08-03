from __future__ import annotations

from visionguard.perception.class_filter import ClassFilter
from visionguard.perception.detection_types import TrackedDetection
from visionguard.types import Detection


class DetectionTracker:
    def __init__(
        self,
        *,
        camera_key: str,
        class_filter: ClassFilter,
        min_hits: int = 2,
        timeout_s: float = 1.0,
        iou_threshold: float = 0.30,
    ) -> None:
        self.camera_key = camera_key
        self.class_filter = class_filter
        self.min_hits = max(1, int(min_hits))
        self.timeout_s = max(0.1, float(timeout_s))
        self.iou_threshold = float(iou_threshold)
        self._next_id = 1
        self._tracks: list[TrackedDetection] = []

    def update(
        self,
        detections: list[Detection],
        *,
        now_s: float,
        frame_shape: tuple[int, int] | None = None,
    ) -> list[TrackedDetection]:
        frame_h = int(frame_shape[0]) if frame_shape else 1
        frame_w = int(frame_shape[1]) if frame_shape else 1
        self._tracks = [track for track in self._tracks if now_s - track.last_seen_time <= self.timeout_s]
        unmatched = list(range(len(self._tracks)))

        for det in sorted(detections, key=lambda item: item.confidence, reverse=True):
            best_index: int | None = None
            best_iou = 0.0
            for idx in unmatched:
                track = self._tracks[idx]
                if track.class_name != det.class_name:
                    continue
                iou = bbox_iou(track.bbox_xyxy, det.bbox_xyxy)
                if iou > best_iou:
                    best_iou = iou
                    best_index = idx
            if best_index is not None and best_iou >= self.iou_threshold:
                track = self._tracks[best_index]
                track.confidence = float(max(track.confidence * 0.35 + det.confidence * 0.65, det.confidence))
                track.x1 = float(det.x1)
                track.y1 = float(det.y1)
                track.x2 = float(det.x2)
                track.y2 = float(det.y2)
                track.last_seen_time = now_s
                track.hits += 1
                track.stable = track.hits >= self.min_hits
                track.frame_width = frame_w
                track.frame_height = frame_h
                track.risk_level = self.class_filter.risk_level(det.class_name)
                unmatched.remove(best_index)
                continue

            self._tracks.append(
                TrackedDetection(
                    track_id=self._next_id,
                    camera_key=self.camera_key,
                    class_id=det.class_id,
                    class_name=det.class_name,
                    confidence=float(det.confidence),
                    x1=float(det.x1),
                    y1=float(det.y1),
                    x2=float(det.x2),
                    y2=float(det.y2),
                    first_seen_time=now_s,
                    last_seen_time=now_s,
                    hits=1,
                    stable=self.min_hits <= 1,
                    frame_width=frame_w,
                    frame_height=frame_h,
                    risk_level=self.class_filter.risk_level(det.class_name),
                )
            )
            self._next_id += 1

        self._tracks = [track for track in self._tracks if now_s - track.last_seen_time <= self.timeout_s]
        self._tracks.sort(key=lambda track: (track.stable, track.hits, track.confidence), reverse=True)
        return list(self._tracks)

    def stable_tracks(self) -> list[TrackedDetection]:
        return [track for track in self._tracks if track.stable]


def bbox_iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)
    inter = max(0.0, inter_x2 - inter_x1) * max(0.0, inter_y2 - inter_y1)
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    if union <= 0.0:
        return 0.0
    return inter / union

