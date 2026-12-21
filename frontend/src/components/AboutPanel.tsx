import { APP_NAME, APP_VERSION, CONTACT_EMAIL } from '../appInfo'
import { useDialog } from './useDialog'
import { srOnly } from './ExportMenu'

/**
 * About card.
 *
 * Rewritten 2026-12-22 (full content rewrite, owner-approved): the 2026-10-26 copy described only
 * the KER flow, with a fixed "sixteen topics, four rated" count and a few claims that no longer
 * hold (XML export, an editable Prompt manager, a fixed date window). This one follows the
 * landing page message. It stays short on purpose: topic counts, ratings and other technical
 * detail belong in the documentation page it links to. The provider sentence is the
 * PROVIDER_LINE constant below. The v0.2.0 copy is kept at ./legacy/AboutPanel.v0.2.0.tsx
 * rather than deleted.
 *
 * Every class is prefixed `pab-` and all element rules are confined to
 * `.pab-card`, so nothing here can style the rest of the app by accident.
 */

// One-line edit if the provider changes (backend/llm_provider.py PROVIDERS).
const PROVIDER_LINE = 'the Anthropic Claude API'

const CSS = `

.pab-wrap{position:fixed;inset:0;z-index:1000;display:flex;justify-content:center;align-items:flex-start;
  padding:28px 16px;overflow-y:auto;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
  color:#1f2328}
.pab-wrap:focus{outline:none}
.pab-card *{box-sizing:border-box}

.pab-scrim{position:fixed;inset:0;background:rgba(31,35,40,.42)}
.pab-card{position:relative;box-sizing:border-box;background:#fff;border-radius:12px;max-width:680px;width:100%;
  box-shadow:0 26px 60px rgba(31,35,40,.28);padding:26px 30px 24px;z-index:2}
.pab-x{position:absolute;top:14px;right:14px;background:#f6f7f4;border:1px solid #e4e5e0;border-radius:6px;
  padding:4px 11px;font-size:12px;color:#6b7178;cursor:pointer;font-family:inherit}
.pab-x:hover{background:#eceee8;color:#1f2328}
.pab-brand{display:flex;align-items:center;gap:11px;margin-bottom:3px}
.pab-pmark{overflow:visible;color:#1f2328;flex:none}
.pab-card h1{font-size:21px;font-weight:700;letter-spacing:-.2px}
.pab-ver{font-size:10.5px;color:#6b7178;border:1px solid #e4e5e0;border-radius:11px;padding:2px 9px;
  margin-left:2px;font-weight:600}
.pab-lede{font-size:13.5px;line-height:1.55;color:#3f464c;margin:12px 0 4px}
.pab-lede strong{color:#1f2328}
.pab-standing{display:flex;gap:9px;align-items:flex-start;background:#f6f7f4;border-left:3px solid #f0cf6a;
  border-radius:4px;padding:10px 12px;margin:14px 0 2px;font-size:12.5px;line-height:1.5;color:#3f464c}
.pab-card h2{font-size:12px;font-weight:700;color:#3f464c;text-transform:uppercase;letter-spacing:.6px;
  margin:22px 0 9px;padding-bottom:5px;border-bottom:1px solid #e4e5e0}
.pab-card p{font-size:13px;line-height:1.58;color:#3f464c}
.pab-card p + p{margin-top:8px}
.pab-card ul{margin:0;padding-left:0;list-style:none}
.pab-card li{font-size:12.8px;line-height:1.55;color:#3f464c;padding-left:16px;position:relative;margin-bottom:7px}
.pab-card li::before{content:'';position:absolute;left:0;top:7px;width:6px;height:6px;border-radius:50%;background:#c9ccc6}
.pab-card li.ok::before{background:#8cba6e}
.pab-card li.warn::before{background:#f0cf6a}
.pab-card li.lim::before{background:#eebcaa}
.pab-card li strong{color:#1f2328}
.pab-grid{display:grid;grid-template-columns:1fr 1fr;gap:9px 18px}
.pab-tile{border:1px solid #e4e5e0;border-radius:6px;padding:9px 11px;background:#fcfcfb}
.pab-tile b{display:block;font-size:12.5px;color:#1f2328;margin-bottom:2px}
.pab-tile span{font-size:11.5px;color:#6b7178;line-height:1.45;display:block}
.pab-foot{margin-top:22px;padding-top:14px;border-top:1px solid #e4e5e0;font-size:11.5px;color:#6b7178;line-height:1.55}
.pab-foot a{color:#3f464c}
.pab-note{margin-top:14px;font-size:12px;line-height:1.5;color:#6b7178;background:#f6f7f4;border-radius:4px;padding:10px 12px}
a.pab-doc{display:inline-block;margin-top:10px;font-size:12.5px;color:#1f2328;font-weight:600;text-decoration:none;
  border-bottom:2px solid #8cba6e;padding-bottom:1px}

`

