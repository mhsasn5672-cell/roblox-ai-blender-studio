#!/usr/bin/env python3
"""
Headless Blender 4.2 R6 Roblox Comedy Short Renderer
Repo: mhsasn5672-cell/roblox-ai-blender-studio
Renders: output/raw_video.mp4 (1080x1920, 24fps, fast EEVEE)
"""

import os
import sys
import math
import glob
import json
import struct
import random
import subprocess

import bpy
import bmesh
from mathutils import Vector, Euler

# ---------------------------------------------------------------------------
# PATHS & CONSTANTS
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")
RIG_DIR = os.path.join(ASSETS_DIR, "Roblox Starter Rigs v1.2")
ALT_FACES_DIR = os.path.join(ASSETS_DIR, "Altiwyres New Faces")
HD_FACES_DIR = os.path.join(ASSETS_DIR, "Roblox HD Faces")
OUTPUT_DIR = os.path.join(REPO_ROOT, "output")
RAW_VIDEO_PATH = os.path.join(OUTPUT_DIR, "raw_video.mp4")
BEATS_META_PATH = os.path.join(OUTPUT_DIR, "beats.json")

FPS = 24
RES_X = 1080
RES_Y = 1920

# Story beat fractions aligned proportionally to the spoken script words
# (172 words across 11 sentences / visual beats)
BEAT_FRACTIONS = {
    "beat1_catch_start": 0.000,       # Caught falling bookshelf + Madison enters screaming
    "beat1_madison_scream": 0.055,    # Snap zoom onto Madison screaming
    "beat2_bob_asleep": 0.117,        # Cut to Bob sleeping under tipping shelf
    "beat3_yank_books": 0.228,        # Madison yanks shelf, books slide 1 inch above nose
    "beat4_narrator_smile": 0.333,    # Narrator smug smile: "every shelf is free"
    "beat5_madison_library": 0.438,   # Madison screams: "Be quiet! This is a library!"
    "beat6_shelfish_pun": 0.525,      # Narrator nods: "You're just shelfish."
    "beat7_red_mine": 0.586,          # Madison turns tomato-red, hugs shelf, yells "Mine!"
    "beat8_librarian": 0.698,         # Librarian slowly lowers glasses: "You owe it 214 books"
    "beat9_pale_chase": 0.821,        # Madison turns pale, bolts out door, librarian chases
    "beat10_bob_wake": 0.920,         # Bob wakes up: "What did I miss?"
    "beat11_shrug_end": 0.952,        # Narrator sets shelf upright & shrugs
}


# ---------------------------------------------------------------------------
# AUDIO DURATION DETECTION
# ---------------------------------------------------------------------------
def find_voiceover_path():
    candidates = [
        os.path.join(REPO_ROOT, "voiceover.mp3"),
        os.path.join(ASSETS_DIR, "voiceover.mp3"),
        os.path.join(REPO_ROOT, "audio", "voiceover.mp3"),
        os.path.join(REPO_ROOT, "input", "voiceover.mp3"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    found = glob.glob(os.path.join(REPO_ROOT, "**", "voiceover.mp3"), recursive=True)
    return found[0] if found else None


def get_mp3_duration_seconds(mp3_path, default=38.0):
    if not mp3_path or not os.path.isfile(mp3_path):
        print(f"[WARN] voiceover.mp3 not found; defaulting duration to {default}s")
        return default

    # 1. Try ffprobe
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                mp3_path,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        val = float(res.stdout.strip())
        if val > 0.5:
            return val
    except Exception:
        pass

    # 2. Try mutagen if installed
    try:
        from mutagen.mp3 import MP3
        audio = MP3(mp3_path)
        if audio.info.length > 0.5:
            return float(audio.info.length)
    except Exception:
        pass

    # 3. Try ffmpeg null decode probe
    try:
        res = subprocess.run(
            ["ffmpeg", "-i", mp3_path, "-f", "null", "-"],
            capture_output=True,
            text=True,
        )
        for line in res.stderr.splitlines():
            if "time=" in line:
                parts = line.split("time=")[-1].split()[0].split(":")
                if len(parts) == 3:
                    return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    except Exception:
        pass

    return default


# ---------------------------------------------------------------------------
# BLENDER SCENE RESET & RENDER SETUP (BLENDER 4.2 READY)
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "NONE"
    return scene


def configure_render(scene, total_frames):
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.fps = FPS
    scene.render.fps_base = 1.0

    # Blender 4.2 uses BLENDER_EEVEE_NEXT; keep safe fallback for older 4.x/3.x
    eevee_items = [
        item.identifier
        for item in scene.render.bl_rna.properties["engine"].enum_items
    ]
    if "BLENDER_EEVEE_NEXT" in eevee_items:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in eevee_items:
        scene.render.engine = "BLENDER_EEVEE"

    eevee = scene.eevee
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = 4
    if hasattr(eevee, "use_taa_reprojection"):
        eevee.use_taa_reprojection = False
    if hasattr(eevee, "use_raytracing"):
        eevee.use_raytracing = False
    if hasattr(eevee, "use_shadows"):
        eevee.use_shadows = False
    if hasattr(eevee, "use_volumetric_shadows"):
        eevee.use_volumetric_shadows = False

    scene.render.resolution_x = RES_X
    scene.render.resolution_y = RES_Y
    scene.render.resolution_percentage = 85
    scene.render.use_persistent_data = True
    

    # Bright vibrant Roblox color management
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.05

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    scene.render.filepath = RAW_VIDEO_PATH
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "REALTIME"
    scene.render.ffmpeg.gopsize = 12
    scene.render.ffmpeg.audio_codec = "NONE"


# ---------------------------------------------------------------------------
# MATERIAL HELPERS (BLENDER 4.2 SAFE)
# ---------------------------------------------------------------------------
def make_material(name, color=(0.8, 0.8, 0.8, 1.0), roughness=0.45, metallic=0.0, emission=None, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 1.0
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"

    return mat


def make_face_material(name, image_path=None, fallback_color=(0.1, 0.1, 0.1, 1.0)):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.35
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.15

    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"

    if image_path and os.path.isfile(image_path):
        try:
            img = bpy.data.images.load(image_path, check_existing=True)
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.extension = "CLIP"
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            return mat
        except Exception as exc:
            print(f"[WARN] Could not load face image {image_path}: {exc}")

    bsdf.inputs["Base Color"].default_value = fallback_color
    return mat


# ---------------------------------------------------------------------------
# FACE TEXTURE DISCOVERY & PROCEDURAL FALLBACK FACES
# ---------------------------------------------------------------------------
def generate_procedural_face_png(filepath, expr):
    """Generates crisp 256x256 RGBA Roblox-style cartoon face PNGs as fallback."""
    import zlib

    w, h = 256, 256
    buf = bytearray(w * h * 4)

    def put_px(x, y, r, g, b, a=255):
        if 0 <= x < w and 0 <= y < h:
            idx = (y * w + x) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = a

    def draw_circle(cx, cy, rad, col):
        r2 = rad * rad
        for py in range(int(cy - rad - 1), int(cy + rad + 2)):
            for px in range(int(cx - rad - 1), int(cx + rad + 2)):
                if (px - cx) ** 2 + (py - cy) ** 2 <= r2:
                    put_px(px, py, *col)

    def draw_ellipse(cx, cy, rx, ry, col):
        for py in range(int(cy - ry - 1), int(cy + ry + 2)):
            for px in range(int(cx - rx - 1), int(cx + rx + 2)):
                if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1.0:
                    put_px(px, py, *col)

    def draw_line(x0, y0, x1, y1, thickness, col):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1) * 2
        for i in range(int(steps) + 1):
            t = i / steps
            draw_circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, thickness, col)

    black = (18, 18, 22, 255)
    white = (250, 250, 255, 255)
    red = (225, 45, 55, 255)
    pink = (245, 115, 135, 255)

    if expr == "sleep":
        # Closed curved sleepy eyes + tiny open snore mouth
        draw_line(58, 104, 102, 112, 6, black)
        draw_line(154, 112, 198, 104, 6, black)
        draw_circle(128, 174, 14, black)
        draw_circle(128, 174, 8, pink)
    elif expr in ("angry", "scream"):
        # Huge wide cartoon eyes or sharp brows + screaming mouth
        draw_line(52, 72, 108, 96, 8, black)
        draw_line(204, 72, 148, 96, 8, black)
        if expr == "scream":
            draw_ellipse(82, 112, 22, 26, white)
            draw_ellipse(174, 112, 22, 26, white)
            draw_circle(82, 114, 9, black)
            draw_circle(174, 114, 9, black)
            draw_ellipse(128, 186, 52, 34, black)
            draw_ellipse(128, 194, 38, 18, red)
            draw_ellipse(128, 162, 42, 9, white)
        else:
            draw_ellipse(82, 114, 16, 20, black)
            draw_ellipse(174, 114, 16, 20, black)
            draw_circle(86, 108, 5, white)
            draw_circle(178, 108, 5, white)
            draw_line(88, 188, 128, 174, 7, black)
            draw_line(128, 174, 168, 188, 7, black)
    elif expr == "shock":
        draw_ellipse(80, 108, 24, 28, white)
        draw_ellipse(176, 108, 24, 28, white)
        draw_circle(80, 108, 8, black)
        draw_circle(176, 108, 8, black)
        draw_ellipse(128, 182, 24, 30, black)
    elif expr == "smile":
        draw_ellipse(82, 105, 14, 20, black)
        draw_ellipse(174, 105, 14, 20, black)
        draw_circle(86, 98, 5, white)
        draw_circle(178, 98, 5, white)
        for a in range(15, 166):
            rad = math.radians(a)
            px = 128 + math.cos(rad) * 44
            py = 148 + math.sin(rad) * 32
            draw_circle(px, py, 6, black)
    else:  # neutral / deadpan
        draw_line(58, 78, 104, 82, 6, black)
        draw_line(152, 82, 198, 78, 6, black)
        draw_ellipse(82, 108, 14, 18, black)
        draw_ellipse(174, 108, 14, 18, black)
        draw_circle(86, 102, 4, white)
        draw_circle(178, 102, 4, white)
        draw_line(96, 176, 160, 176, 6, black)

    # Encode minimal RGBA PNG
    raw_rows = bytearray()
    stride = w * 4
    for y in range(h):
        raw_rows.append(0)
        raw_rows.extend(buf[y * stride : (y + 1) * stride])

    def png_chunk(tag, data):
        chunk = tag + data
        return (
            struct.pack(">I", len(data))
            + chunk
            + struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), 6)
    png_bytes = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", idat) + png_chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "wb") as f:
        f.write(png_bytes)


