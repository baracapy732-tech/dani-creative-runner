#!/usr/bin/env python3
"""
EffectCraft Headless Cloud Runner Test: Chris Moran / Vox-Style Editorial Shot.

Builds a 5.0s, 1920x1080, 60fps 2.5D editorial motion-graphics test composition
via `effectcraft-cli script` (AE-style JSX + app.run engine commands), saves
`.ecproj`, renders a QA PNG frame and full H.264 MP4, and reports render speed.
"""

from __future__ import annotations

import json
import math
import random
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


WORKDIR = Path.cwd().resolve()
ASSETS_DIR = WORKDIR / "work_assets"
OUTPUTS_DIR = WORKDIR / "outputs"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def generate_archival_paper_textures() -> tuple[Path, Path]:
    """Generate warm archival parchment base and subtle fiber multiply overlay."""
    w, h = 1920, 1080
    rng = random.Random(42)

    base_path = ASSETS_DIR / "paper_base.png"
    gw, gh = 480, 270
    grain = Image.new("RGB", (gw, gh))
    gpx = grain.load()
    for y in range(gh):
        for x in range(gw):
            n = rng.randint(-10, 10)
            nx = (x / gw - 0.5) * 2.0
            ny = (y / gh - 0.5) * 2.0
            vig = int(-18.0 * (nx * nx + ny * ny))
            r = max(0, min(255, 239 + n + vig))
            g = max(0, min(255, 231 + n + vig))
            b = max(0, min(255, 214 + n + vig - 2))
            gpx[x, y] = (r, g, b)
    base = grain.resize((w, h), Image.Resampling.BICUBIC)

    draw = ImageDraw.Draw(base)
    for y in range(140, h - 120, 96):
        draw.line([(120, y), (w - 120, y)], fill=(222, 212, 192), width=1)
    for _ in range(340):
        fx = rng.randint(0, w - 1)
        fy = rng.randint(0, h - 1)
        fl = rng.randint(4, 18)
        ang = rng.uniform(0, math.pi * 2)
        fx2 = int(fx + math.cos(ang) * fl)
        fy2 = int(fy + math.sin(ang) * fl)
        c = rng.randint(192, 215)
        draw.line([(fx, fy), (fx2, fy2)], fill=(c, c - 8, c - 20), width=1)
    base.save(base_path)

    mult_path = ASSETS_DIR / "paper_multiply.png"
    mult = Image.new("RGB", (gw, gh))
    mpx = mult.load()
    for y in range(gh):
        for x in range(gw):
            n = rng.randint(-9, 4)
            nx = (x / gw - 0.5) * 2.0
            ny = (y / gh - 0.5) * 2.0
            vig = int(-26.0 * max(0.0, (nx * nx + ny * ny) - 0.30))
            v = max(172, min(255, 249 + n + vig))
            mpx[x, y] = (v, max(166, v - 3), max(160, v - 7))
    mult_img = mult.resize((w, h), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(0.6))
    mult_img.save(mult_path)

    return base_path, mult_path


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft Chris Moran / Vox-Style Headless Test v2 ===", flush=True)

    paper_base, paper_mult = generate_archival_paper_textures()
    print(f"Generated procedural archival textures: {paper_base.name}, {paper_mult.name}", flush=True)

    comp_name = "ChrisMoranTest"
    chosen_font = "DejaVu Serif"

    jsx_code = f"""
app.beginUndoGroup("Build Chris Moran Test");

var compName = {json.dumps(comp_name)};
var chosenFont = {json.dumps(chosen_font)};
var paperBasePath = {json.dumps(str(paper_base))};
var paperMultPath = {json.dumps(str(paper_mult))};

function safeRun(cmd, params) {{
    try {{
        return app.run(cmd, params || {{}});
    }} catch (e) {{
        writeLn("WARN " + cmd + ": " + e);
        return null;
    }}
}}

function setYRot(comp, layerName, deg) {{
    try {{
        var lyr = comp.layer(layerName);
        if (lyr) {{
            lyr.property("ADBE Transform Group").property("ADBE Rotate Y").setValue(deg);
        }}
    }} catch (e) {{
        writeLn("WARN setYRot " + layerName + ": " + e);
    }}
}}

// 0. Create 1920x1080 60fps 5.0s composition
var cRes = app.run("comp.new", {{
    name: compName,
    width: 1920,
    height: 1080,
    frameRate: 60,
    duration: 5.0,
    background: "#EFE7D6"
}});
writeLn("Created comp: " + JSON.stringify(cRes));
var comp = app.project.activeItem;

// 1. Warm archival paper base (imported PNG, positioned back at Z=+140 for parallax)
var impBase = safeRun("file.import", {{ path: paperBasePath }});
if (impBase && impBase.items && impBase.items.length > 0) {{
    var bgFoot = safeRun("layer.addItem", {{ item: impBase.items[0] }});
    if (bgFoot && bgFoot.layer) {{
        var bgId = bgFoot.layer;
        safeRun("layer.setSwitch", {{ layers: [bgId], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: bgId, path: "transform/position", value: [960, 540, 140] }});
        safeRun("prop.set", {{ layer: bgId, path: "transform/scale", value: [130, 130, 100] }});
        writeLn("Wired PaperTextureBase layer id=" + bgId);
    }}
}}

// 2. Editorial archival card plate (3D at Z=0, crisp ivory card with soft drop shadow)
safeRun("layer.newSolid", {{
    name: "EditorialCard",
    width: 1380,
    height: 680,
    color: "#F9F4E8"
}});
safeRun("layer.setSwitch", {{ layers: ["EditorialCard"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "EditorialCard", path: "transform/position", value: [960, 545, 0] }});
setYRot(comp, "EditorialCard", -3.2);
safeRun("effect.apply", {{ layer: "EditorialCard", effect: "Drop Shadow" }});

// Terracotta top rule bar on card
safeRun("layer.newSolid", {{
    name: "TopRuleBar",
    width: 1180,
    height: 7,
    color: "#B83A2D"
}});
safeRun("layer.setSwitch", {{ layers: ["TopRuleBar"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "TopRuleBar", path: "transform/position", value: [960, 290, -10] }});
setYRot(comp, "TopRuleBar", -3.2);
safeRun("prop.addKey", {{
    layer: "TopRuleBar",
    path: "transform/scale",
    keys: [
        {{ time: 0.15, value: [0, 100, 100] }},
        {{ time: 0.85, value: [100, 100, 100] }}
    ],
    interpolation: "easyEase"
}});

// 3. Highlighter marker bar behind "400 MS" with Multiply blend
safeRun("layer.newSolid", {{
    name: "HighlighterBar",
    width: 470,
    height: 112,
    color: "#E8B948"
}});
safeRun("layer.setSwitch", {{ layers: ["HighlighterBar"], switch: "threeD", value: true }});
safeRun("layer.setBlendMode", {{ layers: ["HighlighterBar"], mode: "Multiply" }});
safeRun("prop.set", {{ layer: "HighlighterBar", path: "transform/position", value: [825, 510, -16] }});
setYRot(comp, "HighlighterBar", -3.2);
safeRun("prop.set", {{ layer: "HighlighterBar", path: "transform/opacity", value: 78 }});
safeRun("prop.addKey", {{
    layer: "HighlighterBar",
    path: "transform/scale",
    keys: [
        {{ time: 0.9, value: [0, 100, 100] }},
        {{ time: 1.55, value: [100, 100, 100] }}
    ],
    interpolation: "easyEase"
}});

// 4. Typography stack (Eyebrow, Main Headline, Subhead)
safeRun("layer.newText", {{
    name: "EyebrowLabel",
    text: "FIELD NOTE 01  /  VENOM KINEMATICS",
    font: chosenFont,
    size: 30,
    fill: "#B83A2D"
}});
safeRun("layer.setSwitch", {{ layers: ["EyebrowLabel"], switch: "threeD", value: true }});
setYRot(comp, "EyebrowLabel", -3.2);
safeRun("prop.addKey", {{
    layer: "EyebrowLabel",
    path: "transform/position",
    keys: [
        {{ time: 0.25, value: [960, 385, -24] }},
        {{ time: 0.85, value: [960, 355, -24] }}
    ],
    interpolation: "easyEase"
}});
safeRun("prop.addKey", {{
    layer: "EyebrowLabel",
    path: "transform/opacity",
    keys: [
        {{ time: 0.25, value: 0 }},
        {{ time: 0.75, value: 100 }}
    ],
    interpolation: "easyEase"
}});

safeRun("layer.newText", {{
    name: "MainHeadline",
    text: "THE 400 MS STRIKE",
    font: chosenFont,
    size: 106,
    fill: "#1C1917"
}});
safeRun("layer.setSwitch", {{ layers: ["MainHeadline"], switch: "threeD", value: true }});
setYRot(comp, "MainHeadline", -3.2);
safeRun("prop.addKey", {{
    layer: "MainHeadline",
    path: "transform/position",
    keys: [
        {{ time: 0.45, value: [960, 565, -28] }},
        {{ time: 1.15, value: [960, 515, -28] }}
    ],
    interpolation: "easyEase"
}});
safeRun("prop.addKey", {{
    layer: "MainHeadline",
    path: "transform/opacity",
    keys: [
        {{ time: 0.45, value: 0 }},
        {{ time: 0.95, value: 100 }}
    ],
    interpolation: "easyEase"
}});

safeRun("layer.newText", {{
    name: "SubheadCopy",
    text: "Faster than a human blink. Headless EffectCraft cloud render.",
    font: chosenFont,
    size: 34,
    fill: "#57534E"
}});
safeRun("layer.setSwitch", {{ layers: ["SubheadCopy"], switch: "threeD", value: true }});
setYRot(comp, "SubheadCopy", -3.2);
safeRun("prop.addKey", {{
    layer: "SubheadCopy",
    path: "transform/position",
    keys: [
        {{ time: 0.85, value: [960, 680, -24] }},
        {{ time: 1.45, value: [960, 645, -24] }}
    ],
    interpolation: "easyEase"
}});
safeRun("prop.addKey", {{
    layer: "SubheadCopy",
    path: "transform/opacity",
    keys: [
        {{ time: 0.85, value: 0 }},
        {{ time: 1.35, value: 100 }}
    ],
    interpolation: "easyEase"
}});

// 5. Hand-drawn Chris Moran ink ellipse callout using native AE Shape + Trim Paths
if (comp && comp.layers) {{
    var inkLayer = comp.layers.addShape();
    inkLayer.name = "InkCalloutRing";
    inkLayer.threeDLayer = true;
    var contents = inkLayer.property("ADBE Root Vectors Group");
    var grp = contents.addProperty("ADBE Vector Group");
    grp.name = "CircleMarkup";
    var grpContents = grp.property("ADBE Vectors Group");
    var ellipse = grpContents.addProperty("ADBE Vector Shape - Ellipse");
    ellipse.property("ADBE Vector Ellipse Size").setValue([510, 172]);
    var stroke = grpContents.addProperty("ADBE Vector Graphic - Stroke");
    stroke.property("ADBE Vector Stroke Color").setValue([0.72, 0.22, 0.17, 1.0]);
    stroke.property("ADBE Vector Stroke Width").setValue(9);
    var trim = grpContents.addProperty("ADBE Vector Filter - Trim");
    var trimEnd = trim.property("ADBE Vector Trim End");
    trimEnd.setValueAtTime(1.5, 0);
    trimEnd.setValueAtTime(2.35, 100);
    inkLayer.property("ADBE Transform Group").property("ADBE Position").setValue([825, 510, -45]);
    inkLayer.property("ADBE Transform Group").property("ADBE Rotate Y").setValue(-3.2);
    inkLayer.property("ADBE Transform Group").property("ADBE Rotate Z").setValue(-2.2);
    writeLn("Created native Shape + Trim Paths InkCalloutRing");
}}

safeRun("effect.apply", {{ layer: "InkCalloutRing", effect: "Roughen Edges" }});
safeRun("effect.apply", {{ layer: "InkCalloutRing", effect: "Posterize Time" }});

// 6. 3D Camera with smooth push-in and subtle orbital drift
var cam = safeRun("layer.newCamera", {{ name: "MainCamera", preset: "50mm" }});
if (!cam) {{
    cam = safeRun("layer.newCamera", {{ name: "MainCamera" }});
}}
safeRun("prop.addKey", {{
    layer: "MainCamera",
    path: "transform/position",
    keys: [
        {{ time: 0.0, value: [890, 560, -1780] }},
        {{ time: 5.0, value: [1010, 525, -1420] }}
    ],
    interpolation: "easyEase"
}});

// 7. Top paper-tooth Multiply bleed overlay (using exact returned layer ID!)
var impMult = safeRun("file.import", {{ path: paperMultPath }});
if (impMult && impMult.items && impMult.items.length > 0) {{
    var multLayer = safeRun("layer.addItem", {{ item: impMult.items[0] }});
    if (multLayer && multLayer.layer) {{
        var mId = multLayer.layer;
        safeRun("layer.setBlendMode", {{ layers: [mId], mode: "Multiply" }});
        safeRun("prop.set", {{ layer: mId, path: "transform/opacity", value: 42 }});
        writeLn("Wired PaperMultiplyBleed layer id=" + mId + " (Multiply @ 42%)");
    }}
}}

app.endUndoGroup();
"SCENE_BUILT_OK";
"""

    jsx_path = ASSETS_DIR / "build_chris_moran_test.jsx"
    jsx_path.write_text(jsx_code, encoding="utf-8")

    ecproj_path = OUTPUTS_DIR / "chris_moran_test.ecproj"
    script_proc = subprocess.run(
        [
            "effectcraft-cli",
            "script",
            str(jsx_path),
            "--empty",
            "--save-as",
            str(ecproj_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    print("=== JSX STDOUT ===", flush=True)
    print(script_proc.stdout.strip(), flush=True)
    if script_proc.stderr.strip():
        print("=== JSX STDERR ===", flush=True)
        print(script_proc.stderr.strip(), flush=True)

    # Wire Posterize Time=12fps and Roughen Edges boil expression cleanly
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
                        print(f"Set {ppath} = 12", flush=True)
                    elif low.endswith("/evolution"):
                        subprocess.run(
                            ["effectcraft-cli", "set", comp_name, "InkCalloutRing", ppath, "0", "--expression", "Math.floor(time*12)*37", "--project", str(ecproj_path), "--save"],
                            check=False,
                        )
                        print(f"Set boil expression on {ppath}", flush=True)
        except Exception as exc:
            print(f"Props parse note: {exc}", flush=True)

    # Render QA PNG at t = 2.8s
    qa_png = OUTPUTS_DIR / "effectcraft_chris_moran_qa.png"
    t_png = time.perf_counter()
    subprocess.run(
        [
            "effectcraft-cli",
            "render-frame",
            str(ecproj_path),
            "--comp",
            comp_name,
            "--time",
            "2.8",
            "--out",
            str(qa_png),
        ],
        check=True,
    )
    print(f"Rendered QA PNG ({qa_png.stat().st_size / 1024:.1f} KB) in {time.perf_counter() - t_png:.2f}s", flush=True)

    # Render full 5.0s, 1920x1080, 60fps H.264 MP4
    mp4_path = OUTPUTS_DIR / "effectcraft_chris_moran_test.mp4"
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
            "4500",
            "--progress",
        ],
        check=True,
    )
    render_sec = time.perf_counter() - t_mp4
    mp4_mb = mp4_path.stat().st_size / (1024 * 1024)
    print(
        f"Rendered 300-frame 1080p60 MP4 ({mp4_mb:.2f} MB) in {render_sec:.2f}s "
        f"({300.0 / max(render_sec, 0.01):.1f} fps)",
        flush=True,
    )
    print(f"Total job wall time: {time.perf_counter() - t0:.2f}s", flush=True)


if __name__ == "__main__":
    main()
