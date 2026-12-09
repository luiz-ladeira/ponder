"""The Ponder link mark, made interactive.

Geometry is the delivered mark, unchanged: loops at (27.5,50) r 12.5 and
(72,50) r 14, bridge x 40->58, stroke 7, the whole thing rotated -25 degrees.
At rest the discs sit at scale 1, which is pixel-identical to the filled mark.

One behaviour, on hover or keyboard focus: the mark breathes. The two events
trade weight slowly in sine-eased opposite phase, offset so they are not a
mechanical mirror of each other, while the whole mark sways about two degrees.
Leaving settles it back to rest from wherever it had reached, rather than
snapping. Nothing happens on click.
"""

PATH_D = ('M40.0,50 A12.5,12.5 0 0 1 15.0,50 A12.5,12.5 0 0 1 40.0,50 '
          'L58.0,50 A14.0,14.0 0 0 1 86.0,50 A14.0,14.0 0 0 1 58.0,50')

def mark_svg(uid='mark', size=100, ink='#0f172a', label='Ponder'):
    return f'''<span class="pmark" id="{uid}" tabindex="0" role="img" aria-label="{label}"
      style="--ink:{ink};width:{size}px;height:{size}px">
  <svg viewBox="0 0 100 100" aria-hidden="true">
    <g class="pm-g" fill="none" stroke="var(--ink)" stroke-linecap="round">
      <path class="pm-bridge" d="{PATH_D}" stroke-width="7"/>
      <circle class="pm-ev pm-up" cx="27.5" cy="50" r="12.5" fill="var(--ink)" stroke="none"/>
      <circle class="pm-ev pm-dn" cx="72.0" cy="50" r="14.0" fill="var(--ink)" stroke="none"/>
    </g>
  </svg>
</span>'''

MARK_CSS = '''
.pmark{display:inline-block;line-height:0;border-radius:12px;outline:none;
 -webkit-tap-highlight-color:transparent}
.pmark:focus-visible{box-shadow:0 0 0 2px #0b5fa5}
.pmark svg{width:100%;height:100%;overflow:visible}
.pm-g{transform-box:view-box;transform-origin:50% 50%;transform:rotate(-25deg)}
.pm-ev{transform-box:fill-box;transform-origin:center}
@media (prefers-reduced-motion:reduce){.pm-g,.pm-ev{animation:none!important}}
'''

MARK_JS = '''
function ponderMark(id){
  const el=document.getElementById(id); if(!el) return;
  const g=el.querySelector('.pm-g');
  const up=el.querySelector('.pm-up'), dn=el.querySelector('.pm-dn');
  const calm=matchMedia('(prefers-reduced-motion: reduce)');
  const SOFT='cubic-bezier(.37,0,.63,1)';            // sine-like, no hard edges
  const REST={up:'scale(1)',dn:'scale(1)',g:'rotate(-25deg)'};
  let living=[];

  // the two events trade weight slowly, slightly out of step, while the
  // whole mark sways — a settling motion rather than a pulse
  function breathe(){
    if(calm.matches||living.length) return;
    living=[
      up.animate([{transform:'scale(.91)'},{transform:'scale(1.11)'}],
        {duration:3200,easing:SOFT,iterations:Infinity,direction:'alternate'}),
      dn.animate([{transform:'scale(1.10)'},{transform:'scale(.92)'}],
        {duration:3200,easing:SOFT,iterations:Infinity,direction:'alternate',delay:-520}),
      g.animate([{transform:'rotate(-26.3deg)'},{transform:'rotate(-23.7deg)'}],
        {duration:5200,easing:SOFT,iterations:Infinity,direction:'alternate',delay:-1300}),
    ];
  }
  // settle from wherever the motion had reached, so nothing snaps
  function settle(){
    if(!living.length) return;
    const now=[[up,'up'],[dn,'dn'],[g,'g']].map(([node,k])=>
      [node,getComputedStyle(node).transform,REST[k]]);
    living.forEach(a=>a.cancel()); living=[];
    for(const [node,from,to] of now){
      if(from&&from!=='none')
        node.animate([{transform:from},{transform:to}],
          {duration:900,easing:'cubic-bezier(.22,.7,.3,1)'});
    }
  }
  el.addEventListener('pointerenter',breathe);
  el.addEventListener('pointerleave',settle);
  el.addEventListener('focus',breathe);
  el.addEventListener('blur',settle);
}
'''
