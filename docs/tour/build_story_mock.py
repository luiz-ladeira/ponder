# Builds the story-tour MOCK on top of the current explorer (v29).
# Everything the tour adds is additive: one patch inside draw() for the spotlight,
# plus a CSS block, three markup nodes and one director module.
import json, re, sys

SRC = 'aopwiki_explorer.html'
OUT = 'aopwiki_explorer_story_mock.html'
s = open(SRC, encoding='utf-8').read()
story = json.load(open('handoff/story_v5.json'))

# The Markdown script is now the editable source (story_md_to_json.py writes this file),
# so the on-screen figures are taken exactly as written there - no override here.
assert 'Only 42 of the 599' in story['beats'][1]['body']
assert 'AOP 478' in story['beats'][1]['body'] and 'KER 1977' in story['beats'][2]['body']
assert len(story['beats']) == 15

STAGE = [
 dict(view='network', cam='all',  hl=None),
 dict(view='network', cam='fit',  hl={'aop': 478}),
 dict(view='network', cam='fit',  hl={'ker': 1977}, card=1977),
 dict(view='network', cam='fit',  hl={'ker': 1718}, card=1718),
 dict(view='network', cam='fit',  hl={'ker': 2548}, card=2548),
 dict(view='network', cam='all',  hl=None),
 dict(view='network', cam='all',  hl=None, lit='full'),
 dict(view='network', cam='all',  hl=None, lit='partly'),
 dict(view='network', cam='all',  hl=None, lit='none'),
 dict(view='data', donuts=['aop']),
 dict(view='data', donuts=['ke']),
 dict(view='data', donuts=['ker']),
 dict(view='data', donuts=[], bars=['alevel','klevel']),
 dict(view='data', donuts=[], bars=['alevel'], lift='last'),
 dict(view='network', cam='all', hl=None, scrim=False, spark=True),
]
beats = []
for b, st in zip(story['beats'], STAGE):
    w = len(b['body'].split())
    beats.append(dict(n=b['n'], title=b['title'], body=b['body'], figure=b['figure'],
                      dwell=b.get('dwell_ms') or max(13500, round(6000 + w * 420)), stage=st))
PAYLOAD = json.dumps(dict(title=story['opening_title'], subtitle=story['opening_subtitle'],
                          closing=story['closing_line'], beats=beats), ensure_ascii=False)

def sub(old, new, n=1):
    global s
    assert s.count(old) == n, (old[:70], s.count(old))
    s = s.replace(old, new)

# ---------- 1. draw() spotlight ----------
sub("      ctx.strokeStyle=col?hexA(col,edgeO):'rgba(150,155,160,'+edgeO.toFixed(2)+')';",
    "      let _eo=storyHL?(storyHL.ker.has(l.o.id)?Math.max(edgeO,.92):edgeO*STORY_DIM):edgeO;\n"
    "      let _lit=!!storyLit&&KLEV[l.o.id]===storyLit;\n"
    "      let _sp=sparkle?sparkA(l.o.id):0;\n"
    "      if(storyLit){col=_lit?LITC[storyLit]:null;_eo=_lit?LIT_A:edgeO*.5;}\n"
    "      else if(_sp>0){col=SPARKC;_eo=Math.min(1,edgeO+(1-edgeO)*_sp);}\n"
    "      ctx.strokeStyle=col?hexA(col,_eo):'rgba(150,155,160,'+_eo.toFixed(2)+')';")
sub("ctx.fillStyle=C[rr[j]]||C.GREY;",
    "ctx.fillStyle=_nsp>0?SPARKC:(C[rr[j]]||C.GREY);")
sub(",r=Math.max(.7,p.r*size*Math.min(2.2,Math.sqrt(zoom)));",
    ";let r=Math.max(.7,p.r*size*Math.min(2.2,Math.sqrt(zoom)));\n"
    "    if(storyHL)r=storyHL.ke.has(p.o.id)?Math.max(r,5):r;\n"
    "    const _unrev=!storyLit&&!!REVEALED&&!REVEALED.has(p.o.id);\n"
    "    const _nsp=_unrev?isoA(p.o.id):0;\n"
    "    if(_nsp>0)r=r*(1+.9*_nsp);\n"
    "    ctx.globalAlpha=storyLit? .12 :(storyHL?(storyHL.ke.has(p.o.id)?1:nodeO*STORY_DIM):nodeO);")
