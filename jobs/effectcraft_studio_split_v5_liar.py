#!/usr/bin/env python3
"""
EffectCraft Studio Split Proof v5 (9.5s, 1080p30).
  - Shot 1 (0.00 -> 3.50s): Mode A (Chris Moran / Vox Editorial Archival Bed + Contrast Separation + Safe-Zone Editorial Label + Pure Z Push-In)
  - Hard Cut at 3.50s
  - Shot 2 (3.50 -> 7.00s): Mode B (Upgraded addRoomBox3D() + Low-Contrast Walls + Volumetric Atmospheric Haze + f/1.4 Bokeh FG + Pure Z Dolly-Out)
  - Hard Cut at 7.00s
  - Shot 3 (7.00 -> 9.50s): Ending Micro-Zoom / Crash-Zoom Reveal locked on his shoulder (0px X/Y pan, pure Z push-in -1150 -> -340) where tiny editorial text "liar" snaps in right on landing.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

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


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for fp in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(fp).is_file():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def prep_studio_assets() -> dict[str, Path]:
    """Prepare Chris Moran contrast-separated beds, atmospheric haze plane, editorial ink markup, and tiny 'liar' pop-up."""
    out: dict[str, Path] = {}

    # 1. Mode A: Low-contrast archival editorial bed
    bed_src = INPUTS_DIR / "editorial_archival_bed.jpg"
    bed_img = Image.open(bed_src).convert("RGB").resize((2400, 1350), Image.Resampling.LANCZOS)
    bed_img = ImageEnhance.Contrast(bed_img).enhance(0.84)
    bed_img = ImageEnhance.Color(bed_img).enhance(0.80)
    bed_out = ASSETS_DIR / "mode_a_archival_bed.jpg"
    bed_img.save(bed_out, quality=92)
    out["archival_bed"] = bed_out

    # 2. Mode A: Clean editorial letterpress ink callout + hand-drawn red underline (safe-zone framed)
    markup = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(markup)
    font_lg = load_font(54)
    font_sm = load_font(28)
    draw.text((340, 260), "EXHIBIT A", fill=(36, 32, 28, 232), font=font_lg)
    draw.text((342, 326), "1978 HEARING RECORD", fill=(72, 66, 60, 215), font=font_sm)
    pts = [(336, 322), (440, 318), (545, 323), (645, 317), (695, 321)]
    draw.line(pts, fill=(182, 34, 30, 225), width=8, joint="curve")
    markup = markup.filter(ImageFilter.GaussianBlur(radius=0.5))
    markup_out = ASSETS_DIR / "mode_a_editorial_markup.png"
    markup.save(markup_out)
    out["editorial_markup"] = markup_out

    # 3. Shot 3: High-res tiny "liar" editorial text sprite (rendered crisp at 140px then scaled small in 3D space so it stays razor-sharp when zoomed in!)
    liar_img = Image.new("RGBA", (600, 240), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(liar_img)
    lfont = load_font(120)
    bbox = ldraw.textbbox((0, 0), "liar", font=lfont)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (600 - tw) // 2, (240 - th) // 2 - 12
    # Subtle dark ink shadow behind off-white aged cream letterpress text
    ldraw.text((tx + 4, ty + 5), "liar", fill=(12, 10, 8, 190), font=lfont)
    ldraw.text((tx, ty), "liar", fill=(242, 234, 216, 248), font=lfont)
    # Tiny thin red ink underline right under "liar"
    uy = ty + th + 14
    ldraw.line([(tx - 6, uy), (tx + tw // 2, uy - 2), (tx + tw + 6, uy + 1)], fill=(196, 40, 34, 230), width=7, joint="curve")
    liar_out = ASSETS_DIR / "shot3_tiny_liar.png"
    liar_img.save(liar_out)
    out["tiny_liar"] = liar_out

    # 4. Mode B: Chris Moran contrast-split room walls
    for key, fname in [
        ("back_wall", "wall_back_frontal.png"),
        ("left_wall", "wall_side_windows.png"),
        ("floor_tex", "floor_carpet_topdown.jpg"),
    ]:
        p = INPUTS_DIR / fname
        img = Image.open(p).convert("RGB")
        img = ImageEnhance.Contrast(img).enhance(0.76)
        img = ImageEnhance.Brightness(img).enhance(0.82)
        dest = ASSETS_DIR / f"soft_{p.stem}.jpg"
        img.save(dest, quality=92)
        out[key] = dest

    # 5. Mode B: Volumetric atmospheric depth haze plane
    grad = Image.radial_gradient("L").resize((2200, 1300), Image.Resampling.BILINEAR)
    alpha = grad.point(lambda v: int(42 + (255 - v) * 0.24))
    haze_rgb = Image.new("RGB", (2200, 1300), (36, 28, 20))
    haze = Image.merge("RGBA", (*haze_rgb.split(), alpha))
    haze_out = ASSETS_DIR / "mode_b_atmosphere_haze.png"
    haze.save(haze_out)
    out["haze_plane"] = haze_out

    # 6. Hero cutout (punchy high contrast)
    hero_src = INPUTS_DIR / "layer3_hero_speaker.png"
    hero_rgba = Image.open(hero_src).convert("RGBA")
    rgb = hero_rgba.convert("RGB")
    rgb = ImageEnhance.Contrast(rgb).enhance(1.14)
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.16)
    hero_final = Image.merge("RGBA", (*rgb.split(), hero_rgba.getchannel("A")))
    hero_out = ASSETS_DIR / "hero_high_contrast.png"
    hero_final.save(hero_out)
    out["hero"] = hero_out

    out["fg_observers"] = INPUTS_DIR / "layer5_fg_observers.png"
    return out


def sample_cameras() -> tuple[list[list], list[list]]:
    """
    HARD ZERO X/Y PANNING within every shot:
      - Shot 1 (0.00 -> 3.47s): Mode A Editorial slow pure-Z push-in (Z: -1620 -> -1160), X=960, Y=540 locked.
      - Hard Cut at 3.50s
      - Shot 2 (3.50 -> 6.97s): Mode B 3D Room pure-Z dolly-out (Z: -900 -> -1700), X=960, Y=520 locked.
      - Hard Cut at 7.00s
      - Shot 3 (7.00 -> 9.50s): Shoulder Micro-Zoom Reveal (X=1315, Y=430 locked, 0px pan; pure Z push-in -1120 -> -340).
    """
    pos_keys = []
    poi_keys = []

    for i in range(21):
        u = i / 20.0
        t = round(u * 3.467, 3)
        z = round(-1620.0 + (-1160.0 - (-1620.0)) * ease_in_out_cubic(u), 2)
        pos_keys.append([t, [960.0, 540.0, z]])
        poi_keys.append([t, [960.0, 540.0, 0.0]])

    for i in range(21):
        u = i / 20.0
        t = round(3.500 + u * 3.467, 3)
        z = round(-900.0 + (-1700.0 - (-900.0)) * ease_out_quart(u), 2)
        pos_keys.append([t, [960.0, 520.0, z]])
        poi_keys.append([t, [960.0, 520.0, 0.0]])

    # Shot 3: Hard cut straight onto his shoulder axis (X=1315, Y=430), fast pure-Z micro push-in (-1120 -> -340)
    for i in range(19):
        u = i / 18.0
        t = round(7.000 + u * 2.500, 3)
        z = round(-1120.0 + (-340.0 - (-1120.0)) * ease_out_quart(u), 2)
        pos_keys.append([t, [1315.0, 430.0, z]])
        poi_keys.append([t, [1315.0, 430.0, 0.0]])

    return pos_keys, poi_keys


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft Studio Split Proof v5 (Mode A + Mode B + Shoulder Micro-Zoom 'liar') ===", flush=True)
    assets = prep_studio_assets()
    pos_keys, poi_keys = sample_cameras()
    comp_name = "PaperTrailStudioSplitV5"

    jsx_code = f"""
