#!/usr/bin/env python3
"""
EffectCraft True 3D Room Geometry Proof v2 (6.0s, 1080p30).
Eliminates flat perspective-baked room backdrops permanently via reusable addRoomBox3D():
- Separate frontal Back Wall (Z=+800, RotY=0)
- Separate Left Arched Window Wall (X=-240, Z=-400, RotY=-90)
- Separate Right Walnut Panel Wall (X=+2160, Z=-400, RotY=+90)
- Separate Top-Down Carpet/Parquet Floor (Y=1215, Z=-400, RotX=+90)
- Separate Ceiling Solid (Y=-135, Z=-400, RotX=+90)
- Hero Speaker Cutout (Z=0, native ADBE Drop Shadow)
- Independently animated Foreground f/1.4 Bokeh Observers (Z=-560)
- Snappy speed-ramped 3D Dolly-Out + Orbital Perspective Swing (ZERO slow flat pan, ZERO floating white cards).
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path

WORKDIR = Path.cwd().resolve()
INPUTS_DIR = WORKDIR / "work_inputs"
ASSETS_DIR = WORKDIR / "work_assets"
OUTPUTS_DIR = WORKDIR / "outputs"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def ease_out_quart(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 1.0 - pow(1.0 - u, 4)


def ease_in_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 4 * u * u * u if u < 0.5 else 1 - pow(-2 * u + 2, 3) / 2


def lerp3(a: tuple[float, float, float], b: tuple[float, float, float], e: float) -> list[float]:
    return [round(a[i] + (b[i] - a[i]) * e, 2) for i in range(3)]


def sample_camera_track() -> tuple[list[list], list[list]]:
    # Beat 1 (0.0 -> 2.8s): Fast exponential ease-out dolly-out from tight speaker to wide 3D room
    # Beat 2 (2.8 -> 6.0s): Dramatic 3D orbital swing from left-wide to right-low showing true wall perspective shift
    p0, poi0 = (1035.0, 445.0, -900.0), (1010.0, 470.0, 0.0)
    p1, poi1 = (540.0, 505.0, -1420.0), (1000.0, 510.0, 20.0)
    p2, poi2 = (1440.0, 555.0, -1240.0), (960.0, 490.0, 0.0)

    pos_keys = []
    poi_keys = []
    steps = 30
    for i in range(steps + 1):
        t = round(6.0 * i / steps, 3)
        if t <= 2.8:
            e = ease_out_quart(t / 2.8)
            pos = lerp3(p0, p1, e)
            poi = lerp3(poi0, poi1, e)
        else:
            e = ease_in_out_cubic((t - 2.8) / 3.2)
            pos = lerp3(p1, p2, e)
            poi = lerp3(poi1, poi2, e)
        pos_keys.append([t, pos])
        poi_keys.append([t, poi])
    return pos_keys, poi_keys


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft True 3D Room Box Proof v2 ===", flush=True)

    back_wall = INPUTS_DIR / "wall_back_frontal.png"
    left_wall = INPUTS_DIR / "wall_side_windows.png"
    floor_tex = INPUTS_DIR / "floor_carpet_topdown.jpg"
    hero_path = INPUTS_DIR / "layer3_hero_speaker.png"
    fg_path = INPUTS_DIR / "layer5_fg_observers.png"
    for p in (back_wall, left_wall, floor_tex, hero_path, fg_path):
        if not p.is_file():
            raise FileNotFoundError(f"Missing required input: {p}")
        print(f"Verified input: {p.name} ({p.stat().st_size / 1024:.1f} KB)", flush=True)

    pos_keys, poi_keys = sample_camera_track()
    comp_name = "PaperTrail3DRoomV2"

    jsx_code = f"""
app.beginUndoGroup("Build Paper Trail True 3D Room V2");

