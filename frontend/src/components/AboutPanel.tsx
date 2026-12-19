import { APP_NAME, APP_VERSION, CONTACT_EMAIL } from '../appInfo'
import { useDialog } from './useDialog'
import { srOnly } from './ExportMenu'

/**
 * About card.
 *
 * Rewritten 2026-10-26: the previous copy still described the v0.2.0 pipeline as
 * "three confidence calls" and listed a tab set that no longer exists. This one
 * is written from the registry as it stands - sixteen KER page topics, four of
 * them rated - and the previous version is kept at
 * ./legacy/AboutPanel.v0.2.0.tsx rather than deleted.
 *
 * Every class is prefixed `pab-` and all element rules are confined to
 * `.pab-card`, so nothing here can style the rest of the app by accident.
 */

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
.pab-rated{display:flex;flex-wrap:wrap;gap:6px;margin:9px 0 2px}
.pab-chip{font-size:11px;border:1px solid #e4e5e0;border-radius:12px;padding:3px 10px;color:#3f464c;background:#fff}
.pab-chip i{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px;vertical-align:1px}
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

  <p className="pab-lede">An assistant for assessing <strong>causal confidence in AOP key event
  relationships</strong>. Ponder reads the Open Access literature, writes each section of a KER page
  with every statement tied to a verbatim quote it can point back to, and proposes the confidence
  ratings for you to accept, change or reject.</p>

  <div className="pab-standing">
    <span>A Ponder assessment is a <strong>draft for expert adjudication</strong>. It carries no OECD
    standing, and nothing it produces enters the AOP-Wiki review pipeline unless an author submits it.</span>
  </div>

  <h2>What it does</h2>
  <p>Give it a key event relationship. Ponder builds a mechanism-focused Europe PMC query, retrieves
  Open Access full texts, anchors supporting and contrary evidence in verified quotes, and drafts the{' '}
  <strong>sixteen topics of a KER page</strong> &mdash; from the description and evidence-collection
  strategy through taxonomic, sex and life-stage applicability to uncertainties, modulating factors and
  time-scale.</p>
  <p>Four of those topics carry a rating, using the OECD Developers' Handbook descriptors verbatim:</p>
  <div className="pab-rated">
    <span className="pab-chip"><i style={{ background: '#8cba6e' }}></i>Biological plausibility</span>
    <span className="pab-chip"><i style={{ background: '#f0cf6a' }}></i>Empirical evidence</span>
    <span className="pab-chip"><i style={{ background: '#eebcaa' }}></i>Quantitative understanding</span>
    <span className="pab-chip"><i style={{ background: '#3f464c' }}></i>Overall KER weight of evidence</span>
  </div>
  <p>The overall call is synthesised from the other three rather than asked for on its own, and each
  rating is High, Moderate, Low or Not Specified &mdash; with <em>Not Specified</em> meaning the
  evidence retrieved did not support a call, not that the question was skipped.</p>

  <h2>Working through an assessment</h2>
  <div className="pab-grid">
    <div className="pab-tile"><b>Review strategy</b><span>The search as it was actually run, with the
      retrieval funnel and PRISMA flow.</span></div>
    <div className="pab-tile"><b>WoE evaluation</b><span>The four rated axes, each with its descriptor and the
      evidence behind the call.</span></div>
    <div className="pab-tile"><b>KER page</b><span>Every topic as drafted, in AOP-Wiki order, ready to
      edit.</span></div>
    <div className="pab-tile"><b>Evidence</b><span>Each statement with its quote, paper and stored span;
      accept, reject or override.</span></div>
    <div className="pab-tile"><b>Review findings</b><span>What was read, what was rejected and why, and where
      the gaps are.</span></div>
    <div className="pab-tile"><b>Export</b><span>AOP-Wiki XML, validated against the schema with any warnings
      shown rather than hidden.</span></div>
  </div>

  <h2>Around the assessment</h2>
  <ul>
    <li className="ok"><strong>Evidence</strong> &mdash; statements keep their identity across
      assessments, so evidence accepted once can be reused rather than re-derived.</li>
    <li className="ok"><strong>Database</strong> &mdash; every evaluation, statement and decision is stored
      and queryable, not held in a browser session.</li>
    <li className="ok"><strong>Prompt manager</strong> &mdash; the instructions behind each topic are
      visible and editable, so a rating can be traced to the wording that produced it.</li>
    <li className="ok"><strong>AOP-Wiki Explorer</strong> &mdash; the full key event network of the current
      release, plus coverage across every quarterly release since 2018.</li>
  </ul>

  <h2>Limits worth knowing</h2>
  <ul>
    <li className="lim"><strong>The evidence base is bounded, not exhaustive.</strong> Europe PMC Open
      Access full texts, within configured retrieval caps and a 15-year window. Representative of the
      Open Access subset, not of everything published.</li>
    <li className="lim"><strong>Open Access only.</strong> No abstracts, no paywalled text &mdash; if it
      cannot be quoted in full it is not used.</li>
    <li className="ok"><strong>No quote without a stored span.</strong> Every claim resolves to a PMCID,
      paragraph and character offsets, checked server-side; an unverifiable statement is dropped rather
      than shown.</li>
    <li className="warn"><strong>AOP-Wiki is a structure source only.</strong> Its own confidence ratings
      are never read, so Ponder cannot agree with the wiki by copying it.</li>
    <li className="warn"><strong>Counter-evidence is sought and reported, not required.</strong> It is
      searched for and surfaced under uncertainties; a rating is not withheld merely because none was
      found.</li>
    <li className="warn"><strong>Development status is not endorsement.</strong> AOP-Wiki status tags are
      author-side. EAGMST approval, WNT/WPHA endorsement and Joint Meeting declassification are
      distinct steps, and endorsement speaks to the review process rather than to regulatory
      applicability.</li>
  </ul>

  <a className="pab-doc" href="/api/docs-page" target="_blank" rel="noreferrer">Open the full documentation &#8599;<span style={srOnly}> (opens in a new tab)</span></a>
  <p className="pab-note">The documentation covers the pipeline end to end: how the query is built, how each
  rating is decided, the evidence-confidence rubric, the PRISMA flow and the reproducibility stance.</p>

  <div className="pab-foot">
    Developed by <strong>Luiz Ladeira</strong>, University of Li&egrave;ge &mdash;{' '}
    <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL.replace('@', '[at]')}</a><br />
    {/* NA-29: this read "a configurable LLM provider" until the provider stopped being
        configurable. Anthropic Claude is the only registered adapter (backend/llm_provider.py:
        PROVIDERS is a one-element tuple, and a stored LLM_PROVIDER=gemini resolves to Anthropic
        with a warning), so "configurable" told a reader they could point Ponder at a model of
        their choosing, which no setting can do. The provider is named instead of generalised:
        which model house read the evidence is part of what an assessment was produced by. */}
    Built with Python, FastAPI, DuckDB, React and TypeScript, the Europe PMC API, and the Anthropic
    Claude API &mdash; the only LLM provider Ponder calls &mdash; and developed using{' '}
    <a href="https://claude.ai/code" target="_blank"
    rel="noreferrer">Claude</a> (Anthropic).<br /><br />
    Ponder is a helper tool. <strong>Human validation is required before any usage of outputs.</strong>
  </div>
      </div>
    </div>
  )
}
