#!/usr/bin/env python3
"""
EffectCraft Headless Cloud Runner Test: Chris Moran / Vox-Style Editorial Shot.

Builds a 5.0s, 1920x1080, 60fps 2.5D editorial motion-graphics test composition
via `effectcraft-cli mcp --headless`, saves `.ecproj`, renders a QA PNG frame and
a full H.264 MP4, and reports exact render speed.
"""

from __future__ import annotations

import json
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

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

    # 1. Warm archival paper base (#EFE7D6) with gentle grain and soft vignette
    base_path = ASSETS_DIR / "paper_base.png"
    base = Image.new("RGB", (w, h), (239, 231, 214))

    # Build a 480x270 fine-grain noise tile and upscale softly for natural paper tooth
    gw, gh = 480, 270
    grain = Image.new("RGB", (gw, gh))
    gpx = grain.load()
    for y in range(gh):
        for x in range(gw):
            n = rng.randint(-10, 10)
            # Subtle warm vignette toward edges
            nx = (x / gw - 0.5) * 2.0
            ny = (y / gh - 0.5) * 2.0
            vig = int(-16.0 * (nx * nx + ny * ny))
            r = max(0, min(255, 239 + n + vig))
            g = max(0, min(255, 231 + n + vig))
            b = max(0, min(255, 214 + n + vig - 2))
            gpx[x, y] = (r, g, b)
    base = grain.resize((w, h), Image.Resampling.BICUBIC)

    # Add faint archival horizontal ledger rules and organic fiber flecks
    draw = ImageDraw.Draw(base)
    for y in range(140, h - 120, 96):
        draw.line([(120, y), (w - 120, y)], fill=(224, 214, 195), width=1)
    for _ in range(320):
        fx = rng.randint(0, w - 1)
        fy = rng.randint(0, h - 1)
        fl = rng.randint(4, 18)
        ang = rng.uniform(0, math.pi * 2)
        fx2 = int(fx + math.cos(ang) * fl)
        fy2 = int(fy + math.sin(ang) * fl)
        c = rng.randint(196, 218)
        draw.line([(fx, fy), (fx2, fy2)], fill=(c, c - 8, c - 20), width=1)
    base.save(base_path)

    # 2. Top paper tooth overlay for Multiply blend (near-white with subtle fibers + vignette)
    mult_path = ASSETS_DIR / "paper_multiply.png"
    mult = Image.new("RGB", (gw, gh))
    mpx = mult.load()
    for y in range(gh):
        for x in range(gw):
            n = rng.randint(-8, 4)
            nx = (x / gw - 0.5) * 2.0
            ny = (y / gh - 0.5) * 2.0
            vig = int(-24.0 * max(0.0, (nx * nx + ny * ny) - 0.35))
            v = max(175, min(255, 248 + n + vig))
            mpx[x, y] = (v, max(170, v - 3), max(165, v - 8))
    mult_img = mult.resize((w, h), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(0.6))
    mult_img.save(mult_path)

    return base_path, mult_path