app.beginUndoGroup("Build Paper Trail Studio Split V5");

var compName = {json.dumps(comp_name)};
var archivalBedPath = {json.dumps(str(assets['archival_bed']))};
var markupPath = {json.dumps(str(assets['editorial_markup']))};
var liarPath = {json.dumps(str(assets['tiny_liar']))};
var backWallPath = {json.dumps(str(assets['back_wall']))};
var leftWallPath = {json.dumps(str(assets['left_wall']))};
var floorPath = {json.dumps(str(assets['floor_tex']))};
var hazePath = {json.dumps(str(assets['haze_plane']))};
var heroPath = {json.dumps(str(assets['hero']))};
var fgPath = {json.dumps(str(assets['fg_observers']))};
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

function setShotWindow(lyr, shot) {{
    if (!lyr) {{ return; }}
    if (shot === 1) {{
        keyLayerObj(lyr, "ADBE Opacity", [[0.0, 100], [3.467, 100], [3.500, 0], [9.5, 0]]);
    }} else if (shot === 11) {{
        keyLayerObj(lyr, "ADBE Opacity", [[0.0, 0], [0.50, 0], [0.55, 100], [3.467, 100], [3.500, 0], [9.5, 0]]);
    }} else if (shot === 2) {{
        // Active across Shot 2 AND Shot 3 (3.50s -> 9.50s)
        keyLayerObj(lyr, "ADBE Opacity", [[0.0, 0], [3.467, 0], [3.500, 100], [9.5, 100]]);
    }} else if (shot === 20) {{
        // FG bokeh observers only in Shot 2 (cleared on Shot 3 macro shoulder push-in)
        keyLayerObj(lyr, "ADBE Opacity", [[0.0, 0], [3.467, 0], [3.500, 100], [6.967, 100], [7.000, 0], [9.5, 0]]);
    }} else if (shot === 3) {{
        // Tiny "liar" text hard-pops ON right as the shoulder micro-zoom lands (t=7.55s)
        keyLayerObj(lyr, "ADBE Opacity", [[0.0, 0], [7.500, 0], [7.533, 100], [9.5, 100]]);
    }}
}}

