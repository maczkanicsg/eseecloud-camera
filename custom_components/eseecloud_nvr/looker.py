"""Finds people, vehicles and animals in one picture. Runs in a process of its own.

Reads from stdin: a line with the number of bytes, then a JPEG. Writes one JSON line per picture.
"""

from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

import ncnn
import numpy as np
from PIL import Image

SIZE = 416
STRIDES = (8, 16, 32)
KINDS = {0: "person", 1: "vehicle", 2: "vehicle", 3: "vehicle", 5: "vehicle", 7: "vehicle",
         14: "animal", 15: "animal", 16: "animal", 17: "animal", 18: "animal", 19: "animal",
         21: "animal"}  # fmt: skip
CLASSES = list(KINDS)
LEAST = 0.2  # weaker ones are not even mentioned


class Looker:
    """The YOLOX-tiny model (Megvii, Apache-2.0), converted for ncnn."""

    def __init__(self, model: Path, threads: int = 2) -> None:
        self._net = ncnn.Net()
        self._net.opt.use_vulkan_compute = False
        self._net.opt.num_threads = threads
        if self._net.load_param(f"{model}.param") or self._net.load_model(f"{model}.bin"):
            raise RuntimeError("the model cannot be read")
        grid, stride = [], []
        for step in STRIDES:
            y, x = np.mgrid[: SIZE // step, : SIZE // step]
            grid.append(np.stack([x, y], 2).reshape(-1, 2))
            stride.append(np.full((x.size, 1), step))
        self._grid, self._stride = np.concatenate(grid), np.concatenate(stride)

    def _part(self, image: Image.Image, area: tuple[int, int, int, int]):
        width, height = area[2] - area[0], area[3] - area[1]
        scale = SIZE / max(width, height)
        small = (round(width * scale), round(height * scale))
        pixels = np.full((SIZE, SIZE, 3), 114, np.float32)
        part = image.resize(small, Image.Resampling.BILINEAR, area)
        pixels[: small[1], : small[0]] = np.asarray(part, np.float32)[..., ::-1]
        planes = pixels.transpose(2, 0, 1)
        quarters = [planes[:, i::2, j::2] for j in (0, 1) for i in (0, 1)]
        data = np.ascontiguousarray(np.concatenate(quarters))  # ncnn reads it row by row
        with self._net.create_extractor() as run:
            run.input("in0", ncnn.Mat(data).clone())  # a copy: ncnn does not keep numpy's memory
            found = np.array(run.extract("out0")[1], copy=True)
        centre = (found[:, :2] + self._grid) * self._stride
        half = np.exp(found[:, 2:4]) * self._stride / 2
        boxes = np.concatenate([centre - half, centre + half], 1) / scale
        scores = found[:, 4:5] * found[:, 5:][:, CLASSES]
        return boxes + np.array([area[0], area[1], area[0], area[1]]), scores

    def look(self, image: Image.Image) -> list[dict]:
        """Return what is in the picture, the surest first; boxes are parts of the whole."""
        width, height = image.size
        areas = [(0, 0, width, height)]
        if width > 1.2 * height and width > 2 * SIZE:  # small figures need a closer look
            count = int(np.ceil(width / height * 1.25))
            for left in np.linspace(0, width - height, count):
                areas.append((int(left), 0, int(left) + height, height))
        parts = [self._part(image, area) for area in areas]
        boxes = np.concatenate([part[0] for part in parts])
        scores = np.concatenate([part[1] for part in parts])
        best = scores.max(1)
        rest = np.nonzero(best > LEAST)[0]
        rest = rest[np.argsort(-best[rest])]
        found = []
        while len(rest):
            box = boxes[rest[0]]
            found.append(
                {
                    "kind": KINDS[CLASSES[int(scores[rest[0]].argmax())]],
                    "score": round(float(best[rest[0]]), 3),
                    "shape": round(float((box[2] - box[0]) / (box[3] - box[1])), 2),
                    "box": [
                        round(float(np.clip(value / whole, 0, 1)), 4)
                        for value, whole in zip(box, (width, height) * 2, strict=True)
                    ],
                }
            )
            low, high = np.maximum(box[:2], boxes[rest, :2]), np.minimum(box[2:], boxes[rest, 2:])
            common = np.clip(high - low, 0, None).prod(1)
            sizes = (boxes[rest, 2:] - boxes[rest, :2]).prod(1)
            rest = rest[common / np.minimum(sizes, (box[2:] - box[:2]).prod()) < 0.55]
        return found


def main() -> None:
    """Answer until the input ends."""
    os.nice(10)  # Home Assistant itself goes first
    looker = Looker(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    print("ready", flush=True)
    while line := sys.stdin.buffer.readline():
        data = sys.stdin.buffer.read(int(line))
        try:
            answer = looker.look(Image.open(io.BytesIO(data)).convert("RGB"))
        except (OSError, ValueError) as err:
            answer = {"error": str(err)}
        print(json.dumps(answer), flush=True)


if __name__ == "__main__":
    main()
