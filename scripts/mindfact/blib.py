"""Blender helpers: Roblox-style rounded characters, library sets, lights, camera, compositor."""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix
S0 = 0.55
def lin(c): return c/12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4
def hexc(h, a=1.0):
    h = h.lstrip('#'); r, g, b = (int(h[i:i+2], 16)/255 for i in (0, 2, 4)); return (lin(r), lin(g), lin(b), a)
_m = {}
def mat(hexs, rough=0.5, coat=0.0, sss=0.0, unique=False, emit=0.0):
    key = (hexs, rough, coat, sss, emit)
    if not unique and key in _m: return _m[key]
    m = bpy.data.materials.new('m_'+hexs.lstrip('#')); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = hexc(hexs); b.inputs['Roughness'].default_value = rough
    if coat: b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = 0.15
    if sss: b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (1.0, 0.4, 0.25)
    if emit: b.inputs['Emission Color'].default_value = hexc(hexs); b.inputs['Emission Strength'].default_value = emit
    m.diffuse_color = hexc(hexs)
    if not unique: _m[key] = m
    return m
def tex_mat(path, scale=(1, 1), rough=0.8):
    m = bpy.data.materials.new('t_'+os.path.basename(path)); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path); mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord')
    mp.inputs['Scale'].default_value = (scale[0], scale[1], 1); nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough; return m
def link(ob): bpy.context.scene.collection.objects.link(ob); return ob
def empty(name, parent=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None); e.empty_display_size = 0.2; link(e); e.parent = parent; e.location = loc; return e
def rbox(name, size, loc, m, bevel=0.12, seg=3, parent=None, rot=(0, 0, 0), smooth=True):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    if bevel > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size)*0.48), segments=seg, profile=0.7, affect='EDGES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth: me.shade_smooth()
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(m); ob.location = loc; ob.rotation_euler = rot; link(ob); ob.parent = parent; return ob
def dome(name, r, loc, sc, rot, m, parent):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.02], context='VERTS')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth()
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(m); ob.location = loc; ob.scale = sc; ob.rotation_euler = rot; link(ob); ob.parent = parent; return ob
def sphere(name, r, loc, m, parent=None):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=r); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth()
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(m); ob.location = loc; link(ob); ob.parent = parent; return ob
def face_mat(name, atlas, rows_cols):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfPrincipled'); t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(atlas); t.extension = 'CLIP'; t.interpolation = 'Linear'
    mp = nt.nodes.new('ShaderNodeMapping'); mp.name = 'FaceMap'; tc = nt.nodes.new('ShaderNodeTexCoord')
    cols, rows = rows_cols; mp.inputs['Scale'].default_value = (1/cols, 1/rows, 1)
    nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], b.inputs['Alpha']); b.inputs['Roughness'].default_value = 0.55
    nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    try: m.surface_render_method = 'DITHERED'
    except Exception: pass
    m.blend_method = 'HASHED'; return m
def set_face(char, tile, cols, rows, frame=None):
    mp = char['facemat'].node_tree.nodes['FaceMap']; i, j = tile
    mp.inputs['Location'].default_value = (i/cols, (rows-1-j)/rows, 0)
    if frame is not None: mp.inputs['Location'].keyframe_insert('default_value', frame=frame)