function add3DPlane(comp, path, pos, scale, rotX, rotY, rotZ, addShadow, shot) {{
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
        setShotWindow(lyr, shot);
    }}
    if (addShadow) {{ safeRun("effect.apply", {{ layer: lid, effect: "Drop Shadow" }}); }}
    return lyr;
}}

safeRun("comp.new", {{
    name: compName,
    width: 1920,
    height: 1080,
    frameRate: 30,
    duration: 9.5,
    background: "#16120E"
}});
var comp = app.project.activeItem;

// ================= SHOT 1 (0.0 -> 3.5s): MODE A CHRIS MORAN EDITORIAL =================
add3DPlane(comp, archivalBedPath, [960, 540, 620], [116, 116, 100], 0, 0, 0, false, 1);
add3DPlane(comp, heroPath, [1110, 605, 0], [104, 104, 100], 0, 0, 0, true, 1);
add3DPlane(comp, markupPath, [960, 540, 40], [100, 100, 100], 0, 0, 0, false, 11);

// ================= SHOT 2 & 3 (3.5 -> 9.5s): MODE B UPGRADED 3D ROOM + SHOULDER MICRO-ZOOM =================
add3DPlane(comp, backWallPath,  [960, 540, 800],   [102, 102, 100], 0, 0, 0, false, 2);
add3DPlane(comp, leftWallPath,  [-240, 540, -400], [102, 102, 100], 0, -90, 0, false, 2);
add3DPlane(comp, backWallPath,  [2160, 540, -400], [102, 102, 100], 0, 90, 0, false, 2);
add3DPlane(comp, floorPath,     [960, 1215, -400], [102, 102, 100], 90, 0, 0, false, 2);
safeRun("layer.newSolid", {{ name: "RoomCeiling", width: 2450, height: 2450, color: "#1B1611" }});
safeRun("layer.setSwitch", {{ layers: ["RoomCeiling"], switch: "threeD", value: true }});
safeRun("prop.set", {{ layer: "RoomCeiling", path: "transform/position", value: [960, -135, -400] }});
var ceil = comp.layer("RoomCeiling");
if (ceil) {{
    ceil.property("ADBE Transform Group").property("ADBE Rotate X").setValue(90);
    setShotWindow(ceil, 2);
}}
add3DPlane(comp, hazePath, [960, 540, 420], [108, 108, 100], 0, 0, 0, false, 2);
add3DPlane(comp, heroPath, [920, 600, 0], [108, 108, 100], 0, 0, 0, true, 2);

// Tiny "liar" editorial text positioned right on/above his shoulder at (1335, 420, -18), crisp scale pop on landing
var liarLyr = add3DPlane(comp, liarPath, [1335, 420, -18], [26, 26, 100], 0, 0, 0, true, 3);
keyLayerObj(liarLyr, "ADBE Scale", [
    [7.533, [20, 20, 100]],
    [7.667, [27, 27, 100]],
    [9.500, [27, 27, 100]]
]);

// FG bokeh observers only in Shot 2
var fgLyr = add3DPlane(comp, fgPath, [960, 840, -580], [74, 74, 100], 0, 0, 0, false, 20);
keyLayerObj(fgLyr, "ADBE Position", [
    [3.50, [960, 840, -580]],
    [4.80, [960, 650, -580]],
    [7.00, [960, 635, -580]]
]);

var cam = safeRun("layer.newCamera", {{ name: "MainCamera", preset: "35mm" }});
if (!cam) {{ cam = safeRun("layer.newCamera", {{ name: "MainCamera" }}); }}
keyProp(comp, "MainCamera", "ADBE Position", camPosKeys);
keyProp(comp, "MainCamera", "ADBE Point of Interest", camPoiKeys);

app.endUndoGroup();
"STUDIO_SPLIT_V5_LIAR_BUILT_OK";
"""

    jsx_path = ASSETS_DIR / "build_studio_split_v5_liar.jsx"
    jsx_path.write_text(jsx_code, encoding="utf-8")

    ecproj_path = OUTPUTS_DIR / "studio_split_v5_liar.ecproj"
    proc = subprocess.run(
        ["effectcraft-cli", "script", str(jsx_path), "--empty", "--save-as", str(ecproj_path)],
        capture_output=True, text=True, check=True,
    )
    print(proc.stdout.strip(), flush=True)

    raw_mp4 = ASSETS_DIR / "studio_split_v5_liar_raw.mp4"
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

    final_mp4 = OUTPUTS_DIR / "EC_Studio_Split_V5_Liar_web.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mp4),
            "-vf", "noise=alls=5:allf=t+u,vignette=PI/6",
            "-c:v", "libx264", "-preset", "medium", "-crf", "22",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )
    print(f"DONE: {final_mp4.name} ({final_mp4.stat().st_size / (1024*1024):.2f} MB) in {time.perf_counter() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()

