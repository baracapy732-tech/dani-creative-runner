#!/usr/bin/env python3
"""
Dani Creative Co. - Track 1 Express Lane Shell Renderer (Studio v7.0, RM99 / RM180)
Generates parameterized 60fps 9:16 HTML scenes from a private runtime brand JSON config
(NEVER commit client brand JSONs or client assets to this public repo) and delegates
rendering to engines/infinite_canvas_25d.py.

Shells:
  a : Shell A - Flyer-to-Motion Flip (Brief 01 CRISP & CO. style)
  b : Shell B - Craving-Craft Product Hero (SOLA BREW v6.1 style)
  c : Shell C - Problem-Snap Promo Loop (BUBU & DUDU Loop style)
"""
import argparse
import base64
import html
import json
import mimetypes
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ENGINE_25D = ROOT_DIR / "engines" / "infinite_canvas_25d.py"
RUNTIME_JS = ROOT_DIR / "engines" / "infinite_canvas_runtime.js"


def to_data_uri(path_str: str) -> str:
    if not path_str:
        return ""
    if path_str.startswith("data:"):
        return path_str
    p = Path(path_str)
    if not p.exists():
        raise FileNotFoundError(f"Asset file not found: {p}")
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def build_shell_html(shell: str, cfg: dict) -> str:
    brand = html.escape(cfg.get("brand_name", "BRAND NAME"))
    hook = html.escape(cfg.get("hook", "FRESHLY CRAFTED"))
    headline = html.escape(cfg.get("headline", "LIMITED OFFER"))
    price = html.escape(cfg.get("price", "RM14"))
    cta = html.escape(cfg.get("cta", "ORDER ON WHATSAPP"))
    sub_cta = html.escape(cfg.get("sub_cta", "KUCHING • OPEN DAILY"))

    palette = cfg.get("palette", {})
    bg = palette.get("bg", "#141414")
    surface = palette.get("surface", "#F6F3EC")
    ink = palette.get("ink", "#141414")
    accent = palette.get("accent", "#D95D39")
    light_text = palette.get("light_text", "#F8F6F2")

    display_font = cfg.get("display_font", "Fraunces")
    body_font = cfg.get("body_font", "Plus Jakarta Sans")
    duration = float(cfg.get("duration", 12.0))
    beats = cfg.get("beats", [0.0, 3.0, 6.5, 9.5])
    if len(beats) < 4:
        beats = [0.0, round(duration * 0.25, 2), round(duration * 0.55, 2), round(duration * 0.78, 2)]

    flyer_uri = to_data_uri(cfg.get("flyer_image", ""))
    hero_uri = to_data_uri(cfg.get("hero_image", ""))
    logo_uri = to_data_uri(cfg.get("logo_image", ""))

    runtime_code = RUNTIME_JS.read_text(encoding="utf-8")
    # Strip ES module exports so it runs inline cleanly inside a single self-contained HTML file
    runtime_inline = runtime_code.replace("export ", "")

    fonts_q = (
        f"https://fonts.googleapis.com/css2?"
        f"family={display_font.replace(' ', '+')}:wght@700;800&"
        f"family={body_font.replace(' ', '+')}:wght@500;700&display=swap"
    )

    flyer_tag = f'<img class="flyer-img" src="{flyer_uri}" alt="flyer" />' if flyer_uri else f'<div class="flyer-fallback"><span>{brand}</span><strong>{hook}</strong></div>'
    hero_tag = f'<img class="hero-img" src="{hero_uri}" alt="hero" />' if hero_uri else f'<div class="hero-fallback">{price}</div>'
    logo_tag = f'<img class="logo-img" src="{logo_uri}" alt="logo" />' if logo_uri else f'<div class="logo-text">{brand}</div>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="{fonts_q}" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: {bg}; color: {light_text};
    font-family: '{body_font}', sans-serif;
  }}
  #stage {{
    position: relative; width: 1080px; height: 1920px;
    overflow: hidden; perspective: 2666.7px;
  }}
  #world {{
    position: absolute; inset: 0;
    transform-style: preserve-3d;
    will-change: transform;
  }}
  .plane {{
    position: absolute; inset: 0;
    display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    padding: 360px 135px; /* 18.75% V / 12.5% H strict mobile safe zone */
    text-align: center;
    backface-visibility: hidden;
  }}
  .display {{
    font-family: '{display_font}', serif;
    font-weight: 800; line-height: 1.02;
    letter-spacing: -0.02em;
  }}
  .flyer-img {{
    width: 780px; max-height: 1080px; object-fit: contain;
    box-shadow: 0 36px 90px rgba(0,0,0,0.45);
  }}
  .flyer-fallback {{
    width: 760px; height: 960px; background: {surface}; color: {ink};
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 28px;
    padding: 64px; box-shadow: 0 36px 90px rgba(0,0,0,0.45);
  }}
  .flyer-fallback span {{ font-size: 32px; letter-spacing: 0.14em; font-weight: 700; opacity: 0.7; }}
  .flyer-fallback strong {{ font-family: '{display_font}', serif; font-size: 84px; line-height: 1.04; }}
  .hero-img {{
    width: 720px; max-height: 820px; object-fit: contain;
    filter: drop-shadow(0 42px 54px rgba(0,0,0,0.42));
  }}
  .hero-fallback {{
    width: 520px; height: 520px; border-radius: 50%;
    background: {accent}; color: {light_text};
    display: flex; align-items: center; justify-content: center;
    font-family: '{display_font}', serif; font-size: 132px; font-weight: 800;
  }}
  .logo-img {{ max-width: 340px; max-height: 110px; object-fit: contain; margin-bottom: 32px; }}
  .logo-text {{
    font-size: 32px; font-weight: 700; letter-spacing: 0.22em;
    text-transform: uppercase; opacity: 0.85; margin-bottom: 28px;
  }}
  .hook-title {{ font-size: 104px; max-width: 810px; color: {light_text}; }}
  .offer-title {{ font-size: 92px; max-width: 810px; margin-bottom: 24px; color: {light_text}; }}
  .price-tag {{
    font-family: '{display_font}', serif; font-size: 136px; font-weight: 800;
    color: {accent}; line-height: 1.0; margin: 16px 0 28px;
  }}
  .cta-line {{
    font-size: 40px; font-weight: 700; letter-spacing: 0.08em;
    padding: 22px 48px; background: {accent}; color: {light_text};
  }}
  .sub-cta {{ font-size: 28px; margin-top: 24px; opacity: 0.78; letter-spacing: 0.1em; }}
  .paper-bg {{
    background-color: {surface}; color: {ink};
    background-image: radial-gradient(rgba(20,20,20,0.06) 1px, transparent 1px);
    background-size: 24px 24px;
  }}
