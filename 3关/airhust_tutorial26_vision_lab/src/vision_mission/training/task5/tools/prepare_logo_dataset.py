"""Build the Task 5 dataset: python -m tools.prepare_logo_dataset."""

import hashlib
import random
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from realscene import realscene


DATASET = realscene.BASE_DIR.parent / "logo_dataset"
SPLITS = {"train": (800, 80), "val": (160, 16)}


# 每个拆分单独生成；seen 在拆分间共享，用于检查图像内容是否重复。
def build_split(split, work, positives, negatives, seed, seen):
    random.seed(seed)
    rng = np.random.default_rng(seed)
    np.random.seed(seed)
    images = split / "images"
    labels = split / "labels"
    images.mkdir(parents=True)
    labels.mkdir()

    realscene.OUTPUT_DIR = work
    realscene.NUM_ROUNDS = positives
    realscene.MAX_TARGET_RATIO = 0.60
    realscene.main(epochs=1)
    for i in range(positives):
        img = work / f"E0_R{i}.jpg"
        label = img.with_suffix(".txt")
        cls, xc, yc, w, h = label.read_text().split()
        x, y, w, h = map(float, (xc, yc, w, h))
        if cls != "0" or not (0 <= x - w / 2 < x + w / 2 <= 1 and 0 <= y - h / 2 < y + h / 2 <= 1):
            raise ValueError(f"Invalid YOLO label: {label}")
        img.rename(images / img.name)
        label.rename(labels / label.name)

    backgrounds = sorted(
        path for path in realscene.REAL_IMAGES_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in realscene.IMAGE_SUFFIXES
    )
    for i in range(negatives):
        base = np.asarray(realscene.random_crop(random.choice(backgrounds)))
        noise = rng.normal(0, rng.uniform(1, 3), base.shape[:2])
        image = Image.fromarray(np.clip(base + noise[..., None], 0, 255).astype(np.uint8))
        image.save(images / f"empty_{i:04}.jpg", quality=95)
        (labels / f"empty_{i:04}.txt").touch()

    for path in images.glob("*.jpg"):
        with Image.open(path) as image:
            if image.size != realscene.BASE_SIZE:
                raise ValueError(f"Unexpected image size: {path}")
            digest = hashlib.sha256(image.tobytes()).digest()
        if digest in seen:
            raise ValueError(f"Duplicate image: {path}")
        seen.add(digest)
    print(f"{split.name}: {positives} positives, {negatives} negatives")


def main():
    if DATASET.exists():
        raise SystemExit(f"Dataset already exists: {DATASET}. Move it before rebuilding.")
    seen = set()
    with TemporaryDirectory(prefix=".logo_build_", dir=DATASET.parent) as temp:
        staging = Path(temp) / DATASET.name
        for seed, (name, counts) in enumerate(SPLITS.items(), start=42):
            build_split(staging / name, Path(temp) / "pairs", *counts, seed, seen)
        staging.rename(DATASET)
    print(f"Dataset ready: {DATASET}")


if __name__ == "__main__":
    main()
