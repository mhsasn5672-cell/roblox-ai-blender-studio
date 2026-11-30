"""Final audio: voice (assets/voiceover.mp3) + synthesized SFX on every cut/impact + low-end music bed (ducked 3.5 dB under voice) -> loudnorm -14 LUFS.
usage: audio_mix.py story_data.json out.wav [voice.mp3] [bed.mp3]"""
import json, os, subprocess, sys, numpy as np
SR = 44100; R = np.random.RandomState(7)
D = json.load(open(sys.argv[1])); OUT = sys.argv[2]; VOICE = sys.argv[3] if len(sys.argv) > 3 else ''; BED = sys.argv[4] if len(sys.argv) > 4 else ''
DUR = D['shots'][-1]['t1']+0.25; N = int(DUR*SR)
def load(p):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout; return np.frombuffer(raw, np.float32).copy()
def T(d): return np.arange(int(d*SR))/SR
def lp(x, a):
    y = np.empty_like(x); s = 0.0
    for i in range(len(x)): s += (x[i]-s)*(a if np.isscalar(a) else a[i]); y[i] = s
    return y
def sweep(f0, f1, d, k=6): t = T(d); f = f0*(f1/f0)**(t/d); return np.sin(2*np.pi*np.cumsum(f)/SR)
def dec(d, k): return np.exp(-T(d)*k)
def whoosh(d=0.5): t = T(d); n = R.randn(len(t)); e = np.sin(np.pi*np.clip(t/d, 0, 1))**1.5; a = np.linspace(0.02, 0.5, len(t)); return lp(n, a)*e*3.0
def thud(d=0.55): return (sweep(150, 42, d)*dec(d, 7)+lp(R.randn(int(d*SR)), 0.08)*dec(d, 30)*1.2)*0.9
def boom(d=1.1): return (sweep(95, 28, d)*dec(d, 3.5)+lp(R.randn(int(d*SR)), 0.03)*dec(d, 4)*0.9)
def bonk(d=0.3): t = T(d); return (np.sin(2*np.pi*260*t)+0.6*np.sin(2*np.pi*392*t))*dec(d, 22)*0.6
def ding(d=1.0): t = T(d); return (np.sin(2*np.pi*1318*t)+0.4*np.sin(2*np.pi*2637*t)+0.2*np.sin(2*np.pi*3951*t))*dec(d, 4.5)*0.45
def pop(d=0.14): return (sweep(900, 180, d)*dec(d, 38)+R.randn(int(d*SR))*dec(d, 120)*0.3)*0.8
def gasp(d=0.5): t = T(d); n = lp(R.randn(len(t)), 0.25)-lp(R.randn(len(t)), 0.02); return n*np.sin(np.pi*np.clip(t/d, 0, 1))**2*3.5
def rise(d=0.9): t = T(d); return (sweep(220, 1500, d)*np.clip(t/d, 0, 1)**2*(1-np.clip((t-d*0.9)/(d*0.1), 0, 1))*0.45)
def foot(d=1.5):
    y = np.zeros(int(d*SR))
    for k in range(6):
        s = int(k*0.24*SR); h = thud(0.18)*0.5; y[s:s+len(h)] += h[:len(y)-s]
    return y
def door(d=0.6): y = thud(d)*0.9; c = R.randn(int(0.04*SR))*dec(0.04, 90); y[int(0.2*SR):int(0.2*SR)+len(c)] += c*0.7; return y
def cashier(d=0.9): t = T(d); a = np.sin(2*np.pi*2093*t)*dec(d, 7); b = np.sin(2*np.pi*3136*t)*dec(d, 7); y = a*0.4; s = int(0.12*SR); y[s:] += b[:len(y)-s]*0.4; return y
def crickets(d=1.3): t = T(d); return np.sin(2*np.pi*4300*t)*(0.5+0.5*np.sign(np.sin(2*np.pi*28*t)))*(np.sin(2*np.pi*3.5*t) > -0.2)*0.12
def rimshot(d=0.8):
    y = np.zeros(int(d*SR))
    for s0, g in ((0.0, 1.0), (0.16, 0.9), (0.34, 1.0)):
        h = (R.randn(int(0.16*SR))-lp(R.randn(int(0.16*SR)), 0.1))*dec(0.16, 28)*g*0.6; s = int(s0*SR); y[s:s+len(h)] += h
    return y
