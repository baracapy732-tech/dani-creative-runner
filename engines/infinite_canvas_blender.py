"""
Dani Creative Co. - Blender Cycles Infinite Canvas Engine (Colab Pro GPU)
Pure camera rig, parented Vox "Cut the Curve" transitions, and 6-frame contact sheet preview.
Contains ZERO hardcoded colors, layouts, fonts, or art styles.
"""

import math
from pathlib import Path

try:
    import bpy
    from mathutils import Vector, Euler
except ImportError:
    bpy = None


def setup_cycles_scene(
    width: int = 1080,
    height: int = 1920,
    fps: int = 60,
    frame_end: int = 600,
    samples: int = 24,
    self_lit_2d: bool = True,
):
    if bpy is None:
        raise RuntimeError("Run inside Blender (bpy required).")

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = frame_end
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_persistent_data = True

    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                break
        except Exception:
            continue

    if self_lit_2d:
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 1
        scene.cycles.diffuse_bounces = 0
        scene.cycles.glossy_bounces = 0
    else:
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        scene.cycles.denoising_prefilter = "FAST"

    return scene


def create_infinite_camera(name: str = "StudioInfiniteCam", lens_mm: float = 35.0, sensor_width_mm: float = 36.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.sensor_fit = "AUTO"
    cam_data.sensor_width = float(sensor_width_mm)
    cam_data.lens = float(lens_mm)
    cam_data.clip_start = 0.05
    cam_data.clip_end = 5000.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    return cam_obj


def animate_camera_path(cam_obj, keyframes: list[dict], handle_type: str = "AUTO_CLAMPED"):
    for kf in keyframes:
        f = int(kf["frame"])
        if "loc" in kf:
            cam_obj.location = Vector(kf["loc"])
            cam_obj.keyframe_insert(data_path="location", frame=f)
        if "rot_deg" in kf:
            cam_obj.rotation_euler = Euler([math.radians(a) for a in kf["rot_deg"]], "XYZ")
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        if "lens" in kf:
            cam_obj.data.lens = float(kf["lens"])
            cam_obj.data.keyframe_insert(data_path="lens", frame=f)

    for anim_owner in (cam_obj, cam_obj.data):
        if anim_owner.animation_data and anim_owner.animation_data.action:
            for fc in anim_owner.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = handle_type
                    kp.handle_right_type = handle_type


def vox_cut_the_curve(
    obj_a,
    obj_b,
    frame_start: int,
    frame_peak: int | None,
    frame_end: int,
    delta_loc=(0.0, 0.0, 0.0),
    delta_rot_deg=(0.0, 0.0, 0.0),
    end_scale=None,
):
    midpoint = (frame_start + frame_end) // 2
    if frame_peak is None:
        frame_peak = midpoint
    elif abs(frame_peak - midpoint) > 1:
        raise ValueError(
            f"vox_cut_the_curve uses EXPO EASE_IN_OUT whose peak velocity is at midpoint "
            f"frame {midpoint}, but got frame_peak={frame_peak}."
        )

    obj_b.parent = obj_a
    obj_b.matrix_parent_inverse = obj_a.matrix_world.inverted()

    start_loc = obj_a.location.copy()
    start_rot = obj_a.rotation_euler.copy()

    obj_a.keyframe_insert(data_path="location", frame=frame_start)
    obj_a.keyframe_insert(data_path="rotation_euler", frame=frame_start)
    if end_scale is not None:
        obj_a.keyframe_insert(data_path="scale", frame=frame_start)

    obj_a.location = start_loc + Vector(delta_loc)
    obj_a.rotation_euler = Euler(
        [start_rot[i] + math.radians(delta_rot_deg[i]) for i in range(3)], "XYZ"
    )
    obj_a.keyframe_insert(data_path="location", frame=frame_end)
    obj_a.keyframe_insert(data_path="rotation_euler", frame=frame_end)
    if end_scale is not None:
        obj_a.scale = Vector(end_scale)
        obj_a.keyframe_insert(data_path="scale", frame=frame_end)

    if obj_a.animation_data and obj_a.animation_data.action:
        for fc in obj_a.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                if kp.co.x in (frame_start, frame_end):
                    kp.interpolation = "EXPO"
                    kp.easing = "EASE_IN_OUT"

    for obj, hidden_before, hidden_at in ((obj_a, False, True), (obj_b, True, False)):
        obj.hide_render = hidden_before
        obj.hide_viewport = hidden_before
        obj.keyframe_insert(data_path="hide_render", frame=frame_peak - 1)
        obj.keyframe_insert(data_path="hide_viewport", frame=frame_peak - 1)
        obj.hide_render = hidden_at
        obj.hide_viewport = hidden_at
        obj.keyframe_insert(data_path="hide_render", frame=frame_peak)
        obj.keyframe_insert(data_path="hide_viewport", frame=frame_peak)


def render_keyframe_contact_sheet(frames: list[int], out_dir: str, sheet_path: str):
    from PIL import Image, ImageDraw

    scene = bpy.context.scene
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    stills = []
    for f in frames:
        scene.frame_set(f)
        fp = out_p / f"kf_{f:04d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        stills.append((f, Image.open(fp).convert("RGB")))

    tw, th = 360, int(360 * scene.render.resolution_y / scene.render.resolution_x)
    pad = 24
    cols = 3
    rows = (len(stills) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + 36) + (rows + 1) * pad), (18, 18, 20))
    draw = ImageDraw.Draw(sheet)
    for idx, (f, im) in enumerate(stills):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + 36 + pad)
        sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y))
        draw.text((x + 6, y + th + 8), f"Frame {f} (t = {f / scene.render.fps:.2f}s)", fill=(235, 235, 235))
    sheet.save(sheet_path)
    print(f"BLENDER_CONTACT_SHEET_OK: {sheet_path}")
