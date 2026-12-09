"""Refurbished Ponder landing page, as a static mock.

Not a transcription of the current LandingPage.tsx: a redesign. A sticky
header, a hero that states the proposition and carries the three headline
figures, a band on how an assessment is produced, the coverage donuts with
the statement of purpose, and a page footer. The sign-in form is inert; the
numbers come from build_donuts, which reads the snapshot census.
"""
import base64, os, re, sys
sys.path.append(os.getcwd())
import build_donuts as B
import ponder_mark as M

APP_NAME, APP_VERSION = 'Ponder', '0.2.0'
TAGLINE = 'Causal relationship assessment helper for adverse outcome pathways'
CONTACT, GITHUB = 'lcladeira@uliege.be', 'https://github.com/luiz-ladeira/BH_agents'

LOGOS = [
    ('logos/biomech-ulg.png', 'biomech — University of Liège Research Unit',
     'http://www.biomech.ulg.ac.be/news/', 76),
    ('logos/giga.png', 'GIGA Institute, University of Liège',
     'https://www.giga.uliege.be/cms/c_4113263/fr/giga', 74),
    ('logos/uliege.png', 'University of Liège',
     'https://www.uliege.be/cms/c_8699436/fr/uliege', 104),
]

def data_uri(path):
    """The mock is read as a single file, so the marks travel inside it."""
    return 'data:image/png;base64,' + base64.b64encode(open(path, 'rb').read()).decode()

POINTS = [
    ('Read, not recalled',
     'Open-access papers are retrieved, read in full and reduced to statements. Every '
     'sentence Ponder writes cites one, and a citation with no statement behind it is '
     'refused before you ever see it.'),
    ('Structured like the page it will become',
     'Biological plausibility, empirical support and quantitative understanding, each '
     'rated with its reasons and its uncertainties stated, following the OECD '
     'Users&rsquo; Handbook.'),
    ('Yours to accept or reject',
     'Accept or reject each piece of evidence, override any rating with your own '
     'reasoning, and export the result. What the model produced and what you decided '
     'stay distinguishable.'),
]

# the donut page's CSS, minus the rules that would fight this page's own
donut_css = B.CSS
for rule in (r'body\{[^}]*\}', r'\.wrap\{[^}]*\}', r'h1\{[^}]*\}',
             r'\.lede\{[^}]*\}', r'\.lede b\{[^}]*\}', r':root\{[^}]*\}'):
    donut_css = re.sub(rule, '', donut_css)