def discover_face_textures():
    """Scans Altiwyres New Faces & Roblox HD Faces, matching expressions or generating fallbacks."""
    all_imgs = []
    for folder in (ALT_FACES_DIR, HD_FACES_DIR, ASSETS_DIR):
        if os.path.isdir(folder):
            for ext in ("*.png", "*.PNG", "*.jpg", "*.JPG", "*.webp"):
                all_imgs.extend(glob.glob(os.path.join(folder, "**", ext), recursive=True))

    # Deduplicate while preserving order
    seen = set()
    unique_imgs = []
    for p in all_imgs:
        norm = os.path.abspath(p)
        if norm not in seen and "face" in norm.lower():
            seen.add(norm)
            unique_imgs.append(norm)
    if not unique_imgs:
        unique_imgs = list(dict.fromkeys(os.path.abspath(p) for p in all_imgs))

    keywords = {
        "neutral": ["neutral", "default", "stare", "plain", "serious", "bruh", "chill", "smug"],
        "smile": ["smile", "happy", "grin", "smirk", "joy", "laugh", "wink"],
        "angry": ["angry", "mad", "grump", "rage", "annoy", "frown"],
        "scream": ["scream", "yell", "shout", "mouth", "roar", "rage", "shock"],
        "shock": ["shock", "surprised", "scared", "panic", "omg", "wide", "dizzy"],
        "sleep": ["sleep", "tired", "nap", "snore", "zzz", "closed", "blink"],
    }

    fallback_dir = os.path.join(OUTPUT_DIR, "_fallback_faces")
    chosen = {}

    for expr, kws in keywords.items():
        match = None
        for kw in kws:
            for p in unique_imgs:
                base = os.path.basename(p).lower()
                if kw in base:
                    match = p
                    break
            if match:
                break
        if not match:
            # Generate crisp procedural Roblox face if no keyword match exists
            fb_path = os.path.join(fallback_dir, f"face_{expr}.png")
            generate_procedural_face_png(fb_path, expr)
            match = fb_path
        chosen[expr] = match

    print("[INFO] Discovered/prepared face textures:")
    for k, v in chosen.items():
        print(f"  {k}: {v}")
    return chosen


# ---------------------------------------------------------------------------
# GEOMETRY & R6 RIG LOADER (ASSETS + NORMALIZED HIERARCHY)
# ---------------------------------------------------------------------------
def create_box_mesh(name, size_x, size_y, size_z, offset=(0.0, 0.0, 0.0), bevel=0.03):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(size_x, size_y, size_z), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=2,
            affect="EDGES",
        )
    bmesh.ops.translate(bm, vec=offset, verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_roblox_head_mesh(name, radius=0.58, height=1.05):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=24,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    bmesh.ops.bevel(
        bm,
        geom=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 0.01],
        offset=0.14,
        segments=3,
        affect="EDGES",
    )
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height * 0.5), verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_uv_plane_mesh(name, width=0.92, height=0.88):
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, 0.0, -hh))
    v1 = bm.verts.new((hw, 0.0, -hh))
    v2 = bm.verts.new((hw, 0.0, hh))
    v3 = bm.verts.new((-hw, 0.0, hh))
    face = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def find_r6_rig_file():
    if not os.path.isdir(RIG_DIR):
        return None
    candidates = []
    for ext in ("*.blend", "*.fbx", "*.glb", "*.gltf", "*.obj"):
        candidates.extend(glob.glob(os.path.join(RIG_DIR, "**", ext), recursive=True))

    def rank(path):
        name = os.path.basename(path).lower()
        score = 0
        if "r6" in name:
            score += 100
        if "starter" in name or "base" in name or "blocky" in name:
            score += 30
        if "r15" in name:
            score -= 50
        if name.endswith(".blend"):
            score += 20
        elif name.endswith(".fbx"):
            score += 10
        return -score

    candidates.sort(key=rank)
    return candidates[0] if candidates else None


def extract_r6_limb_template_meshes():
    """
    Loads real R6 limb meshes from assets/Roblox Starter Rigs v1.2/,
    normalizes scale to standard 5.0-unit R6 height facing -Y, and returns
    a dict of template mesh data-blocks per limb (with clean fallback).
    """
    rig_file = find_r6_rig_file()
    imported_objs = []

    if rig_file:
        print(f"[INFO] Loading R6 rig asset: {rig_file}")
        before_objs = set(bpy.data.objects)
        try:
            ext = os.path.splitext(rig_file)[1].lower()
            if ext == ".blend":
                with bpy.data.libraries.load(rig_file, link=False) as (data_from, data_to):
                    data_to.objects = list(data_from.objects)
                tmp_col = bpy.data.collections.new("_TempRigImport")
                bpy.context.scene.collection.children.link(tmp_col)
                for obj in data_to.objects:
                    if obj is not None:
                        tmp_col.objects.link(obj)
            elif ext == ".fbx":
                bpy.ops.import_scene.fbx(filepath=rig_file)
            elif ext in (".glb", ".gltf"):
                bpy.ops.import_scene.gltf(filepath=rig_file)
            elif ext == ".obj":
                bpy.ops.wm.obj_import(filepath=rig_file)
            imported_objs = [o for o in bpy.data.objects if o not in before_objs]
        except Exception as exc:
            print(f"[WARN] Failed loading rig asset ({exc}); using procedural R6 fallback.")
            imported_objs = []

    limb_keywords = {
        "head": ["head"],
        "torso": ["torso", "chest", "body"],
        "left_arm": ["left arm", "leftarm", "l_arm", "l arm", "arm_l", "left_arm"],
        "right_arm": ["right arm", "rightarm", "r_arm", "r arm", "arm_r", "right_arm"],
        "left_leg": ["left leg", "leftleg", "l_leg", "l leg", "leg_l", "left_leg"],
        "right_leg": ["right leg", "rightleg", "r_leg", "r leg", "leg_r", "right_leg"],
    }

    matched = {}
    mesh_objs = [o for o in imported_objs if o.type == "MESH" and len(o.data.vertices) >= 8]

    for limb, kws in limb_keywords.items():
        for obj in mesh_objs:
            nm = obj.name.lower().replace(".", " ")
            if any(kw in nm for kw in kws):
                # Avoid tiny accessories or face decals
                dims = obj.dimensions
                if max(dims) > 0.05:
                    matched[limb] = obj
                    break

    templates = {}
    if len(matched) >= 5:
        print(f"[INFO] Extracted real R6 limbs from asset: {list(matched.keys())}")
        # Compute full rig world bounds
        all_pts = []
        for obj in matched.values():
            mw = obj.matrix_world
            all_pts.extend([mw @ Vector(c) for c in obj.bound_box])

        min_z = min(p.z for p in all_pts)
        max_z = max(p.z for p in all_pts)
        height = max(max_z - min_z, 0.001)
        scale_factor = 5.0 / height

        # Determine facing direction using left vs right arm X coordinates
        flip_z = False
        if "left_arm" in matched and "right_arm" in matched:
            la_center = sum((matched["left_arm"].matrix_world @ Vector(c) for c in matched["left_arm"].bound_box), Vector()) / 8.0
            ra_center = sum((matched["right_arm"].matrix_world @ Vector(c) for c in matched["right_arm"].bound_box), Vector()) / 8.0
            if la_center.x < ra_center.x:
                flip_z = True

        # Bake normalized copies centered on anatomical joint pivots
        for limb, obj in matched.items():
            mesh_copy = obj.data.copy()
            mesh_copy.name = f"Template_{limb}"
            mesh_copy.materials.clear()
            mw = obj.matrix_world.copy()

            verts_world = [mw @ v.co for v in mesh_copy.vertices]
            if flip_z:
                verts_world = [Vector((-v.x, -v.y, v.z)) for v in verts_world]

            # Scale and shift bottom to z=0
            center_x = sum(p.x for p in all_pts) / len(all_pts)
            center_y = sum(p.y for p in all_pts) / len(all_pts)
            if flip_z:
                center_x = -center_x
                center_y = -center_y

            scaled = [
                Vector((
                    (v.x - center_x) * scale_factor,
                    (v.y - center_y) * scale_factor,
                    (v.z - min_z) * scale_factor,
                ))
                for v in verts_world
            ]

            xs = [v.x for v in scaled]
            ys = [v.y for v in scaled]
            zs = [v.z for v in scaled]
            cx = (min(xs) + max(xs)) * 0.5
            cy = (min(ys) + max(ys)) * 0.5

            if limb == "head":
                pivot = Vector((cx, cy, min(zs)))
            elif limb == "torso":
                pivot = Vector((cx, cy, (min(zs) + max(zs)) * 0.5))
            elif limb in ("left_arm", "right_arm"):
                pivot = Vector((cx, cy, max(zs) - 0.35))
            else:  # legs
                pivot = Vector((cx, cy, max(zs)))

            for v, sv in zip(mesh_copy.vertices, scaled):
                v.co = sv - pivot
            mesh_copy.update()
            templates[limb] = mesh_copy

    # Clean up temporary imported objects/collections
    for obj in imported_objs:
        if obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        if col.name.startswith("_TempRigImport"):
            bpy.data.collections.remove(col)

    # Fill any missing limbs with exact Roblox R6 proportional meshes
    if "torso" not in templates:
        templates["torso"] = create_box_mesh("Template_torso", 2.0, 1.0, 2.0, (0.0, 0.0, 0.0), bevel=0.04)
    if "head" not in templates:
        templates["head"] = create_roblox_head_mesh("Template_head", radius=0.58, height=1.05)
    if "left_arm" not in templates:
        templates["left_arm"] = create_box_mesh("Template_left_arm", 0.95, 0.95, 2.0, (0.0, 0.0, -0.65), bevel=0.04)
    if "right_arm" not in templates:
        templates["right_arm"] = create_box_mesh("Template_right_arm", 0.95, 0.95, 2.0, (0.0, 0.0, -0.65), bevel=0.04)
    if "left_leg" not in templates:
        templates["left_leg"] = create_box_mesh("Template_left_leg", 0.96, 0.96, 2.0, (0.0, 0.0, -1.0), bevel=0.04)
    if "right_leg" not in templates:
        templates["right_leg"] = create_box_mesh("Template_right_leg", 0.96, 0.96, 2.0, (0.0, 0.0, -1.0), bevel=0.04)

    return templates