SFX = dict(whoosh=whoosh, thud=thud, boom=boom, bonk=bonk, ding=ding, pop=pop, gasp=gasp, rise=rise, footsteps=foot, door=door, cashier=cashier, crickets=crickets, rimshot=rimshot)
def add(buf, x, t, g_db=0.0):
    s = int(t*SR)
    if s < 0 or s >= len(buf): return
    x = x[:len(buf)-s]*10**(g_db/20); buf[s:s+len(x)] += x
sfx = np.zeros(N, np.float32)
for i, s in enumerate(D['shots']):
    names = set(c[1] for c in (s.get('sfx') or []))
    for lt, nm, g in (s.get('sfx') or []): add(sfx, SFX.get(nm, pop)(), s['t0']+lt, -5+g)
    if i > 0 and not any(c[0] < 0.2 for c in (s.get('sfx') or [])): add(sfx, whoosh(0.28), s['t0']-0.05, -15)
    for im in (s.get('impact') or []): add(sfx, thud(0.4), s['t0']+im['t'], -6)
    if (s.get('fx') or {}).get('flash'): add(sfx, whoosh(0.5), s['t0']-0.12, -2)
voice = np.zeros(N, np.float32)
if VOICE and os.path.exists(VOICE): v = load(VOICE); voice[:min(N, len(v))] = v[:N]
else: print('WARNING: no voiceover file, rendering without voice')
vp = np.abs(voice); k = int(0.05*SR); env = np.convolve(vp, np.ones(k)/k, 'same'); thr = max(env.max()*0.06, 1e-4); act = (env > thr).astype(np.float32)
sm = np.empty_like(act); a = 0.0
for i in range(len(act)): a += (act[i]-a)*(0.0008 if act[i] > a else 0.00012); sm[i] = a
if BED and os.path.exists(BED):
    b = load(BED); b = np.tile(b, int(np.ceil(N/len(b))))[:N]; b = b/(np.sqrt((b**2).mean())+1e-9)
else:
    t = np.arange(N)/SR; roots = [98.0, 110.0, 123.47, 130.81]; seg = 2.0; b = np.zeros(N)
    for i in range(int(np.ceil(DUR/seg))):
        f = roots[i % 4]; s0 = int(i*seg*SR); s1 = min(N, int((i+1)*seg*SR+0.4*SR)); tt = t[s0:s1]-i*seg
        w = np.sin(2*np.pi*f*tt)+0.5*np.sin(2*np.pi*2*f*tt)+0.25*np.sin(2*np.pi*3*f*tt)+0.12*np.sin(2*np.pi*1.5*f*2*tt)
        e = np.clip(tt/0.25, 0, 1)*np.clip((seg+0.4-tt)/0.4, 0, 1); b[s0:s1] += w*e
    pulse = 0.7+0.3*np.sin(2*np.pi*2.0*t)**2; b = b*pulse; b = b/(np.sqrt((b**2).mean())+1e-9)
vrms = np.sqrt((voice[act > 0.5]**2).mean()) if (act > 0.5).any() else 0.1
bed = b*vrms*10**(-24/20)*(1-(1-10**(-3.5/20))*sm)
mix = voice+sfx*vrms*1.0+bed
mix = np.tanh(mix*1.05)/np.tanh(1.05)
tmp = OUT+'.raw.wav'; import wave
with wave.open(tmp, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1)*32767).astype(np.int16).tobytes())
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=7,alimiter=limit=0.86:level=disabled', '-ar', '44100', '-ac', '2', OUT])
print('audio mixed', round(DUR, 2), 's', len([1 for s in D['shots'] for _ in (s.get('sfx') or [])]), 'sfx')
