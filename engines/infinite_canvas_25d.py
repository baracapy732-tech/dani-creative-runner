"""
Dani Creative Co. - Infinite Canvas 2.5D/3D Render Runner (16 GB GitHub Runner / Local)
Deterministic 1080x1920 @ 60fps Chromium frame capture -> FFmpeg master (+ optional audio & watermark).
Supports:
  --mode contact-sheet : Fast 6-frame keyframe contact sheet PNG for approval before full render.
  --mode render        : Full 60fps MP4 master + optional -14 LUFS audio mux + optional watermarked preview.
"""

import argparse
import io
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright


def render_contact_sheet(html_path: Path, duration: float, out_png: Path, width: int, height: int):
    timestamps = [round(duration * r, 3) for r in (0.0, 0.2, 0.4, 0.6, 0.8, 0.96)]
    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
        for ts in timestamps:
            page.evaluate(f"window.renderFrame({ts})")
            raw = page.screenshot(type="png")
            frames.append((ts, Image.open(io.BytesIO(raw)).convert("RGB")))
        browser.close()

    thumb_w, thumb_h = 360, int(360 * height / width)
    pad = 24
    cols, rows = 3, 2
    sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * pad, rows * (thumb_h + 36) + (rows + 1) * pad), (18, 18, 20))
    draw = ImageDraw.Draw(sheet)

    for idx, (ts, img) in enumerate(frames):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + 36 + pad)
        sheet.paste(img.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS), (x, y))
        draw.text((x + 6, y + thumb_h + 8), f"t = {ts:.2f}s (frame {int(round(ts * 60))})", fill=(235, 235, 235))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"CONTACT_SHEET_OK: {out_png}")


def render_video(
    html_path: Path,
    duration: float,
    fps: int,
    out_mp4: Path,
    width: int,
    height: int,
    audio_path: Path | None = None,
    watermark_out: Path | None = None,
):
    total_frames = int(round(duration * fps))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    silent_mp4 = out_mp4.with_suffix(".silent.mp4") if audio_path else out_mp4

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe",
        "-vcodec", "png",
        "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-crf", "18",
        "-movflags", "+faststart",
        str(silent_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
        for f in range(total_frames):
            t = f / fps
            page.evaluate(f"window.renderFrame({t:.6f})")
            png_bytes = page.screenshot(type="png")
            proc.stdin.write(png_bytes)
            if (f + 1) % 60 == 0 or f + 1 == total_frames:
                print(f"Rendered {f + 1}/{total_frames} frames ({t:.2f}s)", flush=True)
        browser.close()

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg video encode failed with exit code {ret}")

    if audio_path and audio_path.exists():
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(silent_mp4),
            "-i", str(audio_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.89",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(out_mp4),
        ], check=True)
        silent_mp4.unlink(missing_ok=True)

    print(f"RENDER_MASTER_OK: {out_mp4}")

    if watermark_out:
        watermark_out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(out_mp4),
            "-vf", "drawtext=text='DANI CREATIVE CO. PREVIEW':fontcolor=white@0.28:fontsize=46:x=(w-text_w)/2:y=(h-text_h)/2",
            "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart",
            str(watermark_out),
        ], check=True)
        print(f"RENDER_WATERMARK_OK: {watermark_out}")


def main():
    ap = argparse.ArgumentParser(description="Dani Creative Co. Infinite Canvas 2.5D/3D Render Runner")
    ap.add_argument("--html", required=True, help="Scene HTML file exposing window.renderFrame(t)")
    ap.add_argument("--mode", choices=["contact-sheet", "render"], default="contact-sheet")
    ap.add_argument("--duration", type=float, default=10.0)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--out", required=True, help="Output PNG (contact-sheet) or MP4 (render)")
    ap.add_argument("--audio", default="", help="Optional audio track to mux at -14 LUFS")
    ap.add_argument("--watermark-out", default="", help="Optional watermarked preview MP4 path")
    args = ap.parse_args()

    html_path = Path(args.html)
    out_path = Path(args.out)

    if args.mode == "contact-sheet":
        render_contact_sheet(html_path, args.duration, out_path, args.width, args.height)
    else:
        audio = Path(args.audio) if args.audio else None
        wm = Path(args.watermark_out) if args.watermark_out else None
        render_video(html_path, args.duration, args.fps, out_path, args.width, args.height, audio, wm)


if __name__ == "__main__":
    main()
