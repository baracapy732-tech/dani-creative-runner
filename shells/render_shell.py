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
import json
import mimetypes
import subprocess
import sys
import urllib.parse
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


def _safe_font_link(family: str) -> str:
    """Build a resilient Google Fonts CSS2 URL without forcing missing display weights."""
    fam = (family or "").strip()
    if not fam:
        return ""
    encoded = urllib.parse.quote_plus(fam)
    return f'<link href="https://fonts.googleapis.com/css2?family={encoded}&display=swap" rel="stylesheet" />'


def _normalize_beats(duration: float, raw_beats) -> list[float]:
    if isinstance(raw_beats, (list, tuple)) and len(raw_beats) >= 4:
        beats = [float(b) for b in raw_beats[:4]]
    else:
        beats = [0.0, round(duration * 0.25, 2), round(duration * 0.55, 2), round(duration * 0.80, 2)]

    # Enforce monotonic beats and keep the final static CTA hold within [1.4s, 1.8s]
    b0 = max(0.0, beats[0])
    b1 = max(b0 + 0.8, min(beats[1], duration * 0.42))
    b2 = max(b1 + 0.9, min(beats[2], duration * 0.70))
    # Transition into final CTA takes 0.45s; clamp b3 so remaining hold is <= 1.8s and >= 1.4s
    min_b3 = max(b2 + 0.8, duration - 1.8 - 0.45)
    max_b3 = max(min_b3, duration - 1.4 - 0.45)
    b3 = max(min_b3, min(beats[3], max_b3))
    return [round(b0, 3), round(b1, 3), round(b2, 3), round(b3, 3)]


def _shell_keyframe_timestamps(shell: str, duration: float, beats: list[float]) -> list[float]:
    """Return one clean timestamp per distinct scene (Scene A, Scene B, Scene C)."""
    b1, b2, b3 = beats[1], beats[2], beats[3]
    if shell == "a":
        t_a = round(min(b1 * 0.45, 1.2), 3)
        t_b = round(min(b1 + 0.55 + (b2 - (b1 + 0.55)) * 0.5, b3 - 0.3), 3)
        t_c = round(min(b3 + 0.55, duration - 0.25), 3)
    elif shell == "b":
        t_a = round(min(b1 * 0.5, 1.2), 3)
        t_b = round(min(b2 + 0.55 + (b3 - (b2 + 0.55)) * 0.4, b3 - 0.2), 3)
        t_c = round(min(b3 + 0.55, duration - 0.25), 3)
    else:
        t_a = round(min(b1 * 0.45, 1.2), 3)
        t_b = round(min(b1 + 0.55 + (b2 - (b1 + 0.55)) * 0.45, b2 - 0.2), 3)
        t_c = round(min(b2 + 0.65, duration - 0.75), 3)
    return [max(0.0, t_a), max(0.0, t_b), max(0.0, t_c)]


