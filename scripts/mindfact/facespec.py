"""Pure-python face spec helpers shared by asset prep (Pillow) and Blender."""
import json
SKIP = {'red', 'pale'}
def spec_of(chardef, eyes, mouth, extra=None):
    sp = {'eyes': eyes, 'mouth': mouth}
    for k, v in (extra or {}).items():
        if k not in SKIP: sp[k] = v
    if chardef.get('blush'): sp['blush'] = True
    if 'glasses' in chardef.get('extras', []): sp['glasses'] = True
    if chardef.get('stache'): sp['stache'] = True; sp['stacheC'] = chardef.get('stacheC', '#3a2515')
    return sp
def key(sp): return json.dumps({k: v for k, v in sorted(sp.items())}, sort_keys=True)
def parse_face(f):
    """-> list of (t, eyes, mouth, extra) keyframes (static face => single entry at t=0)"""
    if not f: return [(0, 'normal', 'smile', {})]
    if isinstance(f[0], list): return [(k[0], k[1], k[2], (k[3] if len(k) > 3 else {})) for k in f]
    return [(0, f[0], f[1], (f[2] if len(f) > 2 else {}))]