class EffectCraftMcpClient:
    """Minimal JSON-RPC 2.0 client over stdio for `effectcraft-cli mcp --headless`."""

    def __init__(self, read_root: Path, write_root: Path) -> None:
        cmd = [
            "effectcraft-cli",
            "mcp",
            "--headless",
            "--automation-read-root",
            str(read_root),
            "--automation-write-root",
            str(write_root),
        ]
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self._next_id = 1
        self._initialize()

    def _send(self, payload: dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def _recv(self) -> dict[str, Any]:
        assert self.proc.stdout is not None
        while True:
            line = self.proc.stdout.readline()
            if not line:
                err = self.proc.stderr.read() if self.proc.stderr else ""
                raise RuntimeError(f"effectcraft-cli mcp closed unexpectedly. stderr:\n{err}")
            line = line.strip()
            if not line:
                continue
            msg = json.loads(line)
            if "id" in msg:
                return msg

    def _initialize(self) -> None:
        req_id = self._next_id
        self._next_id += 1
        self._send(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "dani-studio-runner", "version": "1.0"},
                },
            }
        )
        resp = self._recv()
        if "error" in resp:
            raise RuntimeError(f"MCP initialize failed: {resp['error']}")
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})

    def call(self, tool_name: str, arguments: dict[str, Any] | None = None, check: bool = True) -> Any:
        req_id = self._next_id
        self._next_id += 1
        self._send(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments or {}},
            }
        )
        resp = self._recv()
        if "error" in resp:
            if check:
                raise RuntimeError(f"MCP RPC error in {tool_name}: {resp['error']}")
            return {"_rpc_error": resp["error"]}

        result = resp.get("result", {})
        is_error = result.get("isError", False)
        texts = [
            item.get("text", "")
            for item in result.get("content", [])
            if item.get("type") == "text"
        ]
        raw_text = "\n".join(texts).strip()
        try:
            parsed: Any = json.loads(raw_text) if raw_text else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw_text}

        if is_error:
            if check:
                raise RuntimeError(f"MCP tool {tool_name} failed: {parsed}")
            return {"_tool_error": parsed}
        return parsed

    def close(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def pick_font(fonts_data: Any) -> str:
    """Pick a clean editorial font installed on Ubuntu or bundled in EffectCraft."""
    preferred = [
        "DejaVu Serif",
        "Liberation Serif",
        "Georgia",
        "DejaVu Sans",
        "Inter",
        "Liberation Sans",
    ]
    available: list[str] = []
    if isinstance(fonts_data, dict):
        items = fonts_data.get("fonts") or fonts_data.get("families") or []
    elif isinstance(fonts_data, list):
        items = fonts_data
    else:
        items = []
    for item in items:
        if isinstance(item, dict):
            fam = item.get("family") or item.get("name")
            if fam:
                available.append(str(fam))
        elif isinstance(item, str):
            available.append(item)

    for pref in preferred:
        for fam in available:
            if fam.lower() == pref.lower():
                return fam
    return available[0] if available else "DejaVu Sans"


def find_effect(effects_data: Any, keywords: list[str]) -> str | None:
    """Find an effect name matching any of the provided keywords."""
    if isinstance(effects_data, dict):
        items = effects_data.get("effects") or []
    elif isinstance(effects_data, list):
        items = effects_data
    else:
        items = []
    for kw in keywords:
        kw_low = kw.lower()
        for item in items:
            if isinstance(item, dict):
                name = str(item.get("name") or item.get("id") or "")
            else:
                name = str(item)
            if kw_low in name.lower():
                return name
    return None


def main() -> None:
    t0 = time.perf_counter()
    print("=== EffectCraft Chris Moran / Vox-Style Headless Test ===", flush=True)
    ver = subprocess.run(["effectcraft-cli", "info", "--empty", "--json"], capture_output=True, text=True)
    print(f"CLI Info: {(ver.stdout or ver.stderr).strip()[:240]}", flush=True)

    paper_base, paper_mult = generate_archival_paper_textures()
    print(f"Generated procedural archival textures: {paper_base.name}, {paper_mult.name}", flush=True)

    mcp = EffectCraftMcpClient(WORKDIR, WORKDIR)
    try:
        state = mcp.call("get_state")
        print(f"Engine state app: {json.dumps(state.get('app', state))[:300]}", flush=True)

        fonts = mcp.call("list_fonts", {}, check=False)
        chosen_font = pick_font(fonts)
        print(f"Chosen font: {chosen_font}", flush=True)

        effects = mcp.call("list_effects", {"compact": True}, check=False)
        roughen_fx = find_effect(effects, ["Roughen Edges", "Turbulent Displace"])
        posterize_fx = find_effect(effects, ["Posterize Time"])
        shadow_fx = find_effect(effects, ["Drop Shadow"])
        print(f"Matched effects -> roughen={roughen_fx}, posterize={posterize_fx}, shadow={shadow_fx}", flush=True)

        # Create composition: 1920x1080, 60fps, 5.0 seconds
        comp_name = "ChrisMoranTest"
        mcp.call(
            "execute_command",
            {
                "command": "comp.new",
                "params": {
                    "name": comp_name,
                    "width": 1920,
                    "height": 1080,
                    "frameRate": 60,
                    "duration": 5.0,
                    "backgroundColor": "#EFE7D6",
                },
            },
        )
        print(f"Created comp '{comp_name}' (1920x1080 @ 60fps, 5.0s)", flush=True)

        # Build the scene via After Effects-style JSX + app.run() so we get full control
        # over shapes, Trim Paths, 3D switches, camera, expressions, and easyEase keyframes.
        jsx_code = f"""
        app.beginUndoGroup("Build Chris Moran Test");

        var compName = {json.dumps(comp_name)};
        var chosenFont = {json.dumps(chosen_font)};
        var paperBasePath = {json.dumps(str(paper_base))};
        var paperMultPath = {json.dumps(str(paper_mult))};
        var roughenFx = {json.dumps(roughen_fx)};
        var posterizeFx = {json.dumps(posterize_fx)};
        var shadowFx = {json.dumps(shadow_fx)};

        function safeRun(cmd, params) {{
            try {{
                return app.run(cmd, params || {{}});
            }} catch (e) {{
                writeLn("WARN " + cmd + ": " + e);
                return null;
            }}
        }}

        // 1. Warm archival paper background (imported footage or solid fallback)
        var baseSolid = safeRun("layer.newSolid", {{
            name: "ArchivalPaperBG",
            width: 2400,
            height: 1350,
            color: "#EFE7D6"
        }});
        var impBase = safeRun("file.import", {{ path: paperBasePath }});
        if (impBase && impBase.item) {{
            var bgFoot = safeRun("layer.addItem", {{ item: impBase.item, name: "PaperTextureBase" }});
            if (bgFoot) {{
                safeRun("layer.setSwitch", {{ layers: ["PaperTextureBase"], switch: "threeD", value: true }});
                safeRun("prop.set", {{ layer: "PaperTextureBase", path: "transform/position", value: [960, 540, 140] }});
                safeRun("prop.set", {{ layer: "PaperTextureBase", path: "transform/scale", value: [125, 125, 100] }});
            }}
        }} else {{
            safeRun("layer.setSwitch", {{ layers: ["ArchivalPaperBG"], switch: "threeD", value: true }});
            safeRun("prop.set", {{ layer: "ArchivalPaperBG", path: "transform/position", value: [960, 540, 140] }});
        }}

        // 2. Editorial archival card plate (3D at Z=0)
        safeRun("layer.newSolid", {{
            name: "EditorialCard",
            width: 1360,
            height: 680,
            color: "#F8F3E8"
        }});
        safeRun("layer.setSwitch", {{ layers: ["EditorialCard"], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: "EditorialCard", path: "transform/position", value: [960, 545, 0] }});
        safeRun("prop.set", {{ layer: "EditorialCard", path: "transform/yRotation", value: -3.5 }});
        if (shadowFx) {{
            safeRun("effect.apply", {{ layer: "EditorialCard", effect: shadowFx }});
        }}

        // Subtle terracotta top rule bar on card
        safeRun("layer.newSolid", {{
            name: "TopRuleBar",
            width: 1180,
            height: 6,
            color: "#B83A2D"
        }});
        safeRun("layer.setSwitch", {{ layers: ["TopRuleBar"], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: "TopRuleBar", path: "transform/position", value: [960, 290, -8] }});
        safeRun("prop.set", {{ layer: "TopRuleBar", path: "transform/yRotation", value: -3.5 }});
        safeRun("prop.addKey", {{
            layer: "TopRuleBar",
            path: "transform/scale",
            keys: [
                {{ time: 0.15, value: [0, 100, 100] }},
                {{ time: 0.85, value: [100, 100, 100] }}
            ],
            interpolation: "easyEase"
        }});

        // 3. Highlight marker bar behind "400 MS" with Multiply blend so paper bleeds through
        safeRun("layer.newSolid", {{
            name: "HighlighterBar",
            width: 470,
            height: 112,
            color: "#E8B948"
        }});
        safeRun("layer.setSwitch", {{ layers: ["HighlighterBar"], switch: "threeD", value: true }});
        safeRun("layer.setBlendMode", {{ layers: ["HighlighterBar"], mode: "Multiply" }});
        safeRun("prop.set", {{ layer: "HighlighterBar", path: "transform/position", value: [825, 505, -14] }});
        safeRun("prop.set", {{ layer: "HighlighterBar", path: "transform/yRotation", value: -3.5 }});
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
            size: 32,
            fill: "#B83A2D"
        }});
        safeRun("layer.setSwitch", {{ layers: ["EyebrowLabel"], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: "EyebrowLabel", path: "transform/yRotation", value: -3.5 }});
        safeRun("prop.addKey", {{
            layer: "EyebrowLabel",
            path: "transform/position",
            keys: [
                {{ time: 0.25, value: [960, 380, -22] }},
                {{ time: 0.85, value: [960, 355, -22] }}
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
            size: 112,
            fill: "#1C1917"
        }});
        safeRun("layer.setSwitch", {{ layers: ["MainHeadline"], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: "MainHeadline", path: "transform/yRotation", value: -3.5 }});
        safeRun("prop.addKey", {{
            layer: "MainHeadline",
            path: "transform/position",
            keys: [
                {{ time: 0.45, value: [960, 560, -26] }},
                {{ time: 1.15, value: [960, 515, -26] }}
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
            size: 38,
            fill: "#57534E"
        }});
        safeRun("layer.setSwitch", {{ layers: ["SubheadCopy"], switch: "threeD", value: true }});
        safeRun("prop.set", {{ layer: "SubheadCopy", path: "transform/yRotation", value: -3.5 }});
        safeRun("prop.addKey", {{
            layer: "SubheadCopy",
            path: "transform/position",
            keys: [
                {{ time: 0.85, value: [960, 675, -22] }},
                {{ time: 1.45, value: [960, 640, -22] }}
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
        var comp = app.project.activeItem;
        if (comp && comp.layers) {{
            var inkLayer = comp.layers.addShape();
            inkLayer.name = "InkCalloutRing";
            inkLayer.threeDLayer = true;
            var contents = inkLayer.property("ADBE Root Vectors Group");
            var grp = contents.addProperty("ADBE Vector Group");
            grp.name = "CircleMarkup";
            var grpContents = grp.property("ADBE Vectors Group");
            var ellipse = grpContents.addProperty("ADBE Vector Shape - Ellipse");
            ellipse.property("ADBE Vector Ellipse Size").setValue([520, 175]);
            var stroke = grpContents.addProperty("ADBE Vector Graphic - Stroke");
            stroke.property("ADBE Vector Stroke Color").setValue([0.72, 0.22, 0.17, 1.0]);
            stroke.property("ADBE Vector Stroke Width").setValue(9);
            var trim = grpContents.addProperty("ADBE Vector Filter - Trim");
            var trimEnd = trim.property("ADBE Vector Trim End");
            trimEnd.setValueAtTime(1.5, 0);
            trimEnd.setValueAtTime(2.35, 100);
            inkLayer.property("ADBE Transform Group").property("ADBE Position").setValue([825, 505, -45]);
            inkLayer.property("ADBE Transform Group").property("ADBE Rotate Y").setValue(-3.5);
            inkLayer.property("ADBE Transform Group").property("ADBE Rotate Z").setValue(-2.2);
            writeLn("Created native Shape + Trim Paths InkCalloutRing");
        }}

        // Apply Chris Moran Roughen Edges + Posterize Time (12fps boil) to the hand-drawn ink markup
        if (roughenFx) {{
            safeRun("effect.apply", {{ layer: "InkCalloutRing", effect: roughenFx }});
        }}
        if (posterizeFx) {{
            safeRun("effect.apply", {{ layer: "InkCalloutRing", effect: posterizeFx }});
        }}

        // 6. 3D Camera with smooth push-in and subtle orbital drift
        var cam = safeRun("layer.newCamera", {{
            name: "MainCamera",
            preset: "50mm"
        }});
        if (!cam) {{
            cam = safeRun("layer.newCamera", {{ name: "MainCamera" }});
        }}
        safeRun("prop.addKey", {{
            layer: "MainCamera",
            path: "transform/position",
            keys: [
                {{ time: 0.0, value: [860, 565, -1720] }},
                {{ time: 5.0, value: [1010, 525, -1380] }}
            ],
            interpolation: "easyEase"
        }});
        safeRun("prop.addKey", {{
            layer: "MainCamera",
            path: "transform/pointOfInterest",
            keys: [
                {{ time: 0.0, value: [960, 540, 0] }},
                {{ time: 5.0, value: [935, 520, -20] }}
            ],
            interpolation: "easyEase"
        }});

        // 7. Top paper-tooth Multiply bleed overlay (2D adjustment-like top layer)
        var impMult = safeRun("file.import", {{ path: paperMultPath }});
        if (impMult && impMult.item) {{
            var multLayer = safeRun("layer.addItem", {{ item: impMult.item, name: "PaperMultiplyBleed" }});
            if (multLayer) {{
                safeRun("layer.setBlendMode", {{ layers: ["PaperMultiplyBleed"], mode: "Multiply" }});
                safeRun("prop.set", {{ layer: "PaperMultiplyBleed", path: "transform/opacity", value: 45 }});
            }}
        }}

        app.endUndoGroup();
        "SCENE_BUILT_OK";
        """

        script_res = mcp.call("run_script", {"code": jsx_code, "name": "build_chris_moran_test.jsx"}, check=False)
        print(f"JSX run_script result: {json.dumps(script_res, indent=2)[:1500]}", flush=True)

        # Inspect comp layers and try setting Posterize Time frameRate=12 + Roughen Edges boil expression
        comp_info = mcp.call("get_comp", {"comp": comp_name}, check=False)
        print(f"Comp layers: {json.dumps(comp_info)[:1200]}", flush=True)

        # Inspect InkCalloutRing properties to wire Posterize Time (12fps) & Roughen Edges boil expression accurately
        ink_props = mcp.call("get_layer", {"comp": comp_name, "layer": "InkCalloutRing", "flat": True}, check=False)
        if isinstance(ink_props, dict) and not ink_props.get("_tool_error"):
            props_list = ink_props.get("properties") or []
            for p in props_list:
                path = str(p.get("path", ""))
                if "effects/" in path:
                    low = path.lower()
                    if "framerate" in low or "frame_rate" in low or "frame rate" in low:
                        mcp.call("set_property", {"comp": comp_name, "layer": "InkCalloutRing", "path": path, "value": 12}, check=False)
                        print(f"Set {path} = 12", flush=True)
                    elif "evolution" in low:
                        mcp.call("set_property", {"comp": comp_name, "layer": "InkCalloutRing", "path": path, "expression": "Math.floor(time*12)*37"}, check=False)
                        print(f"Set boil expression on {path}", flush=True)
                    elif "border" in low:
                        mcp.call("set_property", {"comp": comp_name, "layer": "InkCalloutRing", "path": path, "value": 6}, check=False)

        # Save .ecproj
        ecproj_path = OUTPUTS_DIR / "chris_moran_test.ecproj"
        save_res = mcp.call("save_project", {"path": str(ecproj_path)})
        print(f"Saved project: {ecproj_path} -> {save_res}", flush=True)
    finally:
        mcp.close()

    # Render QA PNG at t = 2.8s (after all reveals + Trim Paths ink ring completed)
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
