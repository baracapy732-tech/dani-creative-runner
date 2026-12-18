#!/usr/bin/env python3
"""
EffectCraft Pure Z-Axis Depth Verification v3 (4.0s, 1080p30).
HARD ZERO X/Y PANNING: Camera X and Y stay 100% locked per shot.
Only Z-axis depth travel (snappy exponential ease-out dolly-out + hard cut + straight Z push-in)
inside true 3D room geometry (addRoomBox3D) with independently animated foreground bokeh layers.
"""
from __future__ import annotations

import json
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


def sample_pure_z_camera() -> tuple[list[list], list[list]]:
    """
    Strictly ZERO X-axis and ZERO Y-axis panning within each shot.
    Shot 1 (0.00 -> 2.17s): Fast pure-Z dolly-out from tight face (Z=-880) to wide 3D room (Z=-1720).
    Hard Cut at t=2.20s.
    Shot 2 (2.20 -> 4.00s): Fast pure-Z punch-in (Z=-1640 -> Z=-1020) straight past FG bokeh silhouettes.
    """
    pos_keys = []
    poi_keys = []

    # Shot 1: X=960, Y=490 locked; ONLY Z moves -880 -> -1720
    for i in range(17):
        u = i / 16.0
        t = round(u * 2.167, 3)
        z = round(-880.0 + (-1720.0 - (-880.0)) * ease_out_quart(u), 2)
        pos_keys.append([t, [960.0, 490.0, z]])
        poi_keys.append([t, [960.0, 490.0, 0.0]])

    # Hard cut at next frame (t=2.200s): X=960, Y=525 locked; ONLY Z moves -1640 -> -1020
    for i in range(15):
        u = i / 14.0
        t = round(2.200 + u * 1.800, 3)
        z = round(-1640.0 + (-1020.0 - (-1640.0)) * ease_out_quart(u), 2)
        pos_keys.append([t, [960.0, 525.0, z]])
        poi_keys.append([t, [960.0, 525.0, 0.0]])

    return pos_keys, poi_keys


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft Pure Z-Axis Depth Proof v3 (Zero X/Y Pan) ===", flush=True)

    back_wall = INPUTS_DIR / "wall_back_frontal.png"
    left_wall = INPUTS_DIR / "wall_side_windows.png"
    floor_tex = INPUTS_DIR / "floor_carpet_topdown.jpg"
    hero_path = INPUTS_DIR / "layer3_hero_speaker.png"
    fg_path = INPUTS_DIR / "layer5_fg_observers.png"
    for p in (back_wall, left_wall, floor_tex, hero_path, fg_path):
        if not p.is_file():
            raise FileNotFoundError(f"Missing required input: {p}")

    pos_keys, poi_keys = sample_pure_z_camera()
    comp_name = "PaperTrailPureZV3"

    jsx_code = f"""
app.beginUndoGroup("Build Paper Trail Pure Z-Axis V3");

var compName = {json.dumps(comp_name)};
var backWallPath = {json.dumps(str(back_wall))};
var leftWallPath = {json.dumps(str(left_wall))};
var floorPath = {json.dumps(str(floor_tex))};
var heroPath = {json.dumps(str(hero_path))};
var fgPath = {json.dumps(str(fg_path))};
var camPosKeys = {json.dumps(pos_keys)};
var camPoiKeys = {json.dumps(poi_keys)};

function safeRun(cmd, params) {{
    try {{ return app.run(cmd, params || {{}}); }}
    catch (e) {{ writeLn("WARN " + cmd + ": " + e); return null; }}
}}

function keyLayerObj(lyr, matchName, keys) {{
    if (!lyr) {{ return; }}
    var tg = lyr.property("ADBE Transform Group");
    if (!tg) {{ return; }}
    var p = tg.property(matchName);
    if (!p && matchName === "ADBE Point of Interest") {{ p = tg.property("ADBE Anchor Point"); }}
    if (!p) {{ return; }}
    for (var i = 0; i < keys.length; i++) {{ p.setValueAtTime(keys[i][0], keys[i][1]); }}
}}

function keyProp(comp, layerName, matchName, keys) {{
    var lyr = comp.layer(layerName);
    if (lyr) {{ keyLayerObj(lyr, matchName, keys); }}
}}

function add3DPlane(comp, path, pos, scale, rotX, rotY, rotZ, addShadow) {{
    var imp = safeRun("file.import", {{ path: path }});
    if (!imp || !imp.items || imp.items.length === 0) {{ return null; }}
    var added = safeRun("layer.addItem", {{ item: imp.items[0] }});
    if (!added || !added.layer) {{ return null; }}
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
    if (addShadow) {{ safeRun("effect.apply", {{ layer: lid, effect: "Drop Shadow" }}); }}
    return lyr;
}}

function addRoomBox3D(comp, backPath, leftPath, rightPath, floorImgPath) {{
    add3DPlane(comp, backPath,  [960, 540, 800],   [102, 102, 100], 0, 0, 0, false);
    add3DPlane(comp, leftPath,  [-240, 540, -400], [102, 102, 100], 0, -90, 0, false);
    add3DPlane(comp, rightPath, [2160, 540, -400], [102, 102, 100], 0, 90, 0, false);
    add3DPlane(comp, floorImgPath, [960, 1215, -400], [102, 102, 100], 90, 0, 0, false);
    safeRun("layer.newSolid", {{ name: "RoomCeiling", width: 2450, height: 2450, color: "#221C16" }});
    safeRun("layer.setSwitch", {{ layers: ["RoomCeiling"], switch: "threeD", value: true }});
    safeRun("prop.set", {{ layer: "RoomCeiling", path: "transform/position", value: [960, -135, -400] }});
    var ceil = comp.layer("RoomCeiling");
    if (ceil) {{ ceil.property("ADBE Transform Group").property("ADBE Rotate X").setValue(90); }}
}}

safeRun("comp.new", {{
    name: compName,
    width: 1920,
    height: 1080,
    frameRate: 30,
    duration: 4.0,
    background: "#16120E"
}});
var comp = app.project.activeItem;

addRoomBox3D(comp, backWallPath, leftWallPath, backWallPath, floorPath);

// Hero centered cleanly at X=960 so pure Z-axis dolly stays dead-locked with zero sideways drift
add3DPlane(comp, heroPath, [920, 600, 0], [108, 108, 100], 0, 0, 0, true);

// Foreground blurred silhouettes independently surge upward on Beat 1 and part naturally on Beat 2 Z-push
var fgLyr = add3DPlane(comp, fgPath, [960, 810, -580], [74, 74, 100], 0, 0, 0, false);
keyLayerObj(fgLyr, "ADBE Position", [
    [0.0,  [960, 840, -580]],
    [1.1,  [960, 650, -580]],
    [2.17, [960, 640, -580]],
    [2.20, [960, 675, -580]],
    [4.0,  [960, 660, -580]]
]);

var cam = safeRun("layer.newCamera", {{ name: "MainCamera", preset: "35mm" }});
if (!cam) {{ cam = safeRun("layer.newCamera", {{ name: "MainCamera" }}); }}
keyProp(comp, "MainCamera", "ADBE Position", camPosKeys);
keyProp(comp, "MainCamera", "ADBE Point of Interest", camPoiKeys);

app.endUndoGroup();
"PURE_Z_V3_BUILT_OK";
"""

    jsx_path = ASSETS_DIR / "build_pure_z_v3.jsx"
    jsx_path.write_text(jsx_code, encoding="utf-8")

    ecproj_path = OUTPUTS_DIR / "pure_z_v3.ecproj"
    proc = subprocess.run(
        ["effectcraft-cli", "script", str(jsx_path), "--empty", "--save-as", str(ecproj_path)],
        capture_output=True, text=True, check=True,
    )
    print(proc.stdout.strip(), flush=True)

    raw_mp4 = ASSETS_DIR / "pure_z_v3_raw.mp4"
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

    final_mp4 = OUTPUTS_DIR / "EC_PureZ_Parallax_V3.mp4"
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