</style>
</head>
<body>
<div id="stage">
  <div id="world">
    <div id="sceneA" class="plane"></div>
    <div id="sceneB" class="plane"></div>
    <div id="sceneC" class="plane"></div>
  </div>
</div>
<script>
{runtime_inline}

const SHELL = {json.dumps(shell)};
const DURATION = {duration:.4f};
const BEATS = {json.dumps(beats)};
const stageEl = document.getElementById("stage");
const worldEl = document.getElementById("world");
const sceneA = document.getElementById("sceneA");
const sceneB = document.getElementById("sceneB");
const sceneC = document.getElementById("sceneC");

if (SHELL === "a") {{
  // Shell A: Flyer-to-Motion Flip (Frame 0 sharp flyer -> 3D flip -> hero + offer -> CTA)
  sceneA.innerHTML = `{flyer_tag}`;
  sceneB.innerHTML = `<div class="display offer-title">{headline}</div>{hero_tag}<div class="price-tag">{price}</div>`;
  sceneC.classList.add("paper-bg");
  sceneC.innerHTML = `{logo_tag}<div class="display offer-title" style="color:{ink}">{headline}</div><div class="price-tag">{price}</div><div class="cta-line">{cta}</div><div class="sub-cta" style="color:{ink}">{sub_cta}</div>`;
}} else if (SHELL === "b") {{
  // Shell B: Craving-Craft Product Hero (85mm hero Frame 0 -> craft headline -> price & CTA)
  sceneA.innerHTML = `{logo_tag}{hero_tag}<div class="display hook-title" style="font-size:84px;margin-top:32px">{hook}</div>`;
  sceneB.innerHTML = `<div class="display offer-title">{headline}</div><div class="price-tag">{price}</div>{hero_tag}`;
  sceneC.classList.add("paper-bg");
  sceneC.innerHTML = `{logo_tag}<div class="price-tag">{price}</div><div class="cta-line">{cta}</div><div class="sub-cta" style="color:{ink}">{sub_cta}</div>`;
}} else {{
  // Shell C: Problem-Snap Promo Loop (bold hook Frame 0 -> Vox Cut-the-Curve -> hero offer -> CTA)
  sceneA.classList.add("paper-bg");
  sceneA.innerHTML = `<div class="logo-text" style="color:{ink}">{brand}</div><div class="display hook-title" style="color:{ink}">{hook}</div>`;
  sceneB.innerHTML = `{hero_tag}<div class="display offer-title" style="margin-top:28px">{headline}</div>`;
  sceneC.innerHTML = `{logo_tag}<div class="price-tag">{price}</div><div class="cta-line">{cta}</div><div class="sub-cta">{sub_cta}</div>`;
}}

const b1 = BEATS[1];
const b2 = BEATS[2];
const b3 = BEATS[3];

