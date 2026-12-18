#!/usr/bin/env python3
"""
EffectCraft 3.5s Standalone Shot: Behind-Shoulder Text Pop-Up + Push-In with Rack Focus & Focus Breathing.
  - Hero speaker cutout at Z=0 (starts razor-sharp, racks into creamy f/1.4 foreground blur as camera pushes in).
  - Tiny understated editorial "liar" at Z=+260 (PHYSICALLY BEHIND his shoulder!) rises from behind his shoulder seam at t=0.60s.
  - Camera smoothly pushes in (zero jump-cut) with subtle focus-breathing pulse while focus racks from his shoulder (Z=0) onto the crisp tiny "liar" behind him (Z=+260).
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

WORKDIR = Path.cwd().resolve()
INPUTS_DIR = WORKDIR / "work_inputs"
ASSETS_DIR = WORKDIR / "work_assets"
OUTPUTS_DIR = WORKDIR / "outputs"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def ease_in_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 4 * u * u * u if u < 0.5 else 1 - pow(-2 * u + 2, 3) / 2


def ease_out_expo(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 1.0 if u >= 1.0 else 1.0 - pow(2.0, -9.0 * u)


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for fp in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ):
        if Path(fp).is_file():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def prep_assets() -> dict[str, Path]:
    out: dict[str, Path] = {}

    # 1. Softened low-contrast 3D room walls so foreground & text separate cleanly
    for key, fname in [
        ("back_wall", "wall_back_frontal.png"),
        ("left_wall", "wall_side_windows.png"),
        ("floor_tex", "floor_carpet_topdown.jpg"),
    ]:
        p = INPUTS_DIR / fname
        img = Image.open(p).convert("RGB")
        img = ImageEnhance.Contrast(img).enhance(0.75)
        img = ImageEnhance.Brightness(img).enhance(0.78)
        dest = ASSETS_DIR / f"rack_{p.stem}.jpg"
        img.save(dest, quality=92)
        out[key] = dest

    # 2. Warm atmospheric depth haze plane (Z=+520, between text Z=+260 and back wall Z=+800)
    grad = Image.radial_gradient("L").resize((2200, 1300), Image.Resampling.BILINEAR)
    alpha = grad.point(lambda v: int(46 + (255 - v) * 0.28))
    haze_rgb = Image.new("RGB", (2200, 1300), (28, 22, 16))
    haze = Image.merge("RGBA", (*haze_rgb.split(), alpha))
    haze_out = ASSETS_DIR / "rack_haze.png"
    haze.save(haze_out)
    out["haze_plane"] = haze_out

    # 3. Hero cutout (clean high contrast)
    hero_src = INPUTS_DIR / "layer3_hero_speaker.png"
    hero_rgba = Image.open(hero_src).convert("RGBA")
    rgb = ImageEnhance.Contrast(hero_rgba.convert("RGB")).enhance(1.12)
    hero_final = Image.merge("RGBA", (*rgb.split(), hero_rgba.getchannel("A")))
    hero_out = ASSETS_DIR / "rack_hero.png"
    hero_final.save(hero_out)
    out["hero"] = hero_out

    # 4. Tiny understated editorial "liar" (clean bone-white typography, ZERO fake shadow, ZERO underline, high-res sprite)
    liar_img = Image.new("RGBA", (800, 260), (0, 0, 0, 0))
    draw = ImageDraw.Draw(liar_img)
    font = load_font(128)
    # Subtle wide tracking ("l i a r" rendered with clean letter spacing)
    letters = "liar"
    spacing = 14
    widths = [draw.textbbox((0, 0), ch, font=font)[2] - draw.textbbox((0, 0), ch, font=font)[0] for ch in letters]
    total_w = sum(widths) + spacing * (len(letters) - 1)
    h = draw.textbbox((0, 0), "liar", font=font)[3]
    x = (800 - total_w) // 2
    y = (260 - h) // 2 - 8
    for ch, w in zip(letters, widths):
        draw.text((x, y), ch, fill=(238, 232, 218, 245), font=font)
        x += w + spacing
    liar_out = ASSETS_DIR / "rack_tiny_liar.png"
    liar_img.save(liar_out)
    out["tiny_liar"] = liar_out

    return out


def sample_camera_with_breathing() -> tuple[list[list], list[list]]:
    """
    Continuous 3.5s push-in onto the shoulder/text pocket with lens focus breathing:
      - 0.00 -> 0.60s: Subtle breathing hold on medium shot (Z=-1480 -> -1450)
      - 0.60 -> 2.75s: Smooth continuous push-in toward the behind-shoulder "liar" text (Z: -1450 -> -580)
                       plus a subtle 2.5% optical focus-breathing micro-swell synced to the rack focus at t=1.25s..1.90s.
      - 2.75 -> 3.50s: Subtle settle hold (Z: -580 -> -555)
    """
    pos_keys = []
    poi_keys = []
    # Start centered on the upper torso/shoulder pocket, glide smoothly onto the exact text pocket behind his shoulder
    x0, y0 = 1265.0, 405.0
    x1, y1 = 1265.0, 405.0

    for i in range(43):
        t = round(i * (3.5 / 42.0), 3)
        if t < 0.60:
            u = t / 0.60
            z = -1480.0 + 25.0 * u
            x = x0
            y = y0
        elif t <= 2.75:
            u = (t - 0.60) / 2.15
            e = ease_in_out_cubic(u)
            # Focus-breathing subtle optical swell during rack focus window (t ~ 1.15 -> 2.05s)
            breath = 32.0 * math.sin(math.pi * max(0.0, min(1.0, (t - 1.10) / 0.95))) if 1.10 <= t <= 2.05 else 0.0
            z = -1455.0 + (-580.0 - (-1455.0)) * e + breath
            x = x0 + (x1 - x0) * e
            y = y0 + (y1 - y0) * e
        else:
            u = (t - 2.75) / 0.75
            z = -580.0 + (-550.0 - (-580.0)) * u
            x = x1
            y = y1

        pos_keys.append([t, [round(x, 2), round(y, 2), round(z, 2)]])
        poi_keys.append([t, [round(x, 2), round(y, 2), 260.0]])

    return pos_keys, poi_keys


def sample_liar_rise() -> list[list]:
    """Text starts tucked physically BEHIND his shoulder at Y=495, then rises smoothly up into view at Y=372."""
    keys = []
    for i in range(13):
        u = i / 12.0
        t = round(0.58 + u * 0.52, 3)
        y = round(495.0 + (372.0 - 495.0) * ease_out_expo(u), 2)
        keys.append([t, [1325.0, y, 260.0]])
    return keys


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft Behind-Shoulder Pop-Up + Rack Focus Breathing ===", flush=True)
    assets = prep_assets()
    pos_keys, poi_keys = sample_camera_with_breathing()
    liar_pos_keys = sample_liar_rise()
    comp_name = "PaperTrailShoulderRackFocus"

    jsx_code = f"""
