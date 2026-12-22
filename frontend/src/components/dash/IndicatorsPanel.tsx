/** Indicators: how much is stored (assessments, banked KER statements, methods, exports). Loads on open and on Refresh. */
import DataTable from './DataTable'
import { ago, formatInt, utcDate } from './perfHelpers'
import { normaliseIndicators, type AssessCounts } from './perfTypes'
import { FS } from './typeScale'
import { usePart } from './usePart'
import { About, Alert, grid, Loading, note, Section, Tile, Toolbar, Unknown } from './ui'

const num = (v: number | null, why = 'The server could not count this.') => (v == null ? <Unknown why={why} /> : formatInt(v))

export default function IndicatorsPanel() {
  const { data, error, busy, reload } = usePart('indicators', normaliseIndicators)
  const a = data?.assessments
  const ev = data?.evidence
  const ex = data?.exports
  const refWhy = 'No AOP-Wiki snapshot is registered, so there is no total to compare with.'
  const row = (kind: string, c: AssessCounts, extra?: number | null) => [
    <span>{kind}{extra != null && <span style={{ display: 'block', fontSize: FS.small, fontWeight: 400, color: '#6b7178' }}>{formatInt(extra)} incomplete</span>}</span>,
    num(c.entities), num(c.versions), num(c.added_30d), c.reference == null ? <Unknown why={refWhy} /> : formatInt(c.reference),
  ]
  const decided = ev?.decided ?? null
  return (
    <>
      <Toolbar busy={busy} asOf={data?.generated_at} onRefresh={reload} />
      {error && <Alert>{error}</Alert>}
      {!data && !error && <Loading />}
      {a && ev && (
        <>
          <Section title="Assessments">
            <DataTable caption="Assessments by kind"
                       head={['Kind', 'Assessed (distinct)', 'Stored versions', 'Added in 30 d (versions)', 'AOP-Wiki total (reference)']}
                       right={[1, 2, 3, 4]}
                       rows={[row('KER', a.ker), row('KE', a.ke, a.ke.incomplete), row('AOP', a.aop)]} />
            <p style={note}>
              {a.authored
                ? `Written in Ponder: ${formatInt(a.authored.ke)} key events, ${formatInt(a.authored.ker)} relationships. `
                : 'Written in Ponder: unknown. '}
              {a.reference_release?.release_date ? `Reference: AOP-Wiki release ${a.reference_release.release_date}.` : 'Reference: no AOP-Wiki release registered.'}
            </p>
          </Section>

          <Section title="KER evidence (banked statements)">
            <ul aria-label="KER evidence" style={grid()}>
              <Tile label="Banked statements" value={num(ev.banked)} />
              <Tile label="Validated" value={num(ev.validated)} />
              <Tile label="Unvalidated" value={num(ev.unvalidated)}
                    lines={[ev.unresolved != null && `of which ${formatInt(ev.unresolved)} split votes (unresolved)`]} />
              <Tile label="Rejected" value={num(ev.rejected)} />
              <Tile label="Rejection %"
                    value={ev.rejection_pct == null ? 'No decisions yet' : `${ev.rejection_pct.toFixed(1)}%`}
                    lines={[ev.rejection_pct != null && decided != null && ev.rejected != null
                      && `${formatInt(ev.rejected)} of ${formatInt(decided)} decided`]} />
              <Tile label="Waiting to merge" value={num(ev.merge_queue)}
                    lines={[ev.merge_oldest_at && `oldest queued ${ago(ev.merge_oldest_at, Date.parse(data.generated_at ?? '') || Date.now())}`]} />
            </ul>
          </Section>

          <Section title="Methods (catalogue)">
            {data.methods ? (
              <ul aria-label="Methods" style={grid()}>
                <Tile label="Methods" value={num(data.methods.total)} />
                <Tile label="Approved" value={num(data.methods.approved)} />
                <Tile label="Awaiting curation" value={num(data.methods.draft)} />
                <Tile label="Rejected" value={num(data.methods.rejected)} />
                <Tile label="Added in 30 d" value={num(data.methods.added_30d)} />
              </ul>
            ) : <p style={{ ...note, fontSize: FS.body }}>Not measured yet</p>}
          </Section>

          <Section title="Exports (downloads served)">
            {ex ? (
              <>
                <ul aria-label="Exports" style={grid()}>
                  <Tile label="Counting since" value={utcDate(ex.counting_since) || <Unknown why="No start date was recorded." />} />
                  <Tile label="Total since then" value={num(ex.total)} />
                  <Tile label="Last 30 d" value={num(ex.last_30d)} />
                </ul>
                <DataTable caption="Downloads by format" head={['Format', 'Downloads']} right={[1]}
                           empty="No downloads counted yet." rows={ex.by_format.map((f) => [f.format, formatInt(f.downloads)])} />
              </>
            ) : <p style={{ ...note, fontSize: FS.body }}>Not measured yet</p>}
          </Section>
        </>
      )}
      <About>
        <p style={note}>Assessed counts distinct items; stored versions counts every saved version. KE totals count complete assessments only.</p>
        <p style={note}>KE and AOP evidence is not validated by vote. The bank holds grounded KER-assessment statements only.</p>
        <p style={note}>Validated includes legacy zero-vote rows and admin overrides. Unvalidated is banked minus validated and rejected. Rejection % is rejected over validated plus rejected.</p>
        <p style={note}>These totals cover the whole platform. The Evidence page is scoped to the administrator's own projects, so its numbers differ. The merge count may include rows the review list hides (a moved item or an invisible target).</p>
        <p style={note}>Methods are the rows of the methods catalogue. A method stays "awaiting curation" (draft) until a curator approves or rejects it. Added in 30 d counts by extraction date.</p>
        <p style={note}>Exports count 2xx responses to download routes since the counting date; earlier history does not exist. A download that started but was interrupted still counts. Page views of report.html are not counted. AOP-Wiki release deposits are one format.</p>
      </About>
    </>
  )
}