def build_char(name, sp, atlas=None):
    S = S0*sp.get('size', 1); root = empty(name+'_root'); root.scale = (S, S, S); body = empty(name+'_body', root)
    skin = sp['skin']; shirt = sp['shirt']; pants = sp['pants']; sh = mat(shirt, 0.6, sss=0.05); sk = mat(skin, 0.5, sss=0.25); pt = mat(pants, 0.6)
    skm = mat(skin, 0.45, sss=0.3, unique=True)
    torso = rbox(name+'_torso', (2, 1, 2), (0, 0, 3), sh, 0.14, parent=body)
    arms = []
    for sx, nm in ((-1, 'L'), (1, 'R')):
        a = empty(f'{name}_arm{nm}', body, (sx*1.52, 0, 3.92))
        if sp.get('sleeves') == 'long': rbox('s', (1, 1, 1.75), (0, 0, -0.88), mat(sp.get('sleeveC', shirt), 0.6), 0.22, parent=a); rbox('h', (0.98, 0.98, 0.45), (0, 0, -1.78), sk, 0.2, parent=a)
        else: rbox('s', (1, 1, 1.1), (0, 0, -0.55), sh, 0.22, parent=a); rbox('h', (0.98, 0.98, 1.05), (0, 0, -1.47), sk, 0.22, parent=a)
        arms.append(a)
    legs = []
    for sx, nm in ((-0.5, 'L'), (0.5, 'R')):
        l = empty(f'{name}_leg{nm}', body, (sx, 0, 2)); rbox('l', (1, 1, 2), (0, 0, -1), pt, 0.2, parent=l); rbox('shoe', (1.04, 1.2, 0.5), (0, -0.08, -1.78), mat(sp.get('shoes', '#222222'), 0.5), 0.2, parent=l); legs.append(l)
    head = empty(name+'_head', body, (0, 0, 4.62)); rbox('headm', (1.34, 1.28, 1.28), (0, 0, 0), skm, 0.46, 4, parent=head)
    fm = None; fo = None
    if atlas:
        fm = face_mat(name+'_face', atlas['png'], (atlas['cols'], atlas['rows']))
        bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5); bmesh.ops.transform(bm, matrix=Matrix.Diagonal((1.3, 1.25, 1, 1)), verts=bm.verts)
        uv = bm.loops.layers.uv.new('UVMap')
        for f in bm.faces:
            for lp in f.loops: lp[uv].uv = (lp.vert.co.x/1.3+0.5, lp.vert.co.y/1.25+0.5)
        me = bpy.data.meshes.new(name+'_facem'); bm.to_mesh(me); bm.free(); fo = bpy.data.objects.new(name+'_face', me); fo.data.materials.append(fm)
        fo.location = (0, -0.652, 0); fo.rotation_euler = (math.pi/2, 0, 0); link(fo); fo.parent = head
    hc = sp.get('hairC', '#222222'); hm = mat(hc, 0.28, coat=0.8); hs = sp.get('hair', 'short'); sway = []
    def cap(rad=0.8, rx=-0.4): dome(name+'_cap', rad, (0, 0.06, 0.1), (1.03, 1.1, 0.95), (rx, 0, 0), hm, head); rbox('back', (1.4, 0.4, 1.0), (0, 0.6, -0.02), hm, 0.16, parent=head)
    def fringe():
        for sx in (-1, 1): rbox('fr', (0.72, 0.46, 0.2), (sx*0.32, -0.56, 0.52), hm, 0.07, parent=head, rot=(0.2, sx*0.45, 0))
    if hs in ('short', 'spiky', 'bangs'): cap(0.78, -0.35); fringe()
    if hs == 'spiky':
        for i in range(6):
            bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.26, radius2=0.0, depth=0.8); me = bpy.data.meshes.new('sp'); bm.to_mesh(me); bm.free()
            ob = bpy.data.objects.new('spike', me); ob.data.materials.append(hm); ob.location = (-0.55+i*0.22, 0.05-(i % 2)*0.2, 0.82); ob.rotation_euler = (0, (i-2.5)*0.22, 0); link(ob); ob.parent = head
    if hs == 'twin':
        cap(0.8, -0.4); fringe()
        for sx in (-1, 1):
            rbox('lock', (0.3, 0.5, 1.1), (sx*0.74, -0.3, 0.0), hm, 0.12, parent=head)
            pt_ = rbox('pig', (0.5, 0.5, 1.9), (sx*1.05, 0.35, -0.95), hm, 0.22, parent=head, rot=(0, sx*0.2, 0)); sway.append((pt_, sx*0.2)); sphere('tie', 0.16, (sx*0.95, 0.3, 0.15), mat('#ff3a5a', 0.4), head)
    if hs == 'bun':
        cap(0.78, -0.3); fringe(); b = sphere('bun', 0.4, (0, 0.3, 0.95), hm, head); sway.append((b, 0))
    if hs == 'beanie':
        dome(name+'_beanie', 0.78, (0, 0, 0.08), (1.02, 1.08, 0.95), (-0.1, 0, 0), mat(hc, 0.7), head); rbox('cuff', (1.5, 1.5, 0.24), (0, 0, 0.3), mat(sp.get('hat2', '#444444'), 0.7), 0.1, parent=head)
    return dict(name=name, root=root, body=body, torso=torso, armL=arms[0], armR=arms[1], legL=legs[0], legR=legs[1], head=head, skinmat=skm, facemat=fm, face=fo, sway=sway, skin=skin, S=S)
