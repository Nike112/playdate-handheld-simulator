"""
video_to_frames.py — Convert any video into 1-bit monochrome frame sequence
for the Nike Handheld simulator boot animation.

Usage:
    python3 tools/video_to_frames.py <video_file> [options]

Examples:
    python3 tools/video_to_frames.py boot.mp4
    python3 tools/video_to_frames.py boot.mp4 --fps 15 --dither floyd
    python3 tools/video_to_frames.py boot.mp4 --fps 12 --output assets/sprites/boot/custom

The simulator will automatically play frames named:
    assets/sprites/boot/video_000.png
    assets/sprites/boot/video_001.png
    ...
"""

import os
import sys
import argparse
import subprocess
import tempfile
import shutil
from PIL import Image, ImageFilter, ImageEnhance

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
SIM_DIR      = os.path.dirname(SCRIPT_DIR)
DEFAULT_OUT  = os.path.join(SIM_DIR, "assets", "sprites", "boot")

# Target resolution (matches virtual device screen)
TARGET_W = 320
TARGET_H = 240


# ── Dithering modes ───────────────────────────────────────────────────────────

def dither_floyd_steinberg(img: Image.Image) -> Image.Image:
    """
    Floyd-Steinberg dithering — best quality, gives the classic
    newspaper/PlayDate halftone look.
    """
    return img.convert("1", dither=Image.Dither.FLOYDSTEINBERG)


def dither_threshold(img: Image.Image, threshold: int = 128) -> Image.Image:
    """
    Hard threshold — high contrast, very crisp. Good for clean line art.
    """
    gray = img.convert("L")
    return gray.point(lambda p: 255 if p >= threshold else 0, "1")


def dither_ordered(img: Image.Image) -> Image.Image:
    """
    Bayer ordered dithering — regular pattern, retro look.
    """
    # 4×4 Bayer matrix normalised to 0–255
    bayer = [
        [ 15, 135,  45, 165],
        [195,  75, 225, 105],
        [ 60, 180,  30, 150],
        [240, 120, 210,  90],
    ]
    gray = img.convert("L")
    out  = Image.new("1", gray.size)
    px   = gray.load()
    op   = out.load()
    for y in range(gray.height):
        for x in range(gray.width):
            threshold = bayer[y % 4][x % 4]
            op[x, y]  = 1 if px[x, y] > threshold else 0
    return out


DITHER_MODES = {
    "floyd": dither_floyd_steinberg,
    "threshold": dither_threshold,
    "ordered": dither_ordered,
}


# ── Processing ────────────────────────────────────────────────────────────────

def preprocess(img: Image.Image, contrast: float, brightness: float) -> Image.Image:
    """Enhance contrast/brightness before dithering for better 1-bit results."""
    img = img.convert("RGB")
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Brightness(img).enhance(brightness)
    # Slight sharpening helps edges stay crisp in 1-bit
    img = img.filter(ImageFilter.SHARPEN)
    return img