# a colour beat makes the edges the subject: lit ones thicken, the rest only slightly
sub("      ctx.lineWidth=Math.max(.2,(0.3+Math.log1p(l.o.a)*0.32)*edgeW);",
    "      ctx.lineWidth=Math.max(.2,(0.3+Math.log1p(l.o.a)*0.32)*edgeW*(storyLit?(_lit?3.4:1.6):(1+2.4*_sp)));")
# and the nodes recede to flat grey
sub("    const c=plain.has(p.g)?NEUTRAL:ns.col(p.g);",
    "    const c=_nsp>0?SPARKC:((storyLit||_unrev)?NEUTRAL:(plain.has(p.g)?NEUTRAL:ns.col(p.g)));")
sub("    if(hover===p){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.8;ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}",
    "    if(storyHL&&storyHL.ke.has(p.o.id)){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.4;\n"
    "      ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}\n"
    "    if(hover===p){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.8;ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}")

# ---------- 2. CSS ----------
CSS = """
/* ---------- guided story tour (mock) ---------- */
#playTour{display:inline-flex;align-items:center;gap:6px;border:1px solid #cfd4cd;background:#fff;
  color:#1f2328;font:600 12.5px/1 inherit;padding:7px 12px;border-radius:7px;cursor:pointer}
#playTour:hover{background:#f3f5f2;border-color:#9aa49a}
#playTour .tri{font-size:10px}
#scrim{position:fixed;inset:0;background:rgba(24,27,31,.66);opacity:0;pointer-events:none;
  transition:opacity .4s ease;z-index:900}
body.tour-on #scrim{opacity:1;pointer-events:auto}
body.tour-on #stage{position:relative;z-index:950;border-radius:10px;
  box-shadow:0 0 0 1px rgba(255,255,255,.22),0 26px 90px rgba(0,0,0,.5)}
body.tour-on #modal{background:transparent}
body.tour-on #modal.tourpos{justify-content:flex-start;padding-left:3.5vw}
body.tour-on #modal.tourpos #mc{max-height:76vh;max-width:min(560px,46vw)}
#story{position:fixed;right:26px;bottom:26px;width:384px;max-width:calc(100vw - 52px);
  background:#fff;border-radius:12px;z-index:1200;display:none;overflow:hidden;
  box-shadow:0 30px 90px rgba(0,0,0,.42),0 0 0 1px rgba(31,35,40,.1)}
#story.on{display:block}
#story .shead{display:flex;align-items:center;justify-content:space-between;padding:11px 15px 0}
#story .sn{font:600 11px/1 inherit;letter-spacing:.09em;text-transform:uppercase;color:#7d857c}
#story .sx{border:0;background:none;color:#7d857c;font:600 11.5px/1 inherit;cursor:pointer;padding:3px}
#story .sx:hover{color:#1f2328}
#story .skick{padding:8px 15px 0;font:600 12px/1.35 inherit;color:#4f8a3d}
#story .sfig{padding:9px 15px 0;font:700 25px/1.1 inherit;color:#1f2328;letter-spacing:-.015em}
#story h4{margin:7px 15px 0;font:700 15.5px/1.3 inherit;color:#1f2328}
#story p{margin:7px 15px 0;font:400 13.3px/1.58 inherit;color:#3f464c}
#story p.sclose{margin-top:9px;padding-top:9px;border-top:1px solid #eceee9;font-style:italic;color:#1f2328}
#story .sfoot{display:flex;gap:8px;align-items:center;padding:13px 15px 14px}
#story .sfoot button{border:1px solid #cfd4cd;background:#fff;color:#1f2328;font:600 12px/1 inherit;
  padding:7px 11px;border-radius:7px;cursor:pointer}
#story .sfoot button:hover{background:#f3f5f2}
#story .sfoot button[disabled]{opacity:.4;cursor:default}
#story .sfoot .srestart{margin-left:auto}
#story .sfoot .snext{background:#1f2328;border-color:#1f2328;color:#fff}
#story .sfoot .snext:hover{background:#000}
#story .sbar{height:3px;background:#eceee9}
#story .sbar i{display:block;height:3px;width:0;background:#4f8a3d}
#stage{position:relative}
#helpCard{position:absolute;display:none;z-index:970;background:#fff;border-left:3px solid #8cba6e;
  border-radius:9px;padding:9px 13px;font:600 12.5px/1.2 inherit;color:#1f2328;pointer-events:none;
  box-shadow:0 12px 34px rgba(0,0,0,.24),0 0 0 1px rgba(31,35,40,.1)}
#helpCard i{position:absolute;right:18px;bottom:-6px;width:12px;height:12px;background:#fff;
  transform:rotate(45deg);box-shadow:3px 3px 7px rgba(0,0,0,.07)}
@media (prefers-reduced-motion:reduce){#story .sbar i{transition:none!important}}
"""
sub("</style>", CSS + "</style>")

