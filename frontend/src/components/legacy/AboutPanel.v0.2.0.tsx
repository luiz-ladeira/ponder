export default function AboutPanel({ onClose }: { onClose: () => void }) {
  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 1000,
      background: 'rgba(0,0,0,0.5)',
      display: 'flex', alignItems: 'flex-start', justifyContent: 'center',
      padding: '2rem 1rem', overflowY: 'auto',
    }} onClick={onClose}>
      <div style={{
        background: 'white', borderRadius: 12, padding: '2rem',
        maxWidth: 620, width: '100%', position: 'relative',
        boxShadow: '0 25px 60px rgba(0,0,0,0.3)',
      }} onClick={(e) => e.stopPropagation()}>
        <button onClick={onClose} style={{
          position: 'absolute', top: 16, right: 16,
          background: '#f1f5f9', border: 'none', borderRadius: 6,
          padding: '4px 12px', cursor: 'pointer', fontSize: 13, color: '#475569',
        }}>✕ Close</button>

        <h2 style={{ fontSize: '1.25rem', fontWeight: 700, marginBottom: 2 }}>Ponder</h2>
        <p style={{ fontSize: 13, color: '#64748b', marginBottom: '1.25rem' }}>
          An <strong>OECD Bradford Hill helper</strong> for AOP Key Event Relationships — an assistant/triage
          tool, not a guideline-compliant evaluation. Every claim is grounded in verbatim Open Access
          literature from Europe PMC.
        </p>

        <Section title="What it does">
          <p style={{ marginBottom: 8 }}>
            Enter a KER ID → the tool builds a mechanism-focused literature query, retrieves Open Access
            full texts, grounds supporting and counter-evidence in verbatim quotes, and assigns qualitative
            ratings (High / Moderate / Low / Not Specified) to the three confidence calls — biological
            plausibility, empirical support and quantitative understanding — using the OECD
            Developers' Handbook descriptors verbatim. You then accept, reject, or override
            individual findings.
          </p>
        </Section>

        <Section title="Status and standing">
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            <li>A Ponder assessment is a <strong>draft for expert adjudication</strong>. It has no OECD standing.</li>
            <li>AOP-Wiki development-status tags (under development / open for comment / under review) are
              <strong> author-side</strong> and are not endorsement.</li>
            <li>EAGMST approval, WNT/WPHA endorsement and Joint Meeting declassification are
              <strong> distinct steps</strong>; endorsement expresses confidence in the review process rather
              than automatic regulatory applicability.</li>
            <li>Nothing Ponder produces enters that pipeline unless an author submits it.</li>
          </ul>
        </Section>

        <Section title="Key constraints">
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            <li><strong>Bounded evidence base (not exhaustive).</strong> Assessment covers Europe PMC Open Access literature within configured retrieval caps (MAX_FULL_TEXT, MAX_ARTICLES) and the 15-year window. This is <em>representative</em> of the OA subset, not an exhaustive search of all published evidence.</li>
            <li><strong>Open Access only.</strong> Every quotable source is OA full text — no abstracts, no paywalled content.</li>
            <li><strong>No quote without a stored span.</strong> Every claim resolves to a verified verbatim quote (PMCID + paragraph + char offsets); verification is enforced server-side.</li>
            <li><strong>15-year publication window.</strong> Only articles from the last 15 years are retrieved.</li>
            <li><strong>AOP-Wiki is a structure source only.</strong> Its causality ratings are never consulted.</li>
            <li><strong>Counter-evidence is sought and reported, not required.</strong> It is searched and surfaced in the uncertainties field, but a rating is not withheld solely because none was found.</li>
          </ul>
        </Section>

        <Section title="New in v0.2.0">
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            <li>Paper links now point to <strong>PubMed</strong> (DOI / Europe PMC fallback).</li>
            <li>Broader evidence gathering across more distinct papers, with full-text
              <strong> backfill</strong> past missing OA texts and higher retrieval caps.</li>
            <li>PRISMA flow and the grounding funnel are shown in the <strong>Review</strong> tab;
              the rated-axes tab is now <strong>WoE evaluation</strong>.</li>
            <li>Evaluations are stored in <strong>PonderDB</strong>; the footer carries the
              version, GitHub link, and contact.</li>
          </ul>
        </Section>

        <div style={{
          margin: '1.25rem 0', padding: '0.9rem 1.1rem', background: '#eff6ff',
          border: '1px solid #bfdbfe', borderRadius: 8, fontSize: 14,
        }}>
          <a href="/api/docs-page" target="_blank" rel="noreferrer"
            style={{ color: '#1d4ed8', fontWeight: 600, textDecoration: 'none' }}>
            Open full documentation ↗
          </a>
          <span style={{ color: '#475569' }}>
            {' '}— the complete pipeline, how the search query and each rating are decided, the
            evidence-confidence rubric, the PRISMA flow, and the reproducibility stance.
          </span>
        </div>

        <Section title="Attribution">
          <div style={{ fontSize: 13 }}>
            <strong>Developed by</strong> Luiz Ladeira, University of Liège<br />
            <span style={{ color: '#64748b' }}>
              Contact: lcladeira[at]uliege.be<br />
              Built with: Python, FastAPI, DuckDB (PonderDB datastore), a choice of LLM provider
              (Anthropic Claude via the Messages API),
              Europe PMC API, sentence-transformers, React, TypeScript — and developed using{' '}
              <a href="https://claude.ai/code" target="_blank" rel="noreferrer" style={{ color: '#1d4ed8' }}>Claude Code</a> (Anthropic).
            </span>
          </div>
        </Section>

        <p style={{ fontSize: 12, color: '#94a3b8', marginTop: '1rem', borderTop: '1px solid #e2e8f0', paddingTop: '1rem' }}>
          This is a helper/triage tool. Human validation of individual evidence statements is required before
          use in regulatory or scientific decision-making.
        </p>
      </div>
    </div>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div style={{ marginBottom: '1.25rem' }}>
      <h3 style={{ fontSize: '0.95rem', fontWeight: 600, color: '#0f172a', marginBottom: 6, borderBottom: '1px solid #e2e8f0', paddingBottom: 4 }}>{title}</h3>
      <div style={{ fontSize: 14, color: '#334155', lineHeight: 1.65 }}>{children}</div>
    </div>
  )
}
