"""Caption track (ASS): lowercase bold (reference style), per-speaker colour, emphasis colour on key words, 1-3 words, 65% frame height. usage: make_ass.py story_data.json out.ass"""
import json, sys
D = json.load(open(sys.argv[1])); EM = set(D['emph']); COL = D['spk']; Y = 1248
def bgr(h): h = h.lstrip('#'); return '&H%s%s%s&' % (h[4:6], h[2:4], h[0:2])
groups = []; cur = None
for w in D['words']:
    if not w['c']: continue
    new = (cur is None or cur['sp'] != w['sp'] or cur['s'] != w['s'] or cur['ws'][-1]['p'] or len(cur['ws']) >= 3 or (len(cur['ws']) == 2 and sum(len(x['c']) for x in cur['ws'])+len(w['c']) > 11))
    if new: cur = {'sp': w['sp'], 's': w['s'], 'ws': []}; groups.append(cur)
    cur['ws'].append(w)
def ts(t): h = int(t//3600); m = int(t % 3600//60); s = t % 60; return '%d:%02d:%05.2f' % (h, m, s)
out = ['[Script Info]', 'ScriptType: v4.00+', 'PlayResX: 1080', 'PlayResY: 1920', 'WrapStyle: 2', '', '[V4+ Styles]',
       'Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding',
       'Style: Cap,Poppins ExtraBold,66,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,7,3,5,40,40,40,1', '', '[Events]', 'Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text']
for i, g in enumerate(groups):
    t0 = g['ws'][0]['t0']-0.02; nxt = groups[i+1]['ws'][0]['t0']-0.02 if i+1 < len(groups) else None; t1 = g['ws'][-1]['t1']+0.2
    if nxt is not None and nxt-g['ws'][-1]['t1'] < 0.3: t1 = nxt
    n = sum(len(x['c']) for x in g['ws'])+len(g['ws'])-1; size = int(max(44, min(70, 680/(0.58*max(n, 1)))))
    txt = ' '.join('{\\c%s}%s' % (bgr('#8ff0ff' if x['c'].lower() in EM else COL[g['sp']]), x['c'].lower()) for x in g['ws'])
    out.append('Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,%d)\\fs%d\\fscx118\\fscy118\\t(0,110,\\fscx100\\fscy100)}%s' % (ts(max(t0, 0)), ts(t1), Y, size, txt))
open(sys.argv[2], 'w').write('\n'.join(out)+'\n'); print('captions', len(groups))
