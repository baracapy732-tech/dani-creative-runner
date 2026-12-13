#!/usr/bin/env python3
"""
EffectCraft Headless Cloud Render: Snake Venom Scene 2 Chris Moran Proof Shot (6.0s, 1080p60).

Features:
- Private Drive download of transparent snake cutouts via stdlib urllib + DRIVE_TOKEN_JSON
- Authentic Google Fonts installed locally (Anton, EB Garamond Italic, DM Sans)
- Multi-plane 3D Z-space composition (no boxy cards):
  * Warm archival parchment backdrop (Z=+320) + monumental watermark "WEAPONS" (Z=+260)
  * Russell's Viper cutout (Z=-90) vs Black Mamba cutout (Z=+110) with Drop Shadow
  * Roughened Trim Paths ink callout rings (12fps Posterize Time + boil expression)
  * 50mm 3D Camera with Optical Depth of Field rack focus + heavy Bezier S-curve easing
  * Unified Multiply paper-tooth + lens vignette finish
"""

from __future__ import annotations

import json
import math
import os
import random
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


WORKDIR = Path.cwd().resolve()
ASSETS_DIR = WORKDIR / "work_assets"
OUTPUTS_DIR = WORKDIR / "outputs"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

DRIVE_ASSETS = {
    "russells_viper.png": "1Zqts94vE9uY2X1d8gHkHVz3lci5WWeAM",
    "black_mamba.png": "1WUNXJoaABXU7ROggH-vqRShJfTD4bGJ6",
}

GOOGLE_FONTS = {
    "Anton-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf",
    "EBGaramond-Italic.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/ebgaramond/EBGaramond-Italic%5Bwght%5D.ttf",
    "DMSans.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/dmsans/DMSans%5Bopsz%2Cwght%5D.ttf",
}