# ---------------------------------------------------------------------------
# R6 CHARACTER BUILDER & POSE CONTROLLER
# ---------------------------------------------------------------------------
class R6Character:
    def __init__(
        self,
        name,
        templates,
        face_materials,
        skin_color,
        shirt_color,
        pants_color,
        hair_style="spiky",
        hair_color=(0.06, 0.06, 0.08, 1.0),
        has_glasses=False,
    ):
        self.name = name
        self.col = bpy.data.collections.new(f"Char_{name}")
        bpy.context.scene.collection.children.link(self.col)

        self.skin_mat = make_material(f"{name}_Skin", skin_color, roughness=0.4)
        self.shirt_mat = make_material(f"{name}_Shirt", shirt_color, roughness=0.55)
        self.pants_mat = make_material(f"{name}_Pants", pants_color, roughness=0.6)
        self.hair_mat = make_material(f"{name}_Hair", hair_color, roughness=0.5)

        self.root = self._empty(f"{name}_Root", (0.0, 0.0, 0.0))
        self.pelvis = self._empty(f"{name}_Pelvis", (0.0, 0.0, 2.0), parent=self.root)

        # Legs parented to Pelvis (pivot at hip z=2.0)
        self.left_leg = self._part(f"{name}_LeftLeg", templates["left_leg"], (0.50, 0.0, 0.0), self.pelvis, self.pants_mat)
        self.right_leg = self._part(f"{name}_RightLeg", templates["right_leg"], (-0.50, 0.0, 0.0), self.pelvis, self.pants_mat)

        # Torso parented to Pelvis (center at z=3.0 -> local +1.0)
        self.torso = self._part(f"{name}_Torso", templates["torso"], (0.0, 0.0, 1.0), self.pelvis, self.shirt_mat)

        # Arms & Head parented to Torso
        self.left_arm = self._part(f"{name}_LeftArm", templates["left_arm"], (1.52, 0.0, 0.65), self.torso, self.shirt_mat)
        self.right_arm = self._part(f"{name}_RightArm", templates["right_arm"], (-1.52, 0.0, 0.65), self.torso, self.shirt_mat)
        self.head = self._part(f"{name}_Head", templates["head"], (0.0, 0.0, 1.02), self.torso, self.skin_mat)

        # Compute head front Y for decal placement
        head_min_y = min(v.co.y for v in self.head.data.vertices)
        head_mid_z = (min(v.co.z for v in self.head.data.vertices) + max(v.co.z for v in self.head.data.vertices)) * 0.5
        self.face_y = head_min_y - 0.02

        # Attach switchable face planes
        self.face_planes = {}
        plane_mesh = create_uv_plane_mesh(f"{name}_FacePlaneMesh", width=0.88, height=0.84)
        for expr, fmat in face_materials.items():
            fp = bpy.data.objects.new(f"{name}_Face_{expr}", plane_mesh)
            self.col.objects.link(fp)
            fp.parent = self.head
            fp.location = (0.0, self.face_y, head_mid_z)
            fp.data = plane_mesh.copy()
            fp.data.materials.append(fmat)
            fp.hide_render = expr != "neutral"
            fp.hide_viewport = expr != "neutral"
            self.face_planes[expr] = fp

        # Stylized Roblox Hair
        self._build_hair(hair_style)

        # Optional Librarian Glasses
        self.glasses = None
        if has_glasses:
            self._build_glasses(head_mid_z)

        # Ensure XYZ Euler on all animatable nodes
        for obj in [self.root, self.pelvis, self.torso, self.head, self.left_arm, self.right_arm, self.left_leg, self.right_leg]:
            obj.rotation_mode = "XYZ"

    def _empty(self, name, loc, parent=None):
        obj = bpy.data.objects.new(name, None)
        obj.empty_display_type = "PLAIN_AXES"
        obj.empty_display_size = 0.25
        self.col.objects.link(obj)
        if parent:
            obj.parent = parent
        obj.location = loc
        return obj

    def _part(self, name, template_mesh, loc, parent, mat):
        mesh = template_mesh.copy()
        mesh.name = f"{name}_Mesh"
        mesh.materials.clear()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        self.col.objects.link(obj)
        obj.parent = parent
        obj.location = loc
        return obj

    def _build_hair(self, style):
        if style == "spiky":
            cap = create_box_mesh(f"{self.name}_HairTop", 1.24, 1.24, 0.34, (0.0, 0.05, 1.02), bevel=0.05)
            back = create_box_mesh(f"{self.name}_HairBack", 1.22, 0.30, 0.72, (0.0, 0.50, 0.62), bevel=0.04)
            spike1 = create_box_mesh(f"{self.name}_Spike1", 0.34, 0.42, 0.30, (-0.28, -0.35, 1.15), bevel=0.04)
            spike2 = create_box_mesh(f"{self.name}_Spike2", 0.36, 0.44, 0.34, (0.22, -0.38, 1.18), bevel=0.04)
            for idx, m in enumerate((cap, back, spike1, spike2)):
                self._part(f"{self.name}_Hair_{idx}", m, (0, 0, 0), self.head, self.hair_mat)
        elif style == "long":
            cap = create_box_mesh(f"{self.name}_HairTop", 1.28, 1.28, 0.30, (0.0, 0.06, 1.02), bevel=0.06)
            back = create_box_mesh(f"{self.name}_HairBack", 1.30, 0.32, 1.55, (0.0, 0.52, 0.28), bevel=0.05)
            side_l = create_box_mesh(f"{self.name}_HairSideL", 0.24, 0.52, 1.35, (0.58, 0.12, 0.35), bevel=0.04)
            side_r = create_box_mesh(f"{self.name}_HairSideR", 0.24, 0.52, 1.35, (-0.58, 0.12, 0.35), bevel=0.04)
            for idx, m in enumerate((cap, back, side_l, side_r)):
                self._part(f"{self.name}_Hair_{idx}", m, (0, 0, 0), self.head, self.hair_mat)
        elif style == "bun":
            cap = create_box_mesh(f"{self.name}_HairTop", 1.24, 1.22, 0.28, (0.0, 0.06, 1.02), bevel=0.06)
            bun = create_box_mesh(f"{self.name}_HairBun", 0.62, 0.52, 0.56, (0.0, 0.72, 0.92), bevel=0.12)
            for idx, m in enumerate((cap, bun)):
                self._part(f"{self.name}_Hair_{idx}", m, (0, 0, 0), self.head, self.hair_mat)
        elif style == "cap":
            crown = create_box_mesh(f"{self.name}_CapCrown", 1.24, 1.24, 0.36, (0.0, 0.0, 1.02), bevel=0.08)
            brim = create_box_mesh(f"{self.name}_CapBrim", 1.10, 0.52, 0.10, (0.0, 0.68, 0.88), bevel=0.02)
            cap_mat = make_material(f"{self.name}_CapMat", (0.88, 0.22, 0.20, 1.0), roughness=0.5)
            self._part(f"{self.name}_Cap0", crown, (0, 0, 0), self.head, cap_mat)
            self._part(f"{self.name}_Cap1", brim, (0, 0, 0), self.head, cap_mat)

    def _build_glasses(self, head_mid_z):
        g_root = self._empty(f"{self.name}_Glasses", (0.0, self.face_y - 0.06, head_mid_z + 0.08), parent=self.head)
        g_root.rotation_mode = "XYZ"
        frame_mat = make_material(f"{self.name}_GlassesFrame", (0.06, 0.06, 0.08, 1.0), roughness=0.2, metallic=0.6)
        lens_mat = make_material(f"{self.name}_GlassesLens", (0.75, 0.92, 1.0, 1.0), roughness=0.05, alpha=0.45)

        l_rim = create_box_mesh(f"{self.name}_GL_Rim", 0.38, 0.06, 0.24, (0.24, 0.0, 0.0), bevel=0.02)
        r_rim = create_box_mesh(f"{self.name}_GR_Rim", 0.38, 0.06, 0.24, (-0.24, 0.0, 0.0), bevel=0.02)
        bridge = create_box_mesh(f"{self.name}_G_Bridge", 0.16, 0.05, 0.06, (0.0, 0.0, 0.04), bevel=0.01)
        l_lens = create_box_mesh(f"{self.name}_GL_Lens", 0.30, 0.03, 0.18, (0.24, 0.01, 0.0), bevel=0.0)
        r_lens = create_box_mesh(f"{self.name}_GR_Lens", 0.30, 0.03, 0.18, (-0.24, 0.01, 0.0), bevel=0.0)

        for idx, m in enumerate((l_rim, r_rim, bridge)):
            self._part(f"{self.name}_GFrame_{idx}", m, (0, 0, 0), g_root, frame_mat)
        for idx, m in enumerate((l_lens, r_lens)):
            self._part(f"{self.name}_GLens_{idx}", m, (0, 0, 0), g_root, lens_mat)

        self.glasses = g_root
        self.glasses_base_z = head_mid_z + 0.08

    def set_expression(self, frame, expr):
        if expr not in self.face_planes:
            expr = "neutral"
        for k, fp in self.face_planes.items():
            hidden = k != expr
            fp.hide_render = hidden
            fp.hide_viewport = hidden
            fp.keyframe_insert(data_path="hide_render", frame=frame)
            fp.keyframe_insert(data_path="hide_viewport", frame=frame)

    def key_pose(
        self,
        frame,
        loc=None,
        yaw_deg=None,
        pelvis_loc=None,
        pelvis_rot=(0, 0, 0),
        torso_rot=(0, 0, 0),
        head_rot=(0, 0, 0),
        l_arm_rot=(0, 0, 0),
        r_arm_rot=(0, 0, 0),
        l_leg_rot=(0, 0, 0),
        r_leg_rot=(0, 0, 0),
    ):
        if loc is not None:
            self.root.location = loc
            self.root.keyframe_insert(data_path="location", frame=frame)
        if yaw_deg is not None:
            self.root.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
            self.root.keyframe_insert(data_path="rotation_euler", frame=frame)
        if pelvis_loc is not None:
            self.pelvis.location = pelvis_loc
            self.pelvis.keyframe_insert(data_path="location", frame=frame)

        mapping = [
            (self.pelvis, pelvis_rot),
            (self.torso, torso_rot),
            (self.head, head_rot),
            (self.left_arm, l_arm_rot),
            (self.right_arm, r_arm_rot),
            (self.left_leg, l_leg_rot),
            (self.right_leg, r_leg_rot),
        ]
        for obj, degs in mapping:
            obj.rotation_euler = tuple(math.radians(a) for a in degs)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)


