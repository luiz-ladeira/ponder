"""AOP-Wiki coverage donuts for Ponder's landing page.
Always-on leader-line labels (name + count + share); hover highlights the arc
and opens an explanatory card. Reads the three census CSVs — re-run after each
quarterly snapshot update."""
import csv, math, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "docs" / "data"   # census CSVs live in docs/data/

RELEASE = "2026-10-01"
K = list(csv.DictReader(open(DATA / 'ker_assessment_census.csv', encoding='utf-8')))
P = {r['ker_id']: int(r['n_substantive_topics'])
     for r in csv.DictReader(open(DATA / 'ker_topic_completeness_per_ker.csv', encoding='utf-8'))}
A = list(csv.DictReader(open(DATA / 'aop_full_assessment.csv', encoding='utf-8')))
tb = lambda x: x == 'True'

full = {r['ker_id'] for r in K if r['woe_rating_best'] and r['qu_rating_best']
        and tb(r['woe_text']) and tb(r['qu_text'])}
unwritten = {r['ker_id'] for r in K if P[r['ker_id']] == 0}
assert not (full & unwritten)
NK = len(K)
ker_seg = [('Fully assessed', len(full), '#1d4ed8',
            'A rating and a written justification on both axes — biological plausibility '
            'with empirical support, and quantitative understanding.',
            'Ponder expands what is already there: it widens the evidence corpus behind a '
            'call that has already been made, and surfaces literature published since the '
            'page was written.'),
           ('Partly written', NK - len(full) - len(unwritten), '#93b4fa',
            'Some topics carry text, others are empty — most often the quantitative '
            'understanding subtopics and the evidence collection strategy.',
            'Ponder completes and confirms: it fills the missing topics and tests whether '
            'the written ones still hold against the current literature.'),
           ('Nothing written', len(unwritten), '#e2e8f0',
            'Structure only. The causal link exists in the topology, but not one of the '
            'thirteen assessment topics has been written.',
            'This is the real gain for the community. It is where Ponder can accelerate '
            'completion the most, and bring relationships to a stated level of confidence '
            'for the first time.')]

nk_ = lambda r: int(r['n_kers']); nf = lambda r: int(r['n_full_lenient'])
wk = [r for r in A if nk_(r) > 0]
aop_seg = [('All KERs assessed', sum(1 for r in wk if nf(r) == nk_(r)), '#1d4ed8',
            'Every causal link in the pathway carries both ratings and both narratives. '
            'Two-thirds of these are OECD-endorsed.',
            'Ponder deepens a record that is already complete, and keeps it current as new '
            'evidence appears.'),
           ('Some KERs assessed', sum(1 for r in wk if 0 < nf(r) < nk_(r)), '#93b4fa',
            'The pathway is assessed in places and silent in others, so its weakest link is '
            'undocumented rather than weak.',
            'Ponder completes and confirms, closing the gaps that stop a pathway from being '
            'read end to end.'),
           ('No KER assessed', sum(1 for r in wk if nf(r) == 0), '#e2e8f0',
            'A drawn pathway whose links carry no complete assessment — the largest group, '
            'and the one a regulator cannot yet act on.',
            'This is where Ponder has the most to add: a first written weight of evidence '
            'for every link in the chain.'),
           ('No KERs declared', sum(1 for r in A if nk_(r) == 0), 'url(#hatch)',
            'An AOP entry with an empty relationship list — key events recorded, but no '
            'causal links drawn between them yet.',
            'Nothing for Ponder to assess until the pathway itself is drawn. Counted here so '
            'the denominator stays honest.')]
NA = len(A)
assert sum(s[1] for s in ker_seg) == NK and sum(s[1] for s in aop_seg) == NA

CX = CY = 150; RO, RI = 132, 86; GAP = math.radians(1.1)
PAD, ELBOW = 16, 22          # donut->inflexion, inflexion->label (reference geometry)
FS = 13.5                    # label font size, viewBox units

def text_w(t, bold=False):
    """Rough advance width of a label line, in viewBox units."""
    narrow, wide = set('ijltf.,:;\'1 '), set('MWmw%')
    em = sum(0.30 if c in narrow else 0.72 if c in wide else
             0.62 if c.isupper() else 0.52 for c in t)
    return em * FS * (1.06 if bold else 1.0)