def build_shell_html(shell: str, cfg: dict) -> str:
    palette = cfg.get("palette", {})
    bg = str(palette.get("bg", "#141414"))
    surface = str(palette.get("surface", "#F6F3EC"))
    ink = str(palette.get("ink", "#141414"))
    accent = str(palette.get("accent", "#D95D39"))
    light_text = str(palette.get("light_text", "#F8F6F2"))

    display_font = str(cfg.get("display_font", "Fraunces"))
    body_font = str(cfg.get("body_font", "Plus Jakarta Sans"))
    duration = float(cfg.get("duration", 12.0))
    beats = _normalize_beats(duration, cfg.get("beats"))

    flyer_uri = to_data_uri(cfg.get("flyer_image", ""))
    hero_uri = to_data_uri(cfg.get("hero_image", ""))
    logo_uri = to_data_uri(cfg.get("logo_image", ""))

    runtime_code = RUNTIME_JS.read_text(encoding="utf-8")
    # Strip ES module exports so it runs inline cleanly inside a single self-contained HTML file
    runtime_inline = runtime_code.replace("export ", "")

    font_links = "\n".join(
        link for link in (_safe_font_link(display_font), _safe_font_link(body_font)) if link
    )

    shell_data = {
        "brand": str(cfg.get("brand_name", "BRAND NAME")),
        "hook": str(cfg.get("hook", "FRESHLY CRAFTED")),
        "headline": str(cfg.get("headline", "LIMITED OFFER")),
        "price": str(cfg.get("price", "RM14")),
        "cta": str(cfg.get("cta", "ORDER ON WHATSAPP")),
        "sub_cta": str(cfg.get("sub_cta", "KUCHING \u2022 OPEN DAILY")),
        "ink": ink,
        "flyer_uri": flyer_uri,
        "hero_uri": hero_uri,
        "logo_uri": logo_uri,
    }
    # Escape closing script tags defensively in serialized JSON
    shell_data_json = json.dumps(shell_data).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
{font_links}
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: {bg}; color: {light_text};
    font-family: {json.dumps(body_font)}, sans-serif;
  }}
  #stage {{
    position: relative; width: 1080px; height: 1920px;
    overflow: hidden; perspective: 2666.7px;
  }}
  #world {{
    position: absolute; inset: 0;
    transform-style: preserve-3d;
  }}
  #flipCard, #voxWrap {{
    position: absolute; inset: 0;
    transform-style: preserve-3d;
    transform-origin: 50% 50% 0px;
  }}
  .plane {{
    position: absolute; inset: 0;
    display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    padding: 360px 135px; /* 18.75% V / 12.5% H strict mobile safe zone */
    text-align: center;
    backface-visibility: hidden;
    -webkit-backface-visibility: hidden;
  }}
  .display {{
    font-family: {json.dumps(display_font)}, serif;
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
  .flyer-fallback strong {{ font-family: {json.dumps(display_font)}, serif; font-size: 84px; line-height: 1.04; }}
  .hero-img {{
    width: 720px; max-height: 820px; object-fit: contain;
    filter: drop-shadow(0 42px 54px rgba(0,0,0,0.42));
  }}
  .hero-fallback {{
    width: 520px; height: 520px; border-radius: 50%;
    background: {accent}; color: {light_text};
    display: flex; align-items: center; justify-content: center;
    font-family: {json.dumps(display_font)}, serif; font-size: 132px; font-weight: 800;
  }}
  .logo-img {{ max-width: 340px; max-height: 110px; object-fit: contain; margin-bottom: 32px; }}
  .logo-text {{
    font-size: 32px; font-weight: 700; letter-spacing: 0.22em;
    text-transform: uppercase; opacity: 0.85; margin-bottom: 28px;
  }}
  .hook-title {{ font-size: 104px; max-width: 810px; color: {light_text}; }}
  .offer-title {{ font-size: 92px; max-width: 810px; margin-bottom: 24px; color: {light_text}; }}
  .price-tag {{
    font-family: {json.dumps(display_font)}, serif; font-size: 136px; font-weight: 800;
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
    <div id="flipCard">
      <div id="voxWrap">
        <div id="sceneA" class="plane"></div>
        <div id="sceneB" class="plane"></div>
      </div>
    </div>
    <div id="sceneC" class="plane"></div>
  </div>
</div>
<script>
{runtime_inline}

const SHELL = {json.dumps(shell)};
const DURATION = {duration:.4f};
const BEATS = {json.dumps(beats)};
const DATA = {shell_data_json};

const stageEl = document.getElementById("stage");
const worldEl = document.getElementById("world");
const flipCardEl = document.getElementById("flipCard");
const voxWrapEl = document.getElementById("voxWrap");
const sceneA = document.getElementById("sceneA");
const sceneB = document.getElementById("sceneB");
const sceneC = document.getElementById("sceneC");

function el(tag, className, text, styles) {{
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  if (styles) Object.assign(node.style, styles);
  return node;
}}

function makeFlyer() {{
  if (DATA.flyer_uri) {{
    const img = el("img", "flyer-img");
    img.src = DATA.flyer_uri;
    img.alt = "flyer";
    return img;
  }}
  const box = el("div", "flyer-fallback");
  box.append(el("span", "", DATA.brand), el("strong", "", DATA.hook));
  return box;
}}

function makeHero() {{
  if (DATA.hero_uri) {{
    const img = el("img", "hero-img");
    img.src = DATA.hero_uri;
    img.alt = "hero";
    return img;
  }}
  return el("div", "hero-fallback", DATA.price);
}}

function makeLogo() {{
  if (DATA.logo_uri) {{
    const img = el("img", "logo-img");
    img.src = DATA.logo_uri;
    img.alt = "logo";
    return img;
  }}
  return el("div", "logo-text", DATA.brand);
}}

if (SHELL === "a") {{
  // Shell A: Flyer-to-Motion Flip (Frame 0 sharp flyer -> 3D card flip -> hero + offer -> CTA)
  sceneA.append(makeFlyer());
  sceneB.append(
    el("div", "display offer-title", DATA.headline),
    makeHero(),
    el("div", "price-tag", DATA.price)
  );
  sceneC.classList.add("paper-bg");
  sceneC.append(
    makeLogo(),
    el("div", "display offer-title", DATA.headline, {{ color: DATA.ink }}),
    el("div", "price-tag", DATA.price),
    el("div", "cta-line", DATA.cta),
    el("div", "sub-cta", DATA.sub_cta, {{ color: DATA.ink }})
  );
}} else if (SHELL === "b") {{
  // Shell B: Craving-Craft Product Hero (85mm hero Frame 0 -> beat-1 punch -> beat-2 offer -> CTA)
  sceneA.append(
    makeLogo(),
    makeHero(),
    el("div", "display hook-title", DATA.hook, {{ fontSize: "84px", marginTop: "32px" }})
  );
  sceneB.append(
    el("div", "display offer-title", DATA.headline),
    el("div", "price-tag", DATA.price),
    makeHero()
  );
  sceneC.classList.add("paper-bg");
  sceneC.append(
    makeLogo(),
    el("div", "price-tag", DATA.price),
    el("div", "cta-line", DATA.cta),
    el("div", "sub-cta", DATA.sub_cta, {{ color: DATA.ink }})
  );
}} else {{
  // Shell C: Problem-Snap Promo Loop (bold hook Frame 0 -> Vox Cut-the-Curve -> offer -> CTA -> loop to Scene A)
  sceneA.classList.add("paper-bg");
  sceneA.append(
    el("div", "logo-text", DATA.brand, {{ color: DATA.ink }}),
    el("div", "display hook-title", DATA.hook, {{ color: DATA.ink }})
  );
  sceneB.append(
    makeHero(),
    el("div", "display offer-title", DATA.headline, {{ marginTop: "28px" }})
  );
  sceneC.append(
    makeLogo(),
    el("div", "price-tag", DATA.price),
    el("div", "cta-line", DATA.cta),
    el("div", "sub-cta", DATA.sub_cta)
  );
}}

const b1 = BEATS[1];
const b2 = BEATS[2];
const b3 = BEATS[3];
const cLoopStart = Math.max(b3 + 0.45, DURATION - 0.42);

// Position planes in true 3D space (always w > 0 in front of camera)
if (SHELL === "a") {{
  // #flipCard rotates around its own center at z=0 so both front (sceneA) and back (sceneB) stay at z=0
  sceneA.style.transform = "rotateY(0deg) translate3d(0px, 0px, 0px)";
  sceneB.style.transform = "rotateY(180deg) translate3d(0px, 0px, 0px)";
  sceneC.style.transform = "translate3d(0px, 1920px, 0px)";
}} else if (SHELL === "b") {{
  sceneA.style.transform = "translate3d(0px, 0px, 0px)";
  sceneB.style.transform = "translate3d(1080px, 0px, 0px)";
  sceneC.style.transform = "translate3d(1080px, 1920px, 0px)";
}} else {{
  // Shell C: sceneA & sceneB share #voxWrap at (0,0,0) for applyVoxCutTheCurve; sceneC sits at x=1080
  sceneA.style.transform = "translate3d(0px, 0px, 0px)";
  sceneB.style.transform = "translate3d(0px, 0px, 0px)";
  sceneB.style.visibility = "hidden";
  sceneC.style.transform = "translate3d(1080px, 0px, 0px)";
}}

const rig = new InfiniteCameraRig(
  SHELL === "a"
    ? [
        {{ t: 0.0, x: 0, y: 0, z: 0, ry: 0, lensMm: 50 }},
        {{ t: b1, x: 0, y: 0, z: -110, ry: 0, lensMm: 58, ease: "inOutQuart" }},
        {{ t: b1 + 0.55, x: 0, y: 0, z: 0, ry: 0, lensMm: 85, ease: "inOutQuint" }},
        {{ t: b2, x: 0, y: 0, z: -85, ry: 0, lensMm: 92, ease: "inOutQuart" }},
        {{ t: b2 + 0.45, x: 0, y: 0, z: -145, ry: 0, lensMm: 102, ease: "inOutQuint" }},
        {{ t: b3, x: 0, y: 0, z: -115, ry: 0, lensMm: 90, ease: "linear" }},
        {{ t: b3 + 0.45, x: 0, y: 1920, z: 0, ry: 0, lensMm: 50, ease: "inOutQuint" }},
        {{ t: DURATION, x: 0, y: 1920, z: 0, ry: 0, lensMm: 50, ease: "linear" }},
      ]
    : SHELL === "b"
    ? [
        {{ t: 0.0, x: 0, y: 0, z: 0, ry: 0, lensMm: 85 }},
        {{ t: b1, x: 0, y: 0, z: -110, ry: 0, lensMm: 105, ease: "inOutQuart" }},
        {{ t: b1 + 0.45, x: 0, y: 0, z: -175, ry: 0, lensMm: 135, ease: "inOutQuint" }},
        {{ t: b2, x: 0, y: 0, z: -190, ry: 0, lensMm: 135, ease: "linear" }},
        {{ t: b2 + 0.45, x: 1080, y: 0, z: 0, ry: 0, lensMm: 55, ease: "inOutQuint" }},
        {{ t: b3, x: 1080, y: 0, z: -90, ry: 0, lensMm: 62, ease: "linear" }},
        {{ t: b3 + 0.45, x: 1080, y: 1920, z: 0, ry: 0, lensMm: 50, ease: "inOutQuint" }},
        {{ t: DURATION, x: 1080, y: 1920, z: 0, ry: 0, lensMm: 50, ease: "linear" }},
      ]
    : [
        {{ t: 0.0, x: 0, y: 0, z: 0, rz: 0, lensMm: 35 }},
        {{ t: b1, x: 0, y: 0, z: -90, rz: 0, lensMm: 42, ease: "inOutQuart" }},
        {{ t: b1 + 0.42, x: 0, y: 0, z: 0, rz: 0, lensMm: 80, ease: "voxBell" }},
        {{ t: b2, x: 0, y: 0, z: -85, rz: 0, lensMm: 90, ease: "inOutQuart" }},
        {{ t: b2 + 0.42, x: 1080, y: 0, z: 0, rz: 0, lensMm: 50, ease: "voxBell" }},
        {{ t: b3, x: 1080, y: 0, z: -75, rz: 0, lensMm: 56, ease: "linear" }},
        {{ t: b3 + 0.35, x: 1080, y: 0, z: -30, rz: 0, lensMm: 50, ease: "inOutQuint" }},
        {{ t: cLoopStart, x: 1080, y: 0, z: -30, rz: 0, lensMm: 50, ease: "linear" }},
        {{ t: DURATION, x: 0, y: 0, z: 0, rz: 0, lensMm: 35, ease: "voxBell" }},
      ],
  {{ width: 1080, height: 1920, lensMm: 50 }}
);

registerRenderFrame((t) => {{
  rig.applyToWorld(worldEl, t, stageEl);

  if (SHELL === "a") {{
    // Rotate dedicated #flipCard at z=0 from 0deg (sceneA) to 180deg (sceneB)
    const uFlip = Ease.inOutQuint(clamp((t - b1) / 0.55, 0, 1));
    const deg = lerp(0, 180, uFlip);
    flipCardEl.style.transform = `rotateY(${{deg.toFixed(4)}}deg)`;
  }} else if (SHELL === "c") {{
    if (t >= cLoopStart) {{
      // Seamless loop reset so Frame DURATION matches Frame 0 (sceneA visible at identity)
      voxWrapEl.style.transform = "translate3d(0px, 0px, 0px) rotateZ(0deg) scale(1)";
      sceneA.style.visibility = "visible";
      sceneB.style.visibility = "hidden";
    }} else {{
      applyVoxCutTheCurve({{
        parentEl: voxWrapEl,
        elA: sceneA,
        elB: sceneB,
        t,
        tStart: b1,
        tPeak: b1 + 0.21,
        tEnd: b1 + 0.42,
        from: {{ x: 0, y: 0, z: 0, rz: 0, scale: 1.0 }},
        to: {{ x: 0, y: 0, z: 40, rz: 0, scale: 1.04 }},
      }});
    }}
  }}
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
    ap.add_argument("--mode", choices=["contact-sheet", "keyframes", "render", "full"], default="contact-sheet")
    ap.add_argument("--out", required=True, help="Output PNG (contact-sheet), directory (keyframes), or clean FINAL MP4 (render/full)")
    ap.add_argument("--audio", default="", help="Optional real audio track (MP3/WAV)")
    ap.add_argument("--watermark-out", default="", help="Optional watermarked preview MP4 path")
    ap.add_argument("--work-html", default="output/express_shell_scene.html", help="Generated temporary HTML path")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
    duration = float(cfg.get("duration", 12.0))
    beats = _normalize_beats(duration, cfg.get("beats"))
    work_html = Path(args.work_html)
    work_html.parent.mkdir(parents=True, exist_ok=True)
    work_html.write_text(build_shell_html(args.shell, cfg), encoding="utf-8")
    print(f"SHELL_HTML_BUILT: {work_html} (shell={args.shell}, duration={duration}s, beats={beats})", flush=True)

    engine_mode = "render" if args.mode == "full" else args.mode
    cmd = [
        sys.executable, str(ENGINE_25D),
        "--html", str(work_html),
        "--mode", engine_mode,
        "--duration", str(duration),
        "--fps", "60",
        "--width", "1080",
        "--height", "1920",
        "--max-mb", "15.0",
        "--out", args.out,
    ]
    if engine_mode == "keyframes":
        ts_list = _shell_keyframe_timestamps(args.shell, duration, beats)
        cmd.extend(["--timestamps", ",".join(f"{t:.3f}" for t in ts_list)])
    if args.audio:
        cmd.extend(["--audio", args.audio])
    if args.watermark_out:
        cmd.extend(["--watermark-out", args.watermark_out])

    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
