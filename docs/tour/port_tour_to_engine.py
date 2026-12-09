"""Port the guided tour from the reviewed mock into the app's explorer engine.

The director is lifted verbatim out of the built mock (so the app runs the code
that was checked), then rewritten for the engine's conventions: byId/qsa instead
of document lookups, pex- prefixed ids, on() for window listeners so they unbind
on unmount, and the scrim class on the explorer root rather than <body>.
"""
import re, sys

MOCK = 'aopwiki_explorer_story_mock.html'
ENG  = '/home/ladeira/Ponder/frontend/src/explorer/engine.ts'

mock = open(MOCK, encoding='utf-8').read()
eng  = open(ENG, encoding='utf-8', newline='').read()
assert '#pex-story' not in eng and 'guided story tour' not in eng, 'engine already carries the tour'

def sub(s, old, new, n=1):
    assert s.count(old) == n, (old[:70], s.count(old))
    return s.replace(old, new)

# ---------------------------------------------------------------- 1. CSS
CSS = (
 ".pex #pex-playTour{display:inline-flex;align-items:center;gap:6px;border:1px solid #cfd4cd;background:#fff;"
 "color:#1f2328;font:600 12.5px/1 inherit;padding:7px 12px;border-radius:7px;cursor:pointer}\\n"
 ".pex #pex-playTour:hover{background:#f3f5f2;border-color:#9aa49a}\\n"
 ".pex #pex-playTour .tri{font-size:10px}\\n"
 ".pex #pex-scrim{position:fixed;inset:0;background:rgba(24,27,31,.66);opacity:0;pointer-events:none;"
 "transition:opacity .4s ease;z-index:900}\\n"
 ".pex.tour-on #pex-scrim{opacity:1;pointer-events:auto}\\n"
 ".pex.tour-on #pex-stage{position:relative;z-index:950;border-radius:10px;"
 "box-shadow:0 0 0 1px rgba(255,255,255,.22),0 26px 90px rgba(0,0,0,.5)}\\n"
 ".pex.tour-on #pex-modal{background:transparent}\\n"
 ".pex.tour-on #pex-modal.tourpos{justify-content:flex-start;padding-left:3.5vw}\\n"
 ".pex.tour-on #pex-modal.tourpos #pex-mc{max-height:76vh;max-width:min(560px,46vw)}\\n"
 ".pex #pex-story{position:fixed;right:26px;bottom:26px;width:384px;max-width:calc(100vw - 52px);"
 "background:#fff;border-radius:12px;z-index:1200;display:none;overflow:hidden;"
 "box-shadow:0 30px 90px rgba(0,0,0,.42),0 0 0 1px rgba(31,35,40,.1)}\\n"
 ".pex #pex-story.on{display:block}\\n"
 ".pex #pex-story .shead{display:flex;align-items:center;justify-content:space-between;padding:11px 15px 0}\\n"
 ".pex #pex-story .sn{font:600 11px/1 inherit;letter-spacing:.09em;text-transform:uppercase;color:#7d857c}\\n"
 ".pex #pex-story .sx{border:0;background:none;color:#7d857c;font:600 11.5px/1 inherit;cursor:pointer;padding:3px}\\n"
 ".pex #pex-story .sx:hover{color:#1f2328}\\n"
 ".pex #pex-story .skick{padding:8px 15px 0;font:600 12px/1.35 inherit;color:#4f8a3d}\\n"
 ".pex #pex-story .sfig{padding:9px 15px 0;font:700 25px/1.1 inherit;color:#1f2328;letter-spacing:-.015em}\\n"
 ".pex #pex-story h4{margin:7px 15px 0;font:700 15.5px/1.3 inherit;color:#1f2328}\\n"
 ".pex #pex-story p{margin:7px 15px 0;font:400 13.3px/1.58 inherit;color:#3f464c}\\n"
 ".pex #pex-story p.sclose{margin-top:9px;padding-top:9px;border-top:1px solid #eceee9;font-style:italic;color:#1f2328}\\n"
 ".pex #pex-story .sfoot{display:flex;gap:8px;align-items:center;padding:13px 15px 14px}\\n"
 ".pex #pex-story .sfoot button{border:1px solid #cfd4cd;background:#fff;color:#1f2328;font:600 12px/1 inherit;"
 "padding:7px 11px;border-radius:7px;cursor:pointer}\\n"
 ".pex #pex-story .sfoot button:hover{background:#f3f5f2}\\n"
 ".pex #pex-story .sfoot button[disabled]{opacity:.4;cursor:default}\\n"
 ".pex #pex-story .sfoot .srestart{margin-left:auto}\\n"
 ".pex #pex-story .sfoot .snext{background:#1f2328;border-color:#1f2328;color:#fff}\\n"
 ".pex #pex-story .sfoot .snext:hover{background:#000}\\n"
 ".pex #pex-story .sbar{height:3px;background:#eceee9}\\n"
 ".pex #pex-story .sbar i{display:block;height:3px;width:0;background:#4f8a3d}\\n"
 ".pex #pex-helpCard{position:absolute;display:none;z-index:970;background:#fff;border-left:3px solid #8cba6e;"
 "border-radius:9px;padding:9px 13px;font:600 12.5px/1.2 inherit;color:#1f2328;pointer-events:none;"
 "box-shadow:0 12px 34px rgba(0,0,0,.24),0 0 0 1px rgba(31,35,40,.1)}\\n"
 ".pex #pex-helpCard i{position:absolute;right:18px;bottom:-6px;width:12px;height:12px;background:#fff;"
 "transform:rotate(45deg);box-shadow:3px 3px 7px rgba(0,0,0,.07)}\\n"
 "@media (prefers-reduced-motion:reduce){.pex #pex-story .sbar i{transition:none!important}}\\n"
)
tail = '@media (max-width:900px){.pex .pnav a{display:none}}\\n"'
eng = sub(eng, tail, '@media (max-width:900px){.pex .pnav a{display:none}}\\n' + CSS + '"')

