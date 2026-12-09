/**
 * The public front page: what Ponder is, what the wiki is missing, and the
 * way in.
 *
 * Three bands. The hero states the proposition and carries the three figures
 * the rest of the page earns; the second says how an assessment is produced;
 * the third shows how much of the AOP-Wiki currently carries one, which is
 * the case for the tool existing. Sign-in sits beside the hero, because the
 * two audiences — a visitor sent a link, and the assessor who opens this
 * every morning — should not have to scroll past each other.
 *
 * No API key is asked here. A key is not a credential for Ponder, it is a
 * setting of the account, and asking for two secrets on one form invites
 * people to paste the wrong one into the wrong box. It is set in the console
 * after signing in.
 *
 * In-page links scroll by script rather than by fragment: the page is also
 * read inside sandboxed frames, where a bare hash href is a frame navigation.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { APP_NAME, CONTACT_EMAIL } from '../appInfo'
import { COVERAGE, COVERAGE_RELEASE } from '../aopwikiCoverage'
import { apiError, setToken, type User } from '../session'
import CoverageDonuts from './CoverageDonuts'
import Footer from './Footer'
import PonderMark from './PonderMark'

const INK = '#1f2328'
const MUTED = '#767d83'
const PRIMARY = '#3f464c'

const input: React.CSSProperties = {
  width: '100%', fontSize: 14, padding: '10px 12px', borderRadius: 9,
  border: '1px solid #cfd2cc', boxSizing: 'border-box', background: 'white',
  color: INK,
}
const label: React.CSSProperties = {
  fontSize: 12, fontWeight: 600, color: '#3b4147', marginBottom: 5, display: 'block',
}

/** How an assessment is produced, in three claims it can actually back up. */
const STEPS: { title: string; body: string }[] = [
  {
    title: 'Read, not recalled',
    body: 'Open-access papers are retrieved, read in full and reduced to statements. '
        + 'Every sentence Ponder writes cites one, and a citation with no statement '
        + 'behind it is refused before you ever see it.',
  },
  {
    title: 'Structured like the page it will become',
    body: 'Biological plausibility, empirical support and quantitative understanding, '
        + 'each rated with its reasons and its uncertainties stated, following the '
        + 'OECD Users’ Handbook.',
  },
  {
    title: 'Yours to accept or reject',
    body: 'Accept or reject each piece of evidence, override any rating with your own '
        + 'reasoning, and export the result. What the model produced and what you '
        + 'decided stay distinguishable.',
  },
]

/** Where Ponder is developed. Files live in frontend/public/logos/. */
const LOGOS: { src: string; alt: string; href: string; h: number }[] = [
  { src: '/logos/biomech-ulg.png', alt: 'biomech — University of Liège Research Unit',
    href: 'http://www.biomech.ulg.ac.be/news/', h: 76 },
  { src: '/logos/giga.png', alt: 'GIGA Institute, University of Liège',
    href: 'https://www.giga.uliege.be/cms/c_4113263/fr/giga', h: 74 },
  { src: '/logos/uliege.png', alt: 'University of Liège',
    href: 'https://www.uliege.be/cms/c_8699436/fr/uliege', h: 104 },
]

const n = (v: number) => v.toLocaleString('en-GB')