CSS = '''
:root{--ink:#0f172a;--body:#475569;--mute:#64748b;--line:#e2e8f0;--primary:#0b5fa5;
 --soft:#f8fafc;--measure:none}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
#top,#how,#gap,#signin{scroll-margin-top:88px}
body{margin:0;background:#fff;color:var(--ink);-webkit-font-smoothing:antialiased;
 font:16px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--primary)}
.shell{max-width:1120px;margin:0 auto;padding:0 28px}
/* ── header ───────────────────────────────────────────────────────────── */
header{position:sticky;top:0;z-index:50;background:#fff;
 border-bottom:1px solid transparent;transition:border-color .2s,box-shadow .2s}
header.lifted{border-bottom-color:var(--line);box-shadow:0 1px 14px rgba(15,23,42,.05)}
.bar{display:flex;align-items:center;justify-content:space-between;height:66px}
.brand{display:flex;align-items:center;gap:11px;text-decoration:none;color:var(--ink)}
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
.btn:hover{background:#0a5490}
.btn.ghost{background:none;color:var(--primary);padding:9px 2px;font-weight:600}
.btn.ghost:hover{background:none;color:#0a5490}
/* the generic link colour outranks .btn and .brand on specificity, which left
   white-on-blue text grey and the wordmark link-blue — pin both here */
a.btn,.nav a.btn{color:#fff}
a.btn.ghost,.nav a.btn.ghost{color:var(--primary)}
a.brand,a.brand .name{color:var(--ink)}
/* ── hero ─────────────────────────────────────────────────────────────── */
.hero{padding:76px 0 68px}
.hero-grid{display:grid;grid-template-columns:1.12fr .88fr;gap:76px;align-items:start}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;
 color:var(--primary);margin:0 0 16px}
.hero h1{font-size:3.05rem;line-height:1.07;font-weight:700;letter-spacing:-.032em;
 margin:0 0 20px;max-width:14ch}
.sub{font-size:18.5px;line-height:1.58;color:#334155;margin:0 0 20px;max-width:56ch}
.explain{font-size:14.5px;line-height:1.7;color:var(--mute);margin:0 0 30px;max-width:54ch}
.explain strong{color:#334155;font-weight:600}
.cta{display:flex;align-items:center;gap:20px;margin:0 0 38px}
.figs{display:flex;gap:40px;flex-wrap:wrap;padding-top:26px;border-top:1px solid var(--line)}
.fig .n{font-size:27px;font-weight:650;letter-spacing:-.02em;font-variant-numeric:tabular-nums;
 line-height:1.1}
.fig .k{font-size:13px;color:var(--mute);margin-top:4px;max-width:19ch;line-height:1.45}
.fig.dim .n{color:#94a3b8}
/* ── sign-in ──────────────────────────────────────────────────────────── */
.signin{background:#fff;border-radius:16px;border:1px solid var(--line);
 box-shadow:0 18px 50px rgba(15,23,42,.08);padding:28px 28px 24px}
.signin h2{font-size:18px;margin:0 0 4px}
.signin .note2{font-size:12.5px;color:var(--mute);margin:0 0 20px}
.signin label{font-size:12px;font-weight:600;color:#334155;margin-bottom:5px;display:block}
.signin input{width:100%;font-size:14px;padding:10px 12px;border-radius:9px;
 border:1px solid #cbd5e1;background:#fff;color:var(--ink)}
.signin input:focus{outline:2px solid #bfdbfe;outline-offset:0;border-color:var(--primary)}
.pwrap{position:relative}
.pwrap input{padding-right:54px}
.reveal{position:absolute;right:6px;top:50%;transform:translateY(-50%);background:none;
 border:none;cursor:pointer;padding:4px 7px;font-size:11.5px;font-weight:600;
 color:var(--mute);border-radius:6px}
.signin .btn{width:100%;padding:11px 16px;font-size:14.5px}
.invite{font-size:12px;color:var(--mute);line-height:1.6;margin:18px 0 0;padding-top:15px;
 border-top:1px solid #f1f5f9}
/* ── how it works ─────────────────────────────────────────────────────── */
.band{background:var(--soft);border-top:1px solid var(--line);
 border-bottom:1px solid var(--line);padding:66px 0}
.sec-h{font-size:25px;line-height:1.3;font-weight:650;letter-spacing:-.018em;margin:0 0 10px}
.sec-l{font-size:16px;color:var(--body);max-width:var(--measure);margin:0 0 38px}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}
.step{background:#fff;border:1px solid var(--line);border-radius:14px;padding:24px 24px 26px}
.step .num{width:26px;height:26px;border-radius:8px;background:#eaf2fa;color:var(--primary);
 font-size:12.5px;font-weight:700;display:flex;align-items:center;justify-content:center;
 margin-bottom:14px}
.step h3{font-size:15px;font-weight:650;margin:0 0 7px;letter-spacing:-.005em}
.step p{font-size:13.5px;line-height:1.65;color:var(--mute);margin:0}
/* ── the gap ──────────────────────────────────────────────────────────── */
.gap{padding:76px 0 84px}
.about{background:var(--soft);border-top:1px solid var(--line);padding:60px 0 64px}
.logos{display:grid;grid-template-columns:repeat(3,1fr);align-items:center;
 justify-items:center;gap:40px;margin-top:36px}
@media (max-width:900px){.logos{grid-template-columns:1fr;gap:34px}}
.logos a{display:block;line-height:0;opacity:.88;transition:opacity .18s}
.logos a:hover{opacity:1}
.logos img{display:block;width:auto}
.gap-in{max-width:none}
/* ── footer ───────────────────────────────────────────────────────────── */
footer{border-top:1px solid #1e293b;background:#0f172a;color:#64748b;font-size:12.5px;
 padding:16px 20px;display:flex;align-items:center;justify-content:center;gap:16px;
 flex-wrap:wrap}
footer a{color:#94a3b8;text-decoration:none}
footer a:hover{color:#cbd5e1}
footer .dot{color:#334155}
@media (max-width:900px){
  .hero-grid{grid-template-columns:1fr;gap:44px}
  .hero h1{font-size:2.4rem;max-width:18ch}
  .three{grid-template-columns:1fr}
  .nav a{display:none}
}
''' + M.MARK_CSS + donut_css + '''
/* every body-text block in a full-width section shares one measure, so
   "What Ponder is for", the note and About line up with the leads above them */
.say p,.note{max-width:var(--measure)}
'''

