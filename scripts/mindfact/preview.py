"""Preview: renders a few test stills (EEVEE or Cycles) and logs the time per frame."""
import bpy, os, sys, time, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blib as B
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEN = os.environ.get('GEN', os.path.join(ROOT, 'assets_gen')); OUT = os.environ.get('OUT', os.path.join(ROOT, 'output', 'preview'))
ENGINE = os.environ.get('ENGINE', 'EEVEE').upper(); W = int(os.environ.get('RW', '540')); H = int(os.environ.get('RH', '960')); SAMPLES = int(os.environ.get('SAMPLES', '24'))
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.resolution_x = W; sc.render.resolution_y = H; sc.render.resolution_percentage = 100
faces = json.load(open(os.path.join(GEN, 'faces.json')))
B.reading_room(GEN)
F = faces['madison']
mad = B.build_char('mad', dict(skin='#f6d3b0', shirt='#e65aa6', pants='#4a3a6a', hair='twin', hairC='#d8d8f2', shoes='#ffffff'), F)
hero = B.build_char('hero', dict(skin='#e8b894', shirt='#3b6fd6', pants='#2a2f45', hair='spiky', hairC='#1a1a1a', sleeves='long', shoes='#f2f2f2'), F)
sp0 = {"eyes": "anime_angry", "iris0": "#5a2a8a", "iris1": "#e08aff", "mouth": "teeth"}
B.set_face(mad, F['idx'][json.dumps(sp0, sort_keys=True)], F['cols'], F['rows'])
B.set_face(hero, F['idx'][json.dumps({"eyes": "wide", "mouth": "o", "sweat": True}, sort_keys=True)], F['cols'], F['rows'])
mad['root'].location = (-1.6, 0, 0); mad['root'].rotation_euler = (0, 0, 0.4); hero['root'].location = (1.4, -0.4, 0); hero['root'].rotation_euler = (0, 0, -0.5)
mad['armL'].rotation_euler = (-1.7, 0, 0.1); mad['armR'].rotation_euler = (-1.7, 0, -0.1)
hero['armL'].rotation_euler = (-2.9, 0, 0.3); hero['armR'].rotation_euler = (-2.9, 0, -0.3)
w = bpy.data.worlds.new('W'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.35, 0.4, 0.55, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6; sc.world = w
B.sun('Key', 5.0, (1.0, 0.76, 0.5), (math.radians(55), 0, math.radians(35)), 4)
cam, tgt = B.setup_camera(sc, 46); tgt.location = (0, 0, 2.6); B.area('Rim', 600, (0.4, 0.7, 1.0), (4, 5, 4), 3, tgt)
cam.data.dof.aperture_fstop = 2.0; cam.data.shift_y = -0.09
B.compositor(sc, glare=(ENGINE != 'CYCLES'))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
if ENGINE == 'CYCLES': sc.render.engine = 'CYCLES'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
else:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples = SAMPLES
    for a, v in (('use_raytracing', False), ('use_shadows', True)):
        if hasattr(sc.eevee, a): setattr(sc.eevee, a, v)
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 92
log = open(os.path.join(OUT, 'log_%s.txt' % ENGINE), 'w'); log.write('blender %s engine %s %dx%d samples %d\n' % (bpy.app.version_string, ENGINE, W, H, SAMPLES)); log.flush()
for i, (loc, tl) in enumerate([((0.0, -8.5, 3.0), (0, 0, 2.6)), ((-1.0, -4.4, 3.0), (-1.6, 0, 2.9))]):
    cam.location = loc; tgt.location = tl; sc.render.filepath = os.path.join(OUT, 'shot%d_%s.jpg' % (i, ENGINE)); t0 = time.time(); bpy.ops.render.render(write_still=True); dt = time.time()-t0
    log.write('shot %d: %.1fs\n' % (i, dt)); log.flush(); print('shot', i, dt)
log.close()