const CSS = `
.pl{--pl-measure:none}
.pl a{color:#3f464c}
.pl .shell{max-width:1120px;margin:0 auto;padding:0 28px}
#pl-top,#pl-how,#pl-gap,#pl-about,#pl-signin{scroll-margin-top:88px}
.pl-head{position:sticky;top:0;z-index:50;background:#fff;
 border-bottom:1px solid transparent;transition:border-color .2s,box-shadow .2s}
.pl-head.lifted{border-bottom-color:#e4e5e0;box-shadow:0 1px 14px rgba(31,35,40,.05)}
.pl-bar{display:flex;align-items:center;justify-content:space-between;height:66px}
.pl-brand{display:flex;align-items:center;gap:11px;text-decoration:none;color:#1f2328}
.pl-brand .name{font-size:17.5px;font-weight:650;letter-spacing:-.01em}
.pl-nav{display:flex;align-items:center;gap:26px}
.pl-nav a{font-size:14px;color:#4b5157;text-decoration:none}
.pl-nav a:not(.pl-btn){position:relative;padding:7px 0}
.pl-nav a:not(.pl-btn)::after{content:'';position:absolute;left:0;right:0;bottom:0;height:2px;
 background:#3f464c;border-radius:2px;transform:scaleX(0);transform-origin:left;
 transition:transform .2s cubic-bezier(.2,.8,.3,1)}
.pl-nav a:hover:not(.pl-btn){color:#1f2328}
.pl-nav a:hover:not(.pl-btn)::after,.pl-nav a.on:not(.pl-btn)::after{transform:scaleX(1)}
.pl-nav a.on:not(.pl-btn){color:#1f2328;font-weight:600}
.pl-btn{display:inline-flex;align-items:center;justify-content:center;font-size:14px;
 font-weight:600;padding:9px 16px;border-radius:9px;border:none;background:#3f464c;
 color:#fff;text-decoration:none;cursor:pointer;transition:background .15s}
.pl-btn:hover{background:#2b3136}
.pl-btn.ghost{background:none;color:#3f464c;padding:9px 2px}
.pl-btn.ghost:hover{background:none;color:#2b3136}
/* the generic link colour outranks .pl-btn and .pl-brand on specificity, which
   left white-on-blue text grey and the wordmark link-blue — pin both here */
.pl a.pl-btn,.pl .pl-nav a.pl-btn{color:#fff}
.pl a.pl-btn.ghost,.pl .pl-nav a.pl-btn.ghost{color:#3f464c}
.pl a.pl-brand,.pl a.pl-brand .name{color:#1f2328}
.pl-hero{padding:76px 0 68px}
.pl-hero-grid{display:grid;grid-template-columns:1.12fr .88fr;gap:76px;align-items:start}
.pl-eyebrow{font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;
 color:#3f464c;margin:0 0 16px}
.pl-hero h1{font-size:3.05rem;line-height:1.07;font-weight:700;letter-spacing:-.032em;
 margin:0 0 18px;max-width:14ch}
.pl-trio{display:flex;gap:6px;margin:0 0 22px}
.pl-trio span{height:5px;width:46px;border-radius:3px}
.pl-sub{font-size:18.5px;line-height:1.58;color:#3b4147;margin:0 0 20px;max-width:56ch}
.pl-explain{font-size:14.5px;line-height:1.7;color:#767d83;margin:0 0 30px;max-width:54ch}
.pl-explain strong{color:#3b4147;font-weight:600}
.pl-cta{display:flex;align-items:center;gap:20px;margin:0 0 38px}
.pl-figs{display:flex;gap:40px;flex-wrap:wrap;padding-top:26px;border-top:1px solid #e4e5e0}
.pl-fig .n{font-size:27px;font-weight:650;letter-spacing:-.02em;line-height:1.1;
 font-variant-numeric:tabular-nums}
.pl-fig .k{font-size:13px;color:#767d83;margin-top:4px;max-width:19ch;line-height:1.45}
.pl-fig.dim .n{color:#a7adb3}
.pl-band{background:#f6f7f4;border-top:1px solid #e4e5e0;border-bottom:1px solid #e4e5e0;
 padding:66px 0}
.pl-sec-h{font-size:25px;line-height:1.3;font-weight:650;letter-spacing:-.018em;margin:0 0 10px;
 color:#1f2328}
.pl-sec-l{font-size:16px;color:#4b5157;max-width:var(--pl-measure);margin:0 0 38px}
.pl-three{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}
.pl-step{background:#fff;border:1px solid #e4e5e0;border-radius:14px;padding:24px 24px 26px}
.pl-step .num{width:26px;height:26px;border-radius:8px;background:#eceee9;color:#3f464c;
 font-size:12.5px;font-weight:700;display:flex;align-items:center;justify-content:center;
 margin-bottom:14px}
.pl-step h3{font-size:15px;font-weight:650;margin:0 0 7px;letter-spacing:-.005em;color:#1f2328}
.pl-step p{font-size:13.5px;line-height:1.65;color:#767d83;margin:0}
.pl-gap{padding:76px 0 84px}
.pl-about{background:#f6f7f4;border-top:1px solid #e4e5e0;padding:60px 0 64px}
.pl-logos{display:grid;grid-template-columns:repeat(3,1fr);align-items:center;
 justify-items:center;gap:40px;margin-top:36px}
.pl-logos a{display:block;line-height:0;opacity:.88;transition:opacity .18s}
.pl-logos a:hover{opacity:1}
.pl-logos img{display:block;width:auto}
.pl-say{margin:44px 0 0;padding-top:26px;border-top:1px solid #e4e5e0}
.pl-say h3{color:#1f2328;font-size:13px;font-weight:600;letter-spacing:.04em;
 text-transform:uppercase;margin:0 0 12px}
.pl-say p{margin:0 0 14px;max-width:var(--pl-measure);font-size:16.5px;color:#4b5157}
.pl-say p:last-child{margin:0}
.pl-note{margin:14px 0 0;font-size:13px;color:#767d83;max-width:var(--pl-measure)}
.pl-defn{position:relative;color:#1f2328;border-bottom:1px dashed #a7adb3;cursor:help;
 outline:none}
.pl-defn .pop{position:absolute;left:-14px;bottom:calc(100% + 11px);width:330px;z-index:20;
 background:#fff;border:1px solid #e4e5e0;border-top:3px solid #1f2328;border-radius:9px;
 box-shadow:0 10px 30px -8px rgba(31,35,40,.22),0 2px 6px rgba(31,35,40,.06);
 padding:13px 15px 14px;font-size:13.5px;line-height:1.5;color:#4b5157;text-align:left;
 opacity:0;visibility:hidden;transform:translateY(4px);transition:opacity .13s,transform .13s}
.pl-defn:hover .pop,.pl-defn:focus-visible .pop{opacity:1;visibility:visible;
 transform:translateY(0)}
@media (max-width:900px){
  .pl-hero-grid{grid-template-columns:1fr;gap:44px}
  .pl-hero h1{font-size:2.4rem;max-width:18ch}
  .pl-three{grid-template-columns:1fr}
  .pl-logos{grid-template-columns:1fr;gap:34px}
  .pl-nav a:not(.pl-btn){display:none}
}
`

