from __future__ import annotations

from dataclasses import dataclass, field

from visionguard.perception.detection_tracker import bbox_iou


@dataclass
class QualityDecision:
    keep: bool
    score: float
    reasons: list[str] = field(default_factory=list)


class PseudoLabelQualityFilter:
    def __init__(self, *, keep_score: float = 60.0, min_track_hits: int = 2, lidar_bonus: float = 12.0) -> None:
        self.keep_score = float(keep_score)
        self.min_track_hits = int(min_track_hits)
        self.lidar_bonus = float(lidar_bonus)

    def score_label(self, label: dict, *, track_hits: int = 1, lidar_consistent: bool = False) -> QualityDecision:
        score = float(label.get("confidence", 0.0)) * 100.0
        reasons: list[str] = [f"conf={score:.1f}"]
        if track_hits >= self.min_track_hits:
            score += 18.0
            reasons.append(f"temporal_hits={track_hits}")
        else:
            score -= 15.0
            reasons.append("not_temporally_stable")
        if lidar_consistent:
            score += self.lidar_bonus
            reasons.append("lidar_consistent")
        if str(label.get("class_name")) in {"person", "bicycle", "motorcycle", "car", "bus", "truck"}:
            score += 6.0
            reasons.append("high_risk_class")
        score = max(0.0, min(100.0, score))
        keep = score >= self.keep_score
        if not keep:
            reasons.append("below_keep_score")
        return QualityDecision(keep=keep, score=score, reasons=reasons)


def match_track_hits(labels: list[dict], previous: list[dict], *, iou_threshold: float = 0.35) -> list[int]:
    hits: list[int] = []
    for label in labels:
        label_box = tuple(float(v) for v in label.get("bbox_xyxy", (0, 0, 0, 0)))
        count = 1
        for prev in previous:
            if prev.get("class_name") != label.get("class_name"):
                continue
            prev_box = tuple(float(v) for v in prev.get("bbox_xyxy", (0, 0, 0, 0)))
            if bbox_iou(label_box, prev_box) >= iou_threshold:
                count += 1
                break
        hits.append(count)
    return hits

