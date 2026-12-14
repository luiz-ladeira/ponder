"""Ponder landing page, AOP palette — a second mock for evaluation only.

Same structure as ponder_landing_mock.html; different skin. The colour
language is the one AOP work already uses: pastel green / yellow / red for
level of confidence, over white, warm grey and near-black chrome. The trio is
spent where it carries meaning — the coverage segments, the headline figures,
the three step markers — and nowhere decorative.

Nothing from the third-party AOP-Wiki mark is reproduced; only the palette
idiom is borrowed.
"""
import base64, os, re, sys
sys.path.append(os.getcwd())
import build_donuts as B
import ponder_mark as M

APP_NAME, APP_VERSION = 'Ponder', '0.3.0.dev0'
TAGLINE = 'Causal relationship assessment helper for adverse outcome pathways'
CONTACT, GITHUB = 'lcladeira@uliege.be', 'https://github.com/luiz-ladeira/BH_agents'

# ── palette ─────────────────────────────────────────────────────────────────
INK, BODY, MUTE = '#1f2328', '#4b5157', '#767d83'
LINE, SOFT = '#e4e5e0', '#f6f7f4'
GREEN_MID, GREEN_PALE = '#8cba6e', '#dcebd1'
GREY, GREY_HOVER, GREY_PALE = '#3f464c', '#2b3136', '#eceee9'   # chrome: buttons, links, marks
YELLOW_MID, YELLOW_PALE, YELLOW_INK = '#f0cf6a', '#fbeec2', '#7d6212'
RED, RED_MID, RED_PALE = '#a8432a', '#eebcaa', '#f7d7cb'

SEGMENTS = {              # the donut fills, in confidence order
    '#1d4ed8': GREEN_MID,     # fully assessed
    '#93b4fa': YELLOW_MID,    # partly written
    '#e2e8f0': RED_MID,       # nothing written
}
CHROME = {                # slate chrome -> warm neutral chrome
    '#0f172a': INK, '#475569': BODY, '#64748b': MUTE, '#94a3b8': '#a7adb3',
    '#e2e8f0': LINE, '#f8fafc': SOFT, '#cbd5e1': '#cfd2cc', '#f1f5f9': '#eceee9',
    '#1d4ed8': GREY, '#0b5fa5': GREY,
}

def swap(text, table):
    for a, b in table.items():
        text = text.replace(a, b)
    return text

# segment fills first (they share a hex with the chrome), then the chrome map
CHARTS = swap(swap(B.CHARTS, SEGMENTS), CHROME)
JS_DONUT = swap(swap(B.JS, SEGMENTS), CHROME)
SAY, NOTE = B.SAY, B.NOTE
donut_css = B.CSS
for rule in (r'body\{[^}]*\}', r'\.wrap\{[^}]*\}', r'h1\{[^}]*\}',
             r'\.lede\{[^}]*\}', r'\.lede b\{[^}]*\}', r':root\{[^}]*\}'):
    donut_css = re.sub(rule, '', donut_css)
donut_css = swap(donut_css, CHROME)

STEPS = [
    ('Read, not recalled', GREY_PALE, GREY,
     'Open-access papers are retrieved, read in full and reduced to statements. Every '
     'sentence Ponder writes cites one, and a citation with no statement behind it is '
     'refused before you ever see it.'),
    ('Structured like the page it will become', GREY_PALE, GREY,
     'Biological plausibility, empirical support and quantitative understanding, each '
     'rated with its reasons and its uncertainties stated, following the OECD '
     'Users&rsquo; Handbook.'),
    ('Yours to accept or reject', GREY_PALE, GREY,
     'Accept or reject each piece of evidence, override any rating with your own '
     'reasoning, and export the result. What the model produced and what you decided '
     'stay distinguishable.'),
]
LOGOS = [
    ('logos/biomech-ulg.png', 'biomech — University of Liège Research Unit',
     'http://www.biomech.ulg.ac.be/', 76),
    ('logos/giga.png', 'GIGA Institute, University of Liège',
     'https://www.giga.uliege.be/cms/c_4113263/fr/giga', 74),
    ('logos/uliege.png', 'University of Liège',
     'https://www.uliege.be/cms/c_8699436/fr/uliege', 104),
]
data_uri = lambda p: 'data:image/png;base64,' + base64.b64encode(open(p, 'rb').read()).decode()