steps = ''.join(
    f'<div class="step"><div class="num">{i+1}</div><h3>{t}</h3><p>{b}</p></div>'
    for i, (t, b) in enumerate(POINTS))

JS = M.MARK_JS + '''
ponderMark('brandmark');
addEventListener('scroll',()=>{
  document.querySelector('header').classList.toggle('lifted',scrollY>8);
},{passive:true});
// scroll in-page links by script: inside a sandboxed iframe (the artifact
// viewer) a bare fragment href is a frame navigation, which blanks the page
document.querySelectorAll('a[href^="#"]').forEach(a=>{
  a.addEventListener('click',e=>{
    const t=document.getElementById(a.getAttribute('href').slice(1));
    if(!t) return;
    e.preventDefault();
    t.scrollIntoView({block:'start',
      behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
  });
});
// the nav tracks where you are, so a link reads as navigation and not decoration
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
''' + B.JS

HTML = f'''<!DOCTYPE html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{APP_NAME} &mdash; {TAGLINE}</title>
<style>{CSS}</style>

<header>
  <div class="shell bar">
    <a class="brand" href="#top">{M.mark_svg('brandmark', 30)}<span class="name">{APP_NAME}</span></a>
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
          <div class="fig dim"><div class="n">{len(B.unwritten):,}</div>
            <div class="k">have none written at all</div></div>
        </div>
      </div>
      <aside>
        <div class="signin" id="signin">
          <form id="signin-form">
            <h2>Sign in</h2>
            <p class="note2">Access is by invitation.</p>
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
          <p class="invite">No account? Accounts are issued by the administrator &mdash; write to
            <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>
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
      <div class="gap-in">
        <p class="eyebrow">The gap in the wiki today</p>
        <h2 class="sec-h">Of {B.NK:,} causal links in the AOP-Wiki, {len(B.full)} carry a
          complete assessment.</h2>
        <p class="sec-l">The weight of evidence behind a relationship is what makes it usable for
          a regulatory decision. For {100*len(B.unwritten)/B.NK:.0f}% of relationships it has
          never been written down. Hover a segment for what it holds.</p>
{B.CHARTS}
{B.NOTE}
{B.SAY}
      </div>
    </div>
  </section>
  <section class="about" id="about">
    <div class="shell">
      <p class="eyebrow">About</p>
      <h2 class="sec-h">Developed at the University of Liège.</h2>
      <p class="sec-l">Ponder is built in the Biomechanics Research Unit and the GIGA Institute of
        the University of Liège.</p>
      <div class="logos">{''.join(f'<a href="{url}" target="_blank" rel="noopener noreferrer">'
                 f'<img src="{data_uri(p)}" alt="{alt}" height="{h}" style="height:{h}px">'
                 f'</a>' for p, alt, url, h in LOGOS)}</div>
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
open('ponder_landing_mock.html', 'w').write(HTML)

STANDALONE = f'''<!DOCTYPE html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{APP_NAME} mark &mdash; interactive</title>
<style>
body{{margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;
 justify-content:center;gap:34px;background:#fff;color:#0f172a;
 font:16px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
.row{{display:flex;align-items:center;gap:52px}}
.hint{{font-size:14px;color:#5b6980;max-width:46ch;text-align:center;line-height:1.6}}
.hint b{{color:#0f172a;font-weight:600}}
{M.MARK_CSS}
</style>
<div class="row">{M.mark_svg('big', 220)}{M.mark_svg('mid', 96)}{M.mark_svg('small', 44)}</div>
<p class="hint"><b>Hover a mark</b> and it breathes: the two events trade weight slowly and
  slightly out of step, and the whole mark sways a couple of degrees. Moving away lets it
  settle back from wherever it had reached.</p>
<script>{M.MARK_JS}
['big','mid','small'].forEach(ponderMark);
</script>
</html>'''
open('ponder_mark_interactive.html', 'w').write(STANDALONE)
print('landing', len(HTML), 'bytes | mark page', len(STANDALONE), 'bytes')
