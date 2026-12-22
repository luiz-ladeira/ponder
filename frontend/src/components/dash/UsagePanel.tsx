/** Usage: who uses the platform and how much. Counts only: no names and no rankings. */
import { ago, formatInt, utcDate } from './perfHelpers'
import { WeeklyUsers } from './charts'
import { normaliseUsage } from './perfTypes'
import { usePart } from './usePart'
import { About, Alert, grid, Loading, note, Section, Tile, Toolbar, Unknown } from './ui'

const num = (v: number | null) => (v == null ? <Unknown why="The server could not count this." /> : formatInt(v))

export default function UsagePanel() {
  const { data, error, busy, reload } = usePart('usage', normaliseUsage)
  const now = Date.parse(data?.generated_at ?? '') || Date.now()
  const old = (iso: string | null, what: string) => (iso ? `${what} ${ago(iso, now)}` : null)
  return (
    <>
      <Toolbar busy={busy} asOf={data?.generated_at} onRefresh={reload} />
      {error && <Alert>{error}</Alert>}
      {!data && !error && <Loading />}
      {data && (
        <>
          <Section title="Accounts and activity">
            <ul aria-label="Usage" style={grid()}>
              <Tile label="Approved accounts" value={num(data.accounts.approved)}
                    lines={[data.accounts.admins != null && `${formatInt(data.accounts.admins)} admins`]} />
              <Tile label="Awaiting approval" value={num(data.accounts.pending)} lines={[old(data.accounts.oldest_pending_at, 'oldest')]} />
              <Tile label="Sign-ups (30 d)" value={num(data.accounts.signups_30d)} />
              <Tile label={`Signed in within the last ${data.signed_in.session_days ?? 'few'} days`} value={num(data.signed_in.users)} />
              <Tile label="Users who started a run"
                    value={data.ran.d7 == null || data.ran.d30 == null ? <Unknown why="No runs are metered yet." />
                      : `${formatInt(data.ran.d7)} in 7 d, ${formatInt(data.ran.d30)} in 30 d`} />
              <Tile label="Distinct voters (30 d)" value={num(data.voters_30d)} />
              <Tile label="Projects" value={num(data.projects.total)}
                    lines={[data.projects.new_30d != null && `${formatInt(data.projects.new_30d)} new in 30 d`]} />
              <Tile label="Join requests waiting" value={num(data.projects.join_requests_pending)}
                    lines={[old(data.projects.oldest_request_at, 'oldest')]} />
            </ul>
            <p style={note}>
              {data.votes_30d.cast == null ? 'Votes in 30 d: unknown.'
                : `Votes in 30 d: ${formatInt(data.votes_30d.cast)} cast (${formatInt(data.votes_30d.accepted)} accept, ${formatInt(data.votes_30d.rejected)} reject) by ${data.voters_30d == null ? 'an unknown number of' : formatInt(data.voters_30d)} voters.`}
            </p>
          </Section>
          <Section title="Users who run assessments">
            <WeeklyUsers weeks={data.weekly_users} since={utcDate(data.metered_since) || 'unknown'} />
          </Section>
        </>
      )}
      <About>
        <p style={note}>Sign-ups count every new account, including pending and rejected ones. Erasing an account shrinks this history.</p>
        <p style={note}>Sessions have a fixed expiry, and signing out removes the session, so it lowers the signed-in number.</p>
        <p style={note}>Runs are counted from the date metering began; earlier runs cannot be recovered. Query previews are not counted.</p>
        <p style={note}>Votes: withdrawals are not counted, and a changed vote counts as a second vote.</p>
      </About>
    </>
  )
}