def arcs(seg, total):
    out, a = [], -math.pi / 2
    for lab, n, col, what, why in seg:
        a1 = a + 2 * math.pi * n / total
        s, e = a + GAP / 2, a1 - GAP / 2
        if e <= s: s, e = a, a1
        la = 1 if (e - s) > math.pi else 0
        pt = lambda r, t: (CX + r * math.cos(t), CY + r * math.sin(t))
        (x0, y0), (x1, y1) = pt(RO, s), pt(RO, e)
        (x2, y2), (x3, y3) = pt(RI, e), pt(RI, s)
        d = (f'M{x0:.2f} {y0:.2f}A{RO} {RO} 0 {la} 1 {x1:.2f} {y1:.2f}'
             f'L{x2:.2f} {y2:.2f}A{RI} {RI} 0 {la} 0 {x3:.2f} {y3:.2f}Z')
        m = (s + e) / 2
        ctx, cty = pt((RI + RO) / 2, m)          # centroid dot
        ix, iy = pt(RO + PAD, m)                 # inflexion point
        right = ix > CX
        out.append(dict(label=lab, n=n, pct=100 * n / total, color=col, what=what, why=why,
                        d=d, dx=round(4 * math.cos(m), 2), dy=round(4 * math.sin(m), 2),
                        ctx=ctx, cty=cty, ix=ix, iy=iy, right=right,
                        lx=ix + ELBOW * (1 if right else -1)))
        a = a1
    # keep stacked labels from colliding, per side
    for side in (True, False):
        col = sorted([s for s in out if s['right'] == side], key=lambda s: s['iy'])
        for i in range(1, len(col)):
            if col[i]['iy'] - col[i - 1]['iy'] < 38:
                col[i]['iy'] = col[i - 1]['iy'] + 38
    return out

KS, AS = arcs(ker_seg, NK), arcs(aop_seg, NA)

def extents(segs):
    xs, ys = [CX - RO, CX + RO], [CY - RO, CY + RO]
    for s in segs:                                   # extents of the drawn labels
        w = max(text_w(s['label']), text_w(f"{s['n']:,}  {s['pct']:.1f}%", True))
        tx = s['lx'] + (3 if s['right'] else -3)
        xs += [tx, tx + w] if s['right'] else [tx - w, tx]
        ys += [s['iy'] - FS, s['iy'] + 1.35 * FS + 4]
    return min(xs) - 12, min(ys) - 10, max(xs) + 12, max(ys) + 10


def donut(cid, segs, total, unit, title, vb):
    defs = ('<defs><pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" '
            'patternTransform="rotate(45)"><rect width="7" height="7" fill="#f8fafc"/>'
            '<line x1="0" y1="0" x2="0" y2="7" stroke="#cbd5e1" stroke-width="2.2"/>'
            '</pattern></defs>') if any(s['color'][0] == 'u' for s in segs) else ''
    g = ''
    for i, s in enumerate(segs):
        anc = 'start' if s['right'] else 'end'
        tx = s['lx'] + (3 if s['right'] else -3)
        g += (f'<g class="seg" data-i="{i}" tabindex="0" role="listitem" '
              f'aria-label="{s["label"]}: {s["n"]} of {total}, {s["pct"]:.1f} percent">'
              f'<path class="slice" d="{s["d"]}" fill="{s["color"]}" '
              f'style="--dx:{s["dx"]}px;--dy:{s["dy"]}px"/>'
              f'<circle class="dot" cx="{s["ctx"]:.1f}" cy="{s["cty"]:.1f}" r="2.2"/>'
              f'<polyline class="lead" points="{s["ctx"]:.1f},{s["cty"]:.1f} '
              f'{s["ix"]:.1f},{s["iy"]:.1f} {s["lx"]:.1f},{s["iy"]:.1f}"/>'
              f'<text class="lab" x="{tx:.1f}" y="{s["iy"]:.1f}" text-anchor="{anc}">'
              f'{s["label"]}<tspan class="v" x="{tx:.1f}" dy="1.35em">'
              f'{s["n"]:,}<tspan class="p">  {s["pct"]:.1f}%</tspan></tspan></text></g>')
    return f'''<section class="card" id="{cid}" data-total="{total:,}" data-unit="{unit}">
    <h2>{title}</h2>
    <svg viewBox="{vb}" role="list" aria-label="{title}: assessment coverage">
      {defs}
      <g class="ring">{g}</g>
      <text class="ctr-n" x="150" y="146">{total:,}</text>
      <text class="ctr-l" x="150" y="169">{unit}</text>
    </svg>
  </section>'''

E = [extents(KS), extents(AS)]
VB = (f'{min(e[0] for e in E):.0f} {min(e[1] for e in E):.0f} '
      f'{max(e[2] for e in E) - min(e[0] for e in E):.0f} '
      f'{max(e[3] for e in E) - min(e[1] for e in E):.0f}')

