"""Time only the core's processing interval. Check every decoded output."""
import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw


def chart(rows, destination):
    canvas = Image.new("RGB", (720, 340), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((25, 20), "PixelForge   /   Speedup relative to one worker", fill="#183738")
    scale = 460 / max(1, *(r[-1] or 0 for r in rows))
    for i, (workers, *_, ratio) in enumerate(rows):
        y = 70 + 62 * i
        draw.text((25, y + 8), f"{workers} thread(s)", fill="#183738")
        if ratio is None:
            draw.text((140, y + 8), "Below timer resolution", fill="#183738")
            continue
        right = 140 + round(ratio * scale)
        draw.rectangle((140, y, right, y + 31), fill="#18694d")
        draw.text((right + 10, y + 8), f"{ratio:.2f}x", fill="#183738")
    canvas.save(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("filter", choices=["grayscale", "blur", "sharpen", "sobel"])
    parser.add_argument("tile_size", type=int)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.tile_size < 1 or not args.input.is_file():
        parser.error("Provide an existing input and a positive tile size.")
    binary = os.getenv("PIXELFORGE_BINARY", Path(__file__).resolve().parents[1] / "os-core/pixelforge")
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    quota = Path("/sys/fs/cgroup/cpu.max")
    info = {"system": platform.platform(), "cpu_affinity_count": len(os.sched_getaffinity(0)),
            "cpu_max": quota.read_text().strip() if quota.exists() else None,
            "filter": args.filter, "tile_size": args.tile_size, "input": args.input.name}
    reference = None
    rows = []
    for workers in (1, 2, 4, 8):
        times = []
        for run in range(4):
            target = out / f"{args.filter}-{workers}-{run}.png"
            if target.resolve() == args.input.resolve():
                parser.error("Use a separate output directory.")
            payload = dict(input=str(args.input.resolve()), output=str(target.resolve()),
                           filter=args.filter, threads=workers, tile_size=args.tile_size)
            result = subprocess.run([binary, "--json"], input=json.dumps(payload), text=True,
                                    stdout=subprocess.PIPE, check=True, timeout=120)
            data = json.loads(result.stdout)
            if not data["ok"] or data["tiles_completed"] != data["tiles_total"]:
                raise RuntimeError("Incomplete image job")
            with Image.open(target) as image:
                pixels = (image.size, image.convert("RGB").tobytes())
            if reference is None:
                reference = pixels
            if pixels != reference:
                raise RuntimeError(f"Different pixels with {workers} workers on run {run}")
            if run:
                times.append(data["processing_ms"])
        median = statistics.median(times)
        if workers == 1:
            baseline = median
        ratio = baseline / median if baseline > 0 and median > 0 else None
        rows.append([workers, *times, median, ratio])
        print(f"workers={workers} samples_ms={times} median_ms={median} speedup={ratio}")
    (out / "machine.json").write_text(json.dumps(info, indent=2) + "\n")
    with (out / "benchmark.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["workers", "ms1", "ms2", "ms3", "median_ms", "speedup"])
        writer.writerows(rows)
    chart(rows, out / "speedup.png")
    print("All 16 decoded outputs match. Results saved in", out)


if __name__ == "__main__":
    main()