# ---------------------------------------------------------------------------
# VIBRANT LIBRARY + OUTDOOR ROBLOX NEIGHBORHOOD / PARK WORLD
# ---------------------------------------------------------------------------
def build_world_and_props():
    scene = bpy.context.scene
    env_col = bpy.data.collections.new("Environment")
    scene.collection.children.link(env_col)

    def add_box(name, size, loc, mat, rot_deg=(0, 0, 0), parent=None, bevel=0.02):
        mesh = create_box_mesh(f"{name}_Mesh", size[0], size[1], size[2], (0, 0, 0), bevel=bevel)
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        env_col.objects.link(obj)
        if parent:
            obj.parent = parent
        obj.location = loc
        obj.rotation_mode = "XYZ"
        obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return obj

    # Bright Roblox Sky
    world = bpy.data.worlds.new("RobloxSky")
    scene.world = world
    world.use_nodes = True
    w_nt = world.node_tree
    bg = w_nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.36, 0.74, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 1.05

    # Lighting: Crisp Sun + Bright Interior Fill
    sun_data = bpy.data.lights.new("SunLight", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.97, 0.90)
    sun_obj = bpy.data.objects.new("SunLight", sun_data)
    env_col.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))

    area_data = bpy.data.lights.new("LibraryFill", type="AREA")
    area_data.energy = 1400.0
    area_data.size = 18.0
    area_data.color = (1.0, 0.98, 0.94)
    area_obj = bpy.data.objects.new("LibraryFill", area_data)
    env_col.objects.link(area_obj)
    area_obj.location = (0.0, 0.0, 11.0)

    # Materials
    m_wood_floor = make_material("WoodFloor", (0.68, 0.44, 0.24, 1.0), roughness=0.35)
    m_wood_dark = make_material("WoodDark", (0.42, 0.24, 0.12, 1.0), roughness=0.45)
    m_wall_cream = make_material("WallCream", (0.95, 0.92, 0.82, 1.0), roughness=0.7)
    m_wall_mint = make_material("WallMint", (0.58, 0.84, 0.74, 1.0), roughness=0.65)
    m_grass = make_material("Grass", (0.24, 0.74, 0.28, 1.0), roughness=0.8)
    m_road = make_material("Road", (0.22, 0.24, 0.28, 1.0), roughness=0.75)
    m_sidewalk = make_material("Sidewalk", (0.76, 0.76, 0.78, 1.0), roughness=0.7)
    m_stripe = make_material("Stripe", (0.98, 0.86, 0.20, 1.0), roughness=0.5)
    m_glass = make_material("Glass", (0.72, 0.92, 1.0, 1.0), roughness=0.05, alpha=0.25)
    m_red = make_material("RedProp", (0.90, 0.18, 0.18, 1.0), roughness=0.4)
    m_blue = make_material("BlueProp", (0.18, 0.48, 0.92, 1.0), roughness=0.4)
    m_yellow = make_material("YellowProp", (0.96, 0.78, 0.16, 1.0), roughness=0.4)
    m_green = make_material("GreenProp", (0.22, 0.75, 0.36, 1.0), roughness=0.4)
    m_orange = make_material("OrangeProp", (0.96, 0.48, 0.14, 1.0), roughness=0.4)
    m_white = make_material("WhiteProp", (0.96, 0.96, 0.98, 1.0), roughness=0.4)
    m_trunk = make_material("TreeTrunk", (0.45, 0.28, 0.14, 1.0), roughness=0.8)
    m_leaves = make_material("TreeLeaves", (0.18, 0.66, 0.24, 1.0), roughness=0.7)
    m_house1 = make_material("HouseBlue", (0.34, 0.64, 0.96, 1.0), roughness=0.5)
    m_house2 = make_material("HouseCoral", (0.96, 0.44, 0.42, 1.0), roughness=0.5)
    m_roof = make_material("Roof", (0.72, 0.22, 0.20, 1.0), roughness=0.55)
    m_rug = make_material("Rug", (0.24, 0.56, 0.76, 1.0), roughness=0.85)

    # 1. Library Floor & Interior Walls
    add_box("LibFloor", (24.0, 22.0, 0.4), (0.0, 0.0, -0.2), m_wood_floor, bevel=0.0)
    add_box("BobRug", (5.5, 4.5, 0.06), (0.5, 0.5, 0.03), m_rug, bevel=0.02)

    # Back wall (y = +10.5) with wide window & open front door to the park/neighborhood
    add_box("BackWall_L", (7.5, 0.6, 10.0), (-8.25, 10.5, 5.0), m_wall_cream)
    add_box("BackWall_R", (7.5, 0.6, 10.0), (8.25, 10.5, 5.0), m_wall_cream)
    add_box("BackWall_Top", (9.0, 0.6, 3.2), (0.0, 10.5, 8.4), m_wall_cream)
    add_box("DoorFrame_L", (0.35, 0.75, 6.8), (-4.4, 10.5, 3.4), m_wood_dark)
    add_box("DoorFrame_R", (0.35, 0.75, 6.8), (4.4, 10.5, 3.4), m_wood_dark)
    # Left & Right Library Walls with bright windows
    add_box("LeftWall", (0.6, 22.0, 10.0), (-12.0, 0.0, 5.0), m_wall_mint)
    add_box("RightWall_Low", (0.6, 22.0, 3.0), (12.0, 0.0, 1.5), m_wall_mint)
    add_box("RightWall_Top", (0.6, 22.0, 2.2), (12.0, 0.0, 8.9), m_wall_mint)
    add_box("RightWall_Glass", (0.12, 20.0, 4.8), (12.0, 0.0, 5.4), m_glass, bevel=0.0)
    # Front wall behind camera (for reverse shots!)
    add_box("FrontWall", (24.0, 0.6, 10.0), (0.0, -11.0, 5.0), m_wall_cream)

    # Library Wall Sign ("LIBRARY" vibe blocks)
    add_box("LibSignFrame", (6.0, 0.25, 1.6), (-7.8, 10.0, 7.2), m_wood_dark)
    add_box("LibSignBoard", (5.4, 0.30, 1.15), (-7.8, 9.95, 7.2), m_white)
    add_box("LibSignRedBar", (4.6, 0.34, 0.25), (-7.8, 9.92, 7.45), m_red)

    # Background Static Bookshelves
    bg_shelf_locs = [(-9.5, 7.5, 0.0, 0), (-9.5, -5.5, 0.0, 0), (9.5, -6.0, 0.0, 180)]
    book_mats = [m_red, m_blue, m_yellow, m_green, m_orange]
    for s_idx, (sx, sy, sz, syaw) in enumerate(bg_shelf_locs):
        s_root = add_box(f"BgShelf_{s_idx}", (3.4, 1.1, 5.2), (sx, sy, 2.6), m_wood_dark, (0, 0, syaw))
        for row_z in (-1.4, 0.0, 1.4):
            for b in range(5):
                bx = -1.2 + b * 0.58
                add_box(f"BgBook_{s_idx}_{row_z}_{b}", (0.36, 0.72, 0.95), (bx, -0.1, row_z), book_mats[(b + s_idx) % 5], parent=s_root, bevel=0.01)

    # Librarian's Desk & Overdue Stamp
    add_box("LibDesk", (4.6, 2.0, 2.4), (-6.8, 3.2, 1.2), m_wood_dark)
    add_box("LibDeskTop", (4.9, 2.3, 0.22), (-6.8, 3.2, 2.45), m_wood_floor)
    add_box("OverdueStampBase", (0.65, 0.45, 0.22), (-5.8, 2.6, 2.68), m_red)
    add_box("OverdueStampHandle", (0.28, 0.28, 0.45), (-5.8, 2.6, 2.96), m_wood_dark)
    add_box("DeskBookStack1", (0.95, 0.72, 0.28), (-7.6, 2.7, 2.70), m_blue)
    add_box("DeskBookStack2", (0.88, 0.68, 0.26), (-7.55, 2.72, 2.97), m_yellow)

    # 2. Bright Vibrant Roblox Neighborhood / Park World Outside Door & Windows
    add_box("ParkGrass", (140.0, 140.0, 0.4), (0.0, 40.0, -0.35), m_grass, bevel=0.0)
    add_box("ParkSidewalk", (36.0, 5.0, 0.14), (0.0, 14.0, -0.05), m_sidewalk, bevel=0.0)
    add_box("ParkRoad", (120.0, 10.0, 0.12), (0.0, 22.0, -0.08), m_road, bevel=0.0)
    for sx in range(-45, 50, 10):
        add_box(f"RoadStripe_{sx}", (4.5, 0.45, 0.14), (sx, 22.0, -0.06), m_stripe, bevel=0.0)

    # Stylized Roblox Trees & Neighborhood Houses visible outside
    tree_spots = [(-10.0, 32.0), (9.5, 31.0), (19.0, 16.0), (22.0, 2.0), (-19.0, 34.0), (26.0, 32.0)]
    for idx, (tx, ty) in enumerate(tree_spots):
        add_box(f"TreeTrunk_{idx}", (1.3, 1.3, 4.5), (tx, ty, 2.25), m_trunk)
        add_box(f"TreeCanopyA_{idx}", (4.6, 4.6, 3.4), (tx, ty, 5.6), m_leaves, bevel=0.12)
        add_box(f"TreeCanopyB_{idx}", (3.2, 3.2, 2.2), (tx, ty, 7.6), m_leaves, bevel=0.10)

    house_spots = [(-18.0, 42.0, m_house1), (0.0, 44.0, m_house2), (18.0, 42.0, m_house1), (26.0, -6.0, m_house2)]
    for idx, (hx, hy, hmat) in enumerate(house_spots):
        add_box(f"HouseBody_{idx}", (10.0, 8.0, 7.0), (hx, hy, 3.5), hmat)
        add_box(f"HouseRoof_{idx}", (11.2, 9.2, 2.4), (hx, hy, 8.2), m_roof, bevel=0.08)
        add_box(f"HouseDoor_{idx}", (2.0, 0.4, 3.6), (hx, hy - 4.0, 1.8), m_wood_dark)
        add_box(f"HouseWin_{idx}", (2.4, 0.4, 2.0), (hx + 2.8, hy - 4.0, 4.2), m_glass)

    # 3. HERO ANIMATED BOOKSHELF (Pivot at bottom edge x=0.45, y=0.55 near Bob)
    shelf_pivot = bpy.data.objects.new("HeroShelfPivot", None)
    shelf_pivot.empty_display_type = "PLAIN_AXES"
    env_col.objects.link(shelf_pivot)
    shelf_pivot.location = (0.0, 0.5, 0.0)
    shelf_pivot.rotation_mode = "XYZ"

    # Tall chunky bookshelf centered above pivot
    add_box("HeroShelf_Back", (3.8, 0.25, 5.4), (0.0, -0.55, 2.7), m_wood_dark, parent=shelf_pivot)
    add_box("HeroShelf_Left", (0.28, 1.25, 5.4), (-1.85, 0.0, 2.7), m_wood_dark, parent=shelf_pivot)
    add_box("HeroShelf_Right", (0.28, 1.25, 5.4), (1.85, 0.0, 2.7), m_wood_dark, parent=shelf_pivot)
    for i, sz in enumerate((0.2, 1.55, 2.9, 4.2, 5.3)):
        add_box(f"HeroShelf_Plank_{i}", (3.8, 1.25, 0.22), (0.0, 0.0, sz), m_wood_floor, parent=shelf_pivot)

    # Static books on bottom shelves + Hero Animated Sliding Books on top shelves
    for row_z in (0.75, 2.1):
        for b in range(6):
            add_box(
                f"HeroStaticBook_{row_z}_{b}",
                (0.40, 0.85, 0.96),
                (-1.35 + b * 0.54, 0.05, row_z),
                book_mats[(b + int(row_z)) % 5],
                parent=shelf_pivot,
                bevel=0.01,
            )

    flying_books = []
    for b in range(8):
        row_z = 3.45 if b < 4 else 4.75
        bx = -1.2 + (b % 4) * 0.78
        bk = add_box(
            f"FlyingBook_{b}",
            (0.44, 0.88, 0.96),
            (bx, 0.25, row_z),
            book_mats[b % 5],
            bevel=0.02,
        )
        flying_books.append((bk, bx, row_z))

    # 4. RECEIPT PROP FOR LIBRARIAN CHASE
    receipt = add_box("ReceiptProp", (0.55, 0.05, 1.35), (-6.0, 3.0, -5.0), m_white, bevel=0.0)
    add_box("ReceiptLine1", (0.38, 0.07, 0.10), (0.0, 0.0, 0.35), m_red, parent=receipt, bevel=0.0)
    add_box("ReceiptLine2", (0.38, 0.07, 0.08), (0.0, 0.0, 0.05), m_road, parent=receipt, bevel=0.0)
    add_box("ReceiptLine3", (0.38, 0.07, 0.08), (0.0, 0.0, -0.25), m_road, parent=receipt, bevel=0.0)

    return shelf_pivot, flying_books, receipt