BC = ['#c0392b', '#2e86c1', '#27ae60', '#f1c40f', '#8e44ad', '#e67e22', '#16a085', '#e8e0d0', '#34495e', '#d35400', '#7fb3d5', '#f5b7b1']
def bookcase(x, y, w, h, rz=0, seed=1, d=1.2, rows=5):
    rnd = random.Random(seed); wood = mat('#7a4a26', 0.6); wood2 = mat('#8a5a30', 0.6); t = 0.14
    root = empty(f'case_{seed}', None, (x, y, 0)); root.rotation_euler = (0, 0, rz)
    rbox('l', (t, d, h), (-w/2+t/2, 0, h/2), wood, 0.03, 1, root); rbox('r', (t, d, h), (w/2-t/2, 0, h/2), wood, 0.03, 1, root); rbox('b', (w, 0.1, h), (0, d/2-0.05, h/2), mat('#5e3a1c', 0.7), 0, 1, root); rbox('t', (w, d, t), (0, 0, h-t/2), wood, 0.03, 1, root)
    rh = (h-t)/rows
    for r in range(rows): rbox('sh', (w-2*t, d, t), (0, 0, t+r*rh-t/2), wood2, 0.02, 1, root)
    bm = bmesh.new(); col = bm.loops.layers.color.new('Col')
    for r in range(rows):
        z0 = t+r*rh; xx = -w/2+t+0.06; k = 0
        while xx < w/2-t-0.16:
            bw = 0.1+rnd.random()*0.16; bh = (rh-t)*(0.6+rnd.random()*0.36)
            if rnd.random() < 0.07: xx += 0.35; continue
            c = hexc(BC[rnd.randrange(len(BC))]); res = bmesh.ops.create_cube(bm, size=1.0)
            for v in res['verts']: v.co.x = v.co.x*bw+xx+bw/2; v.co.y = v.co.y*d*0.8; v.co.z = v.co.z*bh+z0+t/2+bh/2
            for v in res['verts']:
                for lp in v.link_loops: lp[col] = c
            xx += bw+0.012; k += 1
    me = bpy.data.meshes.new(f'books_{seed}'); bm.to_mesh(me); bm.free(); me.shade_smooth()
    m = bpy.data.materials.new('bookm'); m.use_nodes = True; nt = m.node_tree; a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'Col'; nt.links.new(a.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color']); nt.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.7
    ob = bpy.data.objects.new(f'books_{seed}', me); ob.data.materials.append(m); link(ob); ob.parent = root; return root
def plane(name, size, loc, m, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5); bmesh.ops.transform(bm, matrix=Matrix.Diagonal((size[0], size[1], 1, 1)), verts=bm.verts)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for lp in f.loops: lp[uv].uv = ((lp.vert.co.x/size[0]+0.5)*size[0]/4, (lp.vert.co.y/size[1]+0.5)*size[1]/4)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); ob.data.materials.append(m); ob.location = loc; ob.rotation_euler = rot; link(ob); return ob
def reading_room(gen):
    wood = tex_mat(os.path.join(gen, 'wood.png')); wall = tex_mat(os.path.join(gen, 'wall.png')); carpet = tex_mat(os.path.join(gen, 'carpet.png'))
    plane('floor', (30, 26), (0, 1, 0), wood); plane('rug', (9, 6.5), (0, -0.4, 0.02), carpet)
    plane('back', (30, 11), (0, 10, 5.5), wall, (math.pi/2, 0, 0)); plane('left', (26, 11), (-14, 1, 5.5), wall, (math.pi/2, 0, math.pi/2)); plane('right', (26, 11), (14, 1, 5.5), wall, (math.pi/2, 0, -math.pi/2))
    plane('ceil', (30, 26), (0, 1, 11), wall, (math.pi, 0, 0))
    for x in (-8, 0, 8):
        win = mat('#fff0c8', 0.5, emit=6.0); rbox('win', (3.2, 0.1, 4.8), (x, 9.7, 5.4), win, 0.02, 1)
        rbox('winf', (3.6, 0.2, 5.2), (x, 9.82, 5.4), mat('#ffffff', 0.5), 0.02, 1)
    bookcase(-13.3, 4, 6, 7.5, math.pi/2, 3); bookcase(-13.3, -2.5, 6, 7.5, math.pi/2, 4); bookcase(13.3, 4, 6, 7.5, -math.pi/2, 5); bookcase(13.3, -2.5, 6, 7.5, -math.pi/2, 6); bookcase(-8, 8.7, 6, 7.5, 0, 7); bookcase(8, 8.7, 6, 7.5, 0, 8)