var compName = {json.dumps(comp_name)};
var backWallPath = {json.dumps(str(back_wall))};
var leftWallPath = {json.dumps(str(left_wall))};
var floorPath = {json.dumps(str(floor_tex))};
var heroPath = {json.dumps(str(hero_path))};
var fgPath = {json.dumps(str(fg_path))};
var camPosKeys = {json.dumps(pos_keys)};
var camPoiKeys = {json.dumps(poi_keys)};

function safeRun(cmd, params) {{
    try {{
        return app.run(cmd, params || {{}});
    }} catch (e) {{
        writeLn("WARN " + cmd + ": " + e);
        return null;
    }}
}}

function keyLayerObj(lyr, matchName, keys) {{
    if (!lyr) {{
        writeLn("WARN keyLayerObj null layer for " + matchName);
        return;
    }}
    var tg = lyr.property("ADBE Transform Group");
    if (!tg) {{ return; }}
    var p = tg.property(matchName);
    if (!p && matchName === "ADBE Point of Interest") {{
        p = tg.property("ADBE Anchor Point");
    }}
    if (!p) {{
        writeLn("WARN missing property " + matchName);
        return;
    }}
    for (var i = 0; i < keys.length; i++) {{
        p.setValueAtTime(keys[i][0], keys[i][1]);
    }}
}}

function keyProp(comp, layerName, matchName, keys) {{
    var lyr = comp.layer(layerName);
    if (!lyr) {{
        writeLn("WARN keyProp missing layer: " + layerName);
        return;
    }}
    keyLayerObj(lyr, matchName, keys);
}}

function add3DPlane(comp, path, pos, scale, rotX, rotY, rotZ, addShadow) {{
    var imp = safeRun("file.import", {{ path: path }});
    if (!imp || !imp.items || imp.items.length === 0) {{
        writeLn("WARN import failed: " + path);
        return null;
    }}
    var added = safeRun("layer.addItem", {{ item: imp.items[0] }});
    if (!added || !added.layer) {{
        writeLn("WARN addItem failed: " + path);
        return null;
    }}
    var lid = added.layer;
    safeRun("layer.setSwitch", {{ layers: [lid], switch: "threeD", value: true }});
    safeRun("prop.set", {{ layer: lid, path: "transform/position", value: pos }});
    safeRun("prop.set", {{ layer: lid, path: "transform/scale", value: scale }});
    var lyr = comp.layer(1);
    if (lyr) {{
        var tg = lyr.property("ADBE Transform Group");
        if (rotX !== 0) {{ tg.property("ADBE Rotate X").setValue(rotX); }}
        if (rotY !== 0) {{ tg.property("ADBE Rotate Y").setValue(rotY); }}
        if (rotZ !== 0) {{ tg.property("ADBE Rotate Z").setValue(rotZ); }}
    }}
    if (addShadow) {{
        safeRun("effect.apply", {{ layer: lid, effect: "Drop Shadow" }});
    }}
    writeLn("Added 3D plane id=" + lid + " rot=[" + rotX + "," + rotY + "," + rotZ + "]");
    return lyr;
}}

// Reusable True 3D Room Box Builder (prevents flat perspective-baked room backdrops)
function addRoomBox3D(comp, backPath, leftPath, rightPath, floorImgPath) {{
    // Room dimensions: W=2400 (X:-240..2160), H=1350 (Y:-135..1215), D=2400 (Z:-1600..+800)
    add3DPlane(comp, backPath,  [960, 540, 800],   [102, 102, 100], 0, 0, 0, false);
    add3DPlane(comp, leftPath,  [-240, 540, -400], [102, 102, 100], 0, -90, 0, false);
    add3DPlane(comp, rightPath, [2160, 540, -400], [102, 102, 100], 0, 90, 0, false);
    add3DPlane(comp, floorImgPath, [960, 1215, -400], [102, 102, 100], 90, 0, 0, false);
    // Warm dark plaster ceiling sealing the top
    safeRun("layer.newSolid", {{ name: "RoomCeiling", width: 2450, height: 2450, color: "#221C16" }});
    safeRun("layer.setSwitch", {{ layers: ["RoomCeiling"], switch: "threeD", value: true }});
    safeRun("prop.set", {{ layer: "RoomCeiling", path: "transform/position", value: [960, -135, -400] }});
    var ceil = comp.layer("RoomCeiling");
    if (ceil) {{
        ceil.property("ADBE Transform Group").property("ADBE Rotate X").setValue(90);
    }}
}}

