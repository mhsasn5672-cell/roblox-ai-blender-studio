"""Xenost-style Roblox comedy short: 150 frames @ 30 fps, 1080x1920 (9:16).

Run:  xvfb-run -a blender --background --python scripts/render_roblox_scene.py
Env:  RENDER_ENGINE=WORKBENCH   fallback if EEVEE cannot start
      PREVIEW=1                 quick low-res / low-sample test render

Pipeline (every stage is wrapped so a video is ALWAYS produced; failures are
logged with "[studio] FAILED: ..." and replaced by procedural fallbacks):
  1. Bright blue gradient sky + one balanced sun (AgX, exposure 0)
  2. Brookhaven GLB             -> background map; stage found with ray casts
  3. R6 rigs (Starter Rigs)     -> giant + normal character (blocky fallback)
  4. Face PNG decals, hair, shirt/pants colours
  5. Armature + root animation, cut-based vertical camera with impact shake
  6. EEVEE render -> output/roblox_short.mp4 (H.264)
"""
import math
import os
import random
import re
import traceback
import types

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
OUT_PATH = os.path.join(ROOT, "output", "roblox_short.mp4")
FPS, FRAMES = 30, 150
IMPACT = 100          # frame where the giant's slam lands
GIANT = 2.2           # giant height multiplier
UP = Vector((0, 0, 1))
PREVIEW = os.environ.get("PREVIEW", "").lower() in ("1", "true", "yes")


def log(*a):
    print("[studio]", *a, flush=True)


def safe(label, fn, *a, default=None, **k):
    try:
        return fn(*a, **k)
    except Exception:
        log("FAILED:", label)
        traceback.print_exc()
        return default


# ------------------------------------------------------------ small maths
def deg(x):
    return math.radians(x)


def lerp(a, b, t):
    return a + (b - a) * t


def sstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def curve(f, pts):
    """Smooth piecewise interpolation through (frame, value) points."""
    if f <= pts[0][0]:
        return pts[0][1]
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if f <= b:
            return lerp(va, vb, sstep((f - a) / float(b - a)))
    return pts[-1][1]


def spring(dt, amp, decay, freq):
    return amp * math.exp(-decay * dt) * math.cos(2 * math.pi * freq * dt) if dt >= 0 else 0.0


# ------------------------------------------------------------ colours
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_color(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


_materials = {}


def material(hex_str, roughness=0.55, emission=0.0):
    key = (hex_str, roughness, emission)
    if key not in _materials:
        mat = bpy.data.materials.new("mat_" + hex_str.lstrip("#"))
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = hex_color(hex_str)
        bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            bsdf.inputs["Emission Color"].default_value = hex_color(hex_str)
            bsdf.inputs["Emission Strength"].default_value = emission
        mat.diffuse_color = hex_color(hex_str)  # Workbench fallback
        _materials[key] = mat
    return _materials[key]


def box(name, size, location, color, roughness=0.55):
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


# ------------------------------------------------------------ asset search
def find_files(exts, include=None, exclude=None):
    """Recursive search in assets/ plus the repo root (non-recursive)."""
    res = set()

    def ok(full):
        rel = os.path.relpath(full, ROOT).lower().replace("\\", "/")
        if "__macosx" in rel or not rel.endswith(exts):
            return False
        if include and not re.search(include, rel):
            return False
        if exclude and re.search(exclude, rel):
            return False
        return True

    for d, _, fs in os.walk(ASSETS):
        for f in fs:
            full = os.path.join(d, f)
            if ok(full):
                res.add(full)
    if os.path.isdir(ROOT):
        for f in os.listdir(ROOT):
            full = os.path.join(ROOT, f)
            if os.path.isfile(full) and ok(full):
                res.add(full)
    return sorted(res)


def fix_image_paths(blend_path):
    base = os.path.dirname(blend_path)
    for img in bpy.data.images:
        fp = img.filepath
        if fp.startswith("//"):
            cand = os.path.normpath(os.path.join(base, fp[2:]))
            if os.path.exists(cand):
                img.filepath = cand


def drop(objs):
    for o in list(objs):
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass


def import_objects(path):
    """Import .blend/.fbx/.glb/.obj and return the new objects (linked to the scene)."""
    scene = bpy.context.scene
    ext = path.lower().rsplit(".", 1)[-1]
    before = set(bpy.data.objects)
    if ext == "blend":
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        objs = [o for o in dst.objects if o]
        fix_image_paths(path)
        for o in objs:
            scene.collection.objects.link(o)
    elif ext == "fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == "obj":
        bpy.ops.wm.obj_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before] if ext != "blend" else objs
    bpy.context.view_layer.update()
    return new


def wbbox(objs):
    pts = []
    for o in objs:
        if o.type == "MESH":
            mw = o.matrix_world
            pts += [mw @ Vector(v) for v in o.bound_box]
    if not pts:
        return None
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


# ------------------------------------------------------------ scene / light
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 40 if PREVIEW else 100
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, FRAMES
    return scene


def setup_sky(scene):
    """Bright Roblox daytime sky: horizon #BFE0FF -> zenith #6EB5FF."""
    world = bpy.data.worlds.new("RobloxSky")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    mr.inputs["From Min"].default_value = -0.05
    mr.inputs["From Max"].default_value = 0.7
    ramp.color_ramp.elements[0].color = hex_color("#BFE0FF")
    ramp.color_ramp.elements[1].color = hex_color("#6EB5FF")
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = world