CSS = '''
:root{--ink:#0f172a;--body:#475569;--mute:#64748b;--line:#e2e8f0}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--body);-webkit-font-smoothing:antialiased;
 font:16px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:1120px;margin:0 auto;padding:60px 28px 72px}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:40px;margin:0 0 4px}
@media (max-width:980px){.charts{grid-template-columns:1fr}}
h1{color:var(--ink);font-size:29px;line-height:1.25;font-weight:650;letter-spacing:-.015em;margin:0 0 14px}
.lede{font-size:17px;max-width:64ch;margin:0 0 40px}
.lede b{color:var(--ink);font-weight:600}
.card{margin:0 0 30px}
.card h2{color:var(--ink);font-size:13px;font-weight:600;letter-spacing:.04em;
 text-transform:uppercase;margin:0 0 2px;padding-bottom:10px;border-bottom:1px solid var(--line)}
.card svg{display:block;width:100%;height:auto;overflow:visible}
.seg{cursor:pointer;outline:none}
.slice{transform-origin:150px 150px;transition:transform .18s cubic-bezier(.2,.8,.3,1)}
.ring.on .seg{opacity:.32;transition:opacity .18s}
.ring.on .seg.hot{opacity:1}
.ring.on .seg.hot .slice{transform:translate(var(--dx),var(--dy))}
.seg:focus-visible .slice{stroke:var(--ink);stroke-width:2}
.dot{fill:#94a3b8}
.lead{fill:none;stroke:#94a3b8;stroke-width:1}
.lab{fill:var(--body);font-size:13.5px}
.lab .v{fill:var(--ink);font-weight:650;font-variant-numeric:tabular-nums}
.lab .p{fill:var(--mute);font-weight:400}
.ctr-n{text-anchor:middle;fill:var(--ink);font-size:33px;font-weight:650;letter-spacing:-.02em;
 font-variant-numeric:tabular-nums}
.ctr-l{text-anchor:middle;fill:var(--mute);font-size:12px;letter-spacing:.05em;text-transform:uppercase}
.say{margin:44px 0 0;padding-top:26px;border-top:1px solid var(--line)}
.say h2{color:var(--ink);font-size:13px;font-weight:600;letter-spacing:.04em;
 text-transform:uppercase;margin:0 0 12px}
.say p{margin:0 0 14px;max-width:none;font-size:16.5px}
.say p:last-child{margin:0}
.defn{position:relative;color:var(--ink);border-bottom:1px dashed #94a3b8;cursor:help;
 outline:none}
.defn .pop{position:absolute;left:-14px;bottom:calc(100% + 11px);width:330px;z-index:20;
 background:#fff;border:1px solid var(--line);border-top:3px solid var(--ink);border-radius:9px;
 box-shadow:0 10px 30px -8px rgba(15,23,42,.22),0 2px 6px rgba(15,23,42,.06);
 padding:13px 15px 14px;font-size:13.5px;line-height:1.5;color:var(--body);text-align:left;
 opacity:0;visibility:hidden;transform:translateY(4px);transition:opacity .13s,transform .13s}
.defn:hover .pop,.defn:focus-visible .pop{opacity:1;visibility:visible;transform:translateY(0)}
.defn:focus-visible{border-bottom-color:var(--ink)}
/* the provenance line is a caption on the charts, so it carries no rule of its
   own — the divider below belongs to the statement that follows it */
.note{margin:14px 0 0;font-size:13px;color:var(--mute);max-width:none}
#tip{position:fixed;z-index:9;pointer-events:none;opacity:0;transform:translateY(4px);
 transition:opacity .13s,transform .13s;width:300px;background:#fff;border:1px solid var(--line);
 border-radius:9px;box-shadow:0 10px 30px -8px rgba(15,23,42,.22),0 2px 6px rgba(15,23,42,.06);
 padding:14px 16px 15px;border-top:3px solid var(--ink)}
#tip.on{opacity:1;transform:translateY(0)}
#tip .h{color:var(--ink);font-weight:600;font-size:14.5px}
#tip .fig{color:var(--ink);font-size:25px;font-weight:650;letter-spacing:-.02em;margin:7px 0 2px;
 font-variant-numeric:tabular-nums}
#tip .fig em{font-style:normal;font-size:14px;font-weight:500;color:var(--mute);margin-left:7px}
#tip .what{font-size:13.5px;line-height:1.5;margin:8px 0 0}
@media (prefers-reduced-motion:reduce){.slice,#tip,.ring.on .seg{transition:none}}
'''