CSS = ('''
:root{--ink:''' + INK + ''';--body:''' + BODY + ''';--mute:''' + MUTE + ''';--line:''' + LINE + ''';
 --primary:''' + GREY + ''';--soft:''' + SOFT + ''';--measure:none}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
#top,#how,#gap,#about,#signin{scroll-margin-top:88px}
body{margin:0;background:#fff;color:var(--ink);-webkit-font-smoothing:antialiased;
 font:16px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--primary)}
.shell{max-width:1120px;margin:0 auto;padding:0 28px}
header{position:sticky;top:0;z-index:50;background:#fff;border-bottom:1px solid transparent;
 transition:border-color .2s,box-shadow .2s}
header.lifted{border-bottom-color:var(--line);box-shadow:0 1px 14px rgba(31,35,40,.06)}
.bar{display:flex;align-items:center;justify-content:space-between;height:66px}
.brand{display:flex;align-items:center;gap:11px;text-decoration:none}
.brand .name{font-size:17.5px;font-weight:650;letter-spacing:-.01em}
.nav{display:flex;align-items:center;gap:26px}
.nav a{font-size:14px;color:var(--body);text-decoration:none}
.nav a:not(.btn){position:relative;padding:7px 0}
.nav a:not(.btn)::after{content:'';position:absolute;left:0;right:0;bottom:0;height:2px;
 background:var(--primary);border-radius:2px;transform:scaleX(0);transform-origin:left;
 transition:transform .2s cubic-bezier(.2,.8,.3,1)}
.nav a:hover:not(.btn){color:var(--ink)}
.nav a:hover:not(.btn)::after,.nav a.on:not(.btn)::after{transform:scaleX(1)}
.nav a.on:not(.btn){color:var(--ink);font-weight:600}
.btn{display:inline-flex;align-items:center;justify-content:center;font-size:14px;
 font-weight:600;padding:9px 16px;border-radius:9px;border:none;background:var(--primary);
 color:#fff;text-decoration:none;cursor:pointer;transition:background .15s}
.btn:hover{background:''' + GREY_HOVER + '''}
.btn.ghost{background:none;color:var(--primary);padding:9px 2px;font-weight:600}
a.btn,.nav a.btn{color:#fff}
a.btn.ghost,.nav a.btn.ghost{color:var(--primary)}
a.brand,a.brand .name{color:var(--ink)}
.hero{padding:76px 0 68px}
.hero-grid{display:grid;grid-template-columns:1.12fr .88fr;gap:76px;align-items:start}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;
 color:var(--primary);margin:0 0 16px}
.hero h1{font-size:3.05rem;line-height:1.07;font-weight:700;letter-spacing:-.032em;
 margin:0 0 18px;max-width:14ch;color:var(--ink)}
.trio{display:flex;gap:6px;margin:0 0 22px}
.trio span{height:5px;width:46px;border-radius:3px}
.sub{font-size:18.5px;line-height:1.58;color:#3b4147;margin:0 0 20px;max-width:56ch}
.explain{font-size:14.5px;line-height:1.7;color:var(--mute);margin:0 0 30px;max-width:54ch}
.explain strong{color:#3b4147;font-weight:600}
.cta{display:flex;align-items:center;gap:20px;margin:0 0 38px}
.figs{display:flex;gap:40px;flex-wrap:wrap;padding-top:26px;border-top:1px solid var(--line)}
.fig .n{font-size:27px;font-weight:650;letter-spacing:-.02em;line-height:1.1;
 font-variant-numeric:tabular-nums}
.fig .k{font-size:13px;color:var(--mute);margin-top:4px;max-width:19ch;line-height:1.45}
.signin{background:#fff;border-radius:16px;border:1px solid var(--line);
 box-shadow:0 18px 50px rgba(31,35,40,.09);padding:28px 28px 24px}
.signin h2{font-size:18px;margin:0 0 4px}
.signin .notice{font-size:12.5px;line-height:1.55;color:var(--body);margin:10px 0 20px;
 padding:11px 13px;background:var(--soft);border:1px solid var(--line);
 border-left:3px solid ''' + YELLOW_MID + ''';border-radius:0 8px 8px 0}
.signin label{font-size:12px;font-weight:600;color:#3b4147;margin-bottom:5px;display:block}
.signin input{width:100%;font-size:14px;padding:10px 12px;border-radius:9px;
 border:1px solid #cfd2cc;background:#fff;color:var(--ink)}
.signin input:focus{outline:2px solid #d6d8d3;border-color:var(--primary)}
.pwrap{position:relative}
.pwrap input{padding-right:54px}
.reveal{position:absolute;right:6px;top:50%;transform:translateY(-50%);background:none;
 border:none;cursor:pointer;padding:4px 7px;font-size:11.5px;font-weight:600;
 color:var(--mute);border-radius:6px}
.signin .btn{width:100%;padding:11px 16px;font-size:14.5px}
.invite{font-size:12px;color:var(--mute);line-height:1.6;margin:18px 0 0;padding-top:15px;
 border-top:1px solid #eceee9}
.band{background:var(--soft);border-top:1px solid var(--line);border-bottom:1px solid var(--line);
 padding:66px 0}
.sec-h{font-size:25px;line-height:1.3;font-weight:650;letter-spacing:-.018em;margin:0 0 10px;
 color:var(--ink)}
.sec-l{font-size:16px;color:var(--body);max-width:var(--measure);margin:0 0 38px}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}
.step{background:#fff;border:1px solid var(--line);border-radius:14px;padding:24px 24px 26px}
.step .num{width:26px;height:26px;border-radius:8px;font-size:12.5px;font-weight:700;
 display:flex;align-items:center;justify-content:center;margin-bottom:14px}
.step h3{font-size:15px;font-weight:650;margin:0 0 7px;letter-spacing:-.005em;color:var(--ink)}
.step p{font-size:13.5px;line-height:1.65;color:var(--mute);margin:0}
.gap{padding:76px 0 84px}
.about{background:var(--soft);border-top:1px solid var(--line);padding:60px 0 64px}
.logos{display:grid;grid-template-columns:repeat(3,1fr);align-items:center;
 justify-items:center;gap:40px;margin-top:36px}
@media (max-width:900px){.logos{grid-template-columns:1fr;gap:34px}}
.logos a{display:block;line-height:0;opacity:.88;transition:opacity .18s}
.logos a:hover{opacity:1}
.logos img{display:block;width:auto}
footer{border-top:1px solid #343a40;background:''' + INK + ''';color:#9aa1a7;font-size:12.5px;
 padding:16px 20px;display:flex;align-items:center;justify-content:center;gap:16px;
 flex-wrap:wrap}
footer a{color:#c3c9ce;text-decoration:none}
footer a:hover{color:#fff}
footer .dot{color:#565d64}
@media (max-width:900px){
  .hero-grid{grid-template-columns:1fr;gap:44px}
  .hero h1{font-size:2.4rem;max-width:18ch}
  .three{grid-template-columns:1fr}
  .nav a:not(.btn){display:none}
}
''' + swap(M.MARK_CSS, CHROME) + donut_css + '''
.say p,.note{max-width:var(--measure)}
''')

