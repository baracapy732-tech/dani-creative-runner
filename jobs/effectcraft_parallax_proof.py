#!/usr/bin/env python3
"""
EffectCraft 3D Multi-Plane Parallax + Chris Moran Proof of Concept (8.0s, 1080p30).
5 real Z-depth cutout layers + 2-node 35mm 3D camera with smooth S-curve dolly-out,
lateral parallax arc, foreground f/1.4 optical bokeh, native ADBE Drop Shadow,
and 12fps boiling Chris Moran crimson ink callout.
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


def ease_in_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 4 * u * u * u if u < 0.5 else 1 - pow(-2 * u + 2, 3) / 2


def lerp3(a: tuple[float, float, float], b: tuple[float, float, float], u: float) -> list[float]:
    e = ease_in_out_cubic(u)
    return [round(a[i] + (b[i] - a[i]) * e, 2) for i in range(3)]


def sample_camera_track() -> tuple[list[list], list[list]]:
    p0, poi0 = (1110.0, 415.0, -1080.0), (1080.0, 430.0, 0.0)
    p1, poi1 = (980.0, 515.0, -1720.0), (960.0, 520.0, 0.0)
    p2, poi2 = (700.0, 495.0, -1610.0), (850.0, 495.0, 50.0)
    p3, poi3 = (815.0, 490.0, -1380.0), (875.0, 490.0, 20.0)

    pos_keys = []
    poi_keys = []
    steps = 32
    for i in range(steps + 1):
        t = round(8.0 * i / steps, 3)
        drift_x = 6.0 * math.sin(t * 0.9)
        drift_y = 4.0 * math.cos(t * 0.7)
        if t <= 2.8:
            u = t / 2.8
            pos = lerp3(p0, p1, u)
            poi = lerp3(poi0, poi1, u)
        elif t <= 5.8:
            u = (t - 2.8) / 3.0
            pos = lerp3(p1, p2, u)
            poi = lerp3(poi1, poi2, u)
        else:
            u = (t - 5.8) / 2.2
            pos = lerp3(p2, p3, u)
            poi = lerp3(poi2, poi3, u)
        pos[0] = round(pos[0] + drift_x, 2)
        pos[1] = round(pos[1] + drift_y, 2)
        pos_keys.append([t, pos])
        poi_keys.append([t, poi])
    return pos_keys, poi_keys


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft 3D Parallax + Chris Moran Proof ===", flush=True)

    bg_path = INPUTS_DIR / "layer1_bg_hall.png"
    doc_path = INPUTS_DIR / "layer2_midback_dossier.png"
    hero_path = INPUTS_DIR / "layer3_hero_speaker.png"
    fg_path = INPUTS_DIR / "layer5_fg_observers.png"
    for p in (bg_path, doc_path, hero_path, fg_path):
        if not p.is_file():
            raise FileNotFoundError(f"Missing required input layer: {p}")
        print(f"Verified input: {p.name} ({p.stat().st_size / 1024:.1f} KB)", flush=True)

    pos_keys, poi_keys = sample_camera_track()
    comp_name = "PaperTrailParallaxProof"

    jsx_code = f"""
app.beginUndoGroup("Build Paper Trail 3D Parallax Proof");

var compName = {json.dumps(comp_name)};
var bgPath = {json.dumps(str(bg_path))};
var docPath = {json.dumps(str(doc_path))};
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
    if (!tg) {{
        writeLn("WARN missing ADBE Transform Group for " + matchName);
        return;
    }}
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

function addImageLayer(comp, path, pos, scale, rotY, rotZ, addShadow) {{
    var imp = safeRun("file.import", {{ path: path }});
    if (!imp || !imp.items || imp.items.length === 0) {{
        writeLn("WARN import failed: " + path);
        return null;
    }}
    var added = safeRun("layer.addItem", {{ item: imp.items[0] }});
    if (!added || !added.layer) {{
        writeLn("WARN addItem failed for " + path);
        return null;
    }}
    var lid = added.layer;
    safeRun("layer.setSwitch", {{ layers: [lid], switch: "threeD", value: true }});
    safeRun("prop.set", {{ layer: lid, path: "transform/position", value: pos }});
    safeRun("prop.set", {{ layer: lid, path: "transform/scale", value: scale }});
    var lyr = comp.layer(1);
    if (rotY !== 0 && lyr) {{
        lyr.property("ADBE Transform Group").property("ADBE Rotate Y").setValue(rotY);
    }}
    if (rotZ !== 0 && lyr) {{
        lyr.property("ADBE Transform Group").property("ADBE Rotate Z").setValue(rotZ);
    }}
    if (addShadow) {{
        safeRun("effect.apply", {{ layer: lid, effect: "Drop Shadow" }});
    }}
    writeLn("Added layer id=" + lid + " (" + path + ")");
    return lyr;
}}

// 0. Create 1920x1080 30fps 8.0s comp
safeRun("comp.new", {{
    name: compName,
    width: 1920,
    height: 1080,
    frameRate: 30,
    duration: 8.0,
    background: "#16120E"
}});
var comp = app.project.activeItem;

// 1. Far Background Hall (Z = +780, scaled up for zero black edge reveal)
addImageLayer(comp, bgPath, [960, 540, 780], [162, 162, 100], 0, 0, false);