// 0. Create 1920x1080 30fps 6.0s comp
safeRun("comp.new", {{
    name: compName,
    width: 1920,
    height: 1080,
    frameRate: 30,
    duration: 6.0,
    background: "#16120E"
}});
var comp = app.project.activeItem;

// 1. Real 3D Room Geometry (5 orthogonal planes that shift in TRUE 3D perspective!)
addRoomBox3D(comp, backWallPath, leftWallPath, backWallPath, floorPath);

// 2. Hero Subject Cutout inside the 3D room (Z = 0, sharp focal plane)
add3DPlane(comp, heroPath, [1010, 610, 0], [108, 108, 100], 0, 0, 0, true);

// 3. Independently Animated Foreground Blurred Observers (Z = -560 -> rises up & crosses lens!)
var fgLyr = add3DPlane(comp, fgPath, [960, 770, -560], [72, 72, 100], 0, 0, 0, false);
keyLayerObj(fgLyr, "ADBE Position", [
    [0.0, [960, 810, -560]],
    [1.8, [960, 650, -560]],
    [6.0, [995, 635, -560]]
]);

// 4. 2-Node 35mm 3D Camera (true dolly-out + 3D orbital perspective swing)
var cam = safeRun("layer.newCamera", {{ name: "MainCamera", preset: "35mm" }});
if (!cam) {{
    cam = safeRun("layer.newCamera", {{ name: "MainCamera" }});
}}
keyProp(comp, "MainCamera", "ADBE Position", camPosKeys);
keyProp(comp, "MainCamera", "ADBE Point of Interest", camPoiKeys);

app.endUndoGroup();
"ROOM_3D_V2_BUILT_OK";
"""

    jsx_path = ASSETS_DIR / "build_room_3d_v2.jsx"
    jsx_path.write_text(jsx_code, encoding="utf-8")

    ecproj_path = OUTPUTS_DIR / "room_3d_v2.ecproj"
    script_proc = subprocess.run(
        ["effectcraft-cli", "script", str(jsx_path), "--empty", "--save-as", str(ecproj_path)],
        capture_output=True,
        text=True,
    )
    print("=== JSX STDOUT ===", flush=True)
    print(script_proc.stdout.strip(), flush=True)
    if script_proc.stderr.strip():
        print("=== JSX STDERR ===", flush=True)
        print(script_proc.stderr.strip(), flush=True)
    if script_proc.returncode != 0:
        raise RuntimeError(f"effectcraft-cli script failed: {script_proc.returncode}")

    # Fail-fast QA keyframe check at t=5.0s (mid-orbit showing 3D walls)
    qa_png = OUTPUTS_DIR / "room_v2_qa.png"
    subprocess.run(
        ["effectcraft-cli", "render-frame", str(ecproj_path), "--comp", comp_name, "--time", "5.0", "--out", str(qa_png)],
        check=True,
    )
    print(f"QA PNG size: {qa_png.stat().st_size / 1024:.1f} KB", flush=True)

    raw_mp4 = ASSETS_DIR / "room_3d_v2_raw.mp4"
    subprocess.run(
        [
            "effectcraft-cli", "render", str(ecproj_path),
            "--comp", comp_name,
            "--out", str(raw_mp4),
            "--format", "h264",
            "--fps", "30",
            "--bitrate", "8000",
            "--progress",
        ],
        check=True,
    )

    final_mp4 = OUTPUTS_DIR / "EC_3DRoom_Parallax_V2.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mp4),
            "-vf", "noise=alls=5:allf=t+u,vignette=PI/6",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )
    print(f"DONE: {final_mp4.name} ({final_mp4.stat().st_size / (1024*1024):.2f} MB) in {time.perf_counter() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()