def download_drive_assets() -> dict[str, Path]:
    """Download private cutout PNGs directly from Google Drive using stdlib urllib."""
    token_raw = os.environ.get("DRIVE_TOKEN_JSON", "").strip()
    if not token_raw:
        raise RuntimeError("DRIVE_TOKEN_JSON env var is empty; cannot fetch private cutouts.")

    tok = json.loads(token_raw.lstrip(chr(0xfeff)))
    access_token = tok.get("token") or tok.get("access_token") or ""
    if tok.get("refresh_token") and tok.get("client_id") and tok.get("client_secret"):
        body = urllib.parse.urlencode(
            {
                "client_id": tok["client_id"],
                "client_secret": tok["client_secret"],
                "refresh_token": tok["refresh_token"],
                "grant_type": "refresh_token",
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            tok.get("token_uri", "https://oauth2.googleapis.com/token"),
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            access_token = json.loads(resp.read().decode("utf-8"))["access_token"]

    paths: dict[str, Path] = {}
    for fname, file_id in DRIVE_ASSETS.items():
        dest = ASSETS_DIR / fname
        url = f"https://www.googleapis.com/drive/v3/files/{file_id}?alt=media"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {access_token}"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
        im = Image.open(dest)
        print(f"Downloaded {fname} ({im.size[0]}x{im.size[1]}, mode={im.mode})", flush=True)
        paths[fname] = dest
    return paths


def install_editorial_fonts() -> None:
    """Install Anton, EB Garamond Italic, and DM Sans into ~/.local/share/fonts."""
    font_dir = Path.home() / ".local" / "share" / "fonts"
    font_dir.mkdir(parents=True, exist_ok=True)
    for fname, url in GOOGLE_FONTS.items():
        dest = font_dir / fname
        if not dest.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                dest.write_bytes(resp.read())
            print(f"Installed font: {fname} ({dest.stat().st_size // 1024} KB)", flush=True)
    subprocess.run(["fc-cache", "-f", str(font_dir)], check=False)


def generate_archival_paper_textures() -> tuple[Path, Path]:
    """Generate warm archival paper plate and top Multiply tooth/vignette overlay."""
    w, h = 1920, 1080
    rng = random.Random(77)

    base_path = ASSETS_DIR / "archival_paper_bg.png"
    gw, gh = 640, 360
    grain = Image.new("RGB", (gw, gh))
    gpx = grain.load()
    for y in range(gh):
        for x in range(gw):
            n = rng.randint(-7, 7)
            nx = (x / gw - 0.5) * 2.0
            ny = (y / gh - 0.5) * 2.0
            rad = nx * nx + ny * ny
            vig = int(-24.0 * max(0.0, rad - 0.25))
            r = max(0, min(255, 234 + n + vig))
            g = max(0, min(255, 227 + n + vig))
            b = max(0, min(255, 212 + n + vig - 2))
            gpx[x, y] = (r, g, b)
    base = grain.resize((w, h), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(base)
    for _ in range(420):
        fx = rng.randint(0, w - 1)
        fy = rng.randint(0, h - 1)
        fl = rng.randint(5, 22)
        ang = rng.uniform(0, math.pi * 2)
        fx2 = int(fx + math.cos(ang) * fl)
        fy2 = int(fy + math.sin(ang) * fl)
        c = rng.randint(190, 214)
        draw.line([(fx, fy), (fx2, fy2)], fill=(c, c - 7, c - 18), width=1)
    base.save(base_path)

    mult_path = ASSETS_DIR / "paper_vignette_multiply.png"
    mult = Image.new("RGB", (gw, gh))
    mpx = mult.load()
    for y in range(gh):
        for x in range(gw):
            n = rng.randint(-8, 3)
            nx = (x / gw - 0.5) * 2.0
            ny = (y / gh - 0.5) * 2.0
            rad = nx * nx + ny * ny
            vig = int(-42.0 * max(0.0, rad - 0.35))
            v = max(145, min(255, 250 + n + vig))
            mpx[x, y] = (v, max(140, v - 3), max(135, v - 7))
    mult_img = mult.resize((w, h), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(0.8))
    mult_img.save(mult_path)

    return base_path, mult_path


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft Scene 2 Chris Moran Proof Shot (6.0s, 1080p60) ===", flush=True)

    install_editorial_fonts()
    cutouts = download_drive_assets()
    paper_bg, paper_mult = generate_archival_paper_textures()

    comp_name = "Scene2Proof"
    viper_path = str(cutouts["russells_viper.png"])
    mamba_path = str(cutouts["black_mamba.png"])

    jsx_code = f"""
app.beginUndoGroup("Build Scene 2 Chris Moran Proof");

var compName = {json.dumps(comp_name)};
var paperBgPath = {json.dumps(str(paper_bg))};
var paperMultPath = {json.dumps(str(paper_mult))};
var viperPath = {json.dumps(viper_path)};
var mambaPath = {json.dumps(mamba_path)};

function safeRun(cmd, params) {{
    try {{
        return app.run(cmd, params || {{}});
    }} catch (e) {{
        writeLn("WARN " + cmd + ": " + e);
        return null;
    }}
}}

function easeKeys(prop, keys, infl) {{
    var inf = infl || 76;
    for (var i = 0; i < keys.length; i++) {{
        prop.setValueAtTime(keys[i][0], keys[i][1]);
    }}
    try {{
        var val = keys[0][1];
        var dims = (val && val.length) ? val.length : 1;
        var easeArr = [];
        for (var d = 0; d < dims; d++) {{
            easeArr.push(new KeyframeEase(0, inf));
        }}
        for (var k = 1; k <= prop.numKeys; k++) {{
            prop.setTemporalEaseAtKey(k, easeArr, easeArr);
        }}
    }} catch (e) {{
        writeLn("NOTE ease fallback: " + e);
    }}
}}

function keyTransform(comp, layerName, matchName, keys, infl) {{
    var lyr = comp.layer(layerName);
    if (!lyr) {{
        writeLn("WARN missing layer for keyTransform: " + layerName);
        return;
    }}
    var p = lyr.property("ADBE Transform Group").property(matchName);
    easeKeys(p, keys, infl);
}}

// 0. Create 1920x1080 60fps 6.0s composition
app.run("comp.new", {{
    name: compName,
    width: 1920,
    height: 1080,
    frameRate: 60,
    duration: 6.0,
    background: "#E9E2D2"
}});
var comp = app.project.activeItem;

// 1. Archival paper backdrop far back at Z=+320 for genuine depth parallax
var impBg = safeRun("file.import", {{ path: paperBgPath }});
if (impBg && impBg.items && impBg.items.length > 0) {{
    var bgLyr = safeRun("layer.addItem", {{ item: impBg.items[0] }});
    if (bgLyr && bgLyr.layer) {{
        var id = bgLyr.layer;
        safeRun("layer.setSwitch", {{ layers: [id], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: id, path: "transform/position", value: [960, 540, 320] }});
        safeRun("prop.set", {{ layer: id, path: "transform/scale", value: [185, 185, 100] }});
        writeLn("Placed archival paper backdrop id=" + id);
    }}
}}

// 2. Monumental faint archival watermark "WEAPONS" at Z=+260
safeRun("layer.newText", {{
    name: "WatermarkWeapons",
    text: "WEAPONS",
    font: "Anton",
    size: 460,
    fill: "#C8BDA7"
}});
safeRun("layer.setSwitch", {{ layers: ["WatermarkWeapons"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "WatermarkWeapons", path: "transform/position", value: [960, 620, 260] }});
safeRun("prop.set", {{ layer: "WatermarkWeapons", path: "transform/opacity", value: 18 }});

// 3. Center brass vertical divider line (Z=+10)
safeRun("layer.newSolid", {{
    name: "CenterDivider",
    width: 3,
    height: 780,
    color: "#B5A47A"
}});
safeRun("layer.setSwitch", {{ layers: ["CenterDivider"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "CenterDivider", path: "transform/position", value: [960, 540, 10] }});
keyTransform(comp, "CenterDivider", "ADBE Scale", [
    [1.80, [100, 0, 100]],
    [2.85, [100, 100, 100]]
], 78);

// 4. LEFT PLANE: Russell's Viper cutout (Z=-90, razor-sharp hero plane 1)
var impViper = safeRun("file.import", {{ path: viperPath }});
if (impViper && impViper.items && impViper.items.length > 0) {{
    var vLyr = safeRun("layer.addItem", {{ item: impViper.items[0] }});
    if (vLyr && vLyr.layer) {{
        var vid = vLyr.layer;
        safeRun("layer.setSwitch", {{ layers: [vid], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: vid, path: "transform/position", value: [515, 415, -90] }});
        safeRun("prop.set", {{ layer: vid, path: "transform/scale", value: [60, 60, 100] }});
        safeRun("effect.apply", {{ layer: vid, effect: "Drop Shadow" }});
        writeLn("Placed Russell's Viper cutout id=" + vid);
    }}
}}

// Viper typography stack (Z=-70, clean editorial hierarchy)
safeRun("layer.newText", {{
    name: "ViperEyebrow",
    text: "Hemotoxin",
    font: "EB Garamond",
    size: 48,
    fill: "#C44536"
}});
safeRun("layer.setSwitch", {{ layers: ["ViperEyebrow"], switch: "threeD", value: true }});
keyTransform(comp, "ViperEyebrow", "ADBE Position", [
    [0.50, [515, 815, -70]],
    [1.20, [515, 788, -70]]
], 80);
keyTransform(comp, "ViperEyebrow", "ADBE Opacity", [
    [0.50, 0],
    [1.05, 100]
], 70);

safeRun("layer.newText", {{
    name: "ViperTitle",
    text: "RUSSELL'S VIPER",
    font: "Anton",
    size: 82,
    fill: "#191716"
}});
safeRun("layer.setSwitch", {{ layers: ["ViperTitle"], switch: "threeD", value: true }});
keyTransform(comp, "ViperTitle", "ADBE Position", [
    [0.65, [515, 900, -70]],
    [1.35, [515, 868, -70]]
], 80);
keyTransform(comp, "ViperTitle", "ADBE Opacity", [
    [0.65, 0],
    [1.15, 100]
], 70);

safeRun("layer.newSolid", {{
    name: "ViperRule",
    width: 470,
    height: 4,
    color: "#C44536"
}});
safeRun("layer.setSwitch", {{ layers: ["ViperRule"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "ViperRule", path: "transform/position", value: [515, 895, -70] }});
keyTransform(comp, "ViperRule", "ADBE Scale", [
    [0.85, [0, 100, 100]],
    [1.55, [100, 100, 100]]
], 82);

safeRun("layer.newText", {{
    name: "ViperSub",
    text: "Targets the bloodstream",
    font: "DM Sans",
    size: 32,
    fill: "#4A453F"
}});
safeRun("layer.setSwitch", {{ layers: ["ViperSub"], switch: "threeD", value: true }});
keyTransform(comp, "ViperSub", "ADBE Position", [
    [1.00, [515, 965, -70]],
    [1.65, [515, 945, -70]]
], 80);
keyTransform(comp, "ViperSub", "ADBE Opacity", [
    [1.00, 0],
    [1.50, 100]
], 70);

// Hand-drawn terracotta ink ring circling Russell's Viper eye + head (Trim Paths + Roughen Edges + 12fps)
var vInk = comp.layers.addShape();
vInk.name = "ViperInkRing";
vInk.threeDLayer = true;
var vGrp = vInk.property("ADBE Root Vectors Group").addProperty("ADBE Vector Group");
var vCont = vGrp.property("ADBE Vectors Group");
var vEll = vCont.addProperty("ADBE Vector Shape - Ellipse");
vEll.property("ADBE Vector Ellipse Size").setValue([240, 170]);
var vStr = vCont.addProperty("ADBE Vector Graphic - Stroke");
vStr.property("ADBE Vector Stroke Color").setValue([0.77, 0.27, 0.21, 1.0]);
vStr.property("ADBE Vector Stroke Width").setValue(6);
var vTrim = vCont.addProperty("ADBE Vector Filter - Trim");
easeKeys(vTrim.property("ADBE Vector Trim End"), [[0.30, 0], [1.15, 100]], 78);
vInk.property("ADBE Transform Group").property("ADBE Position").setValue([418, 260, -110]);
vInk.property("ADBE Transform Group").property("ADBE Rotate Z").setValue(-8);
safeRun("effect.apply", {{ layer: "ViperInkRing", effect: "Roughen Edges" }});
safeRun("effect.apply", {{ layer: "ViperInkRing", effect: "Posterize Time" }});

// 5. RIGHT PLANE: Black Mamba cutout (Z=+110, 200px deeper for real optical DOF rack focus!)
var impMamba = safeRun("file.import", {{ path: mambaPath }});
if (impMamba && impMamba.items && impMamba.items.length > 0) {{
    var mLyr = safeRun("layer.addItem", {{ item: impMamba.items[0] }});
    if (mLyr && mLyr.layer) {{
        var mid = mLyr.layer;
        safeRun("layer.setSwitch", {{ layers: [mid], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: mid, path: "transform/position", value: [1435, 425, 110] }});
        safeRun("prop.set", {{ layer: mid, path: "transform/scale", value: [54, 54, 100] }});
        safeRun("effect.apply", {{ layer: mid, effect: "Drop Shadow" }});
        writeLn("Placed Black Mamba cutout id=" + mid);
    }}
}}

// Black Mamba typography stack (Z=+100)
safeRun("layer.newText", {{
    name: "MambaEyebrow",
    text: "Neurotoxin",
    font: "EB Garamond",
    size: 48,
    fill: "#2F5DA8"
}});
safeRun("layer.setSwitch", {{ layers: ["MambaEyebrow"], switch: "threeD", value: true }});
keyTransform(comp, "MambaEyebrow", "ADBE Position", [
    [2.65, [1435, 815, 100]],
    [3.35, [1435, 788, 100]]
], 80);
keyTransform(comp, "MambaEyebrow", "ADBE Opacity", [
    [2.65, 0],
    [3.15, 100]
], 70);

safeRun("layer.newText", {{
    name: "MambaTitle",
    text: "BLACK MAMBA",
    font: "Anton",
    size: 82,
    fill: "#191716"
}});
safeRun("layer.setSwitch", {{ layers: ["MambaTitle"], switch: "threeD", value: true }});
keyTransform(comp, "MambaTitle", "ADBE Position", [
    [2.80, [1435, 900, 100]],
    [3.50, [1435, 868, 100]]
], 80);
keyTransform(comp, "MambaTitle", "ADBE Opacity", [
    [2.80, 0],
    [3.30, 100]
], 70);

safeRun("layer.newSolid", {{
    name: "MambaRule",
    width: 440,
    height: 4,
    color: "#2F5DA8"
}});
safeRun("layer.setSwitch", {{ layers: ["MambaRule"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "MambaRule", path: "transform/position", value: [1435, 895, 100] }});
keyTransform(comp, "MambaRule", "ADBE Scale", [
    [3.00, [0, 100, 100]],
    [3.65, [100, 100, 100]]
], 82);

safeRun("layer.newText", {{
    name: "MambaSub",
    text: "Targets the nervous system",
    font: "DM Sans",
    size: 32,
    fill: "#4A453F"
}});
safeRun("layer.setSwitch", {{ layers: ["MambaSub"], switch: "threeD", value: true }});
keyTransform(comp, "MambaSub", "ADBE Position", [
    [3.15, [1435, 965, 100]],
    [3.80, [1435, 945, 100]]
], 80);
keyTransform(comp, "MambaSub", "ADBE Opacity", [
    [3.15, 0],
    [3.65, 100]
], 70);

// Hand-drawn cobalt ink ring circling Black Mamba fangs (Trim Paths + Roughen Edges + 12fps)
var mInk = comp.layers.addShape();
mInk.name = "MambaInkRing";
mInk.threeDLayer = true;
var mGrp = mInk.property("ADBE Root Vectors Group").addProperty("ADBE Vector Group");
var mCont = mGrp.property("ADBE Vectors Group");
var mEll = mCont.addProperty("ADBE Vector Shape - Ellipse");
mEll.property("ADBE Vector Ellipse Size").setValue([235, 175]);
var mStr = mCont.addProperty("ADBE Vector Graphic - Stroke");
mStr.property("ADBE Vector Stroke Color").setValue([0.18, 0.36, 0.66, 1.0]);
mStr.property("ADBE Vector Stroke Width").setValue(6);
var mTrim = mCont.addProperty("ADBE Vector Filter - Trim");
easeKeys(mTrim.property("ADBE Vector Trim End"), [[2.50, 0], [3.35, 100]], 78);
mInk.property("ADBE Transform Group").property("ADBE Position").setValue([1535, 250, 85]);
mInk.property("ADBE Transform Group").property("ADBE Rotate Z").setValue(6);
safeRun("effect.apply", {{ layer: "MambaInkRing", effect: "Roughen Edges" }});
safeRun("effect.apply", {{ layer: "MambaInkRing", effect: "Posterize Time" }});

// 6. 50mm 3D Camera with Chris Moran Weighted Pan + Optical Depth of Field Rack Focus
var camRes = safeRun("layer.newCamera", {{ name: "MainCamera", preset: "50mm" }});
if (!camRes) {{
    safeRun("layer.newCamera", {{ name: "MainCamera" }});
}}
var camLyr = comp.layer("MainCamera");
if (camLyr) {{
    var camPos = camLyr.property("ADBE Transform Group").property("ADBE Position");
    easeKeys(camPos, [
        [0.00, [560, 495, -1480]],
        [2.05, [520, 520, -1380]],
        [3.75, [1420, 515, -1280]],
        [5.85, [960, 540, -2480]]
    ], 82);

    try {{
        var camOpts = camLyr.property("ADBE Camera Options Group");
        camOpts.property("ADBE Camera Depth of Field").setValue(1);
        easeKeys(camOpts.property("ADBE Camera Focus Distance"), [
            [0.00, 1390],
            [2.05, 1290],
            [3.75, 1390],
            [5.85, 2480]
        ], 82);
        easeKeys(camOpts.property("ADBE Camera Aperture"), [
            [0.00, 88],
            [3.75, 88],
            [5.85, 24]
        ], 78);
        writeLn("Enabled Camera Depth of Field + optical rack focus!");
    }} catch (e) {{
        writeLn("NOTE Camera DOF options: " + e);
    }}
}}

// 7. Top paper-tooth + warm vignette Multiply overlay (unifies all planes onto one physical sheet)
var impMult = safeRun("file.import", {{ path: paperMultPath }});
if (impMult && impMult.items && impMult.items.length > 0) {{
    var multLyr = safeRun("layer.addItem", {{ item: impMult.items[0] }});
    if (multLyr && multLyr.layer) {{
        var mid2 = multLyr.layer;
        safeRun("layer.setBlendMode", {{ layers: [mid2], mode: "Multiply" }});
        safeRun("prop.set", {{ layer: mid2, path: "transform/opacity", value: 42 }});
        writeLn("Wired PaperVignetteMultiply id=" + mid2);
    }}
}}

app.endUndoGroup();
"SCENE2_PROOF_OK";
"""

    jsx_path = ASSETS_DIR / "build_scene2_proof.jsx"
    jsx_path.write_text(jsx_code, encoding="utf-8")

    ecproj_path = OUTPUTS_DIR / "scene2_proof.ecproj"
    script_proc = subprocess.run(
        ["effectcraft-cli", "script", str(jsx_path), "--empty", "--save-as", str(ecproj_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    print("=== JSX STDOUT ===", flush=True)
    print(script_proc.stdout.strip(), flush=True)

    # Wire 12fps Posterize Time + Roughen Edges boil on both hand-drawn ink rings
    for ring_name in ("ViperInkRing", "MambaInkRing"):
        props_proc = subprocess.run(
            ["effectcraft-cli", "props", comp_name, ring_name, "--flat", "--project", str(ecproj_path), "--json"],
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
                                ["effectcraft-cli", "set", comp_name, ring_name, ppath, "12", "--project", str(ecproj_path), "--save"],
                                check=False,
                            )
                        elif low.endswith("/evolution"):
                            subprocess.run(
                                ["effectcraft-cli", "set", comp_name, ring_name, ppath, "0", "--expression", "Math.floor(time*12)*37", "--project", str(ecproj_path), "--save"],
                                check=False,
                            )
                        elif low.endswith("/border"):
                            subprocess.run(
                                ["effectcraft-cli", "set", comp_name, ring_name, ppath, "5", "--project", str(ecproj_path), "--save"],
                                check=False,
                            )
            except Exception as exc:
                print(f"Props parse note on {ring_name}: {exc}", flush=True)

    # Render 3 QA stills (Viper hero @ 1.6s, Mamba rack @ 3.6s, Wide two-shot @ 5.8s)
    for label, t_sec in (("viper", "1.6"), ("mamba", "3.6"), ("wide", "5.8")):
        out_png = OUTPUTS_DIR / f"s2_ec_qa_{label}.png"
        subprocess.run(
            ["effectcraft-cli", "render-frame", str(ecproj_path), "--comp", comp_name, "--time", t_sec, "--out", str(out_png)],
            check=True,
        )
        print(f"Rendered QA {label} ({out_png.stat().st_size / 1024:.1f} KB)", flush=True)

    # Render full 6.0s (360 frames) 1080p60 H.264 MP4
    mp4_path = OUTPUTS_DIR / "scene2_effectcraft_proof_60fps.mp4"
    t_mp4 = time.perf_counter()
    subprocess.run(
        [
            "effectcraft-cli",
            "render",
            str(ecproj_path),
            "--comp",
            comp_name,
            "--out",
            str(mp4_path),
            "--format",
            "h264",
            "--fps",
            "60",
            "--bitrate",
            "4800",
            "--progress",
        ],
        check=True,
    )
    render_sec = time.perf_counter() - t_mp4
    mp4_mb = mp4_path.stat().st_size / (1024 * 1024)
    print(
        f"Rendered 360-frame 1080p60 MP4 ({mp4_mb:.2f} MB) in {render_sec:.2f}s "
        f"({360.0 / max(render_sec, 0.01):.1f} fps)",
        flush=True,
    )
    print(f"Total job wall time: {time.perf_counter() - t0:.2f}s", flush=True)


if __name__ == "__main__":
    main()