# ---------- 3. markup ----------
sub('<div class="seg" id="vizSeg">',
    '<button id="playTour" title="Play the guided tour"><span class="tri">&#9654;</span>Tour</button>\n'
    '    <div class="seg" id="vizSeg">')
sub('<div id="modal">',
    '<div id="scrim"></div>\n'
    '<div id="story"><div class="shead"><span class="sn"></span>'
    '<button class="sx" type="button">Exit tour</button></div>'
    '<div class="skick"></div><div class="sfig"></div><h4></h4><p class="sbody"></p>'
    '<p class="sclose" hidden></p>'
    '<div class="sfoot"><button class="sprev" type="button">Back</button>'
    '<button class="splay" type="button">Pause</button>'
    '<button class="srestart" type="button">Restart</button>'
    '<button class="snext" type="button">Next</button></div>'
    '<div class="sbar"><i></i></div></div>\n'
    '<div id="modal">')

# ---------- 4. director ----------
JS = """
/* ======================= guided story tour (mock) =======================
   Drives the explorer's own functions - no second renderer. A beat sets the
   view (network or data), what is lit, where the camera sits and which card is
   open; the page dims around the stage so the lit part carries the eye. */
const TOUR=__PAYLOAD__;
const KERBY={};DATA.ker.forEach(e=>KERBY[e.id]=e);
const AOPBY={};DATA.aop.forEach(a=>AOPBY[a.id]=a);
const RM=window.matchMedia&&window.matchMedia('(prefers-reduced-motion:reduce)').matches;
const sEl=document.getElementById('story');
const sNum=sEl.querySelector('.sn'),sKick=sEl.querySelector('.skick'),sFig=sEl.querySelector('.sfig'),
      sTit=sEl.querySelector('h4'),sBody=sEl.querySelector('.sbody'),sClose=sEl.querySelector('.sclose'),
      sPrev=sEl.querySelector('.sprev'),sPlay=sEl.querySelector('.splay'),sNext=sEl.querySelector('.snext'),
      sRestart=sEl.querySelector('.srestart'),
      sFill=sEl.querySelector('.sbar i');
let tour={on:false,i:0,playing:true,timer:null,anim:0,fanim:0,t0:0,left:0,saved:null};

function hlSet(h){
  if(!h)return null;
  if(h.aop){const a=AOPBY[h.aop];return{ke:new Set(a.kes||[]),ker:new Set(a.kr||[])};}
  const e=KERBY[h.ker];return{ke:new Set([e.u,e.d]),ker:new Set([e.id])};
}
function camAllTarget(){const z=zoom,x=panX,y=panY;fitAll();
  const t={z:zoom,px:panX,py:panY};zoom=z;panX=x;panY=y;return t;}
function fitSet(keSet,pad){
  const vis=pts.filter(p=>keSet.has(p.o.id));
  if(!vis.length)return null;
  const xs=vis.map(p=>p.x),ys=vis.map(p=>p.y);
  const cx=(Math.min.apply(null,xs)+Math.max.apply(null,xs))/2,
        cy=(Math.min.apply(null,ys)+Math.max.apply(null,ys))/2;
  const w=Math.max(40,Math.max.apply(null,xs)-Math.min.apply(null,xs)),
        h=Math.max(40,Math.max.apply(null,ys)-Math.min.apply(null,ys));
  const el=document.getElementById('stage'),W=el.clientWidth,H=el.clientHeight;
  if(!W||!H)return null;
  const z=Math.max(.15,Math.min(26,pad*Math.min(W/w,H/h)/space));
  return{z:z,px:-cx*z*space,py:-cy*z*space};
}
/* geometric on zoom, linear on pan - a straight lerp on zoom reads as a lurch */
function tweenCam(t,ms){
  cancelAnimationFrame(tour.anim);
  if(!t)return draw();
  if(RM||!ms){zoom=t.z;panX=t.px;panY=t.py;return draw();}
  const z0=zoom,x0=panX,y0=panY,k=t.z/z0,t0=performance.now();
  (function step(now){
    const u=Math.min(1,(now-t0)/ms),e=u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2;
    zoom=z0*Math.pow(k,e);panX=x0+(t.px-x0)*e;panY=y0+(t.py-y0)*e;draw();
    if(u<1)tour.anim=requestAnimationFrame(step);
  })(performance.now());
}
function setPanels(donuts,bars){
  const map={aop:'d_aop',ke:'d_ke',ker:'d_ker'},ids={aop:'dpDaop',ke:'dpDke',ker:'dpDker'};
  ['aop','ke','ker'].forEach(function(k){
    const on=donuts.indexOf(k)>=0;dataPanels[map[k]]=on;document.getElementById(ids[k]).checked=on;});
  ['status','alevel','klevel'].forEach(function(k){
    const on=bars.indexOf(k)>=0;dataPanels[k]=on;
    document.getElementById('dp'+k.charAt(0).toUpperCase()+k.slice(1)).checked=on;});
  drawData();
}
/* Everything not written through - the yellow, red and grey segments of both
   charts - stays at full strength while the completed green recedes. */
const DONE_COL='#8cba6e';
function liftGaps(mode){
  const st=document.getElementById('stage');
  const rel=DATA.census.releases,last=rel[rel.length-1];
  st.querySelectorAll('#dataview svg').forEach(function(svg){
    svg.classList.toggle('dim',!!mode);
    svg.querySelectorAll('rect.bseg').forEach(function(r){
      const ok=!!mode&&r.dataset.col!==DONE_COL&&(mode!=='last'||r.dataset.rel===last);
      r.classList.toggle('lift',ok);});
    zoomLast(svg,mode==='last');});
  helpCard(!!mode);
}
/* 'last' moves in on the newest column by narrowing the viewBox rather than
   scaling the element: the chart keeps its proportions, nothing is clipped, and
   the lit column sits in the middle of the panel. */
const ZOOM_LAST=1.55;
function zoomLast(svg,on){
  if(!svg.dataset.vb0){const a=svg.getAttribute('viewBox');if(!a)return;svg.dataset.vb0=a;}
  const vb=svg.dataset.vb0.trim().split(/\s+/).map(Number),W=vb[2],H=vb[3];
  if(!on||!W){svg.setAttribute('viewBox',svg.dataset.vb0);return;}
  let cx=W*0.95,x0=1e9,x1=-1e9;
  svg.querySelectorAll('rect.bseg.lift').forEach(function(r){
    const x=parseFloat(r.getAttribute('x')),w=parseFloat(r.getAttribute('width'));
    if(!isNaN(x)){if(x<x0)x0=x;if(x+w>x1)x1=x+w;}});
  if(x1>x0)cx=(x0+x1)/2;
  const ww=W/ZOOM_LAST;
  // keep the window inside the chart, so the frame holds plot rather than blank paper
  const x=Math.min(Math.max(0,cx-ww/2),Math.max(0,W-ww));
  svg.setAttribute('viewBox',x.toFixed(1)+' '+vb[1]+' '+ww.toFixed(1)+' '+H);
}
/* A small card beside the most recent bar, pointing at what is still open. */
function helpCard(on){
  const st=document.getElementById('stage');
  let el=document.getElementById('helpCard');
  if(!el){el=document.createElement('div');el.id='helpCard';
    el.innerHTML='<span>Ponder can help here</span><i></i>';st.appendChild(el);}
  if(!on){el.style.display='none';return;}
  const svg=st.querySelector('#dataview svg');
  const lit=svg?svg.querySelectorAll('rect.bseg.lift'):[];
  if(!lit.length){el.style.display='none';return;}
  let best=null;
  lit.forEach(function(r){const b=r.getBoundingClientRect();
    if(!best||b.right>best.right||(b.right===best.right&&b.top<best.top))best=b;});
  const sb=st.getBoundingClientRect();
  el.style.display='block';
  const w=el.offsetWidth||190,h=el.offsetHeight||40;
  el.style.left=Math.max(8,Math.min(Math.max(8,sb.width-w-8),best.left-sb.left+best.width/2-w+14))+'px';
  el.style.top=Math.max(8,best.top-sb.top-h-14)+'px';
}
function applyStage(st,instant){
  const want=st.view||'network';
  if(viz!==want)document.querySelector('#vizSeg button[data-viz="'+want+'"]').click();
  if(st.card){openKER(KERBY[st.card]);modal.classList.add('tourpos');}
  else{modal.classList.remove('on');modal.classList.remove('tourpos');}
  if(want!=='data')helpCard(false);
  if(want==='data'){storyHL=null;setPanels(st.donuts||[],st.bars||[]);liftGaps(st.lift||false);}
  else{
    storyHL=hlSet(st.hl);
    let tgt=st.cam==='all'?camAllTarget():fitSet(storyHL.ke,st.hl&&st.hl.ker?1.0:.62);
    /* a card open on the left half would otherwise sit on top of what is lit */
    if(tgt&&st.card)tgt.px+=document.getElementById('stage').clientWidth*.18;
    tweenCam(tgt,instant?0:1000);
  }
  if(st.lit)setLit(st.lit);else clearLit();
  if(st.spark)startSpark();else stopSpark();
  document.body.classList.toggle('tour-on',st.scrim!==false);
}
/* One state at a time, in flat colour: its relationships carry the colour, every
   other edge stays grey, and the nodes drop back so the edges are the subject.
   Nothing animates here - the colour is static. */
function setLit(only){
  if(storyLit===only)return;
  storyLit=only;draw();
}
function clearLit(){
  if(!storyLit)return;
  storyLit=null;draw();
}
/* Closing beat: every relationship lights green once, centre outwards, then the
   map is left as it was. Each edge fires exactly once - no loop, no repeat. */
function startSpark(){
  if(sparkle)return;
  buildSpark();
  REVEALED=new Set();              // the map opens flat grey
  cancelAnimationFrame(tour.anim); // the beat's own camera move must not fight the sweep
  const tgt=camAllTarget();
  zoom=5;panX=0;panY=0;            // close in on the centre, where the sweep begins
  sparkle={t0:performance.now(),raf:0,tgt:tgt,z0:5,span:SPARK_MAX+SPARK_MS+40};
  if(RM){finishSpark();return;}    // no sweep without motion: straight to the fitted map
  (function loop(){
    if(!sparkle)return;
    const u=Math.min(1,(performance.now()-sparkle.t0)/sparkle.span),e=u*u*(3-2*u);
    // the camera pulls back over exactly the span of the sweep
    zoom=sparkle.z0*Math.pow(sparkle.tgt.z/sparkle.z0,e);
    panX=sparkle.tgt.px*e;panY=sparkle.tgt.py*e;
    draw();
    if(u>=1){finishSpark();return;}
    sparkle.raf=requestAnimationFrame(loop);
  })();
}
/* Every relationship has fired: the whole diagram comes back, unconnected key
   events included, on the fitted view. */
function finishSpark(){
  const t=sparkle&&sparkle.tgt;
  if(sparkle)cancelAnimationFrame(sparkle.raf);
  sparkle=null;
  if(t){zoom=t.z;panX=t.px;panY=t.py;}
  if(!REVEALED||RM){REVEALED=null;isoQ=null;draw();return;}
  // whatever no relationship could light now sparkles on its own, in random order
  const left=[];
  pts.forEach(function(p){if(!REVEALED.has(p.o.id))left.push(p.o.id);});
  if(!left.length){REVEALED=null;draw();return;}
  for(let i=left.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));
    const t=left[i];left[i]=left[j];left[j]=t;}
  const SPAN=3400,at={};
  left.forEach(function(id,i){at[id]=(i/Math.max(1,left.length-1))*SPAN+Math.random()*260;});
  isoQ={t0:performance.now(),at:at,span:SPAN+ISO_MS+320};
  (function iso(){
    if(!isoQ)return;
    draw();
    if(performance.now()-isoQ.t0>isoQ.span){isoQ=null;REVEALED=null;draw();return;}
    tour.fanim=requestAnimationFrame(iso);
  })();
}
function stopSpark(){
  if(!sparkle&&!REVEALED&&!isoQ)return;
  cancelAnimationFrame(tour.fanim);
  if(sparkle)cancelAnimationFrame(sparkle.raf);
  sparkle=null;REVEALED=null;isoQ=null;draw();
}
function paintCard(){
  const b=TOUR.beats[tour.i];
  sNum.textContent=b.n+' / '+TOUR.beats.length;
  sKick.textContent=tour.i===0?TOUR.title:'';sKick.style.display=tour.i===0?'block':'none';
  sFig.textContent=b.figure||'';sFig.style.display=b.figure?'block':'none';
  sTit.textContent=b.title;sBody.textContent=b.body;
  const last=tour.i===TOUR.beats.length-1;
  sClose.hidden=!last;sClose.textContent=last?TOUR.closing:'';
  sPrev.disabled=tour.i===0;sNext.textContent=last?'Finish':'Next';
}
function runBeat(instant){
  paintCard();applyStage(TOUR.beats[tour.i].stage,instant);arm(TOUR.beats[tour.i].dwell);
}
function arm(ms){
  clearTimeout(tour.timer);
  sFill.style.transition='none';sFill.style.width='0%';void sFill.offsetWidth;
  tour.left=ms;tour.t0=performance.now();
  if(!tour.playing)return;
  sFill.style.transition='width '+ms+'ms linear';sFill.style.width='100%';
  tour.timer=setTimeout(function(){
    if(tour.i<TOUR.beats.length-1)go(1);else{tour.playing=false;sPlay.textContent='Play';}
  },ms);
}
function go(d){
  const n=tour.i+d;
  if(n<0||n>=TOUR.beats.length)return endTour();
  tour.i=n;runBeat(false);
}
function pauseTour(){
  tour.playing=false;clearTimeout(tour.timer);
  const w=sFill.getBoundingClientRect().width,full=sFill.parentNode.getBoundingClientRect().width;
  sFill.style.transition='none';sFill.style.width=w+'px';
  tour.left=Math.max(0,tour.left-(performance.now()-tour.t0));
  sPlay.textContent='Play';
}
function resumeTour(){
  tour.playing=true;sPlay.textContent='Pause';
  const ms=tour.left>600?tour.left:TOUR.beats[tour.i].dwell;
  sFill.style.transition='width '+ms+'ms linear';sFill.style.width='100%';
  tour.t0=performance.now();
  tour.timer=setTimeout(function(){
    if(tour.i<TOUR.beats.length-1)go(1);else{tour.playing=false;sPlay.textContent='Play';}},ms);
}
function startTour(){
  if(tour.on)return;
  tour.saved={viz:viz,zoom:zoom,panX:panX,panY:panY,panels:Object.assign({},dataPanels)};
  tour.on=true;tour.i=0;tour.playing=true;sPlay.textContent='Pause';
  sEl.classList.add('on');runBeat(false);
}
function endTour(){
  if(!tour.on)return;
  clearTimeout(tour.timer);cancelAnimationFrame(tour.anim);
  tour.on=false;tour.playing=false;storyHL=null;clearLit();stopSpark();
  sEl.classList.remove('on');document.body.classList.remove('tour-on');helpCard(false);
  modal.classList.remove('on');modal.classList.remove('tourpos');
  const sv=tour.saved;
  if(sv){
    Object.keys(sv.panels).forEach(function(k){dataPanels[k]=sv.panels[k];});
    [['dpDaop','d_aop'],['dpDke','d_ke'],['dpDker','d_ker'],['dpStatus','status'],
     ['dpAlevel','alevel'],['dpKlevel','klevel']].forEach(function(p){
       document.getElementById(p[0]).checked=!!dataPanels[p[1]];});
    if(viz!==sv.viz)document.querySelector('#vizSeg button[data-viz="'+sv.viz+'"]').click();
    if(viz==='data')drawData();else{fitAll();draw();}
  }
}
document.getElementById('playTour').addEventListener('click',startTour);
sNext.addEventListener('click',function(){tour.i===TOUR.beats.length-1?endTour():go(1);});
sPrev.addEventListener('click',function(){go(-1);});
sRestart.addEventListener('click',function(){
  clearLit();stopSpark();
  tour.i=0;tour.playing=true;sPlay.textContent='Pause';runBeat(false);});
sPlay.addEventListener('click',function(){tour.playing?pauseTour():resumeTour();});
sEl.querySelector('.sx').addEventListener('click',endTour);
window.addEventListener('keydown',function(e){
  if(!tour.on)return;
  if(e.key==='ArrowRight'){e.preventDefault();tour.i===TOUR.beats.length-1?endTour():go(1);}
  else if(e.key==='ArrowLeft'){e.preventDefault();go(-1);}
  else if(e.key===' '){e.preventDefault();tour.playing?pauseTour():resumeTour();}
  else if(e.key==='Escape')endTour();
});
window.addEventListener('resize',function(){if(tour.on&&viz==='network')runBeat(true);});
"""
JS = JS.replace('__PAYLOAD__', PAYLOAD)