const rig = new InfiniteCameraRig(
  SHELL === "a"
    ? [
        {{ t: 0.0, x: 0, y: 0, z: 0, ry: 0, lensMm: 50 }},
        {{ t: b1, x: 0, y: 0, z: -120, ry: 0, lensMm: 50, ease: "inOutQuart" }},
        {{ t: b1 + 0.55, x: 0, y: 0, z: 0, ry: 180, lensMm: 85, ease: "inOutQuint" }},
        {{ t: b3, x: 0, y: 0, z: -90, ry: 180, lensMm: 85, ease: "linear" }},
        {{ t: b3 + 0.45, x: 0, y: 1920, z: 0, ry: 180, lensMm: 50, ease: "inOutQuint" }},
        {{ t: DURATION, x: 0, y: 1920, z: 0, ry: 180, lensMm: 50, ease: "linear" }},
      ]
    : SHELL === "b"
    ? [
        {{ t: 0.0, x: 0, y: 0, z: 0, ry: 0, lensMm: 85 }},
        {{ t: b2, x: 0, y: 0, z: -180, ry: 0, lensMm: 135, ease: "inOutQuart" }},
        {{ t: b2 + 0.45, x: 1080, y: 0, z: 0, ry: 0, lensMm: 50, ease: "inOutQuint" }},
        {{ t: b3, x: 1080, y: 0, z: -80, ry: 0, lensMm: 50, ease: "linear" }},
        {{ t: b3 + 0.45, x: 1080, y: 1920, z: 0, ry: 0, lensMm: 50, ease: "inOutQuint" }},
        {{ t: DURATION, x: 1080, y: 1920, z: 0, ry: 0, lensMm: 50, ease: "linear" }},
      ]
    : [
        {{ t: 0.0, x: 0, y: 0, z: 0, rz: 0, lensMm: 35 }},
        {{ t: b1, x: 0, y: 0, z: -90, rz: 0, lensMm: 35, ease: "inOutQuart" }},
        {{ t: b1 + 0.42, x: 1080, y: 0, z: 0, rz: 0, lensMm: 85, ease: "voxBell" }},
        {{ t: b3, x: 1080, y: 0, z: -110, rz: 0, lensMm: 85, ease: "linear" }},
        {{ t: b3 + 0.42, x: 1080, y: 1920, z: 0, rz: 0, lensMm: 50, ease: "inOutQuint" }},
        {{ t: DURATION, x: 1080, y: 1920, z: 0, rz: 0, lensMm: 50, ease: "linear" }},
      ],
  {{ width: 1080, height: 1920, lensMm: 50 }}
);

// Position planes in true 3D space
if (SHELL === "a") {{
  sceneA.style.transform = "translate3d(0px, 0px, 0px)";
  sceneB.style.transform = "rotateY(180deg) translate3d(0px, 0px, 0px)";
  sceneC.style.transform = "rotateY(180deg) translate3d(0px, 1920px, 0px)";
}} else {{
  sceneA.style.transform = "translate3d(0px, 0px, 0px)";
  sceneB.style.transform = "translate3d(1080px, 0px, 0px)";
  sceneC.style.transform = "translate3d(1080px, 1920px, 0px)";
}}

registerRenderFrame((t) => {{
  rig.applyToWorld(worldEl, t, stageEl);
}});
window.renderFrame(0);
</script>
</body>
</html>
"""


def main() -> None:
    ap = argparse.ArgumentParser(description="Studio v7.0 Track 1 Express Shell Renderer")
    ap.add_argument("--shell", choices=["a", "b", "c"], required=True, help="Express shell: a (Flyer Flip), b (Craving-Craft), c (Problem-Snap)")
    ap.add_argument("--config", required=True, help="Path to private runtime brand JSON config")
    ap.add_argument("--mode", choices=["contact-sheet", "render"], default="contact-sheet")
    ap.add_argument("--out", required=True, help="Output PNG (contact-sheet) or clean FINAL MP4")
    ap.add_argument("--audio", default="", help="Optional real audio track (MP3/WAV)")
    ap.add_argument("--watermark-out", default="", help="Optional watermarked preview MP4 path")
    ap.add_argument("--work-html", default="output/express_shell_scene.html", help="Generated temporary HTML path")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    duration = float(cfg.get("duration", 12.0))
    work_html = Path(args.work_html)
    work_html.parent.mkdir(parents=True, exist_ok=True)
    work_html.write_text(build_shell_html(args.shell, cfg), encoding="utf-8")
    print(f"SHELL_HTML_BUILT: {work_html} (shell={args.shell}, duration={duration}s)", flush=True)

    cmd = [
        sys.executable, str(ENGINE_25D),
        "--html", str(work_html),
        "--mode", args.mode,
        "--duration", str(duration),
        "--fps", "60",
        "--width", "1080",
        "--height", "1920",
        "--max-mb", "15.0",
        "--out", args.out,
    ]
    if args.audio:
        cmd.extend(["--audio", args.audio])
    if args.watermark_out:
        cmd.extend(["--watermark-out", args.watermark_out])

    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
