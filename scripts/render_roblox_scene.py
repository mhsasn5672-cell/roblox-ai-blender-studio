"""Headless Blender 4.2 script: Roblox-style blocky park + R6 character.

Run:  blender --background --python scripts/render_roblox_scene.py
(use `xvfb-run -a` in front on machines without a display)

Output: output/roblox_short.mp4  (1080x1920, 30 fps, 90 frames, H.264)
Env:    RENDER_ENGINE=WORKBENCH  -> fallback if EEVEE cannot start.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "output", "roblox_short.mp4")
FPS = 30
FRAMES = 90
CYCLE = 15  # frames per bounce / wave cycle (90 / 15 = 6 loops)


# ----------------------------------------------------------------- helpers
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_color(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


_materials = {}


def material(hex_str, roughness=0.55):
    key = (hex_str, roughness)
    if key not in _materials:
        mat = bpy.data.materials.new("mat_" + hex_str.lstrip("#"))
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = hex_color(hex_str)
        bsdf.inputs["Roughness"].default_value = roughness
        mat.diffuse_color = hex_color(hex_str)  # used by Workbench fallback
        _materials[key] = mat
    return _materials[key]


def box(name, size, location, color, roughness=0.55):
    """Axis-aligned box centred on `location`; size = (x, y, z) in Blender units."""
    x, y, z = (s / 2 for s in size)
    verts = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
             (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.data.materials.append(material(color, roughness))
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ------------------------------------------------------------------- scene
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = FRAMES
    return scene


def setup_world(scene):
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = hex_color("#5BB8FF")  # blue sky
    bg.inputs["Strength"].default_value = 1.2
    scene.world = world

    sun_data = bpy.data.lights.new("Sun", type="SUN")
    sun_data.energy = 4.0
    sun_data.angle = math.radians(5)
    sun = bpy.data.objects.new("Sun", sun_data)
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    scene.collection.objects.link(sun)


def setup_camera(scene):
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 40
    cam_data.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("Camera", cam_data)
    cam.location = (0, -12.5, 3.4)
    scene.collection.objects.link(cam)

    target = bpy.data.objects.new("CamTarget", None)
    target.location = (0, 0, 2.9)
    scene.collection.objects.link(target)
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    scene.camera = cam


def build_park():
    # green baseplate (top surface at z = 0)
    box("Baseplate", (60, 60, 1), (0, 0, -0.5), "#3FA83F", 0.8)
    # stone path
    box("Path", (4, 60, 0.05), (0, 0, 0.025), "#B8B8C0", 0.8)
    # studs on the baseplate (a sparse grid, Roblox-style)
    for ix in range(-8, 9):
        for iy in range(-6, 14):
            x, y = ix * 2.0, iy * 2.0
            if abs(x) < 3.5:
                continue
            box(f"Stud_{ix}_{iy}", (0.8, 0.8, 0.15), (x, y, 0.07), "#47B847", 0.8)

    # blocky trees
    for i, (x, y) in enumerate([(-6, 6), (6.5, 9), (-8, 14), (8, 3), (-5, 18), (5, 20)]):
        h = 3.0 + (i % 3) * 0.6
        box(f"Trunk_{i}", (0.9, 0.9, h), (x, y, h / 2), "#7A4A21")
        box(f"Leaves_{i}_a", (3.2, 3.2, 2.2), (x, y, h + 0.9), "#1F8A3A")
        box(f"Leaves_{i}_b", (2.0, 2.0, 1.4), (x, y, h + 2.4), "#27A844")

    # colourful toy blocks
    colors = ["#FF4D4D", "#FFC93C", "#4D96FF", "#B46BFF", "#FF8A3C"]
    spots = [(-3.2, -2.5), (3.4, -3.0), (-4.6, 2.5), (4.4, 4.5), (-3.0, 8.0)]
    for i, (x, y) in enumerate(spots):
        s = 1.0 + (i % 2) * 0.5
        box(f"Block_{i}", (s, s, s), (x, y, s / 2), colors[i % len(colors)])

    # park bench
    box("Bench_seat", (2.4, 0.8, 0.2), (-5.0, -0.5, 0.8), "#C97B3A")
    box("Bench_back", (2.4, 0.2, 0.8), (-5.0, -0.8, 1.3), "#C97B3A")
    box("Bench_leg_a", (0.2, 0.7, 0.8), (-5.9, -0.5, 0.4), "#555566")
    box("Bench_leg_b", (0.2, 0.7, 0.8), (-4.1, -0.5, 0.4), "#555566")

    # blocky clouds
    for i, (x, y, z) in enumerate([(-6, 18, 11), (5, 24, 13), (0, 30, 9), (-9, 26, 15)]):
        box(f"Cloud_{i}_a", (5, 2.5, 1.2), (x, y, z), "#FFFFFF", 1.0)
        box(f"Cloud_{i}_b", (3, 2.2, 1.2), (x + 1, y, z + 1.0), "#FFFFFF", 1.0)


# --------------------------------------------------------------- character
def build_character(scene):
    # --- armature (all positions in world space, armature at origin)
    rig_data = bpy.data.armatures.new("RigData")
    rig = bpy.data.objects.new("Rig", rig_data)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, head, tail, parent=None):
        b = rig_data.edit_bones.new(name)
        b.head, b.tail = head, tail
        if parent:
            b.parent = rig_data.edit_bones[parent]
        return b

    bone("root", (0, 0, 0), (0, 0, 0.5))
    bone("torso", (0, 0, 2), (0, 0, 4), "root")
    bone("head", (0, 0, 4), (0, 0, 5.2), "torso")
    bone("arm_R", (1.5, 0, 4), (1.5, 0, 2), "torso")   # +X side
    bone("arm_L", (-1.5, 0, 4), (-1.5, 0, 2), "torso")  # -X side
    bone("leg_R", (0.5, 0, 2), (0.5, 0, 0), "root")
    bone("leg_L", (-0.5, 0, 2), (-0.5, 0, 0), "root")
    bpy.ops.object.mode_set(mode="OBJECT")

    def bind(obj, bone_name):
        """Parent obj to a bone, keeping its current world position."""
        b = rig_data.bones[bone_name]
        obj.parent = rig
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        # Bone parenting is relative to the bone TAIL.
        parent_m = rig.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))
        obj.matrix_parent_inverse = parent_m.inverted()

    yellow, shirt, pants = "#FFD02B", "#FF4F6D", "#233047"
    parts = [
        ("Torso", (2, 1, 2), (0, 0, 3), shirt, "torso"),
        ("Head", (1.3, 1.3, 1.2), (0, 0, 4.6), yellow, "head"),
        ("Arm_R", (1, 1, 2), (1.5, 0, 3), yellow, "arm_R"),
        ("Arm_L", (1, 1, 2), (-1.5, 0, 3), yellow, "arm_L"),
        ("Leg_R", (1, 1, 2), (0.5, 0, 1), pants, "leg_R"),
        ("Leg_L", (1, 1, 2), (-0.5, 0, 1), pants, "leg_L"),
        # face (character looks toward -Y, i.e. at the camera)
        ("Eye_R", (0.18, 0.05, 0.28), (0.28, -0.68, 4.7), "#111111", "head"),
        ("Eye_L", (0.18, 0.05, 0.28), (-0.28, -0.68, 4.7), "#111111", "head"),
        ("Mouth", (0.5, 0.05, 0.1), (0, -0.68, 4.35), "#111111", "head"),
    ]
    bpy.context.view_layer.update()
    for name, size, loc, color, bone_name in parts:
        obj = box(name, size, loc, color)
        bind(obj, bone_name)

    # --- keyframe animation (rotation about each bone's local axes)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    pb = rig.pose.bones
    for p in pb:
        p.rotation_mode = "XYZ"

    for f in range(1, FRAMES + 1):
        t = 2 * math.pi * (f - 1) / CYCLE
        # bounce: root bone's local Y axis == world Z
        pb["root"].location = (0, 0.55 * abs(math.sin(t / 2)), 0)
        # slow body sway: rotation about root's local Y (world Z)
        pb["root"].rotation_euler = (0, math.radians(8) * math.sin(t / 3), 0)
        # right arm waves high (local Z == world Y, negative angle lifts +X arm)
        pb["arm_R"].rotation_euler = (0, 0, -math.radians(140 + 28 * math.sin(t)))
        # left arm pumps / flexes in opposite phase
        pb["arm_L"].rotation_euler = (0, 0, math.radians(65 + 30 * math.sin(t + math.pi)))
        # little head nod and leg flex on every bounce
        pb["head"].rotation_euler = (math.radians(6) * math.sin(t), 0, 0)
        pb["leg_R"].rotation_euler = (math.radians(8) * math.sin(t), 0, 0)
        pb["leg_L"].rotation_euler = (-math.radians(8) * math.sin(t), 0, 0)
        for name in ("root", "arm_R", "arm_L", "head", "leg_R", "leg_L"):
            if name == "root":
                pb[name].keyframe_insert("location", frame=f)
            pb[name].keyframe_insert("rotation_euler", frame=f)
    bpy.ops.object.mode_set(mode="OBJECT")

    # linear interpolation so the motion is crisp and loops cleanly
    action = rig.animation_data.action if rig.animation_data else None
    if action:
        try:
            for fc in action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
        except Exception as exc:  # layered actions in newer Blender
            print("Could not set interpolation:", exc)


# ------------------------------------------------------------------ render
def setup_render(scene):
    wanted = os.environ.get("RENDER_ENGINE", "EEVEE").upper()
    if wanted == "WORKBENCH":
        scene.render.engine = "BLENDER_WORKBENCH"
        shading = scene.display.shading
        shading.light = "STUDIO"
        shading.color_type = "MATERIAL"
        shading.show_shadows = True
        scene.display.render_aa = "8"
    else:
        for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scene.render.engine = name
                break
            except TypeError:
                continue
        ee = scene.eevee
        for attr, val in (("taa_render_samples", 16), ("use_raytracing", False),
                          ("use_gtao", False), ("use_bloom", False),
                          ("use_ssr", False), ("use_volumetric_shadows", False)):
            if hasattr(ee, attr):
                setattr(ee, attr, val)

    scene.view_settings.view_transform = "Standard"  # bright, saturated colours
    scene.render.film_transparent = False

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    scene.render.filepath = OUT_PATH
    scene.render.image_settings.file_format = "FFMPEG"
    ff = scene.render.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    ff.constant_rate_factor = "MEDIUM"
    ff.ffmpeg_preset = "GOOD"
    ff.audio_codec = "NONE"


def main():
    scene = reset_scene()
    setup_world(scene)
    setup_camera(scene)
    build_park()
    build_character(scene)
    setup_render(scene)
    print(f"Rendering {FRAMES} frames -> {OUT_PATH} with {scene.render.engine}")
    bpy.ops.render.render(animation=True)
    print("Done:", OUT_PATH)


main()