export default function AboutPanel({ onClose }: { onClose: () => void }) {
  // UX-08: Escape, focus in, focus trapped, focus returned (see useDialog).
  const dialog = useDialog<HTMLDivElement>({ onDismiss: onClose })
  return (
    <div className="pab-wrap" onClick={onClose} role="dialog" aria-modal="true" aria-label={`About ${APP_NAME}`}
         ref={dialog.ref} onKeyDown={dialog.onKeyDown} tabIndex={-1}>
      <style>{CSS}</style>
      <div className="pab-scrim" />
      <div className="pab-card" onClick={(e) => e.stopPropagation()}>

  <button className="pab-x" onClick={onClose} aria-label={`Close About ${APP_NAME}`}>× Close</button>

  <div className="pab-brand">
    <svg className="pab-pmark" viewBox="0 0 100 100" width="30" height="30" role="img" aria-label="Ponder">
      <g transform="rotate(-25 50 50)" fill="none" stroke="currentColor" strokeLinecap="round">
        <path d="M40.0,50 A12.5,12.5 0 0 1 15.0,50 A12.5,12.5 0 0 1 40.0,50 L58.0,50 A14.0,14.0 0 0 1 86.0,50 A14.0,14.0 0 0 1 58.0,50" strokeWidth="7"/>
        <circle cx="27.5" cy="50" r="12.5" fill="currentColor" stroke="none"/>
        <circle cx="72" cy="50" r="14" fill="currentColor" stroke="none"/>
      </g>
    </svg>
    <h1>{APP_NAME}</h1><span className="pab-ver">v{APP_VERSION}</span>
  </div>

  <p className="pab-lede">Ponder is a platform to help you assess an Adverse Outcome Pathway (AOP), one
  relationship at a time. A team of AI agents screens the primary literature in full and drafts the
  assessment a <strong>key event relationship</strong> (KER) needs &mdash; biological plausibility,
  empirical support, quantitative understanding &mdash; with every claim traceable to the paper it came
  from. Assessments follow the <strong>OECD AOP Developers' Handbook</strong>, and Ponder delivers
  evaluation report drafts for you to use in your AOP projects.</p>

  <div className="pab-standing">
    <span>A Ponder assessment is a <strong>draft for expert adjudication</strong>. It carries no OECD
    standing, and nothing it produces enters the AOP-Wiki review pipeline unless an author submits it.</span>
  </div>

  <h2>How a result is built and checked</h2>
  <ul>
    <li><strong>Search.</strong> Ponder builds a Europe PMC query from the events and retrieves Open Access
      full texts. Counter-evidence is searched for separately.</li>
    <li><strong>Read.</strong> The agents read the full text and propose claims, each with a verbatim
      quote.</li>
    <li><strong>Check.</strong> Each quote is matched to the stored paragraph of the paper and kept with
      its PMCID, paragraph and character offsets. A claim whose quote cannot be found is rejected.</li>
    <li><strong>Rate and review.</strong> Ratings are derived from the verified statements. You can
      accept, reject or override them, and the run keeps a log of every step.</li>
  </ul>

  <h2>Inside a Ponder assessment</h2>
  <div className="pab-grid">
    <div className="pab-tile"><b>Review strategy</b><span>The search as it was actually run, with the
      retrieval funnel and PRISMA flow.</span></div>
    <div className="pab-tile"><b>WoE evaluation</b><span>The rated axes, each with its descriptor and the
      evidence behind the call.</span></div>
    <div className="pab-tile"><b>KER, KE and AOP pages</b><span>Every topic as drafted, in AOP-Wiki order, ready to
      edit.</span></div>
    <div className="pab-tile"><b>Review findings</b><span>What was read, what was rejected and why, and where
      the gaps are.</span></div>
    <div className="pab-tile"><b>Export</b><span>PDF, plain text, session log and a workspace bundle
      (ZIP), plus a report page.</span></div>
    <div className="pab-tile"><b>Evidence</b><span>Each statement with its quote, paper and stored span;
      accept, reject or override.</span></div>
  </div>

  <h2>Limits worth knowing</h2>
  <ul>
    <li className="lim"><strong>The evidence base is bounded, not exhaustive.</strong> Europe PMC Open
      Access full texts, within configured retrieval caps. It does not cover everything published.</li>
    <li className="lim"><strong>Open Access only.</strong> No abstracts, no paywalled text. For a KER you
      choose the publication-date limit of the query.</li>
    <li className="ok"><strong>No quote without a stored span.</strong> An unverifiable statement is
      dropped rather than shown.</li>
    <li className="ok"><strong>AOP-Wiki is a structure source only.</strong> Its own confidence ratings
      are never read, so Ponder provides an independent and fresh assessment.</li>
    <li className="warn"><strong>Counter-evidence is sought and reported, not required.</strong> It is
      searched for and surfaced under uncertainties; a rating is not withheld merely because none was
      found.</li>
  </ul>

  <a className="pab-doc" href="/api/docs-page" target="_blank" rel="noreferrer">Open the full documentation &#8599;<span style={srOnly}> (opens in a new tab)</span></a>
  <p className="pab-note">The developer documentation covers the pipeline end to end: retrieval, grounding,
  the rating rules, PRISMA counts, human review and configuration.</p>

  <div className="pab-foot">
    Developed by <strong>Luiz Ladeira</strong>, University of Li&egrave;ge &mdash;{' '}
    <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL.replace('@', '[at]')}</a><br />
    {/* The provider is named, not generalised (NA-29): Anthropic Claude is the only adapter
        (backend/llm_provider.py PROVIDERS). Change PROVIDER_LINE at the top if that changes. */}
    Built with Python, FastAPI, DuckDB, React and TypeScript, the Europe PMC API, and {PROVIDER_LINE}.
    Developed using <a href="https://claude.ai/code" target="_blank"
    rel="noreferrer">Claude<span style={srOnly}> (opens in a new tab)</span></a> (Anthropic).<br /><br />
    Ponder is a helper tool. <strong>Human validation is required before any usage of outputs.</strong>
  </div>
      </div>
    </div>
  )
}
