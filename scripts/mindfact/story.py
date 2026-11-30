"""Mindfact library short: builds the whole scene in Blender and renders a frame range (60 fps).
env: STORY, GEN, OUT, FRAME_START, FRAME_END (1-based, inclusive) or FRAMES=1,70,...; RW,RH,SAMPLES,ENGINE(EEVEE|CYCLES|WORKBENCH), FPS"""
import bpy, os, sys, json, math, time
from mathutils import Vector, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blib as B
from facespec import spec_of, key, parse_face
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E = os.environ.get
STORY = E('STORY', os.path.join(ROOT, 'shorts', 'library', 'story_data.json')); GEN = E('GEN', os.path.join(ROOT, 'assets_gen')); OUT = E('OUT', os.path.join(ROOT, 'output', 'frames'))
FPS = int(E('FPS', '60')); RW = int(E('RW', '1080')); RH = int(E('RH', '1920')); SAMPLES = int(E('SAMPLES', '8')); ENGINE = E('ENGINE', 'EEVEE').upper()
D = json.load(open(STORY)); FACES = json.load(open(os.path.join(GEN, 'faces.json'))); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.resolution_x = RW; sc.render.resolution_y = RH; sc.render.resolution_percentage = 100; sc.render.fps = FPS
def J(p): return Vector((p[0], -p[2], p[1]))
def hx(v): return v if isinstance(v, str) else '#%06x' % v
def newobjs(fn):
    before = set(sc.collection.objects); r = fn(); return [o for o in sc.collection.objects if o not in before], r