app.beginUndoGroup("Build Behind-Shoulder Rack Focus Shot");

var compName = {json.dumps(comp_name)};
var backWallPath = {json.dumps(str(assets['back_wall']))};
var leftWallPath = {json.dumps(str(assets['left_wall']))};
var floorPath = {json.dumps(str(assets['floor_tex']))};
var hazePath = {json.dumps(str(assets['haze_plane']))};
var heroPath = {json.dumps(str(assets['hero']))};
var liarPath = {json.dumps(str(assets['tiny_liar']))};
var camPosKeys = {json.dumps(pos_keys)};
var camPoiKeys = {json.dumps(poi_keys)};
var liarPosKeys = {json.dumps(liar_pos_keys)};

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

function applyAnimatedBlur(lid, lyr, keys) {{
    var res = safeRun("effect.apply", {{ layer: lid, effect: "Gaussian Blur" }});
    if (!res) {{ res = safeRun("effect.apply", {{ layer: lid, effect: "Fast Box Blur" }}); }}
    if (!lyr) {{ return; }}
    var fx = lyr.property("ADBE Effect Parade");
    if (!fx || fx.numProperties < 1) {{ writeLn("NO_BLUR_EFFECT_ON_" + lid); return; }}
    var eff = fx.property(fx.numProperties);
    var blurProp = eff.property("Blurriness") || eff.property("Blur Radius") || eff.property(1);
    if (!blurProp) {{ writeLn("NO_BLUR_PROP_ON_" + lid); return; }}
    writeLn("BLUR_LOCKED_" + lid + "_" + eff.name + "_" + blurProp.name);
    for (var i = 0; i < keys.length; i++) {{
        blurProp.setValueAtTime(keys[i][0], keys[i][1]);
    }}
}}

function add3DPlane(comp, path, pos, scale, rotX, rotY, rotZ) {{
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
    return {{ lid: lid, lyr: lyr }};
}}

safeRun("comp.new", {{
    name: compName,
    width: 1920,
    height: 1080,
    frameRate: 30,
    duration: 3.5,
    background: "#16120E"
}});
var comp = app.project.activeItem;