# ---------------------------------------------------------------------------
# CAMERA RIG & HARD-CUT / SHAKE / ZOOM HELPERS
# ---------------------------------------------------------------------------
def build_camera_rig():
    scene = bpy.context.scene
    cam_holder = bpy.data.objects.new("CamHolder", None)
    cam_target = bpy.data.objects.new("CamTarget", None)
    cam_data = bpy.data.cameras.new("MainCamera")
    cam_data.lens = 34.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 250.0
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)

    for o in (cam_holder, cam_target, cam_obj):
        scene.collection.collection_children if False else None
        scene.collection.objects.link(o)

    cam_obj.parent = cam_holder
    cam_holder.location = (0.0, -9.0, 3.5)
    cam_target.location = (0.0, 0.0, 3.0)
    cam_obj.rotation_mode = "XYZ"

    track = cam_holder.constraints.new(type="TRACK_TO")
    track.target = cam_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    scene.camera = cam_obj
    return cam_holder, cam_target, cam_obj, cam_data


def key_camera_shot(
    cam_holder,
    cam_target,
    cam_obj,
    cam_data,
    start_f,
    end_f,
    pos_start,
    pos_end,
    tgt_start,
    tgt_end,
    lens_start=34.0,
    lens_end=34.0,
    dutch_deg=0.0,
    shake_amp=0.0,
    shake_frames=0,
):
    end_f = max(end_f, start_f + 1)

    # Start frame
    cam_holder.location = pos_start
    cam_holder.keyframe_insert(data_path="location", frame=start_f)
    cam_target.location = tgt_start
    cam_target.keyframe_insert(data_path="location", frame=start_f)
    cam_data.lens = lens_start
    cam_data.keyframe_insert(data_path="lens", frame=start_f)
    cam_obj.rotation_euler = (0.0, 0.0, math.radians(dutch_deg))
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=start_f)
    cam_obj.location = (0.0, 0.0, 0.0)
    cam_obj.keyframe_insert(data_path="location", frame=start_f)

    # Impact micro-shake inside shot
    if shake_amp > 0.0 and shake_frames > 1:
        rng = random.Random(start_f * 31)
        for sf in range(start_f + 1, min(end_f, start_f + shake_frames)):
            decay = 1.0 - (sf - start_f) / shake_frames
            dx = rng.uniform(-shake_amp, shake_amp) * decay
            dz = rng.uniform(-shake_amp, shake_amp) * decay
            roll = rng.uniform(-3.5, 3.5) * decay
            cam_obj.location = (dx, 0.0, dz)
            cam_obj.keyframe_insert(data_path="location", frame=sf)
            cam_obj.rotation_euler = (0.0, 0.0, math.radians(dutch_deg + roll))
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=sf)
        cam_obj.location = (0.0, 0.0, 0.0)
        cam_obj.keyframe_insert(data_path="location", frame=min(end_f, start_f + shake_frames))

    # End frame (1 frame before next cut so interpolation can be CONSTANT across cuts)
    cam_holder.location = pos_end
    cam_holder.keyframe_insert(data_path="location", frame=end_f)
    cam_target.location = tgt_end
    cam_target.keyframe_insert(data_path="location", frame=end_f)
    cam_data.lens = lens_end
    cam_data.keyframe_insert(data_path="lens", frame=end_f)
    cam_obj.rotation_euler = (0.0, 0.0, math.radians(dutch_deg))
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=end_f)
    cam_obj.location = (0.0, 0.0, 0.0)
    cam_obj.keyframe_insert(data_path="location", frame=end_f)