steps = ''.join(
    f'<div class="step"><div class="num" style="background:{bg};color:{fg}">{i+1}</div>'
    f'<h3>{t}</h3><p>{b}</p></div>'
    for i, (t, bg, fg, b) in enumerate(STEPS))
logos = ''.join(
    f'<a href="{url}" target="_blank" rel="noopener noreferrer">'
    f'<img src="{data_uri(p)}" alt="{alt}" height="{h}" style="height:{h}px"></a>'
    for p, alt, url, h in LOGOS)

JS = M.MARK_JS + '''
ponderMark('brandmark');
addEventListener('scroll',()=>{
  document.querySelector('header').classList.toggle('lifted',scrollY>8);
},{passive:true});
document.querySelectorAll('a[href^="#"]').forEach(a=>{
  a.addEventListener('click',e=>{
    const t=document.getElementById(a.getAttribute('href').slice(1));
    if(!t) return;
    e.preventDefault();
    t.scrollIntoView({block:'start',
      behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
  });
});
const navLinks=[...document.querySelectorAll('.nav a[href^="#"]:not(.btn)')];
const spy=new IntersectionObserver(es=>{
  es.forEach(e=>{
    const l=navLinks.find(a=>a.getAttribute('href')==='#'+e.target.id);
    if(l) l.classList.toggle('on', e.isIntersecting&&e.intersectionRatio>0.08);
  });
},{rootMargin:'-88px 0px -55% 0px',threshold:[0,0.08,0.3]});
navLinks.forEach(a=>{const t=document.querySelector(a.getAttribute('href')); if(t) spy.observe(t);});
document.getElementById('signin-form').addEventListener('submit',e=>e.preventDefault());
document.querySelector('.reveal').addEventListener('click',()=>{
  const f=document.getElementById('pw'), hidden=f.type==='password';
  f.type=hidden?'text':'password';
  document.querySelector('.reveal').textContent=hidden?'Hide':'Show';
});
''' + JS_DONUT

