# Reference style pass (night, moonlit, lantern bokeh, fireflies, rim light, strong bloom, chromatic aberration). exec'd inside story.py globals.
import random, math, bmesh
from mathutils import Vector
for m in bpy.data.materials:
    if m.name.startswith('m_fff0c8') or m.name.startswith('m_cfe8ff'):
        b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.45, 0.6, 1.0, 1); b.inputs['Emission Color'].default_value = (0.45, 0.6, 1.0, 1); b.inputs['Emission Strength'].default_value = 5.0
_nt = sc.node_tree
for n in _nt.nodes:
    if n.bl_idname == 'CompositorNodeGlare': n.threshold = 0.65; n.size = 8; n.mix = -0.1
    if n.bl_idname == 'CompositorNodeColorBalance': n.lift = (0.92, 0.96, 1.12); n.gain = (1.1, 1.0, 0.88)
_cb = [n for n in _nt.nodes if n.bl_idname == 'CompositorNodeColorBalance'][0]
_ld = _nt.nodes.new('CompositorNodeLensdist'); _ld.inputs['Dispersion'].default_value = 0.012; _ld.inputs['Distort'].default_value = 0.0
for _l in [l for l in _nt.links if l.from_node == _cb]:
    _to = _l.to_socket; _nt.links.remove(_l); _nt.links.new(_ld.outputs['Image'], _to)
_nt.links.new(_cb.outputs['Image'], _ld.inputs['Image'])
def _emit(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree
    for n in list(t.nodes): t.nodes.remove(n)
    o = t.nodes.new('ShaderNodeOutputMaterial'); e = t.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = col; e.inputs['Strength'].default_value = strength; t.links.new(e.outputs[0], o.inputs[0]); return m
_bm = bmesh.new(); bmesh.ops.create_icosphere(_bm, subdivisions=1, radius=1.0); _me = bpy.data.meshes.new('spk'); _bm.to_mesh(_me); _bm.free(); _me.materials.append(_emit('spark', (1.0, 0.9, 0.6, 1), 25.0))
_rnd = random.Random(11); SPK = []
for _i in range(70):
    _o = bpy.data.objects.new('spk%d' % _i, _me); B.link(_o); _s = _rnd.uniform(0.025, 0.06); _o.scale = (_s, _s, _s); SPK.append((_o, (_rnd.uniform(-7, 7), _rnd.uniform(-3, 7), _rnd.uniform(0.4, 6.5)), _rnd.uniform(0, 6.28)))
_bk = _emit('bokeh', (1.0, 0.7, 0.35, 1), 40.0); _bme = bpy.data.meshes.new('bok'); _b2 = bmesh.new(); bmesh.ops.create_icosphere(_b2, subdivisions=2, radius=1.0); _b2.to_mesh(_bme); _b2.free(); _bme.materials.append(_bk)
for _i in range(8):
    _o = bpy.data.objects.new('bok%d' % _i, _bme); B.link(_o); _s = _rnd.uniform(0.12, 0.2); _o.scale = (_s, _s, _s); _o.location = (-9+_i*2.6+_rnd.uniform(-0.5, 0.5), 8.6, _rnd.uniform(2.0, 5.0))
TONE = {'warm': ((0.35, 0.75, 1.0), 1300), 'lamp': ((0.55, 0.4, 1.0), 1200), 'rage': ((1.0, 0.2, 0.35), 1500), 'cool': ((0.4, 0.9, 1.0), 1000), 'lobby': ((0.6, 0.8, 1.0), 1000)}
def style_frame(scene, *a):
    t = (scene.frame_current-1)/FPS; s = D['shots'][max(STATE['shot'], 0)]; col, en = TONE.get(s.get('light') or 'warm', TONE['warm'])
    WBG.inputs['Color'].default_value = (0.04, 0.07, 0.2, 1); WBG.inputs['Strength'].default_value = 0.6
    KEY.data.energy = 0.8; KEY.data.color = (0.55, 0.65, 1.0); RIMD.color = col; RIMD.energy = en
    fwd = cam.rotation_quaternion@Vector((0, 0, -1)); tp = cam.location+fwd*cam.data.dof.focus_distance
    LAMPD.energy = 520; LAMPD.color = (1.0, 0.72, 0.42); LAMPD.shadow_soft_size = 0.6; LAMP.location = tp+(cam.location-tp).normalized()*1.3+Vector((0.6, 0, 0.7))
    cam.data.dof.aperture_fstop = 1.5
    for (o, (x, y, z), ph) in SPK: o.location = (x+math.sin(t*0.6+ph)*0.3, y+math.cos(t*0.5+ph)*0.25, z+math.sin(t*0.9+ph*1.7)*0.3)
bpy.app.handlers.frame_change_pre.append(style_frame)