def setup_sun(scene, f):
    """One balanced sun (strength 3.0) shining over the camera's shoulder."""
    data = bpy.data.lights.new("Sun", type="SUN")
    data.energy = 3.0
    data.angle = deg(3)
    data.use_shadow = True
    sun = bpy.data.objects.new("Sun", data)
    yaw = math.atan2(-f.y, -f.x) - math.pi / 2 + deg(30)
    sun.rotation_euler = (deg(55), 0, yaw)
    scene.collection.objects.link(sun)


# ------------------------------------------------------------ environment
def import_map():
    files = find_files((".glb", ".gltf"), include=r"brookhaven") or find_files((".glb", ".gltf"))
    if not files:
        log("no .glb map found")
        return []
    log("importing map:", os.path.relpath(files[0], ROOT))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=files[0])
    new = [o for o in bpy.data.objects if o not in before]
    drop([o for o in new if o.type in ("CAMERA", "LIGHT")])
    new = [o for o in new if o.type not in ("CAMERA", "LIGHT")]
    bpy.context.view_layer.update()
    log("map objects:", len(new))
    return new


def map_extent(meshes):
    xs, ys = [], []
    for o in meshes:
        bb = wbbox([o])
        if bb:
            c = (bb[0] + bb[1]) / 2
            xs.append(c.x)
            ys.append(c.y)

    def span(a):
        a = sorted(a)
        n = len(a)
        lo, hi = (a[int(n * 0.05)], a[min(n - 1, int(n * 0.95))]) if n > 20 else (a[0], a[-1])
        return hi - lo

    cx = sorted(xs)[len(xs) // 2]
    cy = sorted(ys)[len(ys) // 2]
    return max(span(xs), span(ys), 1e-3), (cx, cy)


def find_stage(scene, meshes, H, E, ctr):
    """Ray-cast for an open, flat spot with a wall/house front behind it."""
    dg = bpy.context.evaluated_depsgraph_get()
    top = max(wbbox([o])[1].z for o in meshes) + 10
    down = Vector((0, 0, -1))
    step = 0.06 * E
    hits = []
    for i in range(-4, 5):
        for j in range(-4, 5):
            origin = Vector((ctr[0] + i * step, ctr[1] + j * step, top))
            ok, loc, nrm, _i, _o, _m = scene.ray_cast(dg, origin, down)
            if ok:
                hits.append((loc, nrm))
    if not hits:
        return None
    zs = sorted(h[0].z for h in hits)
    ground = zs[len(zs) // 4]
    dirs = [Vector((math.cos(k * math.tau / 16), math.sin(k * math.tau / 16), 0)) for k in range(16)]
    best = None
    for loc, nrm in hits:
        if abs(loc.z - ground) > 0.8 * H or nrm.z < 0.85:
            continue
        eye = loc + Vector((0, 0, 0.9 * H))
        info = []
        for d in dirs:
            ok, l2, n2, _i, _o, _m = scene.ray_cast(dg, eye, d)
            info.append(((l2 - eye).length, n2) if ok else (1e9, None))
        if min(x[0] for x in info) < 2.5 * H:
            continue
        for k, d in enumerate(dirs):
            dist, n = info[k]
            if not (8 * H <= dist <= 45 * H) or info[(k + 8) % 16][0] < 8 * H:
                continue
            facing = 1.0 if (n is not None and abs(n.z) < 0.4 and n.dot(-d) > 0.3) else 0.0
            score = 2 * facing - abs(dist - 16 * H) / H * 0.1
            if best is None or score > best[0]:
                best = (score, loc.copy(), -d)
    if best:
        log("stage found at", tuple(round(v, 1) for v in best[1]), "score", round(best[0], 2))
        return best[1], best[2]
    loc = min(hits, key=lambda h: (h[0].x - ctr[0]) ** 2 + (h[0].y - ctr[1]) ** 2)[0]
    log("no ideal stage - using map centre")
    return loc.copy(), Vector((0, -1, 0))


def cull_map(meshes, S, R):
    """Hide objects beyond radius R and slice big map meshes down to a disc of radius R."""
    hidden = trimmed = 0
    for o in meshes:
        bb = wbbox([o])
        if not bb:
            continue
        dx = max(bb[0].x - S.x, 0.0, S.x - bb[1].x)
        dy = max(bb[0].y - S.y, 0.0, S.y - bb[1].y)
        if math.hypot(dx, dy) > R:
            o.hide_render = o.hide_viewport = True
            hidden += 1
            continue
        me = o.data
        n = len(me.polygons)
        if me.users > 1 or n < 200:
            continue
        cen = np.empty(n * 3, dtype=np.float32)
        me.polygons.foreach_get("center", cen)
        cen = cen.reshape(n, 3)
        m = np.array(o.matrix_world)
        wx = cen[:, 0] * m[0, 0] + cen[:, 1] * m[0, 1] + cen[:, 2] * m[0, 2] + m[0, 3]
        wy = cen[:, 0] * m[1, 0] + cen[:, 1] * m[1, 1] + cen[:, 2] * m[1, 2] + m[1, 3]
        far = np.hypot(wx - S.x, wy - S.y) > R
        if not far.any():
            continue
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(far)[0]], context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.update()
        trimmed += 1
    log(f"culling radius {R:.1f}: hidden {hidden} objects, trimmed {trimmed} big meshes")


def add_far_ground(S, R, H):
    """Flat green plane just under the map so the trimmed edge never shows."""
    size = R * 8
    box("FarGround", (size, size, 0.2 * H), (S.x, S.y, S.z - 0.1 * H - 0.03 * H), "#5FB760", 0.9)


def build_park():
    """Procedural fallback environment (used only if no map could be imported)."""
    box("Baseplate", (60, 60, 1), (0, 0, -0.5), "#3FA83F", 0.8)
    box("Path", (4, 60, 0.05), (0, 0, 0.025), "#B8B8C0", 0.8)
    for i, (x, y) in enumerate([(-6, 6), (6.5, 9), (-8, 14), (8, 3), (-5, 18), (5, 20)]):
        h = 3.0 + (i % 3) * 0.6
        box(f"Trunk_{i}", (0.9, 0.9, h), (x, y, h / 2), "#7A4A21")
        box(f"Leaves_{i}", (3.2, 3.2, 2.2), (x, y, h + 0.9), "#1F8A3A")
    for i, (x, y) in enumerate([(-3.2, -2.5), (3.4, -3.0), (-4.6, 2.5), (4.4, 4.5)]):
        box(f"Block_{i}", (1.2, 1.2, 1.2), (x, y, 0.6), ["#FF4D4D", "#FFC93C", "#4D96FF", "#B46BFF"][i])


# ------------------------------------------------------------ naming helpers
def tokens(name):
    return [t.lower() for t in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", name)]


def classify(name):
    """Return (part, side) from an object/bone/material name."""
    t = tokens(name)
    j = "".join(t)
    side = None
    if "left" in t or "l" in t or j.startswith("left"):
        side = "L"
    elif "right" in t or "r" in t or j.startswith("right"):
        side = "R"
    part = None
    if "head" in j:
        part = "head"
    elif "arm" in j and "armor" not in j and not re.search(r"lower|fore|hand|wrist|finger", j):
        part = "arm"
    elif re.search(r"leg|thigh", j) and not re.search(r"lower|foot|calf|shin", j):
        part = "leg"
    elif re.search(r"torso|chest|body", j):
        part = "torso"
    return part, side


SKIP_NAMES = re.compile(r"hair|hat|acc|face|eye|mouth|brow|rootpart|hitbox", re.I)


def part_mesh(objs, part, side=None):
    for o in objs:
        if o.type == "MESH" and not SKIP_NAMES.search(o.name):
            p, s = classify(o.name)
            if p == part and (side is None or s == side):
                return o
    return None


def find_bones(rig):
    found = {}
    for pb in rig.pose.bones:
        part, side = classify(pb.name)
        key = None
        if part == "head":
            key = "head"
        elif part == "arm" and side:
            key = "arm" + side
        elif part == "leg" and side:
            key = "leg" + side
        elif part == "torso":
            key = "torso"
        if key:
            z = (rig.matrix_world @ pb.bone.head_local).z
            if key not in found or z > found[key][0]:
                found[key] = (z, pb)
    return {k: v[1] for k, v in found.items()}


# ------------------------------------------------------------ characters
def select_rig_group(objs):
    objs = [o for o in objs if o.type not in ("CAMERA", "LIGHT")]
    arms = [o for o in objs if o.type == "ARMATURE"]
    if not arms:
        drop(objs)
        return None

    def members(a):
        res = [a]
        for o in objs:
            if o is a:
                continue
            p, hit = o, False
            while p is not None:
                if p is a:
                    hit = True
                    break
                p = p.parent
            if not hit and o.type == "MESH":
                hit = any(m.type == "ARMATURE" and m.object is a for m in o.modifiers)
            if hit:
                res.append(o)
        return res

    groups = [(a, members(a)) for a in arms]

    def score(g):
        a, m = g
        text = (a.name + " " + " ".join(o.name for o in m)).lower()
        return (0 if "r6" in text else 1, abs(len(a.data.bones) - 7), -sum(o.type == "MESH" for o in m))

    groups.sort(key=score)
    a, m = groups[0]
    if not any(o.type == "MESH" for o in m):
        drop(objs)
        return None
    keep = set(m)
    if len(groups) == 1:  # rigid parts that are not parented to the armature
        keep |= {o for o in objs if o.type in ("MESH", "EMPTY", "ARMATURE")}
    drop([o for o in objs if o not in keep])
    return list(keep)


def load_real_rig():
    files = find_files((".blend", ".fbx", ".glb", ".gltf"), include=r"starter|rig",
                       exclude=r"hair|face|pose|accessor|lightroom|gfx|brookhaven")
    files.sort(key=lambda p: (0 if "r6" in p.lower() else 1, 0 if p.lower().endswith(".blend") else 1, len(p)))
    for path in files[:6]:
        log("trying rig file:", os.path.relpath(path, ROOT))
        objs = safe("import rig " + os.path.basename(path), import_objects, path, default=[])
        chosen = select_rig_group(objs) if objs else None
        if chosen:
            return chosen
    return None


def duplicate_group(objs):
    """Deep-copy a whole rig (armature + every child mesh) and remap parents/modifiers."""
    scene = bpy.context.scene
    mapping = {}
    for o in objs:
        c = o.copy()
        if o.data is not None and o.type in ("MESH", "ARMATURE", "CURVE"):
            c.data = o.data.copy()
        scene.collection.objects.link(c)
        mapping[o] = c
    for o, c in mapping.items():
        c.parent = mapping.get(o.parent)
        if c.parent:
            c.parent_type = o.parent_type
            c.parent_bone = o.parent_bone
            c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        for m in c.modifiers:
            if m.type == "ARMATURE" and m.object in mapping:
                m.object = mapping[m.object]
        for con in c.constraints:
            if getattr(con, "target", None) in mapping:
                con.target = mapping[con.target]
    bpy.context.view_layer.update()
    log("duplicated rig:", len(mapping), "objects")
    return list(mapping.values())


def build_procedural_character(tag):
    """Blocky R6 fallback: armature + rigid box parts (left side is +X, faces -Y)."""
    scene = bpy.context.scene
    data = bpy.data.armatures.new(tag + "_RigData")
    rig = bpy.data.objects.new(tag + "_Rig", data)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    defs = {
        "Torso": ((0, 0, 2), (0, 0, 4), None),
        "Head": ((0, 0, 4), (0, 0, 5.2), "Torso"),
        "Left Arm": ((1.5, 0, 4), (1.5, 0, 2), "Torso"),
        "Right Arm": ((-1.5, 0, 4), (-1.5, 0, 2), "Torso"),
        "Left Leg": ((0.5, 0, 2), (0.5, 0, 0), "Torso"),
        "Right Leg": ((-0.5, 0, 2), (-0.5, 0, 0), "Torso"),
    }
    for name, (h, t, p) in defs.items():
        b = data.edit_bones.new(name)
        b.head, b.tail = h, t
        if p:
            b.parent = data.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    parts = [
        ("Torso", (2, 1, 2), (0, 0, 3)), ("Head", (1.3, 1.3, 1.2), (0, 0, 4.6)),
        ("Left Arm", (1, 1, 2), (1.5, 0, 3)), ("Right Arm", (1, 1, 2), (-1.5, 0, 3)),
        ("Left Leg", (1, 1, 2), (0.5, 0, 1)), ("Right Leg", (1, 1, 2), (-0.5, 0, 1)),
    ]
    objs = [rig]
    for name, size, loc in parts:
        o = box(f"{tag}_{name}", size, loc, "#FFD02B")
        b = data.bones[name]
        o.parent = rig
        o.parent_type = "BONE"
        o.parent_bone = name
        # bone parenting is relative to the bone TAIL
        o.matrix_parent_inverse = (rig.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
        objs.append(o)
    return objs


def pick_face(hints, seed):
    pngs = find_files((".png",), include=r"face",
                      exclude=r"normal|rough|metal|height|bump|icon|preview|thumb|template|_n\.")
    if not pngs:
        return None
    for h in hints:
        m = [p for p in pngs if re.search(h, os.path.basename(p).lower())]
        if m:
            return m[seed % len(m)]
    return random.Random(seed).choice(pngs)


def add_face(char, png):
    scene = bpy.context.scene
    head = part_mesh(char.objs, "head")
    bb = wbbox([head]) if head else None
    if not bb:
        return
    c = (bb[0] + bb[1]) / 2
    size = bb[1].z - bb[0].z
    corners = [Vector((x, y, z)) for x in (bb[0].x, bb[1].x) for y in (bb[0].y, bb[1].y) for z in (bb[0].z, bb[1].z)]
    front = max((p - c).dot(char.f) for p in corners)
    s = size * 0.95
    mesh = bpy.data.meshes.new(char.tag + "_FaceMesh")
    mesh.from_pydata([(-s / 2, 0, -s / 2), (s / 2, 0, -s / 2), (s / 2, 0, s / 2), (-s / 2, 0, s / 2)], [], [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new(name="UVMap")
    for i, p in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = p
    plane = bpy.data.objects.new(char.tag + "_Face", mesh)
    scene.collection.objects.link(plane)
    plane.location = c + char.f * (front + 0.02 * size)
    plane.rotation_euler.z = math.atan2(char.f.y, char.f.x) + math.pi / 2
    mat = bpy.data.materials.new(char.tag + "_FaceMat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(png)
    tex.extension = "CLIP"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])   # self-lit => crisp, never washed out
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.9
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    mat.use_backface_culling = False
    mesh.materials.append(mat)
    bpy.context.view_layer.update()
    plane.parent = head
    plane.matrix_parent_inverse = head.matrix_world.inverted()
    char.objs.append(plane)
    log(char.tag, "face:", os.path.basename(png))


def add_face_fallback(char):
    head = part_mesh(char.objs, "head")
    bb = wbbox([head]) if head else None
    if not bb:
        return
    c = (bb[0] + bb[1]) / 2
    h = bb[1].z - bb[0].z
    front = max((p - c).dot(char.f) for p in
                [Vector((x, y, z)) for x in (bb[0].x, bb[1].x) for y in (bb[0].y, bb[1].y) for z in (bb[0].z, bb[1].z)])
    right = char.l * -1
    for nm, off, sz in (("EyeL", char.l * 0.2 * h, (0.14, 0.04, 0.25)), ("EyeR", right * 0.2 * h, (0.14, 0.04, 0.25)),
                        ("Mouth", Vector((0, 0, -0.28 * h)), (0.4, 0.04, 0.08))):
        o = box(f"{char.tag}_{nm}", (sz[0] * h, sz[1] * h, sz[2] * h), c + char.f * (front + 0.02 * h) + off + Vector((0, 0, 0.1 * h)), "#111111")
        o.rotation_euler.z = math.atan2(char.f.y, char.f.x) + math.pi / 2
        bpy.context.view_layer.update()
        o.parent = head
        o.matrix_parent_inverse = head.matrix_world.inverted()
        char.objs.append(o)


HAIR_RE = re.compile(r"hair|hat|cap|beanie|crown|helmet|wig|bun|pony|afro|spike|fringe|bangs", re.I)


def add_hair(char, idx):
    scene = bpy.context.scene
    head = part_mesh(char.objs, "head")
    if not head:
        log(char.tag, "no head mesh - skipping hair")
        return
    files = find_files((".fbx", ".obj", ".glb", ".gltf", ".blend"), include=r"avatar",
                       exclude=r"rig|pose|face|r6|r15")
    files = [p for p in files if os.path.getsize(p) < 30_000_000]
    named = [p for p in files if HAIR_RE.search(os.path.basename(p))]
    if named:
        k = idx % len(named)
        named = named[k:] + named[:k]
    order = named + [p for p in files if p not in named]
    for path in order[:10]:
        objs = [o for o in safe("import accessory", import_objects, path, default=[])
                if o.type not in ("CAMERA", "LIGHT", "ARMATURE")]
        meshes = [o for o in objs if o.type == "MESH"]
        pick = [o for o in meshes if HAIR_RE.search(o.name)]
        if pick:
            pick = [pick[idx % len(pick)]]
        elif HAIR_RE.search(os.path.basename(path)):
            pick = meshes
        if not pick:
            drop(objs)
            continue
        for o in pick:           # detach from any parent without moving
            w = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = w
        drop([o for o in objs if o not in pick])
        objs = list(pick)
        bpy.context.view_layer.update()
        ab, hb = wbbox(objs), wbbox([head])
        aw = max(ab[1].x - ab[0].x, ab[1].y - ab[0].y, 1e-4)
        hw = max(hb[1].x - hb[0].x, hb[1].y - hb[0].y)
        s = hw * 1.15 / aw
        grp = bpy.data.objects.new(char.tag + "_Hair", None)
        scene.collection.objects.link(grp)
        grp.location = Vector(((ab[0].x + ab[1].x) / 2, (ab[0].y + ab[1].y) / 2, ab[0].z))
        bpy.context.view_layer.update()
        inv = grp.matrix_world.inverted()
        for o in objs:
            o.parent = grp
            o.matrix_parent_inverse = inv
        grp.scale = (s, s, s)
        grp.rotation_euler.z = math.atan2(char.f.y, char.f.x) + math.pi / 2
        grp.location = Vector(((hb[0].x + hb[1].x) / 2, (hb[0].y + hb[1].y) / 2,
                               hb[1].z - 0.3 * (hb[1].z - hb[0].z)))
        bpy.context.view_layer.update()
        grp.parent = head
        grp.matrix_parent_inverse = head.matrix_world.inverted()
        char.objs += objs + [grp]
        log(char.tag, "hair:", os.path.basename(path), [o.name for o in objs])
        return
    log(char.tag, "no hair mesh found in AvatarPack")


def recolor(char, shirt, pants, skin):
    for o in char.objs:
        if o.type != "MESH" or SKIP_NAMES.search(o.name):
            continue
        part, _ = classify(o.name)
        color = {"head": skin, "arm": skin, "torso": shirt, "leg": pants}.get(part)
        if color:
            o.data.materials.clear()
            o.data.materials.append(material(color, 0.5))


def setup_char(tag, objs, S, f, rgt, H, height_mult, lateral, turn, colors, face_png, hair_idx):
    scene = bpy.context.scene
    for o in objs:
        if re.search(r"rootpart|hitbox", o.name.lower()):
            o.hide_render = o.hide_viewport = True
    bpy.context.view_layer.update()
    rig = next((o for o in objs if o.type == "ARMATURE"), None)
    vis = [o for o in objs if o.type == "MESH" and not o.hide_render]
    bb = wbbox(vis)
    height = max(bb[1].z - bb[0].z, 1e-4)
    feet = Vector(((bb[0].x + bb[1].x) / 2, (bb[0].y + bb[1].y) / 2, bb[0].z))
    root = bpy.data.objects.new(tag + "_Root", None)
    scene.collection.objects.link(root)
    root.location = feet
    bpy.context.view_layer.update()
    inv = root.matrix_world.inverted()
    oset = set(objs)
    for o in objs:
        if o.parent not in oset:
            o.parent = root
            o.matrix_parent_inverse = inv
    bpy.context.view_layer.update()

    bones = find_bones(rig) if rig else {}
    f0 = Vector((0, -1, 0))  # native facing; detected from the arm bones when possible
    if "armL" in bones and "armR" in bones:
        d = (rig.matrix_world @ bones["armL"].bone.head_local) - (rig.matrix_world @ bones["armR"].bone.head_local)
        d.z = 0
        if d.length > 1e-4:
            f0 = d.cross(UP).normalized()
    f_t = Quaternion(UP, deg(turn)) @ f
    yaw = math.atan2(f_t.y, f_t.x) - math.atan2(f0.y, f0.x)
    k = H * height_mult / height
    root.rotation_mode = "QUATERNION"
    root.rotation_quaternion = Quaternion(UP, yaw)
    root.scale = (k, k, k)
    root.location = S + rgt * lateral * H
    bpy.context.view_layer.update()

    char = types.SimpleNamespace(
        tag=tag, root=root, rig=rig, objs=objs, k=k, base_loc=root.location.copy(), base_yaw=yaw,
        f0=f0, l0=UP.cross(f0), f=f_t, l=UP.cross(f_t), pb={}, pivot_a={}, H=H)
    log(tag, "height", round(height, 3), "scale", round(k, 4), "bones", sorted(bones),
        "meshes", sorted(o.name for o in objs if o.type == "MESH"))
    if rig:
        rig.data.pose_position = "POSE"
        char.W3 = rig.matrix_world.to_3x3().normalized()
        char.Winv = char.W3.inverted()
        mw_inv = rig.matrix_world.inverted()
        for key in ("armL", "armR", "head"):
            if key == "head" and not part_mesh(objs, "head"):
                continue
            if key in bones:
                char.pb[key] = bones[key]
                char.pivot_a[key] = mw_inv @ pivot_for(char, bones[key], key)
    recolor(char, *colors)
    if face_png:
        safe(tag + " face", add_face, char, face_png)
    else:
        safe(tag + " fallback face", add_face_fallback, char)
    safe(tag + " hair", add_hair, char, hair_idx)
    return char


def pivot_for(char, pb, key):
    mesh = None
    if key.startswith("arm"):
        mesh = part_mesh(char.objs, "arm", key[3])
    elif key == "head":
        mesh = part_mesh(char.objs, "head")
    bb = wbbox([mesh]) if mesh else None
    if bb:
        c = (bb[0] + bb[1]) / 2
        return Vector((c.x, c.y, bb[0].z if key == "head" else bb[1].z))
    mw = char.rig.matrix_world
    h, t = mw @ pb.bone.head_local, mw @ pb.bone.tail_local
    if key == "head":
        return h if h.z <= t.z else t
    return h if h.z >= t.z else t


# ------------------------------------------------------------ posing
def pose_bone(char, key, q_world, thick=None, frame=1):
    """Rotate a bone about its pivot by a WORLD-space rotation (rig-agnostic)."""
    if key not in char.pb:
        return
    pb = char.pb[key]
    ra = char.Winv @ q_world.to_matrix() @ char.W3
    p = char.pivot_a[key]
    t = Matrix.Translation(p) @ ra.to_4x4() @ Matrix.Translation(-p)
    rest = pb.bone.matrix_local
    basis = rest.inverted() @ t @ rest
    if thick:
        basis = basis @ Matrix.Diagonal((thick, 1.0, thick, 1.0))
    pb.rotation_mode = "QUATERNION"
    pb.matrix_basis = basis
    for path in ("location", "rotation_quaternion", "scale"):
        pb.keyframe_insert(path, frame=frame)


def arm_q(char, side, lat, fwd):
    s = 1.0 if side == "L" else -1.0
    return Quaternion(char.l, -deg(fwd)) @ Quaternion(char.f, s * deg(lat))


def head_q(char, yaw, pitch, roll):
    return Quaternion(UP, deg(yaw)) @ Quaternion(char.l, deg(pitch)) @ Quaternion(char.f, deg(roll))


def key_root(char, fr, off, yaw=0.0, pitch=0.0, roll=0.0, sz=1.0):
    r = char.root
    sxy = 1.0 / math.sqrt(max(sz, 0.05))
    r.location = char.base_loc + off
    r.rotation_mode = "QUATERNION"
    r.rotation_quaternion = (Quaternion(UP, char.base_yaw + deg(yaw)) @ Quaternion(char.l0, deg(pitch))
                             @ Quaternion(char.f0, deg(roll)))
    r.scale = (char.k * sxy, char.k * sxy, char.k * sz)
    for path in ("location", "rotation_quaternion", "scale"):
        r.keyframe_insert(path, frame=fr)


def giant_frame(fr):
    t = fr / FPS
    lat = curve(fr, [(1, 6), (44, 6), (68, 38), (80, 150), (95, 150), (97, 176), (100, 12),
                     (106, 24), (120, 14), (128, 40), (150, 40)])
    if 80 <= fr <= 96:
        lat += 5 * math.sin(2 * math.pi * 9 * t)
    if fr >= 122:
        lat += 7 * math.sin(2 * math.pi * 1.2 * t)
    fwd = curve(fr, [(1, 0), (97, 0), (100, 55), (106, 35), (120, 30), (128, 0), (150, 0)])
    thick = curve(fr, [(1, 1.0), (60, 1.0), (80, 1.65), (100, 1.5), (150, 1.5)])
    pitch = curve(fr, [(1, 0), (88, 0), (96, -10), (100, 14), (110, 3), (122, 0)])
    sz = curve(fr, [(1, 1.0), (96, 1.04), (100, 0.86), (105, 1.0), (150, 1.0)])
    sz += spring((fr - IMPACT) / FPS, 0.05, 6, 3.5) + 0.01 * math.sin(2 * math.pi * 0.8 * t)
    hop = 0.05 * abs(math.sin(2 * math.pi * 3 * t)) if 80 <= fr <= 95 else 0.0
    yaw = curve(fr, [(1, 0), (40, 0), (60, -18), (78, 0), (150, 0)])
    head_pitch = curve(fr, [(1, 0), (78, -8), (95, -8), (100, 12), (112, 0)])
    return lat, fwd, thick, pitch, sz, hop, yaw, head_pitch


def animate_characters(giant, normal, S, f, rgt, H):
    """Returns normal_pos(fr) for the follow camera; keys everything."""

    def normal_motion(fr):
        off, pitch, yaw, sz = Vector((0, 0, 0)), 0.0, 0.0, 1.0
        if fr >= 60:
            off += -rgt * H * 0.18 * sstep((fr - 60) / 36.0)
        u = (fr - IMPACT) / 24.0
        if u >= 0:
            e = ease_out(min(u, 1.0))
            off += -rgt * 0.5 * H * e + f * 1.1 * H * e
            if u <= 1:
                off += UP * 2.4 * H * 4 * u * (1 - u)
                pitch = 720 * sstep(u)
                sz = 1.0 + 0.12 * math.sin(math.pi * u)
            else:
                dt = (fr - IMPACT - 24) / FPS
                sz = curve(fr, [(IMPACT + 24, 0.78), (IMPACT + 32, 1.0)]) + spring(dt, 0.05, 5, 3)
                yaw = 18 * spring(dt, 1.0, 1.2, 1.6)
        return off, pitch, yaw, sz

    for fr in range(1, FRAMES + 1):
        t = fr / FPS
        # ---- giant
        lat, fwd, thick, pitch, sz, hop, yaw, hp = giant_frame(fr)
        pose_bone(giant, "armL", arm_q(giant, "L", lat, fwd), thick, fr)
        pose_bone(giant, "armR", arm_q(giant, "R", lat, fwd), thick, fr)
        pose_bone(giant, "head", head_q(giant, 0, hp, 0), None, fr)
        key_root(giant, fr, UP * hop * H * GIANT, yaw, pitch, 0, sz)

        # ---- normal
        pre = fr < IMPACT
        u = (fr - IMPACT) / 24.0
        scratch = curve(fr, [(1, 0), (12, 0), (20, 1), (54, 1), (62, 0)])
        l_lat, l_fwd = lerp(6, 25, scratch), scratch * (140 + 7 * math.sin(2 * math.pi * 3 * t))
        r_lat = curve(fr, [(1, 8), (30, 8), (38, 35), (58, 35), (66, 22), (96, 28)])
        r_lat += 5 * math.sin(2 * math.pi * 2 * t) if 30 <= fr <= 60 else 0.0
        r_fwd = 0.0
        if 80 <= fr < IMPACT:
            r_lat += 3 * math.sin(2 * math.pi * 12 * t)
        h_yaw = curve(fr, [(1, 0), (20, 16), (96, 16)])
        h_roll = 12 * math.sin(2 * math.pi * 0.9 * t)
        h_pitch = 0.0
        if not pre:
            if u <= 1:   # flailing in the air
                w = math.sin(2 * math.pi * 3 * t)
                l_lat = r_lat = 100 + 55 * w
                l_fwd = r_fwd = 40 * math.sin(2 * math.pi * 3 * t + 1)
                h_yaw, h_roll, h_pitch = 0, 20 * w, -15
            else:        # dizzy after landing
                dt = (fr - IMPACT - 24) / FPS
                l_lat = r_lat = curve(fr, [(IMPACT + 24, 90), (IMPACT + 40, 15), (150, 15)])
                l_fwd = r_fwd = 0
                h_yaw, h_roll = 0, 25 * spring(dt, 1.0, 1.0, 1.5) + 8 * math.sin(2 * math.pi * 1.5 * t)
        pose_bone(normal, "armL", arm_q(normal, "L", l_lat, l_fwd), None, fr)
        pose_bone(normal, "armR", arm_q(normal, "R", r_lat, r_fwd), None, fr)
        pose_bone(normal, "head", head_q(normal, h_yaw, h_pitch, h_roll), None, fr)
        off, n_pitch, n_yaw, n_sz = normal_motion(fr)
        n_roll = 1.5 * math.sin(2 * math.pi * 12 * t) if 80 <= fr < IMPACT else 0.0
        key_root(normal, fr, off, n_yaw, n_pitch, n_roll, n_sz)

    def normal_pos(fr):
        return normal.base_loc + normal_motion(fr)[0] + UP * H * 1.0

    return normal_pos


# ------------------------------------------------------------ camera
def animate_camera(scene, S, f, rgt, H, normal_pos):
    cd = bpy.data.cameras.new("Cam")
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 36.0
    cd.clip_start = max(0.01, 0.05 * H)
    cd.clip_end = max(1000.0, 400 * H)
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def P(x, y, z):
        return S + rgt * x * H + f * y * H + UP * z * H

    # (first, last, pos0, pos1, target0, target1, lens0, lens1, roll_deg, follow)
    shots = [
        (1, 28, (0.15, 6.9, 2.2), (0.05, 6.2, 2.0), (0.1, 0, 1.7), (0.1, 0, 1.7), 35, 35, 0, False),   # wide establish
        (29, 58, (-1.6, 4.2, 1.5), (-1.2, 2.4, 1.25), (-0.95, 0, 1.15), (-0.95, 0, 1.2), 40, 50, 0, False),  # push-in on confused guy
        (59, 78, (1.2, 3.8, 0.35), (1.1, 3.2, 0.45), (1.05, 0, 1.5), (1.05, 0, 1.7), 28, 28, 0, False),  # low-angle on giant
        (79, 96, (0.7, 2.9, 1.9), (0.85, 2.4, 2.0), (1.05, 0, 1.7), (1.05, 0, 1.7), 35, 45, 8, False),  # dutch flex close-up
        (97, 106, (-0.2, 5.2, 0.5), (-0.2, 4.6, 0.6), (0.1, 0, 1.3), (0.1, 0, 1.3), 30, 30, 0, False),  # slam wide
        (107, 126, (0.3, 3.8, 0.6), (0.3, 3.8, 0.6), (0, 0, 1.0), (0, 0, 1.0), 40, 40, 0, True),       # follow the launch
        (127, 150, (0.0, 5.6, 2.0), (0.1, 7.4, 2.6), (0.15, 0, 1.5), (0.15, 0, 1.5), 32, 32, 0, False),  # pull-out
    ]
    prev = None
    for fr in range(1, FRAMES + 1):
        s = next(x for x in shots if x[0] <= fr <= x[1])
        u = sstep((fr - s[0]) / float(max(1, s[1] - s[0])))
        pos = P(*[lerp(a, b, u) for a, b in zip(s[2], s[3])])
        tgt = P(*[lerp(a, b, u) for a, b in zip(s[4], s[5])])
        lens = lerp(s[6], s[7], u)
        if s[9]:
            tgt = normal_pos(fr)
            pos = tgt + rgt * 0.3 * H + f * 3.8 * H + UP * (-0.4) * H
        amp = 0.004 + (0.03 * math.exp(-(fr - IMPACT) / 7.0) if fr >= IMPACT else 0.0)
        sx = amp * H * (math.sin(fr * 2.7) + 0.5 * math.sin(fr * 5.3 + 1))
        sy = amp * H * (math.sin(fr * 3.1 + 2) + 0.5 * math.sin(fr * 6.1))
        pos = pos + rgt * sx + UP * sy
        if fr >= IMPACT:
            lens += 8 * spring((fr - IMPACT) / FPS, 1.0, 9, 3)
        roll = s[8] + (amp * 120 * math.sin(fr * 4.3) if fr >= IMPACT else 0.0)
        q = (tgt - pos).normalized().to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), deg(roll))
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        cam.location = pos
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = q
        cd.lens = lens
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_quaternion", frame=fr)
        cd.keyframe_insert("lens", frame=fr)


def make_impact_ring(scene, giant, f, H):
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.04, major_segments=48, minor_segments=8)
    ring = bpy.context.active_object
    ring.name = "ImpactRing"
    ring.data.materials.append(material("#FFFFFF", 0.5, emission=1.5))
    ring.location = giant.base_loc + f * 0.9 * H + UP * 0.05 * H
    for fr in range(1, FRAMES + 1):
        u = (fr - IMPACT) / 14.0
        s = H * 6 * ease_out(u) if 0 <= u <= 1 else 0.001
        ring.scale = (s, s, s)
        ring.keyframe_insert("scale", frame=fr)


# ------------------------------------------------------------ render
def setup_render(scene):
    if os.environ.get("RENDER_ENGINE", "EEVEE").upper() == "WORKBENCH":
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "MATERIAL"
        scene.display.shading.show_shadows = True
        scene.display.render_aa = "8"
    else:
        for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scene.render.engine = name
                break
            except TypeError:
                continue
        ee = scene.eevee
        for attr, val in (("taa_render_samples", 4 if PREVIEW else 8), ("use_shadows", True),
                          ("use_raytracing", False), ("shadow_ray_count", 1), ("shadow_step_count", 3),
                          ("use_gtao", False), ("use_bloom", False)):
            if hasattr(ee, attr):
                try:
                    setattr(ee, attr, val)
                except Exception:
                    pass
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = "AgX - Punchy"      # vibrant Roblox colours
    except Exception:
        pass
    vs.exposure = 0.0
    vs.gamma = 1.0
    scene.render.use_persistent_data = True   # keep textures/BVH between frames
    scene.render.use_compositing = False      # no bloom / post nodes
    scene.render.use_sequencer = False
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


# ------------------------------------------------------------ main
def main():
    scene = reset_scene()
    map_objs = safe("map import", import_map, default=[]) or []
    meshes = [o for o in map_objs if o.type == "MESH"]

    H, S, f = 5.0, Vector((0, 0, 0)), Vector((0, -1, 0))
    if meshes:
        E, ctr = map_extent(meshes)
        H = 5.0 * E / 1500.0      # assume Brookhaven is ~1500 studs wide -> 1 stud = E/1500
        log("map extent", round(E, 2), "-> character height H =", round(H, 3))
        stage = safe("stage search", find_stage, scene, meshes, H, E, ctr)
        if stage:
            S, f = stage
        R = 35 * H                # everything farther than this from the stage is removed
        safe("map culling", cull_map, meshes, S, R)
        safe("far ground", add_far_ground, S, R, H)
    else:
        build_park()

    setup_sky(scene)
    setup_sun(scene, f)

    rgt = (-f).cross(UP).normalized()
    face_g = safe("giant face", pick_face, [r"smug|evil|angry|mad|determin|confident|smirk|cool|grin|tough"], 1)
    face_n = safe("normal face", pick_face, [r"confus|shock|surpris|scare|worr|nervous|sweat|derp|huh|question"], 2)

    base = safe("rig", load_real_rig)
    spare = safe("rig duplicate", duplicate_group, base) if base else None   # copy BEFORE any setup

    def make_char(tag, objs, mult, lateral, turn, colors, face, hair):
        args = (S, f, rgt, H, mult, lateral, turn, colors, face, hair)
        if objs:
            try:
                return setup_char(tag, objs, *args)
            except Exception:
                log("FAILED: setup of real rig for", tag, "- using blocky fallback")
                traceback.print_exc()
                drop(objs)
        return setup_char(tag, build_procedural_character(tag), *args)

    giant = make_char("Giant", base, GIANT, 1.05, -22, ("#FF3D81", "#1B2A49", "#FFD02B"), face_g, 0)
    normal = make_char("Normal", spare, 1.0, -0.95, 20, ("#2D9CFF", "#2E3A59", "#FFD02B"), face_n, 1)

    normal_pos = safe("character animation", animate_characters, giant, normal, S, f, rgt, H) \
        or (lambda fr: normal.base_loc + UP * H)
    safe("impact ring", make_impact_ring, scene, giant, f, H)
    safe("camera animation", animate_camera, scene, S, f, rgt, H, normal_pos)
    if scene.camera is None:  # static emergency camera so a video is still produced
        cd = bpy.data.cameras.new("Cam")
        cd.sensor_fit, cd.sensor_height, cd.lens = "VERTICAL", 36.0, 35
        cam = bpy.data.objects.new("Cam", cd)
        scene.collection.objects.link(cam)
        cam.location = S + f * 7 * H + UP * 2 * H
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = (S + UP * 1.5 * H - cam.location).normalized().to_track_quat("-Z", "Y")
        scene.camera = cam
    setup_render(scene)
    scene.frame_set(1)
    log("ASSET REPORT: giant bones", sorted(giant.pb), "| normal bones", sorted(normal.pb),
        "| map meshes", len(meshes))
    log(f"Rendering {FRAMES} frames -> {OUT_PATH} with {scene.render.engine}")
    bpy.ops.render.render(animation=True)
    log("Done:", OUT_PATH)


main()