def enforce_constant_cut_keyframes(cut_end_frames, objects):
    """Sets interpolation to CONSTANT on the final frame of each shot so cuts snap instantaneously."""
    cut_set = set(cut_end_frames)
    for obj in objects:
        anim = getattr(obj, "animation_data", None)
        if not anim or not anim.action:
            continue
        for fcurve in anim.action.fcurves:
            for kp in fcurve.keyframe_points:
                if int(round(kp.co.x)) in cut_set:
                    kp.interpolation = "CONSTANT"


# ---------------------------------------------------------------------------
# MAIN STORY CHOREOGRAPHY & ANIMATION
# ---------------------------------------------------------------------------
def animate_story(total_frames, characters, shelf_pivot, flying_books, receipt, cam_rig):
    narrator, madison, bob, librarian = characters
    cam_holder, cam_target, cam_obj, cam_data = cam_rig

    def f_at(frac):
        return max(1, min(total_frames, int(round(frac * total_frames)) + 1))

    f1 = f_at(BEAT_FRACTIONS["beat1_catch_start"])
    f1b = f_at(BEAT_FRACTIONS["beat1_madison_scream"])
    f2 = f_at(BEAT_FRACTIONS["beat2_bob_asleep"])
    f3 = f_at(BEAT_FRACTIONS["beat3_yank_books"])
    f4 = f_at(BEAT_FRACTIONS["beat4_narrator_smile"])
    f5 = f_at(BEAT_FRACTIONS["beat5_madison_library"])
    f6 = f_at(BEAT_FRACTIONS["beat6_shelfish_pun"])
    f7 = f_at(BEAT_FRACTIONS["beat7_red_mine"])
    f8 = f_at(BEAT_FRACTIONS["beat8_librarian"])
    f9 = f_at(BEAT_FRACTIONS["beat9_pale_chase"])
    f10 = f_at(BEAT_FRACTIONS["beat10_bob_wake"])
    f11 = f_at(BEAT_FRACTIONS["beat11_shrug_end"])

    # Export exact beat frame & timestamp table for post_process.py synchronization
    beats_meta = {
        "fps": FPS,
        "total_frames": total_frames,
        "duration": total_frames / FPS,
        "beats": {k: (f_at(v) - 1) / FPS for k, v in BEAT_FRACTIONS.items()},
    }
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(BEATS_META_PATH, "w", encoding="utf-8") as fp:
        json.dump(beats_meta, fp, indent=2)

    # Helper to insert Madison's skin color keyframes
    madison_bsdf = madison.skin_mat.node_tree.nodes["Principled BSDF"]
    skin_normal = (0.98, 0.82, 0.70, 1.0)
    skin_tomato = (1.00, 0.10, 0.08, 1.0)
    skin_pale = (0.94, 0.96, 1.00, 1.0)

    def key_madison_skin(frame, rgba):
        madison_bsdf.inputs["Base Color"].default_value = rgba
        madison_bsdf.inputs["Base Color"].keyframe_insert(data_path="default_value", frame=frame)

    def key_shelf(frame, loc=(0.0, 0.5, 0.0), rot_deg=(0.0, 0.0, 0.0)):
        shelf_pivot.location = loc
        shelf_pivot.keyframe_insert(data_path="location", frame=frame)
        shelf_pivot.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        shelf_pivot.keyframe_insert(data_path="rotation_euler", frame=frame)

    # Park flying books on shelf initially, then shoot them over Bob at Beat 3
    for bk, bx, row_z in flying_books:
        bk.location = (bx, 0.75, row_z)
        bk.rotation_euler = (math.radians(-18), 0.0, 0.0)
        bk.keyframe_insert(data_path="location", frame=f1)
        bk.keyframe_insert(data_path="rotation_euler", frame=f1)
        bk.keyframe_insert(data_path="location", frame=f3 - 1)
        bk.keyframe_insert(data_path="rotation_euler", frame=f3 - 1)

    # Hide receipt underground until librarian chase
    receipt.location = (-5.8, 3.2, -5.0)
    receipt.keyframe_insert(data_path="location", frame=f1)
    receipt.keyframe_insert(data_path="location", frame=f9 - 1)

    # -----------------------------------------------------------------------
    # BEAT 1 (f1 -> f2): Narrator catches falling shelf + Madison storms in screaming
    # -----------------------------------------------------------------------
    key_madison_skin(f1, skin_normal)
    key_shelf(f1, (0.0, 0.5, 0.0), (-34.0, 0.0, 0.0))
    key_shelf(f1b, (0.0, 0.5, 0.0), (-36.0, 0.0, 0.0))

    # Narrator bracing heroically under the tilted shelf
    narrator.set_expression(f1, "shock")
    narrator.key_pose(
        f1, loc=(-0.9, -2.5, 0.0), yaw_deg=165,
        pelvis_loc=(0, 0, 1.8), pelvis_rot=(10, 0, 0),
        torso_rot=(22, 0, 0), head_rot=(-18, 0, 0),
        l_arm_rot=(132, 0, -10), r_arm_rot=(132, 0, 10),
        l_leg_rot=(-18, 0, 0), r_leg_rot=(22, 0, 0),
    )

    # Bob flat asleep under the tipping shelf
    bob.set_expression(f1, "sleep")
    bob.key_pose(
        f1, loc=(0.2, -0.8, 0.55), yaw_deg=0,
        pelvis_loc=(0, 0, 0.0), pelvis_rot=(90, 0, 0),
        torso_rot=(0, 0, 0), head_rot=(-6, 10, 0),
        l_arm_rot=(10, -25, 0), r_arm_rot=(10, 25, 0),
    )

    # Madison rushes in from right side & screams at f1b
    madison.set_expression(f1, "angry")
    madison.key_pose(
        f1, loc=(4.8, -1.6, 0.0), yaw_deg=-75,
        torso_rot=(12, 0, 0), l_arm_rot=(70, -15, 0), r_arm_rot=(45, 15, 0),
        l_leg_rot=(25, 0, 0), r_leg_rot=(-25, 0, 0),
    )
    madison.set_expression(f1b, "scream")
    madison.key_pose(
        f1b, loc=(2.4, -1.4, 0.0), yaw_deg=-85,
        torso_rot=(14, 0, 0), head_rot=(-10, 0, 0),
        l_arm_rot=(128, -28, 0), r_arm_rot=(120, 28, 0),
        l_leg_rot=(0, 0, 0), r_leg_rot=(0, 0, 0),
    )

    # Librarian calmly at desk in background
    librarian.set_expression(f1, "neutral")
    librarian.key_pose(f1, loc=(-6.8, 4.6, 0.0), yaw_deg=25)

    # Shots 1A & 1B
    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f1, f1b - 1,
        pos_start=(-4.8, -7.2, 3.6), pos_end=(-3.8, -6.2, 3.3),
        tgt_start=(0.2, -0.8, 2.8), tgt_end=(0.4, -1.0, 3.0),
        lens_start=30, lens_end=34, dutch_deg=-3.0, shake_amp=0.14, shake_frames=8,
    )
    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f1b, f2 - 1,
        pos_start=(-0.6, -4.6, 3.8), pos_end=(0.2, -3.5, 4.1),
        tgt_start=(2.2, -1.4, 4.1), tgt_end=(2.3, -1.4, 4.2),
        lens_start=38, lens_end=48, dutch_deg=4.0, shake_amp=0.16, shake_frames=10,
    )

    # -----------------------------------------------------------------------
    # BEAT 2 (f2 -> f3): Low-angle reveal of Bob fast asleep right under tipping shelf
    # -----------------------------------------------------------------------
    bob.set_expression(f2, "sleep")
    bob.key_pose(
        f2, loc=(0.2, -0.8, 0.55), yaw_deg=0,
        pelvis_loc=(0, 0, 0.0), pelvis_rot=(90, 0, 0),
        head_rot=(-8, -12, 0), l_arm_rot=(15, -20, 0), r_arm_rot=(15, 20, 0),
    )
    # Subtle snoring head bob halfway
    f2_mid = (f2 + f3) // 2
    bob.key_pose(
        f2_mid, loc=(0.2, -0.8, 0.55), yaw_deg=0,
        pelvis_loc=(0, 0, 0.0), pelvis_rot=(90, 0, 0),
        head_rot=(2, -12, 0), l_arm_rot=(15, -20, 0), r_arm_rot=(15, 20, 0),
    )
    narrator.set_expression(f2, "neutral")
    key_shelf(f2, (0.0, 0.5, 0.0), (-42.0, 0.0, 0.0))

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f2, f3 - 1,
        pos_start=(2.6, -4.4, 1.3), pos_end=(1.7, -3.5, 1.1),
        tgt_start=(0.2, -1.6, 1.3), tgt_end=(0.2, -1.7, 1.2),
        lens_start=34, lens_end=42, dutch_deg=-6.0,
    )

    # -----------------------------------------------------------------------
    # BEAT 3 (f3 -> f4): Madison grabs other side & yanks; books fly 1 inch over Bob's nose
    # -----------------------------------------------------------------------
    madison.set_expression(f3, "angry")
    madison.key_pose(
        f3, loc=(1.8, -0.3, 0.0), yaw_deg=-90,
        torso_rot=(-12, 0, 0), l_arm_rot=(95, 0, 0), r_arm_rot=(95, 0, 0),
        l_leg_rot=(-15, 0, 0), r_leg_rot=(18, 0, 0),
    )
    f3_yank = f3 + max(4, (f4 - f3) // 3)
    madison.key_pose(
        f3_yank, loc=(2.6, -0.3, 0.0), yaw_deg=-90,
        torso_rot=(-26, 0, 0), l_arm_rot=(105, -10, 0), r_arm_rot=(105, 10, 0),
        l_leg_rot=(-25, 0, 0), r_leg_rot=(26, 0, 0),
    )
    key_shelf(f3, (0.0, 0.5, 0.0), (-40.0, 0.0, 0.0))
    key_shelf(f3_yank, (0.0, 0.5, 0.0), (-18.0, 0.0, 0.0))

    # Animate flying books skimming 1 inch above Bob's sleeping face and landing on floor
    rng = random.Random(77)
    for idx, (bk, bx, row_z) in enumerate(flying_books):
        mid_f = f3 + 5 + (idx % 3)
        land_f = min(f4 - 2, mid_f + 9)
        bk.location = (bx + rng.uniform(-0.3, 0.3), -1.7, 1.55 + (idx % 2) * 0.25)
        bk.rotation_euler = (math.radians(rng.uniform(-90, 90)), math.radians(rng.uniform(-60, 60)), math.radians(rng.uniform(-45, 45)))
        bk.keyframe_insert(data_path="location", frame=mid_f)
        bk.keyframe_insert(data_path="rotation_euler", frame=mid_f)

        bk.location = (bx * 1.3 + rng.uniform(-0.8, 0.8), -3.2 - (idx % 3) * 0.55, 0.22)
        bk.rotation_euler = (math.radians(90), math.radians(rng.uniform(-25, 25)), math.radians(rng.uniform(-140, 140)))
        bk.keyframe_insert(data_path="location", frame=land_f)
        bk.keyframe_insert(data_path="rotation_euler", frame=land_f)

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f3, f4 - 1,
        pos_start=(-4.4, -5.2, 2.2), pos_end=(-3.2, -4.6, 2.0),
        tgt_start=(0.3, -1.2, 1.9), tgt_end=(0.2, -1.8, 1.6),
        lens_start=32, lens_end=36, dutch_deg=3.0, shake_amp=0.18, shake_frames=12,
    )

    # -----------------------------------------------------------------------
    # BEAT 4 (f4 -> f5): Narrator smugly smiles ("You reserved a shelf where every shelf is free")
    # -----------------------------------------------------------------------
    narrator.set_expression(f4, "smile")
    narrator.key_pose(
        f4, loc=(-1.3, -2.6, 0.0), yaw_deg=-105,
        pelvis_loc=(0, 0, 2.0), pelvis_rot=(0, 0, 0),
        torso_rot=(0, 4, 0), head_rot=(-4, 8, -12),
        l_arm_rot=(28, -18, 0), r_arm_rot=(58, 22, 0),
        l_leg_rot=(0, 0, 0), r_leg_rot=(0, 0, 0),
    )
    key_shelf(f4, (0.0, 0.5, 0.0), (-8.0, 0.0, 0.0))

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f4, f5 - 1,
        pos_start=(1.6, -4.8, 4.1), pos_end=(1.0, -4.0, 4.2),
        tgt_start=(-1.3, -2.6, 4.2), tgt_end=(-1.3, -2.6, 4.3),
        lens_start=38, lens_end=48, dutch_deg=-2.0,
    )

    # -----------------------------------------------------------------------
    # BEAT 5 (f5 -> f6): Madison screams "BE QUIET! THIS IS A LIBRARY!"
    # -----------------------------------------------------------------------
    madison.set_expression(f5, "scream")
    madison.key_pose(
        f5, loc=(2.1, -1.4, 0.0), yaw_deg=-65,
        torso_rot=(18, 0, 0), head_rot=(-14, 0, 0),
        l_arm_rot=(155, -35, 0), r_arm_rot=(155, 35, 0),
        l_leg_rot=(0, 0, 0), r_leg_rot=(0, 0, 0),
    )

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f5, f6 - 1,
        pos_start=(-0.8, -3.9, 3.8), pos_end=(0.0, -3.1, 4.2),
        tgt_start=(2.1, -1.4, 4.2), tgt_end=(2.1, -1.4, 4.3),
        lens_start=42, lens_end=54, dutch_deg=6.0, shake_amp=0.22, shake_frames=14,
    )

    # -----------------------------------------------------------------------
    # BEAT 6 (f6 -> f7): Narrator nods deadpan ("You're just shelfish.")
    # -----------------------------------------------------------------------
    narrator.set_expression(f6, "neutral")
    narrator.key_pose(
        f6, loc=(-1.3, -2.6, 0.0), yaw_deg=-105,
        pelvis_loc=(0, 0, 2.0), torso_rot=(0, 0, 0),
        head_rot=(14, 0, -10), l_arm_rot=(12, -8, 0), r_arm_rot=(12, 8, 0),
    )
    narrator.key_pose(
        f6 + max(3, (f7 - f6) // 2), loc=(-1.3, -2.6, 0.0), yaw_deg=-105,
        pelvis_loc=(0, 0, 2.0), torso_rot=(0, 0, 0),
        head_rot=(-4, 0, -10), l_arm_rot=(12, -8, 0), r_arm_rot=(12, 8, 0),
    )

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f6, f7 - 1,
        pos_start=(1.2, -4.4, 4.1), pos_end=(0.7, -3.7, 4.2),
        tgt_start=(-1.3, -2.6, 4.3), tgt_end=(-1.3, -2.6, 4.35),
        lens_start=40, lens_end=50, dutch_deg=0.0,
    )

    # -----------------------------------------------------------------------
    # BEAT 7 (f7 -> f8): Madison's face turns bright tomato-red; hugs shelf & yells "MINE!"
    # -----------------------------------------------------------------------
    key_madison_skin(f7 - 1, skin_normal)
    key_madison_skin(f7 + 4, skin_tomato)
    madison.set_expression(f7, "angry")
    madison.set_expression(f7 + max(5, (f8 - f7) // 2), "scream")
    madison.key_pose(
        f7, loc=(1.9, 0.2, 0.0), yaw_deg=-90,
        torso_rot=(8, 0, 0), head_rot=(-8, 0, 12),
        l_arm_rot=(88, 22, 0), r_arm_rot=(88, -22, 0),
    )
    key_shelf(f7, (0.0, 0.5, 0.0), (0.0, 0.0, 0.0))

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f7, f8 - 1,
        pos_start=(-1.2, -3.6, 3.8), pos_end=(-0.4, -2.6, 4.2),
        tgt_start=(1.9, 0.2, 4.1), tgt_end=(1.9, 0.2, 4.25),
        lens_start=38, lens_end=52, dutch_deg=-5.0, shake_amp=0.18, shake_frames=12,
    )

    # -----------------------------------------------------------------------
    # BEAT 8 (f8 -> f9): Librarian slowly lowers glasses: "You owe it 214 books."
    # -----------------------------------------------------------------------
    librarian.set_expression(f8, "neutral")
    librarian.key_pose(
        f8, loc=(-6.5, 4.2, 0.0), yaw_deg=15,
        torso_rot=(0, 0, 0), head_rot=(6, 0, 0),
        l_arm_rot=(20, -8, 0), r_arm_rot=(88, 28, 0),
    )
    if librarian.glasses is not None:
        librarian.glasses.location.z = librarian.glasses_base_z
        librarian.glasses.keyframe_insert(data_path="location", frame=f8)
        librarian.glasses.location.z = librarian.glasses_base_z - 0.19
        librarian.glasses.keyframe_insert(data_path="location", frame=f8 + max(6, (f9 - f8) // 2))
        librarian.glasses.keyframe_insert(data_path="location", frame=f9 - 1)

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f8, f9 - 1,
        pos_start=(-5.2, -0.6, 4.3), pos_end=(-5.8, 1.0, 4.35),
        tgt_start=(-6.5, 4.2, 4.3), tgt_end=(-6.5, 4.2, 4.35),
        lens_start=36, lens_end=56, dutch_deg=0.0,
    )

    # -----------------------------------------------------------------------
    # BEAT 9 (f9 -> f10): Madison turns pale, bolts out door; Librarian chases with receipt
    # -----------------------------------------------------------------------
    key_madison_skin(f9, skin_pale)
    madison.set_expression(f9, "shock")
    madison.key_pose(
        f9, loc=(1.5, 2.2, 0.0), yaw_deg=180,
        torso_rot=(22, 0, 0), head_rot=(-12, 0, 0),
        l_arm_rot=(135, -25, 0), r_arm_rot=(135, 25, 0),
        l_leg_rot=(45, 0, 0), r_leg_rot=(-45, 0, 0),
    )

    # Sprinting run cycle out through the open doorway into the neighborhood/park!
    run_steps = 4
    for s in range(1, run_steps + 1):
        sf = min(f10 - 1, f9 + int((f10 - f9) * (s / run_steps)))
        t = s / run_steps
        leg_a = 55 if s % 2 == 1 else -55
        madison.key_pose(
            sf, loc=(1.0 - t * 1.2, 2.2 + t * 18.0, 0.0), yaw_deg=180,
            torso_rot=(24, 0, 0),
            l_arm_rot=(120 + leg_a * 0.4, -22, 0), r_arm_rot=(120 - leg_a * 0.4, 22, 0),
            l_leg_rot=(leg_a, 0, 0), r_leg_rot=(-leg_a, 0, 0),
        )

    librarian.set_expression(f9, "angry")
    for s in range(0, run_steps + 1):
        sf = min(f10 - 1, f9 + int((f10 - f9) * (s / run_steps)))
        t = s / run_steps
        leg_a = -50 if s % 2 == 1 else 50
        lx = -4.2 + t * 4.5
        ly = 4.2 + t * 13.5
        librarian.key_pose(
            sf, loc=(lx, ly, 0.0), yaw_deg=195,
            torso_rot=(18, 0, 0),
            l_arm_rot=(40, -15, 0), r_arm_rot=(115, 10, 0),
            l_leg_rot=(leg_a, 0, 0), r_leg_rot=(-leg_a, 0, 0),
        )
        # Receipt held in Librarian's raised right hand
        receipt.location = (lx + 1.4, ly + 1.2, 3.85)
        receipt.rotation_euler = (math.radians(15), math.radians(10), math.radians(25))
        receipt.keyframe_insert(data_path="location", frame=sf)
        receipt.keyframe_insert(data_path="rotation_euler", frame=sf)

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f9, f10 - 1,
        pos_start=(2.2, -3.0, 4.2), pos_end=(0.5, 5.5, 4.0),
        tgt_start=(0.2, 7.0, 3.2), tgt_end=(0.0, 17.0, 3.2),
        lens_start=28, lens_end=30, dutch_deg=2.0, shake_amp=0.10, shake_frames=8,
    )

    # -----------------------------------------------------------------------
    # BEAT 10 (f10 -> f11): Bob wakes up ("What did I miss?")
    # -----------------------------------------------------------------------
    bob.set_expression(f10, "shock")
    bob.key_pose(
        f10, loc=(0.2, -0.8, 0.0), yaw_deg=0,
        pelvis_loc=(0, 0, 1.25), pelvis_rot=(18, 0, 0),
        torso_rot=(10, 0, 0), head_rot=(-10, 15, 0),
        l_arm_rot=(65, -25, 0), r_arm_rot=(65, 25, 0),
        l_leg_rot=(-75, 0, 0), r_leg_rot=(-75, 0, 0),
    )

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f10, f11 - 1,
        pos_start=(2.4, -4.4, 2.7), pos_end=(1.8, -3.7, 2.8),
        tgt_start=(0.2, -0.8, 2.4), tgt_end=(0.2, -0.8, 2.5),
        lens_start=38, lens_end=44, dutch_deg=-3.0,
    )

    # -----------------------------------------------------------------------
    # BEAT 11 (f11 -> total_frames): Narrator sets shelf straight & shrugs
    # -----------------------------------------------------------------------
    key_shelf(f11, (0.0, 0.5, 0.0), (0.0, 0.0, 0.0))
    narrator.set_expression(f11, "smile")
    narrator.key_pose(
        f11, loc=(-2.2, -2.0, 0.0), yaw_deg=-25,
        pelvis_loc=(0, 0, 2.0), pelvis_rot=(0, 0, 0),
        torso_rot=(0, 0, 0), head_rot=(4, 14, 0),
        l_arm_rot=(35, -48, 0), r_arm_rot=(35, 48, 0),
        l_leg_rot=(0, 0, 0), r_leg_rot=(0, 0, 0),
    )

    key_camera_shot(
        cam_holder, cam_target, cam_obj, cam_data,
        f11, total_frames,
        pos_start=(0.2, -7.2, 3.6), pos_end=(0.0, -6.4, 3.7),
        tgt_start=(-0.9, -0.8, 3.2), tgt_end=(-1.0, -0.8, 3.3),
        lens_start=34, lens_end=38, dutch_deg=0.0,
    )

    # Snap interpolation to CONSTANT on cut end frames so camera & actors never glide between shots
    cut_ends = [f1b - 1, f2 - 1, f3 - 1, f4 - 1, f5 - 1, f6 - 1, f7 - 1, f8 - 1, f9 - 1, f10 - 1, f11 - 1]
    all_anim_objs = [cam_holder, cam_target, cam_obj, cam_data, shelf_pivot, receipt]
    for ch in characters:
        all_anim_objs.extend([ch.root, ch.pelvis, ch.torso, ch.head, ch.left_arm, ch.right_arm, ch.left_leg, ch.right_leg])
        all_anim_objs.extend(ch.face_planes.values())
    enforce_constant_cut_keyframes(cut_ends, all_anim_objs)