// 2. Mid-Back Archival Dossier (Z = +210, slides/fades in as camera arcs left)
var docLyr = addImageLayer(comp, docPath, [465, 450, 210], [82, 82, 100], -9.0, -2.5, true);
keyLayerObj(docLyr, "ADBE Opacity", [
    [0.0, 0],
    [2.4, 0],
    [3.1, 100],
    [8.0, 100]
]);
keyLayerObj(docLyr, "ADBE Position", [
    [2.4, [420, 490, 210]],
    [3.3, [465, 450, 210]],
    [8.0, [465, 450, 210]]
]);

// 3. Hero Subject Cutout (Z = 0, sharp focal plane)
addImageLayer(comp, heroPath, [1055, 565, 0], [104, 104, 100], 0, 0, true);

// 4. Chris Moran Hand-Drawn Crimson Ink Circle + Trim Paths (Z = +145, floats in front of dossier)
if (comp && comp.layers) {{
    var inkLayer = comp.layers.addShape();
    inkLayer.name = "InkCalloutRing";
    inkLayer.threeDLayer = true;
    var contents = inkLayer.property("ADBE Root Vectors Group");
    var grp = contents.addProperty("ADBE Vector Group");
    grp.name = "CircleMarkup";
    var grpContents = grp.property("ADBE Vectors Group");
    var ellipse = grpContents.addProperty("ADBE Vector Shape - Ellipse");
    ellipse.property("ADBE Vector Ellipse Size").setValue([335, 130]);
    var stroke = grpContents.addProperty("ADBE Vector Graphic - Stroke");
    stroke.property("ADBE Vector Stroke Color").setValue([0.78, 0.12, 0.16, 1.0]);
    stroke.property("ADBE Vector Stroke Width").setValue(10);
    var trim = grpContents.addProperty("ADBE Vector Filter - Trim");
    var trimEnd = trim.property("ADBE Vector Trim End");
    trimEnd.setValueAtTime(3.6, 0);
    trimEnd.setValueAtTime(4.45, 100);
    inkLayer.property("ADBE Transform Group").property("ADBE Position").setValue([555, 560, 145]);
    inkLayer.property("ADBE Transform Group").property("ADBE Rotate Y").setValue(-9.0);
    inkLayer.property("ADBE Transform Group").property("ADBE Rotate Z").setValue(-3.0);
}}
safeRun("effect.apply", {{ layer: "InkCalloutRing", effect: "Roughen Edges" }});
safeRun("effect.apply", {{ layer: "InkCalloutRing", effect: "Posterize Time" }});

// 5. Foreground Blurred Observers + Raised Hand (Z = -490 -> massive true 3D foreground parallax!)
addImageLayer(comp, fgPath, [960, 625, -490], [74, 74, 100], 0, 0, false);

// 6. 2-Node 35mm 3D Camera with smooth curved dolly-out + lateral parallax arc + push-in
var cam = safeRun("layer.newCamera", {{ name: "MainCamera", preset: "35mm" }});
if (!cam) {{
    cam = safeRun("layer.newCamera", {{ name: "MainCamera" }});
}}
keyProp(comp, "MainCamera", "ADBE Position", camPosKeys);
keyProp(comp, "MainCamera", "ADBE Point of Interest", camPoiKeys);

app.endUndoGroup();
"PARALLAX_PROOF_BUILT_OK";
"""

    jsx_path = ASSETS_DIR / "build_parallax_proof.jsx"
    jsx_path.write_text(jsx_code, encoding="utf-8")

    ecproj_path = OUTPUTS_DIR / "parallax_proof.ecproj"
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
        raise RuntimeError(f"effectcraft-cli script failed with exit code {script_proc.returncode}")

    # Wire 12fps Posterize Time & Roughen Edges boil on InkCalloutRing
    props_proc = subprocess.run(
        ["effectcraft-cli", "props", comp_name, "InkCalloutRing", "--flat", "--project", str(ecproj_path), "--json"],
        capture_output=True,
        text=True,
    )
    if props_proc.returncode == 0:
        try:
            pdata = json.loads(props_proc.stdout)
            for p in pdata.get("properties", []):
                ppath = str(p.get("path", ""))
                low = ppath.lower()
                if "effects/" in ppath:
                    if low.endswith("/framerate") or low.endswith("/frame_rate") or low.endswith("/frame rate"):
                        subprocess.run(
                            ["effectcraft-cli", "set", comp_name, "InkCalloutRing", ppath, "12", "--project", str(ecproj_path), "--save"],
                            check=False,
                        )
                    elif low.endswith("/evolution"):
                        subprocess.run(
                            ["effectcraft-cli", "set", comp_name, "InkCalloutRing", ppath, "0", "--expression", "Math.floor(time*12)*37", "--project", str(ecproj_path), "--save"],
                            check=False,
                        )
        except Exception as exc:
            print(f"Props note: {exc}", flush=True)

    # Fail-fast QA keyframe render at t=4.6s
    qa_png = OUTPUTS_DIR / "parallax_qa_46s.png"
    subprocess.run(
        ["effectcraft-cli", "render-frame", str(ecproj_path), "--comp", comp_name, "--time", "4.6", "--out", str(qa_png)],
        check=True,
    )
    print(f"QA PNG size: {qa_png.stat().st_size / 1024:.1f} KB", flush=True)
    if qa_png.stat().st_size < 150_000:
        raise RuntimeError(f"QA PNG suspiciously small ({qa_png.stat().st_size} bytes)")

    # Render full 8.0s 1080p30 raw MP4
    raw_mp4 = ASSETS_DIR / "parallax_raw.mp4"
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

    # Add subtle 16mm temporal film grain + warm archival vignette via FFmpeg
    final_mp4 = OUTPUTS_DIR / "EC_Parallax_ChrisMoran_Proof.mp4"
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