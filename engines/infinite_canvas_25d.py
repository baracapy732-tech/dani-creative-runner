#!/usr/bin/env python3
"""
Dani Creative Co. - Infinite Canvas 2.5D/3D Render Runner (Studio v7.0, 16 GB GitHub Runner / Local)
Single consolidated 60fps Chromium -> FFmpeg commercial & content render engine.

Features:
  - Waits for document.fonts.ready before capturing Frame 0 (zero fallback system fonts)
  - Supports both window.renderFrame(t) and window.__renderFrame(t)
  - --mode contact-sheet : Fast 6-frame 3x2 contact sheet PNG with 12% H / 18% V safe-zone overlay (9:16)
  - --mode keyframes     : Standalone full-resolution PNGs (keyframe_01.png, etc.) per distinct scene
  - --mode render / full : Full 60fps MP4 master with -maxrate 8M -bufsize 16M, -14 LUFS / <= -1.0 dBTP
                           audio mastering, post-AAC TruePeak & LUFS audit, optional --max-mb size gate
                           (15 MB for Tracks 1 & 2, 0 for Track 3), and optional --watermark-out preview.
"""

import argparse
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

WATERMARK_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
)


def _resolve_render_fn(page) -> str:
    fn_name = page.evaluate(
        "() => typeof window.renderFrame === 'function' ? 'renderFrame' "
        ": (typeof window.__renderFrame === 'function' ? '__renderFrame' : '')"
    )
    if not fn_name:
        raise RuntimeError(
            "Scene HTML must define window.renderFrame(t) or window.__renderFrame(t)."
        )
    return fn_name


def _wait_for_ready(page) -> None:
    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
    page.wait_for_timeout(150)


def _draw_safe_zone(img: Image.Image) -> Image.Image:
    """Draw subtle 12% H / 18% V mobile title-safe box on 9:16 preview thumbnails."""
    w, h = img.size
    if h <= w:
        return img
    annotated = img.copy()
    draw = ImageDraw.Draw(annotated)
    x0, x1 = int(round(w * 0.12)), int(round(w * 0.88))
    y0, y1 = int(round(h * 0.18)), int(round(h * 0.82))
    draw.rectangle([x0, y0, x1, y1], outline=(0, 230, 180), width=2)
    return annotated


def _resolve_watermark_fontfile() -> str:
    """Resolve an explicit font file path for FFmpeg drawtext and escape drive colons."""
    for candidate in WATERMARK_FONT_CANDIDATES:
        if os.path.isfile(candidate):
            # FFmpeg filtergraph requires forward slashes and escaped colons (e.g. C\:/Windows/Fonts/...)
            return candidate.replace("\\", "/").replace(":", "\\:")
    return ""


def verify_audio_levels(
    mp4_path: Path,
    min_lufs: float = -16.0,
    max_lufs: float = -12.0,
    max_tp_dbtp: float = -1.0,
) -> dict:
    """Run FFmpeg loudnorm measurement pass on final AAC MP4 to verify LUFS and TruePeak."""
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats",
            "-i", str(mp4_path),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    stderr = proc.stderr or ""
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, re.DOTALL)
    if not m:
        raise RuntimeError(
            f"Could not parse loudnorm JSON from FFmpeg output on {mp4_path} "
            f"(exit_code={proc.returncode})."
        )
    try:
        stats = json.loads(m.group(0))
        lufs = float(stats["input_i"])
        tp = float(stats["input_tp"])
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(
            f"Invalid loudnorm JSON values from FFmpeg on {mp4_path}: {exc}"
        ) from exc

    print(f"[AUDIO AUDIT] Measured: {lufs:.2f} LUFS | TruePeak: {tp:.2f} dBTP", flush=True)
    if not (min_lufs <= lufs <= max_lufs):
        raise RuntimeError(
            f"Post-AAC integrated loudness {lufs:.2f} LUFS is outside allowed range "
            f"[{min_lufs:.1f}, {max_lufs:.1f}] LUFS on {mp4_path}"
        )
    if tp > max_tp_dbtp:
        raise RuntimeError(
            f"Post-AAC TruePeak {tp:.2f} dBTP exceeds limit {max_tp_dbtp:.2f} dBTP on {mp4_path}"
        )
    return {"lufs": lufs, "true_peak_dbtp": tp}


