/**
 * The public front page, minimal version.
 *
 * One band: what Ponder is, with the way in beside it. The eyebrow, the
 * headline and the green/yellow/red rule carry the proposition; the sign-in
 * card sits in the same grid so a visitor sent a link and the assessor who
 * opens this every morning do not have to scroll past each other.
 *
 * The fuller page — the three-step band, the coverage donuts and the
 * "What Ponder is for" prose — is kept verbatim in
 * frontend/landing-archive/LandingPage.full.tsx, outside the build.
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
import { apiError, setToken, type User } from '../session'
import { navigate } from '../useHashRoute'
import Footer from './Footer'
import PonderMark from './PonderMark'

const INK = '#1f2328'
const MUTED = '#6b7178'
const PRIMARY = '#3f464c'

const input: React.CSSProperties = {
  width: '100%', fontSize: 14, padding: '10px 12px', borderRadius: 9,
  border: '1px solid #cfd2cc', boxSizing: 'border-box', background: 'white',
  color: INK,
}
const label: React.CSSProperties = {
  fontSize: 12, fontWeight: 600, color: '#3b4147', marginBottom: 5, display: 'block',
}

/** Where Ponder is developed. Files live in frontend/public/logos/. */
const LOGOS: { src: string; alt: string; href: string; h: number }[] = [
  { src: '/logos/biomech-ulg.png', alt: 'biomech — University of Liège Research Unit',
    href: 'http://www.biomech.ulg.ac.be/news/', h: 76 },
  { src: '/logos/giga.png', alt: 'GIGA Institute, University of Liège',
    href: 'https://www.giga.uliege.be/cms/c_4113263/fr/giga', h: 74 },
  { src: '/logos/uliege.png', alt: 'University of Liège',
    href: 'https://www.uliege.be/cms/c_8699436/fr/uliege', h: 104 },
]

const CSS = `
.pl{--pl-measure:none}
.pl a{color:#3f464c}
.pl .shell{max-width:1120px;margin:0 auto;padding:0 28px}
#pl-top,#pl-about,#pl-signin{scroll-margin-top:88px}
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
/* the generic link colour outranks .pl-btn and .pl-brand on specificity, which
   left white-on-grey text grey and the wordmark link-coloured — pin both here */
.pl a.pl-btn,.pl .pl-nav a.pl-btn{color:#fff}
.pl a.pl-brand,.pl a.pl-brand .name{color:#1f2328}
.pl-hero{padding:76px 0 68px}
.pl-hero-grid{display:grid;grid-template-columns:1.12fr .88fr;gap:76px;align-items:start}
.pl-eyebrow{font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;
 color:#3f464c;margin:0 0 16px}
.pl-hero h1{font-size:3.05rem;line-height:1.07;font-weight:700;letter-spacing:-.032em;
 margin:0 0 18px;max-width:17ch}
.pl-trio{display:flex;gap:6px;margin:0 0 22px}
.pl-trio span{height:5px;width:46px;border-radius:3px}
.pl-lede p{font-size:14.5px;line-height:1.72;color:#4b5157;margin:0 0 17px;
 max-width:var(--pl-measure)}
.pl-lede p strong{color:#1f2328}
.pl-lede p:last-child{margin:0}
.pl-sec-h{font-size:25px;line-height:1.3;font-weight:650;letter-spacing:-.018em;margin:0 0 10px;
 color:#1f2328}
.pl-sec-l{font-size:16px;color:#4b5157;max-width:var(--pl-measure);margin:0 0 38px}
.pl-about{background:#f6f7f4;border-top:1px solid #e4e5e0;padding:60px 0 64px}
.pl-logos{display:grid;grid-template-columns:repeat(3,1fr);align-items:center;
 justify-items:center;gap:40px;margin-top:36px}
.pl-logos a{display:block;line-height:0;opacity:.88;transition:opacity .18s}
.pl-logos a:hover{opacity:1}
.pl-logos img{display:block;width:auto}
@media (max-width:900px){
  .pl-hero-grid{grid-template-columns:1fr;gap:44px}
  .pl-hero h1{font-size:2.4rem;max-width:18ch}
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
    const el = document.getElementById('pl-about')
    if (el) spy.observe(el)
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
            <a href="#pl-about" onClick={jump('pl-about')}
               className={here === 'pl-about' ? 'on' : ''}>About</a>
            <a href="#/explorer" onClick={(e) => { e.preventDefault(); navigate('explorer') }}>Explorer</a>
            <a href={`mailto:${CONTACT_EMAIL}`}>Contact</a>
            <a className="pl-btn" href="#pl-signin" onClick={jump('pl-signin')}>Sign in</a>
          </nav>
        </div>
      </header>

      <main id="pl-top">
        <section className="pl-hero">
          <div className="shell pl-hero-grid">
            <div>
              <p className="pl-eyebrow">AOP causality assessment</p>
              <h1>Weight of evidence for every link in a pathway.</h1>
              <div className="pl-trio" aria-hidden="true">
                <span style={{ background: '#8cba6e' }} />
                <span style={{ background: '#f0cf6a' }} />
                <span style={{ background: '#eebcaa' }} />
              </div>
              <div className="pl-lede">
                <p>
                  Ponder is a platform to help you assess an Adverse Outcome Pathway, one
                  relationship at a time. Our team of AI agents screens the primary literature
                  in full and drafts the assessment a <strong>key event relationship</strong>{' '}
                  needs — biological plausibility, empirical support, quantitative
                  understanding — with every claim traceable to the paper it came from.
                </p>
                <p>
                  Every assessment follows the <strong>OECD AOP Developers’ Handbook</strong>,
                  line by line, and Ponder delivers the evaluation report for you to use in your
                  AOP projects.
                </p>
              </div>
            </div>
            <aside id="pl-signin">
              <SignInCard onSignedIn={onSignedIn} />
            </aside>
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
      background: '#f3d0c3', border: '1px solid #f3cdbd', color: '#8d3621',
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
        <p style={{
          fontSize: 12.5, lineHeight: 1.55, color: '#4b5157', margin: '10px 0 20px',
          padding: '11px 13px', background: '#f6f7f4', border: '1px solid #e4e5e0',
          borderLeft: '3px solid #f0cf6a', borderRadius: '0 8px 8px 0',
        }}>
          {APP_NAME} is under development. At this stage we are testing it to get it ready for
          the community, and testing access is by invitation.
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
        Are you an AOP developer and would like to test {APP_NAME}?{' '}
        <a href={`mailto:${CONTACT_EMAIL}`} style={{ color: PRIMARY }}>Get in touch!</a>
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
      borderRadius: 9, border: 'none', background: busy ? '#6b7178' : PRIMARY,
      color: 'white', cursor: busy ? 'default' : 'pointer',
    }}>{busy ? busyLabel : label}</button>
  )
}