JS = '''
const TIP=document.getElementById('tip'), D=__DATA__;
function show(cid,i,ev){
  const s=D[cid][i], card=document.getElementById(cid);
  card.querySelector('.ring').classList.add('on');
  card.querySelectorAll('.seg').forEach(g=>g.classList.toggle('hot',+g.dataset.i===i));
  card.querySelector('.ctr-n').textContent=s.n.toLocaleString();
  card.querySelector('.ctr-l').textContent=s.pct.toFixed(1)+'% of '+card.dataset.total;
  TIP.style.borderTopColor=s.color==='#e2e8f0'?'#94a3b8':(s.color[0]==='u'?'#cbd5e1':s.color);
  TIP.innerHTML='<div class="h">'+s.label+'</div><div class="fig">'+s.n.toLocaleString()+
    '<em>'+s.pct.toFixed(1)+'% of '+card.dataset.total+'</em></div>'+
    '<p class="what">'+s.what+'</p>';
  TIP.classList.add('on'); if(ev) move(ev);
}
function move(ev){
  const w=TIP.offsetWidth,h=TIP.offsetHeight;
  let x=ev.clientX+18, y=ev.clientY-h/2;
  if(x+w>innerWidth-12) x=ev.clientX-w-18;
  TIP.style.left=Math.max(12,x)+'px';
  TIP.style.top=Math.min(Math.max(12,y),innerHeight-h-12)+'px';
}
function hide(cid){
  const card=document.getElementById(cid);
  card.querySelector('.ring').classList.remove('on');
  card.querySelectorAll('.hot').forEach(e=>e.classList.remove('hot'));
  card.querySelector('.ctr-n').textContent=card.dataset.total;
  card.querySelector('.ctr-l').textContent=card.dataset.unit;
  TIP.classList.remove('on');
}
for(const cid of Object.keys(D)){
  const card=document.getElementById(cid);
  card.querySelectorAll('.seg').forEach(g=>{
    const i=+g.dataset.i;
    g.addEventListener('mouseenter',e=>show(cid,i,e));
    g.addEventListener('mousemove',move);
    g.addEventListener('focus',()=>{const r=g.getBoundingClientRect();
      show(cid,i,{clientX:r.left+r.width/2,clientY:r.top+r.height/2});});
    g.addEventListener('blur',()=>hide(cid));
  });
  card.addEventListener('mouseleave',()=>hide(cid));
}
// belt and braces: a fixed card must not outlive the pointer, the grid or a scroll
const hideAll=()=>{for(const c of Object.keys(D)) hide(c);};
const grid=document.querySelector('.charts');
if(grid) grid.addEventListener('mouseleave',hideAll);
addEventListener('scroll',()=>{if(TIP.classList.contains('on')) hideAll();},{passive:true});
addEventListener('blur',hideAll);
'''.replace('__DATA__', json.dumps(
    {'kers': [{k: s[k] for k in ('label','n','pct','color','what')} for s in KS],
     'aops': [{k: s[k] for k in ('label','n','pct','color','what')} for s in AS]}))

CHARTS = f'''  <div class="charts">
  {donut('aops', AS, NA, 'Adverse outcome pathways', 'Adverse outcome pathways', VB)}
  {donut('kers', KS, NK, 'Key event relationships', 'Key event relationships', VB)}
  </div>'''

SAY = f'''  <section class="say">
    <h2>What Ponder is for</h2>
    <p>Ponder reads the primary literature in full and drafts the assessment a relationship
      needs &mdash; biological plausibility, empirical support, quantitative understanding
      &mdash; written against the OECD Handbook&rsquo;s own criteria, with every sentence
      traceable to a span in a published paper.</p>
    <p>A pathway carries no more confidence than its relationships do. Where no key event
      relationship has been assessed there is no confidence in the pathway at all &mdash;
      not low confidence, but none stated &mdash; and that is the position of
      {sum(1 for r in wk if nf(r) == 0)} of the {NA} pathways in the wiki today. Confidence in an adverse outcome
      pathway is assembled link by link, which is why a single unwritten relationship can
      hold back a chain that is otherwise well evidenced.</p>
    <p>Ponder exists to make that work faster. It removes the weeks of reading that a single
      link demands before a word can be written, which is what keeps {len(unwritten):,}
      relationships empty. Where an assessment already exists, Ponder widens the evidence
      behind it and brings it up to date; where only a rating exists, it supplies the
      justification the rating has always implied.</p>
    <p>A person stays in the loop from end to end. Every statement Ponder extracts is shown
      beside the passage it came from, for a curator to accept or reject one at a time, and
      the rating is the curator&rsquo;s decision rather than the model&rsquo;s. Ponder does
      the reading and sets out the reasoning; the expert judges what the evidence is
      worth.</p>
  </section>'''

