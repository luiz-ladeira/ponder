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
import { useEffect, useId, useRef, useState } from 'react'
import { APP_NAME, CONTACT_EMAIL } from '../appInfo'
import { apiError, clearToken, setToken, type User } from '../session'
import { navigate } from '../useHashRoute'
import Footer from './Footer'
import SkipLink from './SkipLink'
import PonderMark from './PonderMark'
import { PARTNER_LINKS } from '../links'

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

/** An inline link or link-like button with a 24px hit area (WCAG 2.5.8). The
 *  padding is cancelled by an equal negative margin so the line it sits in does
 *  not grow and the link looks exactly as it did before. */
const inlineLink: React.CSSProperties = {
  display: 'inline-block', padding: '4px 2px', margin: '-4px -2px',
}

/** Where Ponder is developed. One definition, in `links.ts` (D-8). */
const LOGOS = PARTNER_LINKS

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
/* One visible keyboard ring for the whole page (WCAG 2.4.7 / 2.4.11). Dark ink
   at 2px with a 2px gap reads on the white page and, because the gap shows the
   page colour, also on the dark buttons, whose own fill would swallow a ring
   drawn flush against it. The footer is dark and sets its own light ring. */
.pl :focus-visible{outline:2px solid #1f2328;outline-offset:2px}
.pl input[aria-invalid="true"]{border-color:#8d3621}
.pl-btn:focus-visible,.pl-submit:focus-visible{outline:2px solid #1f2328;outline-offset:3px;
 box-shadow:0 0 0 2px #fff}
.pl-eyebrow{font-size:12px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;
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
  /* On a phone the sign-in card used to sit under the whole lede, below the
     fold. The copy column dissolves into the grid so the card can slot in
     between the headline and the prose: proposition first, way in next. */
  .pl-hero{padding:36px 0 44px}
  .pl-hero-grid{grid-template-columns:1fr;gap:0}
  .pl-hero-copy{display:contents}
  .pl-hero-copy>*{order:1}
  .pl-hero-copy>.pl-lede{order:3;margin-top:36px}
  .pl-hero-grid>aside{order:2;margin-top:8px}
  .pl-hero h1{font-size:2.1rem;max-width:18ch}
  .pl-logos{grid-template-columns:1fr;gap:34px}
  /* About is the next section down and the brand link already goes to the top;
     Explorer and Contact have no other way in from here, so they stay. */
  .pl-nav{gap:16px}
  .pl-nav a[href="#pl-about"]{display:none}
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

      <SkipLink target="pl-top" />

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

      <main id="pl-top" tabIndex={-1} style={{ outline: 'none' }}>
        <section className="pl-hero">
          <div className="shell pl-hero-grid">
            <div className="pl-hero-copy">
              <p className="pl-eyebrow">AOP assessment helper</p>
              <h1>Weight of evidence for every link in a pathway.</h1>
              <div className="pl-trio" aria-hidden="true">
                <span style={{ background: '#8cba6e' }} />
                <span style={{ background: '#f0cf6a' }} />
                <span style={{ background: '#eebcaa' }} />
              </div>
              <div className="pl-lede">
                <p>
                  Ponder is a platform to help you assess an Adverse Outcome Pathway, one
                  relationship at a time. AI agents screen the primary literature
                  and draft the assessment a <strong>key event relationship</strong>{' '}
                  needs — biological plausibility, empirical support, quantitative
                  understanding — with every claim traceable to the paper it came from.
                </p>
                <p>
                  Every assessment follows the <strong>OECD AOP Developers’ Handbook</strong>,
                  and Ponder delivers the evaluation report drafts for you to use in your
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
  const [confirmTouched, setConfirmTouched] = useState(false)
  const [showNew, setShowNew] = useState(false)
  // Which fields the current error is about. A wrong email/password is about
  // both; a refused network call or a mismatch is not (or is about one field),
  // and marking fields invalid for the wrong reason would misdirect the reader.
  const [badCreds, setBadCreds] = useState(false)
  // Bumped on every new error so an identical message still moves focus again.
  const [errorTick, setErrorTick] = useState(0)
  const errorRef = useRef<HTMLDivElement>(null)
  const confirmRef = useRef<HTMLInputElement>(null)
  const focusConfirm = useRef(false)
  const emailId = useId()
  const passwordId = useId()
  const newId = useId()
  const confirmId = useId()
  const errorId = useId()
  const confirmMsgId = useId()

  // Hand focus to the failure: a role="alert" region is announced when it
  // appears, but a keyboard user whose focus is on the Sign in button would
  // otherwise be left looking at nothing. A mismatch goes to the field that
  // has to change; everything else to the message itself.
  useEffect(() => {
    if (!error) return
    if (focusConfirm.current) { focusConfirm.current = false; confirmRef.current?.focus() }
    else errorRef.current?.focus()
  }, [errorTick]) // eslint-disable-line react-hooks/exhaustive-deps

  function fail(message: string, opts: { creds?: boolean; confirm?: boolean } = {}) {
    setBadCreds(!!opts.creds)
    focusConfirm.current = !!opts.confirm
    setError(message)
    setErrorTick((t) => t + 1)
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true); setError(''); setBadCreds(false)
    try {
      const r = await axios.post('/api/auth/login', {
        email: email.trim(), password,
      })
      // Stored now because the password call below is authenticated with it.
      // "Use a different account" on the next screen clears it again.
      setToken(r.data.token)
      if (r.data.user?.must_change_password) { setMustChange(r.data.user); return }
      onSignedIn()
    } catch (err) {
      fail(apiError(err, 'Sign-in failed.'),
           { creds: axios.isAxiosError(err) && err.response?.status === 401 })
    } finally { setBusy(false) }
  }

  async function changePassword(e: React.FormEvent) {
    e.preventDefault()
    if (next !== confirm) {
      setConfirmTouched(true)
      fail('The two passwords do not match.', { confirm: true }); return
    }
    setBusy(true); setError('')
    try {
      await axios.post('/api/auth/password', {
        current_password: password, new_password: next,
      })
      onSignedIn()
    } catch (err) {
      fail(apiError(err, 'Could not change the password.'))
    } finally { setBusy(false) }
  }

  /** Leave the forced-change screen: drop the token stored at sign-in so a
   *  reload does not carry on as an account that has not chosen a password. */
  function switchAccount() {
    clearToken()
    setMustChange(null)
    setPassword(''); setNext(''); setConfirm(''); setConfirmTouched(false)
    setShowNew(false); setShow(false)
    setError(''); setBadCreds(false)
  }

  const card: React.CSSProperties = {
    background: 'white', borderRadius: 16, border: '1px solid #e4e5e0',
    boxShadow: '0 18px 50px rgba(31,35,40,0.08)', padding: '28px 28px 24px',
  }
  const errorBox = error ? (
    <div ref={errorRef} id={errorId} role="alert" tabIndex={-1} style={{
      background: '#f3d0c3', border: '1px solid #f3cdbd', color: '#8d3621',
      borderRadius: 8, padding: '9px 12px', fontSize: 13, marginBottom: 14,
      lineHeight: 1.5,
    }}>
      {error}
      {badCreds && (
        <>
          {' '}Ponder is by invitation: check the address you were invited with, or ask
          your administrator to reset the password. No account yet?{' '}
          <a href={`mailto:${CONTACT_EMAIL}`} style={{ ...inlineLink, color: '#8d3621' }}>
            Get in touch
          </a>.
        </>
      )}
    </div>
  ) : null

  if (mustChange) {
    const mismatch = confirmTouched && confirm !== '' && next !== confirm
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
            <label htmlFor={newId} style={label}>New password</label>
            <PasswordField id={newId} value={next} onChange={setNext} autoFocus
                           autoComplete="new-password" minLength={10}
                           show={showNew} onToggle={() => setShowNew(!showNew)}
                           describedBy={`${newId}-hint`} />
            <div id={`${newId}-hint`} style={{ fontSize: 12, color: MUTED, marginTop: 5 }}>
              At least 10 characters.
            </div>
          </div>
          <div style={{ marginBottom: 18 }}>
            <label htmlFor={confirmId} style={label}>Repeat it</label>
            {/* Shares the New password toggle: two switches for one decision
                left one box readable and the other dots. */}
            <PasswordField id={confirmId} value={confirm} onChange={setConfirm}
                           autoComplete="new-password" inputRef={confirmRef}
                           show={showNew} onToggle={() => setShowNew(!showNew)}
                           onBlur={() => setConfirmTouched(true)}
                           invalid={mismatch}
                           describedBy={mismatch ? confirmMsgId : undefined} />
            {mismatch && (
              <div id={confirmMsgId} style={{ fontSize: 12, color: '#8d3621', marginTop: 5 }}>
                The two passwords do not match.
              </div>
            )}
          </div>
          <PrimaryButton busy={busy} label="Save and continue" busyLabel="Saving…" />
          <button type="button" onClick={switchAccount} style={{
            ...inlineLink, display: 'block', margin: '12px auto 0', background: 'none',
            border: 'none', cursor: 'pointer', fontSize: 13, color: PRIMARY, padding: '5px 8px',
          }}>Use a different account</button>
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
          <label htmlFor={emailId} style={label}>Email</label>
          <input id={emailId} style={input} type="email" value={email} required autoFocus
                 autoComplete="username"
                 aria-invalid={badCreds || undefined}
                 aria-describedby={badCreds ? errorId : undefined}
                 onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div style={{ marginBottom: 20 }}>
          <label htmlFor={passwordId} style={label}>Password</label>
          <PasswordField id={passwordId} value={password} onChange={setPassword}
                         autoComplete="current-password"
                         invalid={badCreds} describedBy={badCreds ? errorId : undefined}
                         show={show} onToggle={() => setShow(!show)} />
        </div>
        <PrimaryButton busy={busy} label="Sign in" busyLabel="Signing in…" />
      </form>

      <p style={{
        fontSize: 12, color: MUTED, lineHeight: 1.6, margin: '18px 0 0',
        paddingTop: 15, borderTop: '1px solid #eceee9',
      }}>
        Are you an AOP developer and would like to test {APP_NAME}?{' '}
        <a href={`mailto:${CONTACT_EMAIL}`} style={{ ...inlineLink, color: PRIMARY }}>Get in touch!</a>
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
function PasswordField({
  id, value, onChange, show: showProp, onToggle, invalid, describedBy, inputRef, onBlur,
  ...rest
}: {
  /** Bound to the caller's <label htmlFor>. */
  id: string
  value: string
  onChange: (v: string) => void
  show?: boolean
  onToggle?: () => void
  invalid?: boolean
  describedBy?: string
  inputRef?: React.Ref<HTMLInputElement>
  onBlur?: () => void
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
        id={id}
        ref={inputRef}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        onBlur={onBlur}
        style={{ ...input, paddingRight: 64 }}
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
          background: 'none', border: 'none', cursor: 'pointer', padding: '7px 10px',
          minWidth: 44, minHeight: 28,
          fontSize: 12, fontWeight: 600, color: MUTED, borderRadius: 6,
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
    <button type="submit" disabled={busy} className="pl-submit" style={{
      width: '100%', fontSize: 14.5, fontWeight: 600, padding: '11px 16px',
      borderRadius: 9, border: 'none', background: busy ? '#6b7178' : PRIMARY,
      color: 'white', cursor: busy ? 'default' : 'pointer',
    }}>{busy ? busyLabel : label}</button>
  )
}