def process_frame(frame_path: str, dither_fn, contrast: float,
                  brightness: float) -> Image.Image:
    """Load a raw frame, resize to 320×240, apply 1-bit conversion."""
    img = Image.open(frame_path)

    # Resize to target (letterbox/pillarbox with black bars if aspect differs)
    img.thumbnail((TARGET_W, TARGET_H), Image.LANCZOS)
    canvas = Image.new("RGB", (TARGET_W, TARGET_H), (0, 0, 0))
    offset = ((TARGET_W - img.width) // 2, (TARGET_H - img.height) // 2)
    canvas.paste(img, offset)

    # Enhance then dither
    enhanced = preprocess(canvas, contrast, brightness)
    return dither_fn(enhanced)


# ── ffmpeg extraction ─────────────────────────────────────────────────────────

def extract_frames(video_path: str, tmp_dir: str, fps: float) -> int:
    """Extract frames from video using ffmpeg. Returns frame count."""
    out_pattern = os.path.join(tmp_dir, "frame_%05d.png")
    cmd = [
        "ffmpeg", "-i", video_path,
        "-vf", f"fps={fps}",
        "-vsync", "vfr",
        "-q:v", "1",
        out_pattern,
        "-y", "-loglevel", "error"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"ffmpeg error:\n{result.stderr}")
        sys.exit(1)

    frames = sorted(f for f in os.listdir(tmp_dir) if f.endswith(".png"))
    return len(frames)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Convert video to 1-bit monochrome frame sequence for Nike Handheld boot animation"
    )
    parser.add_argument("video",
                        help="Path to input video file (mp4, mov, gif, etc.)")
    parser.add_argument("--fps",    type=float, default=15,
                        help="Frames per second to extract (default: 15)")
    parser.add_argument("--output", default=os.path.join(DEFAULT_OUT, "video"),
                        help="Output path prefix (default: assets/sprites/boot/video)")
    parser.add_argument("--dither", choices=["floyd", "threshold", "ordered"],
                        default="floyd",
                        help="Dithering algorithm (default: floyd — best quality)")
    parser.add_argument("--contrast",   type=float, default=1.4,
                        help="Contrast boost before dithering (default: 1.4)")
    parser.add_argument("--brightness", type=float, default=1.1,
                        help="Brightness adjustment (default: 1.1)")
    parser.add_argument("--preview",    action="store_true",
                        help="Open first 5 frames in Preview after conversion")

    args   = parser.parse_args()
    dither = DITHER_MODES[args.dither]

    if not os.path.exists(args.video):
        print(f"Error: video file not found: {args.video}")
        sys.exit(1)

    out_dir = os.path.dirname(args.output)
    os.makedirs(out_dir, exist_ok=True)
    prefix  = os.path.basename(args.output)

    print(f"Input:      {args.video}")
    print(f"FPS:        {args.fps}")
    print(f"Dither:     {args.dither}")
    print(f"Output:     {args.output}_NNN.png")
    print()

    # Extract frames to temp dir
    with tempfile.TemporaryDirectory() as tmp:
        print("Extracting frames with ffmpeg...")
        n = extract_frames(args.video, tmp, args.fps)
        print(f"Extracted {n} frames")
        print("Converting to 1-bit monochrome...")

        raw_frames = sorted(
            os.path.join(tmp, f) for f in os.listdir(tmp) if f.endswith(".png")
        )

        saved = []
        for i, fpath in enumerate(raw_frames):
            processed = process_frame(fpath, dither, args.contrast, args.brightness)
            # Convert 1-bit PIL image → proper black/white PNG pygame can load
            out_img = processed.convert("RGB")
            out_path = f"{args.output}_{i:03d}.png"
            out_img.save(out_path, optimize=True)
            saved.append(out_path)

            # Progress
            bar = "#" * (40 * (i + 1) // n)
            sys.stdout.write(f"\r  [{bar:<40}] {i+1}/{n}")
            sys.stdout.flush()

        print(f"\n\nDone! {n} frames saved to {out_dir}/")
        print(f"First frame: {saved[0]}")
        print(f"Last frame:  {saved[-1]}")

        # Estimate playback duration
        duration = n / args.fps
        print(f"\nPlayback:   {n} frames @ {args.fps}fps = {duration:.1f} seconds")

        # File size summary
        total_kb = sum(os.path.getsize(f) for f in saved) / 1024
        print(f"Total size: {total_kb:.0f} KB ({total_kb/1024:.1f} MB)")

        if args.preview:
            import subprocess
            subprocess.run(["open"] + saved[:5])

    print(f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Next step: the simulator will auto-play these frames.
In boot.py, the VideoBootScene loads '{prefix}_NNN.png'
from assets/sprites/boot/ automatically.

Run:  python3 main.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
""")


if __name__ == "__main__":
    main()