def render_keyframes(
    html_path: Path,
    duration: float,
    out_dir: Path,
    width: int,
    height: int,
    timestamps: list[float] | None = None,
) -> list[Path]:
    """Render standalone full-resolution PNG keyframes (keyframe_01.png, etc.)."""
    if not timestamps:
        timestamps = [round(duration * r, 3) for r in (0.05, 0.38, 0.72, 0.92)]

    target_dir = out_dir.parent if out_dir.suffix.lower() == ".png" else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu-sandbox"])
        try:
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
            _wait_for_ready(page)
            fn_name = _resolve_render_fn(page)
            for idx, ts in enumerate(timestamps, start=1):
                page.evaluate(f"window.{fn_name}({ts:.6f})")
                kf_path = target_dir / f"keyframe_{idx:02d}.png"
                page.screenshot(path=str(kf_path), type="png")
                saved.append(kf_path)
                print(f"KEYFRAME_OK: {kf_path} (t={ts:.3f}s, {width}x{height})", flush=True)
        finally:
            browser.close()

    return saved


def render_contact_sheet(
    html_path: Path,
    duration: float,
    out_png: Path,
    width: int,
    height: int,
    fps: int = 60,
    show_safe_zone: bool = True,
):
    timestamps = [round(duration * r, 3) for r in (0.0, 0.2, 0.4, 0.6, 0.8, 0.96)]
    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu-sandbox"])
        try:
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
            _wait_for_ready(page)
            fn_name = _resolve_render_fn(page)
            for ts in timestamps:
                page.evaluate(f"window.{fn_name}({ts:.6f})")
                raw = page.screenshot(type="png")
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                frames.append((ts, img))
        finally:
            browser.close()

    thumb_w = 360
    thumb_h = int(round(360 * height / width))
    pad = 24
    cols, rows = 3, 2
    sheet = Image.new(
        "RGB",
        (cols * thumb_w + (cols + 1) * pad, rows * (thumb_h + 36) + (rows + 1) * pad),
        (18, 18, 20),
    )
    draw = ImageDraw.Draw(sheet)

    for idx, (ts, img) in enumerate(frames):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + 36 + pad)
        thumb = img.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        if show_safe_zone:
            thumb = _draw_safe_zone(thumb)
        sheet.paste(thumb, (x, y))
        draw.text(
            (x + 6, y + thumb_h + 8),
            f"t = {ts:.2f}s (frame {int(round(ts * fps))})",
            fill=(235, 235, 235),
        )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"CONTACT_SHEET_OK: {out_png}", flush=True)


