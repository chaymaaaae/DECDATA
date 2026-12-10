"""Prepare VehiDE splits and optionally train YOLO11n."""

import argparse
import json
import random
from pathlib import Path

from PIL import Image

CLASSES = ("mat_bo_phan", "rach", "mop_lom", "tray_son", "vo_kinh", "thung", "be_den")
SEED = 42
BASELINE_TRAIN, BASELINE_VAL, BASELINE_TEST = 500, 100, 150


def export_split(records, names, paths, output, split):
    image_dir = output / "images" / split
    label_dir = output / "labels" / split
    image_dir.mkdir(parents=True)
    label_dir.mkdir(parents=True)
    counts = dict.fromkeys(CLASSES, 0)
    skipped_boxes = 0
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
                skipped_boxes += 1
                continue
            box = ((left + right) / (2 * width), (top + bottom) / (2 * height),
                   (right - left) / width, (bottom - top) / height)
            rows.append(f"{CLASSES.index(label)} " + " ".join(f"{v:.8f}" for v in box))
            counts[label] += 1
        (image_dir / image.name).symlink_to(image.resolve())
        (label_dir / f"{image.stem}.txt").write_text("\n".join(rows) + ("\n" if rows else ""), encoding="utf-8")
    print(f"{split}: {len(names)} images; box counts {counts}")
    if skipped_boxes:
        print(f"{split}: skipped {skipped_boxes} zero-area boxes after clipping to the image")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/vehide"))
    parser.add_argument("--output", type=Path, help="New output directory; full runs default to data/raw/vehide-yolo-full")
    parser.add_argument("--full", action="store_true", help="Use all official images, reserving the baseline validation split")
    parser.add_argument("--train-size", type=int, help="Subset only; defaults to 500")
    parser.add_argument("--val-size", type=int, help="Subset only; defaults to 100")
    parser.add_argument("--test-size", type=int, help="Subset only; defaults to 150")
    parser.add_argument("--epochs", type=int, help="Defaults to 50 for --full, otherwise 5")
    parser.add_argument("--imgsz", type=int, help="Defaults to 640 for --full, otherwise 416")
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--patience", type=int, help="Early stopping patience; defaults to 10 for --full, otherwise 100")
    parser.add_argument("--device", help="For example, 0 for CUDA, mps for Apple Silicon, or cpu")
    parser.add_argument("--weights", default="yolo11n.pt")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    sizes = (args.train_size, args.val_size, args.test_size)
    if args.full and any(size is not None for size in sizes):
        parser.error("--full cannot be combined with subset sizes")
    if any(value is not None and value <= 0 for value in (*sizes, args.epochs, args.imgsz, args.batch, args.patience)):
        parser.error("sizes, epochs, batch, and patience must be positive")
    output = (args.output or Path("data/raw/vehide-yolo-full" if args.full else "data/raw/vehide-yolo")).resolve()
    if output.exists():
        parser.error("--output must be a new directory")
    train = json.loads((args.dataset / "0Train_via_annos.json").read_text(encoding="utf-8"))
    holdout = json.loads((args.dataset / "0Val_via_annos.json").read_text(encoding="utf-8"))
    if train.keys() & holdout.keys():
        parser.error("annotated filenames overlap across official splits")
    rng = random.Random(SEED)
    if args.full:
        if len(train) < BASELINE_TRAIN + BASELINE_VAL or not holdout:
            parser.error("the dataset is too small to preserve the baseline validation split")
        # Reproduce the original 500/100 draw exactly, then train on everything
        # from the official training split except those same 100 validation images.
        val_names = rng.sample(sorted(train), BASELINE_TRAIN + BASELINE_VAL)[BASELINE_TRAIN:]
        train_names = sorted(train.keys() - set(val_names))
        test_names = sorted(holdout)
    else:
        train_size = args.train_size or BASELINE_TRAIN
        val_size = args.val_size or BASELINE_VAL
        test_size = args.test_size or BASELINE_TEST
        if train_size + val_size > len(train) or test_size > len(holdout):
            parser.error("the requested subset exceeds the dataset")
        dev = rng.sample(sorted(train), train_size + val_size)
        train_names, val_names = dev[:train_size], dev[train_size:]
        test_names = rng.sample(sorted(holdout), test_size)
    train_paths = {p.name: p for p in (args.dataset / "image").rglob("*") if p.is_file()}
    holdout_paths = {p.name: p for p in (args.dataset / "validation").rglob("*") if p.is_file()}
    export_split(train, train_names, train_paths, output, "train")
    export_split(train, val_names, train_paths, output, "val")
    export_split(holdout, test_names, holdout_paths, output, "test")
    config = output / "data.yaml"
    config.write_text(f"path: {json.dumps(str(output))}\ntrain: images/train\nval: images/val\n"
                      f"test: images/test\nnames: {json.dumps(CLASSES)}\n", encoding="utf-8")
    print(f"Dataset configuration: {config}")
    if not args.prepare_only:
        from ultralytics import YOLO

        model = YOLO(args.weights)
        model.train(data=str(config), epochs=args.epochs or (50 if args.full else 5),
                    imgsz=args.imgsz or (640 if args.full else 416), device=args.device,
                    batch=args.batch, patience=args.patience or (10 if args.full else 100),
                    workers=0, seed=SEED, project=str(output), name="detector")
        print(f"Trained weights: {output / 'detector/weights/best.pt'}")


if __name__ == "__main__":
    main()
