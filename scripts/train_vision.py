"""Prepare a small, reproducible VehiDE subset and optionally train YOLO11n."""

import argparse
import json
import random
from pathlib import Path

from PIL import Image

CLASSES = ("mat_bo_phan", "rach", "mop_lom", "tray_son", "vo_kinh", "thung", "be_den")


def export_split(records, names, paths, output, split):
    image_dir = output / "images" / split
    label_dir = output / "labels" / split
    image_dir.mkdir(parents=True)
    label_dir.mkdir(parents=True)
    counts = dict.fromkeys(CLASSES, 0)
    for name in names:
        image = paths[name]
        with Image.open(image) as source:
            width, height = source.size
        rows = []
        for region in records[name]["regions"]:
            xs, ys = region["all_x"], region["all_y"]
            label = region["class"]
            if len(xs) != len(ys) or len(xs) < 3:
                raise ValueError(f"invalid polygon in {name}")
            left, right = max(0, min(xs)), min(width, max(xs))
            top, bottom = max(0, min(ys)), min(height, max(ys))
            if right <= left or bottom <= top:
                continue
            box = ((left + right) / (2 * width), (top + bottom) / (2 * height),
                   (right - left) / width, (bottom - top) / height)
            rows.append(f"{CLASSES.index(label)} " + " ".join(f"{v:.8f}" for v in box))
            counts[label] += 1
        (image_dir / image.name).symlink_to(image.resolve())
        (label_dir / f"{image.stem}.txt").write_text("\n".join(rows) + ("\n" if rows else ""), encoding="utf-8")
    print(f"{split}: {len(names)} images; box counts {counts}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/vehide"))
    parser.add_argument("--output", type=Path, default=Path("data/raw/vehide-yolo"))
    parser.add_argument("--train-size", type=int, default=500)
    parser.add_argument("--val-size", type=int, default=100)
    parser.add_argument("--test-size", type=int, default=150)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--device", help="For example, 0 for CUDA, mps for Apple Silicon, or cpu")
    parser.add_argument("--weights", default="yolo11n.pt")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if min(args.train_size, args.val_size, args.test_size, args.epochs, args.imgsz) <= 0:
        parser.error("sizes and epochs must be positive")
    output = args.output.resolve()
    if output.exists():
        parser.error("--output must be a new directory")
    train = json.loads((args.dataset / "0Train_via_annos.json").read_text(encoding="utf-8"))
    holdout = json.loads((args.dataset / "0Val_via_annos.json").read_text(encoding="utf-8"))
    if train.keys() & holdout.keys():
        parser.error("annotated filenames overlap across official splits")
    if args.train_size + args.val_size > len(train) or args.test_size > len(holdout):
        parser.error("the requested subset exceeds the dataset")
    rng = random.Random(42)
    dev = rng.sample(sorted(train), args.train_size + args.val_size)
    test = rng.sample(sorted(holdout), args.test_size)
    train_paths = {p.name: p for p in (args.dataset / "image").rglob("*") if p.is_file()}
    holdout_paths = {p.name: p for p in (args.dataset / "validation").rglob("*") if p.is_file()}
    export_split(train, dev[:args.train_size], train_paths, output, "train")
    export_split(train, dev[args.train_size:], train_paths, output, "val")
    export_split(holdout, test, holdout_paths, output, "test")
    config = output / "data.yaml"
    config.write_text(f"path: {json.dumps(str(output))}\ntrain: images/train\nval: images/val\n"
                      f"test: images/test\nnames: {json.dumps(CLASSES)}\n", encoding="utf-8")
    print(f"Dataset configuration: {config}")
    if not args.prepare_only:
        from ultralytics import YOLO

        model = YOLO(args.weights)
        model.train(data=str(config), epochs=args.epochs, imgsz=args.imgsz, device=args.device,
                    batch=8, workers=0, seed=42, project=str(output), name="detector")
        print(f"Trained weights: {output / 'detector/weights/best.pt'}")


if __name__ == "__main__":
    main()