# ---------------------------------------------------------------------------
# ENTRYPOINT
# ---------------------------------------------------------------------------
def main():
    scene = reset_scene()

    vo_path = find_voiceover_path()
    duration_sec = get_mp3_duration_seconds(vo_path, default=38.0)
    total_frames = max(int(math.ceil(duration_sec * FPS)), 48)
    print(f"[INFO] Voiceover: {vo_path} | Duration: {duration_sec:.2f}s | Frames: {total_frames} @ {FPS}fps")

    configure_render(scene, total_frames)

    face_paths = discover_face_textures()
    face_materials = {expr: make_face_material(f"FaceMat_{expr}", path) for expr, path in face_paths.items()}

    templates = extract_r6_limb_template_meshes()

    narrator = R6Character(
        name="Narrator",
        templates=templates,
        face_materials=face_materials,
        skin_color=(0.95, 0.76, 0.60, 1.0),
        shirt_color=(0.08, 0.08, 0.10, 1.0),
        pants_color=(0.10, 0.11, 0.15, 1.0),
        hair_style="spiky",
        hair_color=(0.05, 0.05, 0.07, 1.0),
    )
    madison = R6Character(
        name="Madison",
        templates=templates,
        face_materials=face_materials,
        skin_color=(0.98, 0.82, 0.70, 1.0),
        shirt_color=(0.95, 0.22, 0.56, 1.0),
        pants_color=(0.12, 0.12, 0.14, 1.0),
        hair_style="long",
        hair_color=(0.10, 0.06, 0.04, 1.0),
    )
    bob = R6Character(
        name="Bob",
        templates=templates,
        face_materials=face_materials,
        skin_color=(0.98, 0.84, 0.24, 1.0),
        shirt_color=(0.16, 0.46, 0.92, 1.0),
        pants_color=(0.18, 0.52, 0.28, 1.0),
        hair_style="cap",
        hair_color=(0.88, 0.22, 0.20, 1.0),
    )
    librarian = R6Character(
        name="Librarian",
        templates=templates,
        face_materials=face_materials,
        skin_color=(0.94, 0.78, 0.66, 1.0),
        shirt_color=(0.18, 0.54, 0.50, 1.0),
        pants_color=(0.24, 0.22, 0.26, 1.0),
        hair_style="bun",
        hair_color=(0.78, 0.78, 0.82, 1.0),
        has_glasses=True,
    )

    shelf_pivot, flying_books, receipt = build_world_and_props()
    cam_rig = build_camera_rig()

    animate_story(
        total_frames=total_frames,
        characters=(narrator, madison, bob, librarian),
        shelf_pivot=shelf_pivot,
        flying_books=flying_books,
        receipt=receipt,
        cam_rig=cam_rig,
    )

    print(f"[INFO] Starting headless EEVEE render -> {RAW_VIDEO_PATH}")
    bpy.ops.render.render(animation=True)
    print(f"[SUCCESS] Rendered raw video: {RAW_VIDEO_PATH}")


if __name__ == "__main__":
    main()