def sun(name, energy, color, rot, angle=3):
    d = bpy.data.lights.new(name, 'SUN'); d.energy = energy; d.color = color[:3]; d.angle = math.radians(angle); o = bpy.data.objects.new(name, d); o.rotation_euler = rot; link(o); return o
def area(name, energy, color, loc, size, target):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.color = color[:3]; d.size = size; o = bpy.data.objects.new(name, d); o.location = loc; link(o)
    c = o.constraints.new('TRACK_TO'); c.target = target; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'; return o
def setup_camera(scene, fov=50):
    cd = bpy.data.cameras.new('Cam'); cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24; cd.lens = 12/math.tan(math.radians(fov)/2)
    cam = bpy.data.objects.new('Cam', cd); link(cam); tgt = empty('CamTarget'); c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
    cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = 2.2; scene.camera = cam; return cam, tgt
def compositor(scene, glare=True, vignette=0.55):
    scene.use_nodes = True; nt = scene.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    rl = nt.nodes.new('CompositorNodeRLayers'); last = rl.outputs['Image']
    if glare:
        g = nt.nodes.new('CompositorNodeGlare'); g.glare_type = 'FOG_GLOW'; g.quality = 'MEDIUM'; g.threshold = 0.9; g.size = 7; g.mix = -0.55; nt.links.new(last, g.inputs['Image']); last = g.outputs['Image']
    cb = nt.nodes.new('CompositorNodeColorBalance'); cb.correction_method = 'LIFT_GAMMA_GAIN'; cb.lift = (0.98, 0.98, 1.03); cb.gain = (1.04, 1.0, 0.96); nt.links.new(last, cb.inputs['Image']); last = cb.outputs['Image']
    el = nt.nodes.new('CompositorNodeEllipseMask'); el.width = 0.95; el.height = 0.8; el.x = 0.5; el.y = 0.45; bl = nt.nodes.new('CompositorNodeBlur'); bl.size_x = 220; bl.size_y = 220; bl.filter_type = 'FAST_GAUSS'
    nt.links.new(el.outputs['Mask'], bl.inputs['Image']); mx = nt.nodes.new('CompositorNodeMixRGB'); mx.blend_type = 'MULTIPLY'; mx.inputs['Fac'].default_value = vignette
    inv = nt.nodes.new('CompositorNodeMath'); inv.operation = 'MAXIMUM'; inv.inputs[1].default_value = 0.35; nt.links.new(bl.outputs['Image'], inv.inputs[0])
    nt.links.new(last, mx.inputs[1]); nt.links.new(inv.outputs['Value'], mx.inputs[2]); out = nt.nodes.new('CompositorNodeComposite'); nt.links.new(mx.outputs['Image'], out.inputs['Image'])