def quad(name, w, h, m, loc, rot=(0, 0, 0)):
    import bmesh; from mathutils import Matrix
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5); bmesh.ops.transform(bm, matrix=Matrix.Diagonal((w, h, 1, 1)), verts=bm.verts); uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for lp in f.loops: lp[uv].uv = (lp.vert.co.x/w+0.5, lp.vert.co.y/h+0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); ob.data.materials.append(m); ob.location = loc; ob.rotation_euler = rot; B.link(ob); return ob
def img_mat(png, emit=0.0, alpha=True, rough=0.6):
    m = bpy.data.materials.new('i_'+png); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(GEN, png+'.png')); t.extension = 'CLIP'
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough
    if alpha: nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    if emit: nt.links.new(t.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emit
    try: m.surface_render_method = 'DITHERED'
    except Exception: pass
    m.blend_method = 'HASHED'; return m
FR = (math.pi/2, 0, 0)   # quad facing -Y
# ---------------- sets
def set_reading():
    B.reading_room(GEN); wd = B.mat('#6a4a2a', 0.6)
    B.rbox('seat', (1.5, 1.5, 0.14), (0, 0.15, 0.78), wd, 0.04); B.rbox('chback', (1.5, 0.14, 2.0), (0, 0.95, 1.75), wd, 0.04, rot=(0.18, 0, 0))
    for x, y in ((-0.65, 0.8), (0.65, 0.8), (-0.65, -0.5), (0.65, -0.5)): B.rbox('leg', (0.12, 0.12, 0.78), (x, y, 0.39), wd, 0.02, 1)
    B.rbox('table', (2.6, 2.6, 0.14), (7.2, -0.6, 1.2), B.mat('#8a5a30', 0.5), 0.05); B.rbox('tleg', (0.24, 0.24, 1.2), (7.2, -0.6, 0.6), wd, 0.03, 1)
    B.rbox('lampb', (0.16, 0.16, 1.0), (7.2, -0.6, 1.8), B.mat('#666666', 0.4), 0.02, 1); B.rbox('shade', (0.9, 0.9, 0.6), (7.2, -0.6, 2.5), B.mat('#ffe2a0', 0.5, emit=3.0), 0.12)
    B.rbox('bk', (0.9, 0.7, 0.12), (6.7, -0.9, 1.33), B.mat('#d04a4a', 0.6), 0.03); B.rbox('bk', (0.8, 0.6, 0.12), (6.75, -0.9, 1.45), B.mat('#4a78d0', 0.6), 0.03)
def set_desk():
    blue = B.tex_mat(os.path.join(GEN, 'blue.png')); wall = B.tex_mat(os.path.join(GEN, 'wall.png'))
    B.plane('floor', (30, 26), (0, 1, 0), blue); B.plane('back', (30, 11), (0, 10, 5.5), wall, (math.pi/2, 0, 0)); B.plane('left', (26, 11), (-14, 1, 5.5), wall, (math.pi/2, 0, math.pi/2)); B.plane('right', (26, 11), (14, 1, 5.5), wall, (math.pi/2, 0, -math.pi/2)); B.plane('ceil', (30, 26), (0, 1, 11), wall, (math.pi, 0, 0))
    for x in (-9, 9): B.rbox('win', (3.4, 0.1, 4.8), (x, 9.7, 5.6), B.mat('#cfe8ff', 0.5, emit=7.0), 0.02, 1); B.rbox('winf', (3.8, 0.2, 5.2), (x, 9.82, 5.6), B.mat('#ffffff', 0.5), 0.02, 1)
    B.bookcase(-4.2, 9.1, 6, 8, 0, 12); B.bookcase(4.2, 9.1, 6, 8, 0, 13); B.bookcase(-13.3, 3, 6, 8, math.pi/2, 14); B.bookcase(13.3, 3, 6, 8, -math.pi/2, 15)
    B.rbox('counter', (9, 1.6, 1.9), (0, 4, 0.95), B.mat('#7a4a26', 0.6), 0.05); B.rbox('ctop', (9.4, 2.0, 0.18), (0, 4, 1.95), B.mat('#c98c52', 0.4), 0.04)
    B.rbox('mon', (1.9, 0.12, 1.2), (-1.6, 4.3, 2.8), B.mat('#222222', 0.4), 0.04); q = quad('monitor', 1.6, 0.8, img_mat('monitor', 1.0, False), (-1.6, 4.22, 2.82), FR)
    q2 = quad('silence', 2.2, 0.85, img_mat('sign_silence', 0.2, False), (6.5, 9.65, 5.5), FR); B.rbox('cart', (2.4, 1.1, 0.12), (6.5, 1.5, 1.0), B.mat('#6a8ab0', 0.5), 0.03); B.rbox('cart2', (2.4, 1.1, 0.12), (6.5, 1.5, 0.45), B.mat('#6a8ab0', 0.5), 0.03)
    for i in range(7): B.rbox('cb', (0.2, 0.8, 0.7), (5.4+i*0.3, 1.5, 1.4), B.mat(B.BC[i % len(B.BC)], 0.6), 0.02, 1)
def set_lobby():
    tile = B.tex_mat(os.path.join(GEN, 'tile.png')); wall = B.tex_mat(os.path.join(GEN, 'wall.png'))
    B.plane('floor', (30, 26), (0, 1, 0), tile); B.plane('back', (30, 11), (0, 10, 5.5), wall, (math.pi/2, 0, 0)); B.plane('left', (26, 11), (-14, 1, 5.5), wall, (math.pi/2, 0, math.pi/2)); B.plane('right', (26, 11), (14, 1, 5.5), wall, (math.pi/2, 0, -math.pi/2)); B.plane('ceil', (30, 26), (0, 1, 11), wall, (math.pi, 0, 0))
    B.rbox('doorf', (7.4, 0.3, 7.4), (5, 9.8, 3.7), B.mat('#cfd4dc', 0.5), 0.05); B.rbox('doorg', (6.6, 0.2, 6.6), (5, 9.6, 3.3), B.mat('#cfe8ff', 0.5, emit=9.0), 0.02, 1); B.rbox('doorm', (0.15, 0.25, 6.8), (5, 9.5, 3.4), B.mat('#888888', 0.4), 0.02, 1)
    quad('exit', 2.4, 0.9, img_mat('sign_exit', 0.8, False), (5, 9.55, 8.2), FR); quad('returns', 2.4, 0.9, img_mat('sign_returns', 0.5, False), (-5, 9.55, 5.5), FR)
    B.bookcase(-10, 9.1, 6, 7.5, 0, 21); B.bookcase(-4.2, 9.1, 6, 7.5, 0, 22); B.rbox('bench', (3, 1, 0.2), (-9, 2, 0.9), B.mat('#8a5a30', 0.5), 0.04)
SETS = {}
for nm, fn in (('reading', set_reading), ('desk', set_desk), ('lobby', set_lobby)): SETS[nm] = newobjs(fn)[0]
# ---------------- props
PR = {}
def mk_shelf():
    piv = B.empty('shelf'); c = B.bookcase(0, 0, 4.2, 6.4, 0, 30, d=1.3); c.parent = piv
    q = quad('tag', 1.5, 0.6, img_mat('tag', 0.3, False), (-0.9, -0.7, 4.3), FR); q.parent = piv; return piv
def mk_book(col):
    b = B.rbox('bk', (0.9, 0.6, 0.14), (0, 0, 0), B.mat(col, 0.6), 0.03); return b
def mk_receipt(): return quad('receipt', 0.5, 3.2, img_mat('receipt', 0.4, False), (0, 0, -1.4), FR)
def mk_stamp():
    p = B.empty('stamp'); B.rbox('base', (0.9, 0.9, 0.12), (0, 0, 0.06), B.mat('#2a2a2a', 0.5), 0.05, parent=p); B.rbox('pad', (0.76, 0.76, 0.05), (0, 0, 0.14), B.mat('#b02020', 0.5), 0.02, parent=p); B.rbox('hdl', (0.24, 0.24, 0.5), (0, 0, 0.45), B.mat('#8a5a30', 0.5), 0.05, parent=p)
    q = quad('ovd', 1.5, 0.6, img_mat('overdue', 0.5, False), (0, -0.5, 0.35), FR); q.parent = p; return p
def mk_stack():
    p = B.empty('stack')
    for i in range(9): B.rbox('b', (0.9, 0.6, 0.12), (((i*37) % 7)*0.03-0.1, ((i*23) % 5)*0.03, 0.06+i*0.12), B.mat(B.BC[i % len(B.BC)], 0.6), 0.02, parent=p, rot=(0, 0, (i % 3-1)*0.15))
    return p
for nm, fn in (('shelf', mk_shelf), ('bk1', lambda: mk_book('#c0392b')), ('bk2', lambda: mk_book('#2e86c1')), ('bk3', lambda: mk_book('#f1c40f')), ('bk4', lambda: mk_book('#27ae60')), ('receipt', mk_receipt), ('stamp', mk_stamp), ('bookstack', mk_stack)):
    PR[nm] = newobjs(fn)
# ---------------- characters
CH = {}
for nm, cd in D['chars'].items():
    sp = {k: (hx(v) if k in ('skin', 'shirt', 'pants', 'hairC', 'shoes', 'hat2', 'sleeveC') else v) for k, v in cd.items()}
    objs, ch = newobjs(lambda: B.build_char(nm, sp, FACES.get(nm))); ch['objs'] = objs; ch['def'] = cd; ch['vis'] = True
    for j in ('armL', 'armR', 'legL', 'legR', 'head', 'body'): ch[j].rotation_mode = 'YZX'
    CH[nm] = ch
# ---------------- effects
def billboard(png, emit=2.0):
    q = quad('fx_'+png, 1, 1, img_mat(png, emit), (0, 0, -50)); q.rotation_mode = 'QUATERNION'; q.hide_render = True; return q
VEIN = billboard('vein'); BURST = billboard('burst', 4.0); ZS = [billboard('z', 1.5) for _ in range(3)]
# ---------------- lights / world / camera
KEY = B.sun('Key', 3.0, (1, 0.8, 0.6), (0.9, 0, 0.6), 4); KEY.rotation_mode = 'QUATERNION'
RIMD = bpy.data.lights.new('Rim', 'AREA'); RIMD.size = 5; RIM = bpy.data.objects.new('Rim', RIMD); B.link(RIM); RIM.rotation_mode = 'QUATERNION'
LAMPD = bpy.data.lights.new('Lamp', 'POINT'); LAMPD.shadow_soft_size = 0.4; LAMP = bpy.data.objects.new('Lamp', LAMPD); B.link(LAMP)
W = bpy.data.worlds.new('W'); W.use_nodes = True; sc.world = W; WBG = W.node_tree.nodes['Background']
cam, _t = B.setup_camera(sc, 50); cam.constraints.clear(); cam.rotation_mode = 'QUATERNION'; cam.data.dof.focus_object = None; cam.data.dof.aperture_fstop = 2.0; cam.data.shift_y = float(E('SHIFTY', '0.09'))
def build_comp():
    sc.use_nodes = True; nt = sc.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    rl = nt.nodes.new('CompositorNodeRLayers'); last = rl.outputs['Image']
    if ENGINE != 'WORKBENCH':
        g = nt.nodes.new('CompositorNodeGlare'); g.glare_type = 'FOG_GLOW'; g.quality = 'MEDIUM'; g.threshold = 0.85; g.size = 7; g.mix = -0.5; nt.links.new(last, g.inputs['Image']); last = g.outputs['Image']
    cb = nt.nodes.new('CompositorNodeColorBalance'); cb.correction_method = 'LIFT_GAMMA_GAIN'; cb.lift = (0.98, 0.98, 1.03); cb.gain = (1.04, 1.0, 0.96); nt.links.new(last, cb.inputs['Image']); last = cb.outputs['Image']
    el = nt.nodes.new('CompositorNodeEllipseMask'); el.width = 0.95; el.height = 0.8; el.x = 0.5; el.y = 0.45; bl = nt.nodes.new('CompositorNodeBlur'); bl.size_x = int(RW*0.2); bl.size_y = int(RW*0.2); bl.filter_type = 'FAST_GAUSS'; nt.links.new(el.outputs['Mask'], bl.inputs['Image'])
    inv = nt.nodes.new('CompositorNodeMath'); inv.operation = 'MAXIMUM'; inv.inputs[1].default_value = 0.4; nt.links.new(bl.outputs['Image'], inv.inputs[0])
    mx = nt.nodes.new('CompositorNodeMixRGB'); mx.blend_type = 'MULTIPLY'; mx.inputs['Fac'].default_value = 0.5; nt.links.new(last, mx.inputs[1]); nt.links.new(inv.outputs['Value'], mx.inputs[2]); last = mx.outputs['Image']
    im = nt.nodes.new('CompositorNodeImage'); im.image = bpy.data.images.load(os.path.join(GEN, 'speedlines.png')); sk = nt.nodes.new('CompositorNodeScale'); sk.space = 'RENDER_SIZE'; sk.frame_method = 'STRETCH'; nt.links.new(im.outputs['Image'], sk.inputs['Image'])
    ao = nt.nodes.new('CompositorNodeAlphaOver'); ao.name = 'LINES'; ao.inputs['Fac'].default_value = 0.0; nt.links.new(last, ao.inputs[1]); nt.links.new(sk.outputs['Image'], ao.inputs[2]); last = ao.outputs['Image']
    fl = nt.nodes.new('CompositorNodeMixRGB'); fl.name = 'FLASH'; fl.blend_type = 'MIX'; fl.inputs['Fac'].default_value = 0.0; fl.inputs[2].default_value = (1, 1, 1, 1); nt.links.new(last, fl.inputs[1]); out = nt.nodes.new('CompositorNodeComposite'); nt.links.new(fl.outputs['Image'], out.inputs['Image'])
build_comp(); FLASH = sc.node_tree.nodes['FLASH']; LINES = sc.node_tree.nodes['LINES']
sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
if ENGINE == 'CYCLES': sc.render.engine = 'CYCLES'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
elif ENGINE == 'WORKBENCH': sc.render.engine = 'BLENDER_WORKBENCH'
else:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples = SAMPLES
    for a, v in (('use_raytracing', False), ('use_shadows', True), ('shadow_ray_count', 1), ('shadow_step_count', 6), ('use_volumetric_shadows', False)):
        if hasattr(sc.eevee, a): setattr(sc.eevee, a, v)
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'; sc.render.image_settings.compression = 15
# ---------------- poses (ported from the Three.js rig) ; joint euler in JS convention
def pose(name, t, o):
    P = {j: [0, 0, 0] for j in ('armL', 'armR', 'legL', 'legR', 'head', 'bodyR')}; P['bodyP'] = [0, 0, 0]; s = math.sin; ab = abs
    def S(j, x=None, y=None, z=None):
        for i, v in enumerate((x, y, z)):
            if v is not None: P[j][i] = v
    sw = s(t*3)
    if name == 'point': S('armR', -1.55, None, 0.1); S('armL', sw*0.05); S('head', None, 0.2)
    elif name == 'angry': S('armL', -0.5+s(t*22)*0.15, None, -0.2); S('armR', -0.5-s(t*22)*0.15, None, 0.2); S('head', 0.1); P['bodyP'][1] = ab(s(t*14))*0.08
    elif name == 'run': f = s(t*14); S('legL', f*0.95); S('legR', -f*0.95); S('armL', -f*0.9); S('armR', f*0.9); P['bodyP'][1] = ab(f)*0.25; S('bodyR', 0.18)
    elif name == 'flee': f = s(t*16); S('legL', f); S('legR', -f); S('armL', -f); S('armR', f); P['bodyP'][1] = ab(f)*0.28; S('bodyR', 0.2)
    elif name == 'shrug': S('armL', -0.5, None, -0.9); S('armR', -0.5, None, 0.9); S('head', None, None, 0.18); P['bodyP'][1] = ab(s(t*4))*0.05
    elif name == 'smug': S('armL', -1.05, 0, 0.65); S('armR', -1.05, 0, -0.65); S('head', -0.1, 0, 0.1); P['bodyP'][1] = ab(s(t*2))*0.02
    elif name == 'scared': S('armL', -0.85, 0, 0.4); S('armR', -0.85, 0, -0.4); P['bodyP'][0] = s(t*42)*0.04; S('legL', None, None, -0.12); S('legR', None, None, 0.12); S('bodyR', -0.1)
    elif name == 'sit_up': S('legL', -1.57); S('legR', -1.57); S('armL', -0.8); S('armR', -0.8); S('head', 0.05)
    elif name == 'stretch': S('armL', -3.0+s(t*4)*0.1, None, -0.7); S('armR', -3.0, None, 0.7); S('head', -0.3); S('bodyR', -0.1)
    elif name == 'hold_up': S('armL', -2.95+s(t*26)*0.035, 0, -0.28); S('armR', -2.95+s(t*23)*0.035, 0, 0.28); S('head', -0.1); S('legL', 0.15, 0, -0.12); S('legR', -0.15, 0, 0.12); S('bodyR', -0.06); P['bodyP'][1] = ab(s(t*20))*0.03
    elif name == 'yank': S('armL', -1.8, 0, 0.15); S('armR', -1.8, 0, -0.15); S('bodyR', -0.28+s(t*14)*0.05); S('legL', 0.3); S('legR', -0.25); S('head', 0.12)
    elif name == 'chair_sleep': S('legL', -1.45); S('legR', -1.45); S('armL', -0.15, 0, -0.1); S('armR', -0.15, 0, 0.1); S('head', o.get('tilt', -0.75)); S('bodyR', -0.22); P['bodyP'][1] = s(t*2.6)*0.03
    elif name == 'glasses': S('armR', -2.35, 0, 0.15); S('armL', 0.05); S('head', 0.12)
    elif name == 'hug': S('armL', -1.3, 0, 0.8); S('armR', -1.3, 0, -0.8); S('bodyR', 0.1)
    else: S('armL', sw*0.07); S('armR', -sw*0.07); P['bodyP'][1] = ab(s(t*2.2))*0.02
    return P
def ez(x): return x*x*(3-2*x)
def ezb(x): c1 = 1.70158; c3 = c1+1; return 1+c3*(x-1)**3+c1*(x-1)**2
def pose_at(spec, lt, o):
    if isinstance(spec, str): return pose(spec, lt, o)
    i = 0
    while i < len(spec)-1 and lt >= spec[i+1][0]: i += 1
    if i >= len(spec)-1 or lt <= spec[0][0]: return pose(spec[min(i, len(spec)-1)][1], lt, o)
    t0, n0 = spec[i][0], spec[i][1]; t1, n1 = spec[i+1][0], spec[i+1][1]; ty = spec[i+1][2] if len(spec[i+1]) > 2 else None
    u = (lt-t0)/(t1-t0); u = ezb(u) if ty == 'b' else ez(u); A = pose(n0, lt, o); Bp = pose(n1, lt, o)
    return {k: [A[k][j]+(Bp[k][j]-A[k][j])*u for j in range(3)] for k in A}
def trk(arr, lt, lin=False):
    if lt <= arr[0][0]: return arr[0][1:]
    if lt >= arr[-1][0]: return arr[-1][1:]
    i = 0
    while lt >= arr[i+1][0]: i += 1
    A, Bq = arr[i], arr[i+1]; u = (lt-A[0])/(Bq[0]-A[0]); u = u if lin else ez(u); return [A[k+1]+(Bq[k+1]-A[k+1])*u for k in range(len(A)-1)]
def noise(t, s): return math.sin(t*s+1.3)*0.5+math.sin(t*s*2.3+0.7)*0.3+math.sin(t*s*4.1)*0.2
def eul(j, v): j.rotation_euler = (v[0], -v[2], v[1])
WORDS = D['words']
def speaking(t): return any(w['t0'] <= t <= w['t1'] for w in WORDS)
def lerpc(a, b, k): return tuple(a[i]+(b[i]-a[i])*k for i in range(3))+(1.0,)
RED = B.hexc('#e0333a'); PALE = B.hexc('#d9e6d6')
STATE = {'set': None, 'shot': -1}; T0S = [s['t0'] for s in D['shots']]
def vis(objs, on):
    for o in objs: o.hide_render = not on; o.hide_viewport = not on
for n, o in SETS.items(): vis(o, False)
for n, (o, r) in PR.items(): vis(o, False)
def apply_light(name, sh):
    L = D['light'][name]; h = L['hemi']; c = B.hexc(hx(h[0])); WBG.inputs['Color'].default_value = c; WBG.inputs['Strength'].default_value = h[2]*0.55
    s = L['sun']; KEY.data.energy = s[0]*1.7; KEY.data.color = B.hexc(hx(s[1]))[:3]; KEY.rotation_quaternion = (-J(s[2])).to_track_quat('-Z', 'Y')
    r = L['rim']; RIMD.energy = r[0]*420; RIMD.color = B.hexc(hx(r[1]))[:3]; RIM.location = J(r[2]); RIM.rotation_quaternion = (-J(r[2])+Vector((0, 0, 2.5))).to_track_quat('-Z', 'Y')
    lp = L.get('lamp'); LAMPD.energy = lp[0]*7 if lp else 0
    if lp: LAMPD.color = B.hexc(hx(lp[1]))[:3]; LAMP.location = J(lp[2])
def apply(f):
    t = (f-1)/FPS; i = 0
    while i < len(T0S)-1 and t >= T0S[i+1]: i += 1
    s = D['shots'][i]; lt = t-s['t0']; u = min(lt/max(s['t1']-s['t0'], 0.01), 1)
    if STATE['shot'] != i:
        if STATE['set'] != s['set']:
            for n, o in SETS.items(): vis(o, n == s['set'])
            STATE['set'] = s['set']
        STATE['shot'] = i
    apply_light(s.get('light') or 'warm', s); fx = s.get('fx') or {}
    spk = speaking(t); anger = None
    for nm, ch in CH.items():
        a = (s.get('ch') or {}).get(nm)
        if not a:
            if ch['vis']: vis(ch['objs'], False); ch['vis'] = False
            continue
        if not ch['vis']: vis(ch['objs'], True); ch['vis'] = True
        p0 = a.get('p') or [0, 0, 0]; mv = a.get('mv') or [0, 0, 0]; pos = [p0[k]+mv[k]*u for k in range(3)]; ry = a.get('ry', 0); tr = a.get('tr')
        if tr:
            if tr.get('p'): pos = trk(tr['p'], lt, a.get('lin'))
            if tr.get('ry'): ry = trk(tr['ry'], lt, a.get('lin'))[0]
        pos = list(pos); pos[0] += (noise(t, 45)*a['jit'] if a.get('jit') else 0); ch['root'].location = J(pos); ch['root'].rotation_euler = (0, 0, math.radians(ry+a.get('spin', 0)*lt))
        P = pose_at(a.get('pose', 'idle'), lt+a.get('ph', 0), a.get('opt') or {}); S = ch['S']
        for j in ('armL', 'armR', 'legL', 'legR', 'head'): eul(ch[j], P[j])
        eul(ch['body'], P['bodyR']); bp = P['bodyP']; ch['body'].location = Vector((bp[0], -bp[2], bp[1]))/S
        for k, (ob, base) in enumerate(ch['sway']): ob.rotation_euler[1] = base+math.sin(t*3.1+k)*0.07
        fcs = parse_face(a.get('face')); j = 0
        while j < len(fcs)-1 and lt >= fcs[j+1][0]: j += 1
        _, e, m, ex = fcs[j]
        if a.get('talk') and spk: tm = a.get('tm') or ['open', 'flat']; m = tm[0] if int(t*11) % 2 else tm[1]
        F = FACES.get(nm)
        if F and ch['facemat']:
            idx = F['idx'].get(key(spec_of(ch['def'], e, m, ex)))
            if idx: B.set_face(ch, idx, F['cols'], F['rows'])
        rd0 = a.get('red'); rd = (trk(rd0, lt)[0] if isinstance(rd0, list) else (rd0 or 0)); pl = ex.get('pale', 0)
        col = B.hexc(hx(ch['skin']))[:3]
        if rd: col = lerpc(col, RED[:3], rd)[:3]
        if pl: col = lerpc(col, PALE[:3], pl)[:3]
        ch['skinmat'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = tuple(col)+(1.0,)
        if a.get('anger'): anger = ch
    for nm, (objs, root) in PR.items():
        a = (s.get('pr') or {}).get(nm)
        if not a: vis(objs, False); continue
        vis(objs, True); p = a.get('p') or [0, 0, 0]; mv = a.get('mv') or [0, 0, 0]; pos = [p[k]+mv[k]*u for k in range(3)]; rx = a.get('rx', 0); ry = a.get('ry', 0); rz = a.get('rz', 0); tr = a.get('tr')
        if tr:
            if tr.get('p'): pos = trk(tr['p'], lt, a.get('lin'))
            if tr.get('rx'): rx = trk(tr['rx'], lt)[0]
            if tr.get('ry'): ry = trk(tr['ry'], lt)[0]
            if tr.get('rz'): rz = trk(tr['rz'], lt)[0]
        root.rotation_mode = 'YZX'; root.location = J(pos); root.rotation_euler = (math.radians(rx), -math.radians(rz+a.get('rzs', 0)*lt), math.radians(ry+a.get('spin', 0)*lt)); sc_ = a.get('s', 1); root.scale = (sc_, sc_, sc_)
    cm = s['cam']; p = cm['p']; l = cm['l']; mv = cm.get('mv') or [(l[k]-p[k])*0.07 for k in range(3)]; lmv = cm.get('lmv') or [0, 0, 0]
    sh = (cm.get('shake', 0))*max(0, 1-lt*cm.get('decay', 1.2))+0.012; e = u*u*(3-2*u)*0.4+u*0.6
    cp = [p[0]+mv[0]*e+noise(t, 30)*sh, p[1]+mv[1]*e+noise(t+9, 28)*sh, p[2]+mv[2]*e+noise(t+19, 26)*sh]; lp_ = [l[0]+lmv[0]*e, l[1]+lmv[1]*e, l[2]+lmv[2]*e]
    cv = J(cp); lv = J(lp_); d = lv-cv; q = d.to_track_quat('-Z', 'Y'); roll = math.radians(cm.get('roll', 0)+noise(t+4, 20)*sh*2); q = Quaternion(d.normalized(), roll)@q
    cam.location = cv; cam.rotation_quaternion = q; fov = cm.get('fov', 68)+cm.get('fovmv', 0)*e; cam.data.lens = 12/math.tan(math.radians(fov)/2); cam.data.dof.focus_distance = max(d.length, 0.5)
    fl = 0.0
    for ft in fx.get('flash', []):
        dd = lt-ft
        if 0 <= dd < 0.3: fl = max(fl, 1-dd/0.3)
    FLASH.inputs['Fac'].default_value = fl; LINES.inputs['Fac'].default_value = (1.0 if fx.get('lines') and lt < 1.1 else 0.0)*(max(0.0, 1-max(0, lt-0.8)/0.3) if fx.get('lines') else 0)
    VEIN.hide_render = anger is None
    if anger:
        hp = anger['head'].matrix_world.translation; qr = cam.rotation_quaternion; right = qr@Vector((1, 0, 0)); up = qr@Vector((0, 1, 0)); sc2 = 0.5*(1+0.18*math.sin(t*22))
        VEIN.location = hp+right*0.75*anger['S']*1.2+up*0.8*anger['S']*1.4+(cv-hp).normalized()*0.8; VEIN.rotation_quaternion = qr; VEIN.scale = (sc2, sc2, sc2)
    BURST.hide_render = True
    for im in s.get('impact') or []:
        dd = lt-im['t']
        if 0 <= dd < 0.24: BURST.hide_render = False; BURST.location = J(im['p']); BURST.rotation_quaternion = cam.rotation_quaternion; k = im.get('s', 1)*(0.7+dd*7)*0.7; BURST.scale = (k, k, k)
    for k, z in enumerate(ZS):
        z.hide_render = not (s.get('snore') and CH['bob']['vis'] and not s.get('snoreFx') is False)
        if not z.hide_render:
            hp = CH['bob']['head'].matrix_world.translation; ph = ((t*0.9+k/3) % 1); qr = cam.rotation_quaternion; right = qr@Vector((1, 0, 0)); up = qr@Vector((0, 1, 0))
            z.location = hp+right*(0.7+ph*0.5)+up*(0.5+ph*1.3); z.rotation_quaternion = qr; z.scale = (0.3+ph*0.5,)*3
def on_frame(scene, *a):
    f = scene.frame_current
    if f % 30 == 1: print('frame', f, time.strftime('%H:%M:%S'), flush=True)
    apply(f)
bpy.app.handlers.frame_change_pre.clear(); bpy.app.handlers.frame_change_pre.append(on_frame)
frames = E('FRAMES')
if frames:
    for f in [int(x) for x in frames.split(',')]:
        sc.frame_set(f); sc.render.filepath = os.path.join(OUT, 'still_%05d.png' % f); t0 = time.time(); bpy.ops.render.render(write_still=True); print('still', f, round(time.time()-t0, 1), 's', flush=True)
else:
    F0 = int(E('FRAME_START', '1')); F1 = int(E('FRAME_END', str(int(round(D['shots'][-1]['t1']*FPS)))))
    sc.frame_start = F0; sc.frame_end = F1; sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True); print('done', F0, F1, flush=True)