# ---------------------------------------------------------------- 2. markup
eng = sub(eng,
  '<div class=\\"seg\\" id=\\"pex-vizSeg\\">',
  '<button id=\\"pex-playTour\\" title=\\"Play the guided tour\\">'
  '<span class=\\"tri\\">&#9654;</span>Tour</button>\\n    '
  '<div class=\\"seg\\" id=\\"pex-vizSeg\\">')
eng = sub(eng,
  '<div id=\\"pex-modal\\">',
  '<div id=\\"pex-scrim\\"></div>\\n'
  '<div id=\\"pex-story\\"><div class=\\"shead\\"><span class=\\"sn\\"></span>'
  '<button class=\\"sx\\" type=\\"button\\">Exit tour</button></div>'
  '<div class=\\"skick\\"></div><div class=\\"sfig\\"></div><h4></h4><p class=\\"sbody\\"></p>'
  '<p class=\\"sclose\\" hidden></p>'
  '<div class=\\"sfoot\\"><button class=\\"sprev\\" type=\\"button\\">Back</button>'
  '<button class=\\"splay\\" type=\\"button\\">Pause</button>'
  '<button class=\\"srestart\\" type=\\"button\\">Restart</button>'
  '<button class=\\"snext\\" type=\\"button\\">Next</button></div>'
  '<div class=\\"sbar\\"><i></i></div></div>\\n'
  '<div id=\\"pex-modal\\">')

# ---------------------------------------------------------------- 3. tour state + draw patches
# lifted from the mock, which carries them inline
def grab(pat, text=mock):
    m = re.search(pat, text)
    assert m, pat[:60]
    return m.group(0)

state = mock[mock.index('let storyHL=null;const STORY_DIM=.10;'):mock.index('let off=new Set()')]
eng = sub(eng,
  'let off=new Set(),plain=new Set(),pts=[],links=[],colourKey=',
  state + 'let off=new Set(),plain=new Set(),pts=[],links=[],colourKey=')

eng = sub(eng,
  "      ctx.strokeStyle=col?hexA(col,edgeO):'rgba(150,155,160,'+edgeO.toFixed(2)+')';",
  "      let _eo=storyHL?(storyHL.ker.has(l.o.id)?Math.max(edgeO,.92):edgeO*STORY_DIM):edgeO;\n"
  "      let _lit=!!storyLit&&KLEV[l.o.id]===storyLit;\n"
  "      let _sp=sparkle?sparkA(l.o.id):0;\n"
  "      if(storyLit){col=_lit?LITC[storyLit]:null;_eo=_lit?LIT_A:edgeO*.5;}\n"
  "      else if(_sp>0){col=SPARKC;_eo=Math.min(1,edgeO+(1-edgeO)*_sp);}\n"
  "      ctx.strokeStyle=col?hexA(col,_eo):'rgba(150,155,160,'+_eo.toFixed(2)+')';")
eng = sub(eng,
  "      ctx.lineWidth=Math.max(.2,(0.3+Math.log1p(l.o.a)*0.32)*edgeW);",
  "      ctx.lineWidth=Math.max(.2,(0.3+Math.log1p(l.o.a)*0.32)*edgeW*(storyLit?(_lit?3.4:1.6):(1+2.4*_sp)));")