/** Scroll without touching location.hash, which a hosting frame may react to. */
function jump(id: string) {
  return (e: React.MouseEvent) => {
    const target = document.getElementById(id)
    if (!target) return
    e.preventDefault()
    target.scrollIntoView({
      block: 'start',
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
    })
  }
}

export default function LandingPage({ onSignedIn }: { onSignedIn: () => void }) {
  const [lifted, setLifted] = useState(false)
  const [here, setHere] = useState('')

  useEffect(() => {
    const onScroll = () => setLifted(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    // the nav tracks where you are, so a link reads as navigation, not decoration
    const spy = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        const id = e.target.id
        if (e.isIntersecting && e.intersectionRatio > 0.08) setHere(id)
        else setHere((prev) => (prev === id ? '' : prev))
      })
    }, { rootMargin: '-88px 0px -55% 0px', threshold: [0, 0.08, 0.3] })
    for (const id of ['pl-how', 'pl-gap', 'pl-about']) {
      const el = document.getElementById(id)
      if (el) spy.observe(el)
    }
    return () => { window.removeEventListener('scroll', onScroll); spy.disconnect() }
  }, [])

  return (
    <div className="pl" style={{ background: '#ffffff', color: INK }}>
      <style>{CSS}</style>

      <header className={`pl-head${lifted ? ' lifted' : ''}`}>
        <div className="shell pl-bar">
          <a className="pl-brand" href="#pl-top" onClick={jump('pl-top')}>
            <PonderMark size={30} />
            <span className="name">{APP_NAME}</span>
          </a>
          <nav className="pl-nav">
            <a href="#pl-how" onClick={jump('pl-how')}
               className={here === 'pl-how' ? 'on' : ''}>How it works</a>
            <a href="#pl-gap" onClick={jump('pl-gap')}
               className={here === 'pl-gap' ? 'on' : ''}>Coverage</a>
            <a href="#pl-about" onClick={jump('pl-about')}
               className={here === 'pl-about' ? 'on' : ''}>About</a>
            <a href={`mailto:${CONTACT_EMAIL}`}>Contact</a>
            <a className="pl-btn" href="#pl-signin" onClick={jump('pl-signin')}>Sign in</a>
          </nav>
        </div>
      </header>

      <main id="pl-top">
        <section className="pl-hero">
          <div className="shell pl-hero-grid">
            <div>
              <p className="pl-eyebrow">Adverse outcome pathways</p>
              <h1>Weight of evidence for every link in a pathway.</h1>
              <div className="pl-trio" aria-hidden="true">
                <span style={{ background: '#8cba6e' }} />
                <span style={{ background: '#f0cf6a' }} />
                <span style={{ background: '#eebcaa' }} />
              </div>
              <p className="pl-sub">
                Ponder reads the primary literature in full and drafts the assessment a key
                event relationship needs — biological plausibility, empirical support,
                quantitative understanding — with every claim traceable to the paper it came
                from.
              </p>
              <p className="pl-explain">
                An <strong>Adverse Outcome Pathway</strong> describes how a molecular
                initiating event leads, through a chain of key events, to an adverse outcome.
                Each link in that chain is a <strong>Key Event Relationship</strong>, and the
                case for it rests on the published evidence.
              </p>
              <div className="pl-cta">
                <a className="pl-btn" href="#pl-signin" onClick={jump('pl-signin')}>Sign in</a>
                <a className="pl-btn ghost" href="#pl-gap" onClick={jump('pl-gap')}>
                  See the coverage →
                </a>
              </div>
              <div className="pl-figs">
                <div className="pl-fig">
                  <div className="n">{n(COVERAGE.kers)}</div>
                  <div className="k">causal links in the AOP-Wiki</div>
                </div>
                <div className="pl-fig">
                  <div className="n">{n(COVERAGE.fullyAssessed)}</div>
                  <div className="k">carry a complete assessment</div>
                </div>
                <div className="pl-fig dim">
                  <div className="n">{n(COVERAGE.noneWritten)}</div>
                  <div className="k">have none written at all</div>
                </div>
              </div>
            </div>
            <aside id="pl-signin">
              <SignInCard onSignedIn={onSignedIn} />
            </aside>
          </div>
        </section>

        <section className="pl-band" id="pl-how">
          <div className="shell">
            <p className="pl-eyebrow">How an assessment is produced</p>
            <h2 className="pl-sec-h">Evidence first, structure second, judgement last.</h2>
            <p className="pl-sec-l">
              Each assessment is assembled in the open: the papers it rests on, the reasoning
              drawn from them, and the decision left to the person reviewing it.
            </p>
            <div className="pl-three">
              {STEPS.map((s, i) => (
                <div className="pl-step" key={s.title}>
                  <div className="num">{i + 1}</div>
                  <h3>{s.title}</h3>
                  <p>{s.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="pl-gap" id="pl-gap">
          <div className="shell">
            <p className="pl-eyebrow">The gap in the wiki today</p>
            <h2 className="pl-sec-h">
              Of {n(COVERAGE.kers)} causal links in the AOP-Wiki, {COVERAGE.fullyAssessed} carry
              a complete assessment.
            </h2>
            <p className="pl-sec-l">
              The weight of evidence behind a relationship is what makes it usable for a
              regulatory decision. For {Math.round(100 * COVERAGE.noneWritten / COVERAGE.kers)}%
              of relationships it has never been written down. Hover a segment for what it
              holds.
            </p>

            <CoverageDonuts />

            <p className="pl-note">
              <span className="pl-defn" tabIndex={0}>Counted
                <span className="pop">
                  A topic counts as written when its field holds at least 50 characters of
                  visible text, excluding placeholders such as “TBD” and “see below”; ratings
                  are the High / Moderate / Low values recorded by each parent AOP. A pathway
                  counts as fully assessed when every one of its relationships carries both
                  ratings and both narratives.
                </span>
              </span> from the AOP-Wiki XML download, {COVERAGE_RELEASE} quarterly release.
            </p>

            <section className="pl-say">
              <h3>What Ponder is for</h3>
              <p>
                Ponder reads the primary literature in full and drafts the assessment a
                relationship needs — biological plausibility, empirical support, quantitative
                understanding — written against the OECD Handbook’s own criteria, with every
                sentence traceable to a span in a published paper.
              </p>
              <p>
                A pathway carries no more confidence than its relationships do. Where no key
                event relationship has been assessed there is no confidence in the pathway at
                all — not low confidence, but none stated — and that is the position
                of {COVERAGE.aopsNoKerAssessed} of the {COVERAGE.aops} pathways in the wiki
                today. Confidence in an adverse outcome pathway is assembled link by link,
                which is why a single unwritten relationship can hold back a chain that is
                otherwise well evidenced.
              </p>
              <p>
                Ponder exists to make that work faster. It removes the weeks of reading that a
                single link demands before a word can be written, which is what
                keeps {n(COVERAGE.noneWritten)} relationships empty. Where an assessment
                already exists, Ponder widens the evidence behind it and brings it up to date;
                where only a rating exists, it supplies the justification the rating has
                always implied.
              </p>
              <p>
                A person stays in the loop from end to end. Every statement Ponder extracts is
                shown beside the passage it came from, for a curator to accept or reject one at
                a time, and the rating is the curator’s decision rather than the model’s.
                Ponder does the reading and sets out the reasoning; the expert judges what the
                evidence is worth.
              </p>
            </section>
          </div>
        </section>
        <section className="pl-about" id="pl-about">
          <div className="shell">
            <p className="pl-eyebrow">About</p>
            <h2 className="pl-sec-h">Developed at the University of Liège.</h2>
            <p className="pl-sec-l">
              Ponder is built in the Biomechanics Research Unit and the GIGA Institute of the
              University of Liège.
            </p>
            <div className="pl-logos">
              {LOGOS.map((l) => (
                <a key={l.src} href={l.href} target="_blank" rel="noopener noreferrer">
                  <img src={l.src} alt={l.alt} height={l.h} style={{ height: l.h }} />
                </a>
              ))}
            </div>
          </div>
        </section>
      </main>

      <Footer position="static" />
    </div>
  )
}

function SignInCard({ onSignedIn }: { onSignedIn: () => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [mustChange, setMustChange] = useState<User | null>(null)
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await axios.post('/api/auth/login', {
        email: email.trim(), password,
      })
      setToken(r.data.token)
      if (r.data.user?.must_change_password) { setMustChange(r.data.user); return }
      onSignedIn()
    } catch (err) {
      setError(apiError(err, 'Sign-in failed.'))
    } finally { setBusy(false) }
  }

  async function changePassword(e: React.FormEvent) {
    e.preventDefault()
    if (next !== confirm) { setError('The two passwords do not match.'); return }
    setBusy(true); setError('')
    try {
      await axios.post('/api/auth/password', {
        current_password: password, new_password: next,
      })
      onSignedIn()
    } catch (err) {
      setError(apiError(err, 'Could not change the password.'))
    } finally { setBusy(false) }
  }

  const card: React.CSSProperties = {
    background: 'white', borderRadius: 16, border: '1px solid #e4e5e0',
    boxShadow: '0 18px 50px rgba(31,35,40,0.08)', padding: '28px 28px 24px',
  }
  const errorBox = error ? (
    <div style={{
      background: '#fef2f2', border: '1px solid #fecaca', color: '#991b1b',
      borderRadius: 8, padding: '9px 12px', fontSize: 13, marginBottom: 14,
      lineHeight: 1.5,
    }}>{error}</div>
  ) : null

  if (mustChange) {
    return (
      <div style={card}>
        <form onSubmit={changePassword}>
          <h2 style={{ fontSize: 18, margin: '0 0 6px' }}>Choose your own password</h2>
          <p style={{ fontSize: 13, color: MUTED, lineHeight: 1.6, margin: '0 0 18px' }}>
            The password you just used was set by an administrator, so two
            people know it. Pick one only you know.
          </p>
          {errorBox}
          <div style={{ marginBottom: 13 }}>
            <label style={label}>New password</label>
            <PasswordField value={next} onChange={setNext} autoFocus
                           autoComplete="new-password" minLength={10} />
            <div style={{ fontSize: 11.5, color: MUTED, marginTop: 5 }}>
              At least 10 characters.
            </div>
          </div>
          <div style={{ marginBottom: 18 }}>
            <label style={label}>Repeat it</label>
            <PasswordField value={confirm} onChange={setConfirm}
                           autoComplete="new-password" />
          </div>
          <PrimaryButton busy={busy} label="Save and continue" busyLabel="Saving…" />
        </form>
      </div>
    )
  }

  return (
    <div style={card}>
      <form onSubmit={submit}>
        <h2 style={{ fontSize: 18, margin: '0 0 4px' }}>Sign in</h2>
        <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 20px' }}>
          Access is by invitation.
        </p>
        {errorBox}
        <div style={{ marginBottom: 14 }}>
          <label style={label}>Email</label>
          <input style={input} type="email" value={email} required autoFocus
                 autoComplete="username"
                 onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div style={{ marginBottom: 20 }}>
          <label style={label}>Password</label>
          <PasswordField value={password} onChange={setPassword}
                         autoComplete="current-password"
                         show={show} onToggle={() => setShow(!show)} />
        </div>
        <PrimaryButton busy={busy} label="Sign in" busyLabel="Signing in…" />
      </form>

      <p style={{
        fontSize: 12, color: MUTED, lineHeight: 1.6, margin: '18px 0 0',
        paddingTop: 15, borderTop: '1px solid #eceee9',
      }}>
        No account? Accounts are issued by the administrator — write to{' '}
        <a href={`mailto:${CONTACT_EMAIL}`} style={{ color: PRIMARY }}>
          {CONTACT_EMAIL}
        </a>.
      </p>
    </div>
  )
}

/**
 * A password box with a reveal control.
 *
 * Typing a long password blind into a form that may reject it is how people
 * end up choosing short ones. The eye is a button, not an icon: it is
 * reachable by keyboard and says what it does.
 */
function PasswordField({ value, onChange, show: showProp, onToggle, ...rest }: {
  value: string
  onChange: (v: string) => void
  show?: boolean
  onToggle?: () => void
  autoFocus?: boolean
  autoComplete?: string
  minLength?: number
}) {
  const [local, setLocal] = useState(false)
  const visible = showProp ?? local
  const toggle = onToggle ?? (() => setLocal(!local))
  return (
    <div style={{ position: 'relative' }}>
      <input
        {...rest}
        style={{ ...input, paddingRight: 54 }}
        type={visible ? 'text' : 'password'}
        value={value}
        required
        onChange={(e) => onChange(e.target.value)}
      />
      <button
        type="button"
        onClick={toggle}
        aria-label={visible ? 'Hide password' : 'Show password'}
        style={{
          position: 'absolute', right: 6, top: '50%', transform: 'translateY(-50%)',
          background: 'none', border: 'none', cursor: 'pointer', padding: '4px 7px',
          fontSize: 11.5, fontWeight: 600, color: MUTED, borderRadius: 6,
        }}
      >
        {visible ? 'Hide' : 'Show'}
      </button>
    </div>
  )
}

function PrimaryButton({ busy, label, busyLabel }: {
  busy: boolean; label: string; busyLabel: string
}) {
  return (
    <button type="submit" disabled={busy} style={{
      width: '100%', fontSize: 14.5, fontWeight: 600, padding: '11px 16px',
      borderRadius: 9, border: 'none', background: busy ? '#a7adb3' : PRIMARY,
      color: 'white', cursor: busy ? 'default' : 'pointer',
    }}>{busy ? busyLabel : label}</button>
  )
}
