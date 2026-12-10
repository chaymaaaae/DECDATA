"""Analyze real photos with configured YOLO weights, or use known SVG fixtures."""

import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from ..evidence import Issue, item
from ..intake import Attachment

SVG = {
    "damage-left-side.svg": ("left-side-damage", "front_left_door", 12, [465, 280, 620, 395]),
    "damage-front-bumper.svg": ("front-bumper-clear", "front_bumper", 11, None),
    "damage-rear-view.svg": ("rear-view-clear", "rear", 11, None),
}


class ImageExtractor:
    def __init__(self, fixture_dir: Path, weights: Path | None = None, threshold: float = 0.25, *, imgsz: int = 640):
        self.fixture_dir = fixture_dir
        self.weights = weights
        self.threshold = threshold
        self.imgsz = imgsz
        self.model = None

    def extract(self, attachment: Attachment) -> tuple[list[dict], list[Issue]]:
        path, ref = attachment.path, attachment.source_ref
        if path.suffix.lower() == ".svg":
            try:
                uploaded = path.read_bytes()
                fixture = next(((name, value) for name, value in SVG.items()
                                if (self.fixture_dir / name).is_file()
                                and uploaded == (self.fixture_dir / name).read_bytes()), None)
                if fixture:
                    _, (key, zone, line, bbox) = fixture
                    attrs = {"image_id": path.name, "zone": zone, "severity": "unknown",
                             "observation_method": "synthetic_fixture_annotation"}
                    if bbox:
                        attrs["bbox_xyxy"] = bbox
                    claim = (f"The synthetic illustration marks damage at {zone}." if bbox else
                             f"The synthetic illustration depicts no visible damage at {zone}.")
                    return [item(f"ev-image-{key}", "image", f"{ref}#L{line}", claim, attrs)], []
            except OSError:
                return [], [Issue("low_quality", ref, "cannot read SVG fixture")]
            return [], [Issue("invalid_input", ref, "only the shipped synthetic SVG fixtures are supported")]

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path) as source:
                    photo = source.convert("RGB")
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            return [], [Issue("low_quality", ref, "cannot decode photo")]
        if not self.weights or not self.weights.is_file():
            return [], [Issue("extraction_failed", ref, "configure local damage detector weights with --weights")]
        try:
            if self.model is None:
                from ultralytics import YOLO

                self.model = YOLO(str(self.weights), task="detect")
            result = self.model.predict(photo, conf=self.threshold, imgsz=self.imgsz, verbose=False)[0]
            boxes = result.boxes
            entries = []
            for i, (bbox, score, label) in enumerate(zip(boxes.xyxy.tolist(), boxes.conf.tolist(), boxes.cls.tolist()), 1):
                category = result.names[int(label)]
                entries.append(item(f"ev-image-{attachment.index}-damage-{i}", "image", f"{ref}#detection-{i}",
                                    f"The damage detector predicts {category} in the recorded image region.",
                                    {"image_id": path.name, "damage_type": category, "bbox_xyxy": bbox,
                                     "severity": "unknown", "observation_method": "yolo_detection",
                                      "model_weights": self.weights.name, "inference_imgsz": self.imgsz}, confidence=score))
            if entries:
                return entries, []
            return [], [Issue("needs_human_review", ref, "no detections at threshold; damage status remains unknown")]
        except Exception as exc:  # Third-party model failures should not erase other evidence.
            return [], [Issue("extraction_failed", ref, f"photo inference failed ({type(exc).__name__})")]