// 1. 3D Room Box (softened & softly out of focus behind atmospheric haze)
var backObj = add3DPlane(comp, backWallPath, [960, 540, 800],   [102, 102, 100], 0, 0, 0);
var leftObj = add3DPlane(comp, leftWallPath, [-240, 540, -400], [102, 102, 100], 0, -90, 0);
var rightObj = add3DPlane(comp, backWallPath, [2160, 540, -400], [102, 102, 100], 0, 90, 0);
add3DPlane(comp, floorPath, [960, 1215, -400], [102, 102, 100], 90, 0, 0);
safeRun("layer.newSolid", {{ name: "RoomCeiling", width: 2450, height: 2450, color: "#1B1611" }});
safeRun("layer.setSwitch", {{ layers: ["RoomCeiling"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "RoomCeiling", path: "transform/position", value: [960, -135, -400] }});
var ceil = comp.layer("RoomCeiling");
if (ceil) {{ ceil.property("ADBE Transform Group").property("ADBE Rotate X").setValue(90); }}

if (backObj) {{ applyAnimatedBlur(backObj.lid, backObj.lyr, [[0.0, 5], [1.2, 8], [2.7, 13], [3.5, 14]]); }}
if (rightObj) {{ applyAnimatedBlur(rightObj.lid, rightObj.lyr, [[0.0, 5], [2.7, 12]]); }}

// 2. Volumetric atmospheric depth haze plane at Z=+520 (behind text, in front of wall)
add3DPlane(comp, hazePath, [960, 540, 520], [108, 108, 100], 0, 0, 0);

// 3. TINY "liar" TEXT AT Z=+260 (PHYSICALLY BEHIND HIS SHOULDER!)
// Rises from behind his shoulder seam at t=0.58s, starts soft (blur 10), breathes & snaps razor-sharp (blur 0) as camera pushes in!
var liarObj = add3DPlane(comp, liarPath, [1325, 495, 260], [22, 22, 100], 0, 0, 0);
if (liarObj) {{
    keyLayerObj(liarObj.lyr, "ADBE Position", liarPosKeys);
    keyLayerObj(liarObj.lyr, "ADBE Opacity", [[0.0, 0], [0.55, 0], [0.72, 100], [3.5, 100]]);
    // Rack focus + subtle DSLR focus-breathing hunt (10 -> 0 -> 2.2 -> 0)
    applyAnimatedBlur(liarObj.lid, liarObj.lyr, [
        [0.55, 11.0],
        [1.15, 7.5],
        [1.75, 0.0],
        [2.05, 2.2],
        [2.35, 0.0],
        [3.50, 0.0]
    ]);
}}

// 4. HERO SPEAKER AT Z=0 (PHYSICALLY IN FRONT OF THE TEXT!)
// Starts razor-sharp (blur 0), then racks into creamy f/1.4 foreground bokeh (blur 22) as focus shifts behind his shoulder onto "liar"!
var heroObj = add3DPlane(comp, heroPath, [920, 600, 0], [108, 108, 100], 0, 0, 0);
if (heroObj) {{
    applyAnimatedBlur(heroObj.lid, heroObj.lyr, [
        [0.00, 0.0],
        [0.95, 0.0],
        [1.45, 7.5],
        [2.05, 18.0],
        [2.70, 22.0],
        [3.50, 22.0]
    ]);
}}

var cam = safeRun("layer.newCamera", {{ name: "MainCamera", preset: "35mm" }});
if (!cam) {{ cam = safeRun("layer.newCamera", {{ name: "MainCamera" }}); }}
var camLyr = comp.layer("MainCamera");
keyLayerObj(camLyr, "ADBE Position", camPosKeys);
keyLayerObj(camLyr, "ADBE Point of Interest", camPoiKeys);

app.endUndoGroup();
"SHOULDER_RACK_FOCUS_BUILT_OK";
"""

    jsx_path = ASSETS_DIR / "build_shoulder_rack.jsx"
    jsx_path.write_text(jsx_code, encoding="utf-8")

    ecproj_path = OUTPUTS_DIR / "shoulder_rack_liar.ecproj"
    proc = subprocess.run(
        ["effectcraft-cli", "script", str(jsx_path), "--empty", "--save-as", str(ecproj_path)],
        capture_output=True, text=True, check=True,
    )
    print(proc.stdout.strip(), flush=True)

    raw_mp4 = ASSETS_DIR / "shoulder_rack_raw.mp4"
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

    final_mp4 = OUTPUTS_DIR / "EC_Shoulder_RackFocus_Liar.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mp4),
            "-vf", "noise=alls=5:allf=t+u,vignette=PI/6",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )
    print(f"DONE: {final_mp4.name} ({final_mp4.stat().st_size / (1024*1024):.2f} MB) in {time.perf_counter() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()

