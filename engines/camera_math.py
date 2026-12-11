#!/usr/bin/env python3
"""
Dani Creative Co. - Cross-Engine Optical Camera Math (Studio v7.0)
Maps a real 36mm full-frame lens focal length (matching Blender sensor_fit='AUTO')
to identical CSS 2.5D perspective_px, Three.js vertical fov_v, and Blender lens_mm
at any viewport resolution (9:16, 16:9, 4:5, 4K).
"""
import argparse
import json
import math


def lens_to_camera(
    lens_mm: float,
    width: int = 1080,
    height: int = 1920,
    sensor_long_mm: float = 36.0,
) -> dict:
    if lens_mm <= 0 or width <= 0 or height <= 0:
        raise ValueError("lens_mm, width, and height must be positive.")

    long_px = max(width, height)
    sensor_w = sensor_long_mm * (width / long_px)
    sensor_h = sensor_long_mm * (height / long_px)

    fov_v_rad = 2.0 * math.atan(sensor_h / (2.0 * lens_mm))
    fov_h_rad = 2.0 * math.atan(sensor_w / (2.0 * lens_mm))
    perspective_px = height / (2.0 * math.tan(fov_v_rad / 2.0))

    return {
        "lens_mm": round(float(lens_mm), 2),
        "width": int(width),
        "height": int(height),
        "sensor_fit": "AUTO",
        "sensor_width_mm": round(sensor_long_mm, 2),
        "css_perspective_px": round(perspective_px, 1),
        "css_safe_max_z_px": round(perspective_px * 0.65, 1),
        "threejs_fov_v_deg": round(math.degrees(fov_v_rad), 2),
        "threejs_fov_h_deg": round(math.degrees(fov_h_rad), 2),
        "blender_lens_mm": round(float(lens_mm), 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Studio v7.0 Cross-Engine Optical Camera Math")
    ap.add_argument("--lens", type=float, default=35.0)
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    out = (
        [lens_to_camera(mm, args.width, args.height) for mm in (16, 24, 35, 50, 85, 135)]
        if args.all
        else lens_to_camera(args.lens, args.width, args.height)
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