HTML = f'''<!DOCTYPE html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{APP_NAME} &mdash; {TAGLINE}</title>
<style>{CSS}</style>

<header>
  <div class="shell bar">
    <a class="brand" href="#top">{M.mark_svg('brandmark', 30, INK)}<span class="name">{APP_NAME}</span></a>
    <nav class="nav">
      <a href="#how">How it works</a>
      <a href="#gap">Coverage</a>
      <a href="#about">About</a>
      <a href="mailto:{CONTACT}">Contact</a>
      <a class="btn" href="#signin">Sign in</a>
    </nav>
  </div>
</header>

<main id="top">
  <section class="hero">
    <div class="shell hero-grid">
      <div>
        <p class="eyebrow">Adverse outcome pathways</p>
        <h1>Weight of evidence for every link in a pathway.</h1>
        <div class="trio" aria-hidden="true">
          <span style="background:{GREEN_MID}"></span>
          <span style="background:{YELLOW_MID}"></span>
          <span style="background:{RED_MID}"></span>
        </div>
        <p class="sub">Ponder reads the primary literature in full and drafts the assessment a
          key event relationship needs &mdash; biological plausibility, empirical support,
          quantitative understanding &mdash; with every claim traceable to the paper it came
          from.</p>
        <p class="explain">An <strong>Adverse Outcome Pathway</strong> describes how a molecular
          initiating event leads, through a chain of key events, to an adverse outcome. Each link
          in that chain is a <strong>Key Event Relationship</strong>, and the case for it rests on
          the published evidence.</p>
        <div class="cta">
          <a class="btn" href="#signin">Sign in</a>
          <a class="btn ghost" href="#gap">See the coverage &#8594;</a>
        </div>
        <div class="figs">
          <div class="fig"><div class="n">{B.NK:,}</div>
            <div class="k">causal links in the AOP-Wiki</div></div>
          <div class="fig"><div class="n">{len(B.full)}</div>
            <div class="k">carry a complete assessment</div></div>
          <div class="fig"><div class="n">{len(B.unwritten):,}</div>
            <div class="k">have none written at all</div></div>
        </div>
      </div>
      <aside>
        <div class="signin" id="signin">
          <form id="signin-form">
            <h2>Sign in</h2>
            <p class="notice">Ponder is under development. At this stage we are testing it to
              get it ready for the community, and testing access is by invitation.</p>
            <div style="margin-bottom:14px">
              <label for="em">Email</label>
              <input id="em" type="email" autocomplete="username">
            </div>
            <div style="margin-bottom:20px">
              <label for="pw">Password</label>
              <div class="pwrap">
                <input id="pw" type="password" autocomplete="current-password">
                <button type="button" class="reveal">Show</button>
              </div>
            </div>
            <button type="submit" class="btn">Sign in</button>
          </form>
          <p class="invite">Are you an AOP developer and would like to test Ponder?
            <a href="mailto:{CONTACT}">Get in touch!</a></p>
        </div>
      </aside>
    </div>
  </section>

  <section class="band" id="how">
    <div class="shell">
      <p class="eyebrow">How an assessment is produced</p>
      <h2 class="sec-h">Evidence first, structure second, judgement last.</h2>
      <p class="sec-l">Each assessment is assembled in the open: the papers it rests on, the
        reasoning drawn from them, and the decision left to the person reviewing it.</p>
      <div class="three">{steps}</div>
    </div>
  </section>

  <section class="gap" id="gap">
    <div class="shell">
      <p class="eyebrow">The gap in the wiki today</p>
      <h2 class="sec-h">Of {B.NK:,} causal links in the AOP-Wiki, {len(B.full)} carry a complete
        assessment.</h2>
      <p class="sec-l">The weight of evidence behind a relationship is what makes it usable for
        a regulatory decision. For {100*len(B.unwritten)/B.NK:.0f}% of relationships it has
        never been written down. Hover a segment for what it holds.</p>
{CHARTS}
{NOTE}
{SAY}
    </div>
  </section>

  <section class="about" id="about">
    <div class="shell">
      <p class="eyebrow">About</p>
      <h2 class="sec-h">Developed at the University of Liège.</h2>
      <p class="sec-l">Ponder is built in the Biomechanics Research Unit and the GIGA Institute
        of the University of Liège.</p>
      <div class="logos">{logos}</div>
    </div>
  </section>
</main>

<footer>
  <span>{APP_NAME} v{APP_VERSION}</span><span class="dot">&middot;</span>
  <a href="{GITHUB}" target="_blank" rel="noopener noreferrer">GitHub &#8599;</a>
  <span class="dot">&middot;</span><a href="mailto:{CONTACT}">Contact</a>
</footer>
<div id="tip" role="tooltip"></div>
<script>{JS}</script>
</html>'''
open('ponder_landing_mock_aop.html', 'w').write(HTML)
print('wrote ponder_landing_mock_aop.html', len(HTML), 'bytes')