# storyHL / STORY_DIM must exist before draw() runs
sub("let zoom=1,panX=0,panY=0,drag=false,moved=0,lx=0,ly=0,hover=null,hoverEdge=null;",
    "let zoom=1,panX=0,panY=0,drag=false,moved=0,lx=0,ly=0,hover=null,hoverEdge=null;\n"
    "let storyHL=null;const STORY_DIM=.10;let storyLit=null;\n"
    "const LITC={full:'#8cba6e',partly:'#f0cf6a',none:'#eebcaa'};\n"
    "const KLEV={};DATA.ker.forEach(function(e){var t=(e.bp>0?1:0)+(e.em>0?1:0)+(e.qu>0?1:0);\n"
    "  KLEV[e.id]=(t===3&&e.w!=='Not Specified'&&e.q!=='Not Specified')?'full':((e.nf>0||t>0)?'partly':'none');});\n"
    "const LIT_A=.95;let sparkle=null,REVEALED=null,isoQ=null;const SPARKC='#8cba6e';\n"
    "const ISO_MS=170;\n"
    "/* The key events no relationship can light sparkle on their own, in random\n"
    "   order, one flash each, and are left in colour. */\n"
    "function isoA(id){\n"
    "  if(!isoQ)return 0;\n"
    "  const w=isoQ.at[id];if(w===undefined)return 0;\n"
    "  const t=performance.now()-isoQ.t0-w;\n"
    "  if(t<0)return 0;\n"
    "  if(t>ISO_MS){REVEALED.add(id);return 0;}\n"
    "  return Math.sin((t/ISO_MS)*Math.PI);\n"
    "}\n"
    "const SPARK={},SPARK_MS=120,SPARK_TICK=22;\n"
    "const SPARK_AT0=3,SPARK_AT1=6,SPARK_SLOW=2000,SPARK_RAMP=5000;let SPARK_MAX=0;\n"
    "/* The closing sweep. Relationships are ordered by the distance of their midpoint\n"
    "   from the centre of the network and fire in small groups, so the green runs\n"
    "   outwards; a little scatter keeps it from marching. It opens at three at a time\n"
    "   for the first two seconds, then accelerates to six. Each fires exactly once. */\n"
    "function buildSpark(){\n"
    "  const r=[];\n"
    "  for(let i=0;i<links.length;i++){const A=pts[links[i].a],B=pts[links[i].b];\n"
    "    if(!A||!B)continue;\n"
    "    const mx=(A.x+B.x)/2,my=(A.y+B.y)/2;\n"
    "    r.push([links[i].o.id,Math.sqrt(mx*mx+my*my)]);}\n"
    "  r.sort(function(a,b){return a[1]-b[1];});\n"
    "  SPARK_MAX=0;\n"
    "  let t=0,i=0;\n"
    "  while(i<r.length){\n"
    "    const over=Math.max(0,t-SPARK_SLOW)/SPARK_RAMP;\n"
    "    const g=Math.round(Math.min(SPARK_AT1,SPARK_AT0+(SPARK_AT1-SPARK_AT0)*Math.min(1,over)));\n"
    "    for(let k=0;k<g&&i<r.length;k++,i++){\n"
    "      const w=Math.max(0,t+(Math.random()*2-1)*SPARK_TICK*1.5);\n"
    "      SPARK[r[i][0]]=w;if(w>SPARK_MAX)SPARK_MAX=w;}\n"
    "    t+=SPARK_TICK;}\n"
    "}\n"
    "function sparkA(id){\n"
    "  const w=SPARK[id];if(w===undefined)return 0;\n"
    "  const t=performance.now()-sparkle.t0-w;\n"
    "  if(t<0)return 0;\n"
    "  if(REVEALED){const e=KERBY[id];if(e){REVEALED.add(e.u);REVEALED.add(e.d);}}\n"
    "  if(t>SPARK_MS)return 0;\n"
    "  return Math.sin((t/SPARK_MS)*Math.PI);\n"
    "}")

i = s.rindex('</script>')
s = s[:i] + JS + '\n' + s[i:]
open(OUT, 'w', encoding='utf-8').write(s)
print('wrote', OUT, len(s))