NOTE = f'''  <p class="note"><span class="defn" tabindex="0">Counted<span class="pop">A topic counts as
    written when its field holds at least 50 characters of visible text, excluding placeholders
    such as &ldquo;TBD&rdquo; and &ldquo;see below&rdquo;; ratings are the High / Moderate / Low
    values recorded by each parent AOP. A pathway counts as fully assessed when every one of its
    relationships carries both ratings and both narratives.</span></span> from the AOP-Wiki XML
    download, {RELEASE} quarterly release.</p>'''

HTML = f'''<!DOCTYPE html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Where the evidence is missing — AOP-Wiki coverage</title>
<style>{CSS}</style>
<div class="wrap">
  <h1>Of {NK:,} causal links in the AOP-Wiki, {len(full)} carry a complete assessment.</h1>
  <p class="lede">Every key event relationship is a claim that one biological event causes
    another, and the weight of evidence behind that claim is what makes it usable for a
    regulatory decision. For <b>{100*len(unwritten)/NK:.0f}% of relationships it has never been
    written down.</b> Hover a segment for what Ponder can do there.</p>
  {CHARTS}
  {NOTE}
  {SAY}
</div>
<div id="tip" role="tooltip"></div>
<script>{JS}</script>
</html>'''

# ── the same numbers and geometry, as a TypeScript module for the app ────────
def ts_module():
    # the app renders the AOP confidence palette; the standalone mock keeps its own
    APP_FILL = {'#1d4ed8': '#8cba6e', '#93b4fa': '#f0cf6a', '#e2e8f0': '#eebcaa'}

    def seg_ts(s):
        return ('    { label: %r, n: %d, pct: %.4f, color: %r, what: %r,\n'
                '      d: %r, dx: %.2f, dy: %.2f, ctx: %.2f, cty: %.2f,\n'
                '      ix: %.2f, iy: %.2f, lx: %.2f, right: %s },\n'
                % (s['label'], s['n'], s['pct'], APP_FILL.get(s['color'], s['color']),
                   s['what'], s['d'],
                   s['dx'], s['dy'], s['ctx'], s['cty'], s['ix'], s['iy'], s['lx'],
                   'true' if s['right'] else 'false')).replace("'", '"')
    charts = ''
    for cid, segs, total, unit, title in (
            ('aops', AS, NA, 'Adverse outcome pathways', 'Adverse outcome pathways'),
            ('kers', KS, NK, 'Key event relationships', 'Key event relationships')):
        charts += ('  {\n    id: "%s", title: "%s", unit: "%s", total: %d,\n'
                   '    viewBox: "%s",\n    segments: [\n%s    ],\n  },\n'
                   % (cid, title, unit, total, VB, ''.join(seg_ts(s) for s in segs)))
    return f'''// GENERATED by build_donuts.py from data/aop-wiki-snapshot.xml.
// Do not edit by hand: re-run the generator after a snapshot update and copy
// the file back in. Every figure below is counted, not asserted.
export interface CoverageSegment {{
  label: string; n: number; pct: number; color: string; what: string;
  d: string; dx: number; dy: number; ctx: number; cty: number;
  ix: number; iy: number; lx: number; right: boolean;
}}
export interface CoverageChart {{
  id: string; title: string; unit: string; total: number; viewBox: string;
  segments: CoverageSegment[];
}}

/** Quarterly release the counts were taken from. */
export const COVERAGE_RELEASE = '{RELEASE}'

export const COVERAGE = {{
  kers: {NK},
  fullyAssessed: {len(full)},
  partlyWritten: {NK - len(full) - len(unwritten)},
  noneWritten: {len(unwritten)},
  aops: {NA},
  aopsNoKerAssessed: {sum(1 for r in wk if nf(r) == 0)},
}}

export const COVERAGE_CHARTS: CoverageChart[] = [
{charts}]
'''


if __name__ == '__main__':
    (HERE / 'ponder_gap_donuts.html').write_text(HTML, encoding='utf-8')
    # Copy aopwikiCoverage.ts to frontend/src/ by hand after review (generated file).
    (HERE / 'aopwikiCoverage.ts').write_text(ts_module(), encoding='utf-8')
    print('KER:', [(s['label'], s['n'], round(s['pct'],1)) for s in KS])
    print('AOP:', [(s['label'], s['n'], round(s['pct'],1)) for s in AS])
    print('label y (ker):', [round(s['iy']) for s in KS], ' (aop):', [round(s['iy']) for s in AS])
    print('totals', NK, NA, '| wrote ponder_gap_donuts.html', len(HTML), 'bytes')