def render_video(
    html_path: Path,
    duration: float,
    fps: int,
    out_mp4: Path,
    width: int,
    height: int,
    audio_path: Path | None = None,
    watermark_out: Path | None = None,
    max_mb: float = 15.0,
):
    # Pre-flight audio check BEFORE launching Playwright/FFmpeg
    if audio_path:
        if not audio_path.exists() or audio_path.stat().st_size < 16384:
            raise RuntimeError(f"Invalid or missing real audio file (>= 16384 bytes required): {audio_path}")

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
        "-crf", "19",
        "-maxrate", "8M",
        "-bufsize", "16M",
        "-movflags", "+faststart",
        str(silent_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    capture_ok = False
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu-sandbox"])
            try:
                page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
                _wait_for_ready(page)
                fn_name = _resolve_render_fn(page)
                for f in range(total_frames):
                    t = f / fps
                    page.evaluate(f"window.{fn_name}({t:.6f})")
                    png_bytes = page.screenshot(type="png")
                    assert proc.stdin is not None
                    proc.stdin.write(png_bytes)
                    if (f + 1) % 60 == 0 or f + 1 == total_frames:
                        print(f"Rendered {f + 1}/{total_frames} frames ({t:.2f}s)", flush=True)
            finally:
                browser.close()
        capture_ok = True
    finally:
        if proc.stdin and not proc.stdin.closed:
            try:
                proc.stdin.close()
            except OSError:
                pass
        if not capture_ok and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg video encode failed with exit code {ret}")

    if audio_path:
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(silent_mp4),
            "-i", str(audio_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-af", "loudnorm=I=-14:TP=-1.6:LRA=11,alimiter=limit=0.88",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(out_mp4),
        ], check=True)
        silent_mp4.unlink(missing_ok=True)
        verify_audio_levels(out_mp4, min_lufs=-16.0, max_lufs=-12.0, max_tp_dbtp=-1.0)

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"RENDER_MASTER_OK: {out_mp4} ({size_mb:.2f} MB)", flush=True)
    if max_mb > 0 and size_mb > max_mb:
        raise RuntimeError(
            f"Master {out_mp4.name} is {size_mb:.2f} MB, exceeding --max-mb {max_mb:.2f} MB cap."
        )

    if watermark_out:
        watermark_out.parent.mkdir(parents=True, exist_ok=True)
        fontfile = _resolve_watermark_fontfile()
        font_opt = f"fontfile='{fontfile}':" if fontfile else ""
        drawtext = (
            f"drawtext={font_opt}text='DANI CREATIVE CO. PREVIEW':"
            "fontcolor=white@0.28:fontsize=46:x=(w-text_w)/2:y=(h-text_h)/2:"
            "borderw=2:bordercolor=black@0.45:shadowcolor=black@0.45:shadowx=2:shadowy=2"
        )
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(out_mp4),
            "-vf", drawtext,
            "-c:v", "libx264", "-crf", "21", "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart",
            str(watermark_out),
        ], check=True)
        wm_mb = watermark_out.stat().st_size / (1024 * 1024)
        print(f"RENDER_WATERMARK_OK: {watermark_out} ({wm_mb:.2f} MB)", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Dani Creative Co. Studio v7.0 2.5D/3D Render Runner")
    ap.add_argument("--html", required=True, help="Scene HTML file exposing window.renderFrame(t)")
    ap.add_argument("--mode", choices=["contact-sheet", "keyframes", "render", "full"], default="contact-sheet")
    ap.add_argument("--duration", type=float, default=10.0)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--out", required=True, help="Output PNG (contact-sheet), dir (keyframes), or MP4 (render/full)")
    ap.add_argument("--timestamps", default="", help="Optional comma-separated timestamps in seconds for --mode keyframes")
    ap.add_argument("--audio", default="", help="Optional real audio track to mux at -14 LUFS")
    ap.add_argument("--watermark-out", default="", help="Optional watermarked preview MP4 path (Track 1)")
    ap.add_argument("--max-mb", type=float, default=15.0, help="Max file size in MB (0 = unlimited for Track 3)")
    ap.add_argument("--no-safe-zone", action="store_true", help="Disable 12% H / 18% V safe-zone box on contact sheet")
    args = ap.parse_args()

    html_path = Path(args.html)
    out_path = Path(args.out)

    if args.mode == "contact-sheet":
        render_contact_sheet(
            html_path, args.duration, out_path, args.width, args.height,
            fps=args.fps, show_safe_zone=not args.no_safe_zone,
        )
    elif args.mode == "keyframes":
        ts_list = [float(x.strip()) for x in args.timestamps.split(",") if x.strip()] if args.timestamps else None
        render_keyframes(
            html_path, args.duration, out_path, args.width, args.height,
            timestamps=ts_list,
        )
    else:
        audio = Path(args.audio) if args.audio else None
        wm = Path(args.watermark_out) if args.watermark_out else None
        render_video(
            html_path, args.duration, args.fps, out_path, args.width, args.height,
            audio_path=audio, watermark_out=wm, max_mb=args.max_mb,
        )


if __name__ == "__main__":
    main()