eng = sub(eng,
  ",r=Math.max(.7,p.r*size*Math.min(2.2,Math.sqrt(zoom)));",
  ";let r=Math.max(.7,p.r*size*Math.min(2.2,Math.sqrt(zoom)));\n"
  "    if(storyHL)r=storyHL.ke.has(p.o.id)?Math.max(r,5):r;\n"
  "    const _unrev=!storyLit&&!!REVEALED&&!REVEALED.has(p.o.id);\n"
  "    const _nsp=_unrev?isoA(p.o.id):0;\n"
  "    if(_nsp>0)r=r*(1+.9*_nsp);\n"
  "    ctx.globalAlpha=storyLit? .12 :(storyHL?(storyHL.ke.has(p.o.id)?1:nodeO*STORY_DIM):nodeO);")
eng = sub(eng,
  "    const c=plain.has(p.g)?NEUTRAL:ns.col(p.g);",
  "    const c=_nsp>0?SPARKC:((storyLit||_unrev)?NEUTRAL:(plain.has(p.g)?NEUTRAL:ns.col(p.g)));")
eng = sub(eng,
  "ctx.fillStyle=C[rr[j]]||C.GREY;",
  "ctx.fillStyle=_nsp>0?SPARKC:(C[rr[j]]||C.GREY);")
eng = sub(eng,
  "    if(hover===p){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.8;ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}",
  "    if(storyHL&&storyHL.ke.has(p.o.id)){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.4;\n"
  "      ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}\n"
  "    if(hover===p){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.8;ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}")

# ---------------------------------------------------------------- 4. the director
i = mock.index('/* ======================= guided story tour')
j = mock.rindex('</script>')
director = mock[i:j]
reps = [
 ("document.getElementById('stage')", "stage"),
 ("document.getElementById('story')", "byId('story')"),
 ("document.getElementById('playTour')", "byId('playTour')"),
 ("document.getElementById('helpCard')", "byId('helpCard')"),
 ("el.id='helpCard'", "el.id='pex-helpCard'"),
 ("document.getElementById(ids[k]).checked=on", "byId(ids[k]).checked=on"),
 ("document.getElementById('dp'+k.charAt(0).toUpperCase()+k.slice(1)).checked=on",
  "byId('dp'+k.charAt(0).toUpperCase()+k.slice(1)).checked=on"),
 ("document.getElementById(p[0]).checked=!!dataPanels[p[1]]", "byId(p[0]).checked=!!dataPanels[p[1]]"),
 ("document.querySelector('#vizSeg button[data-viz=\"'+want+'\"]').click()",
  "qsa('#pex-vizSeg button[data-viz=\"'+want+'\"]')[0].click()"),
 ("document.querySelector('#vizSeg button[data-viz=\"'+sv.viz+'\"]').click()",
  "qsa('#pex-vizSeg button[data-viz=\"'+sv.viz+'\"]')[0].click()"),
 ("st.querySelectorAll('#dataview svg')", "qsa('#pex-dataview svg')"),
 ("st.querySelector('#dataview svg')", "qsa('#pex-dataview svg')[0]"),
 ("document.body.classList.toggle('tour-on',st.scrim!==false)", "root.classList.toggle('tour-on',st.scrim!==false)"),
 ("document.body.classList.remove('tour-on')", "root.classList.remove('tour-on')"),
 ("window.addEventListener('keydown',function(e){", "on(window,'keydown',function(e){"),
 ("window.addEventListener('resize',function(){", "on(window,'resize',function(){"),
]
for a, b in reps:
    assert a in director, ('director: ' + a[:60])
    director = director.replace(a, b)
assert 'document.getElementById' not in director and 'document.querySelector' not in director, \
    'a document lookup survived the rewrite'
director = director.replace('(mock)', '(app)')
director += ("\ncleanups.push(function(){clearTimeout(tour.timer);cancelAnimationFrame(tour.anim);"
             "cancelAnimationFrame(tour.fanim);if(sparkle)cancelAnimationFrame(sparkle.raf);});\n")

anchor = "renderColourSelect();renderEdgeColourSelect();renderAxisSelects();build();resize();"
eng = sub(eng, anchor, director + "\n" + anchor)

open(ENG, 'w', encoding='utf-8', newline='').write(eng)
b = open(ENG, 'rb').read()
print('ported; engine.ts now', len(b), 'bytes, crlf', b.count(b'\r\n'), 'lf', b.count(b'\n'))
