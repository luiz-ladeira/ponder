/** Maintenance: backups, database size, the AOP-Wiki snapshot and the price table. */
import axios from 'axios'
import { useId, useState, type FormEvent } from 'react'
import { apiError } from '../../session'
import { useDialog } from '../useDialog'
import DataTable from './DataTable'
import { ago, agoSecs, formatBytes, formatInt, utcDate, utcDateTime } from './perfHelpers'
import { normaliseMaintenance, type Actor, type BackupItem } from './perfTypes'
import { usePart } from './usePart'
import { About, Alert, btn, INK, Loading, Marked, note, Section, Toolbar, Unknown } from './ui'

const ROLES: Record<string, string> = { assessments: 'Assessments', users: 'Users', statements: 'Statements', wal: 'Write-ahead log' }

const EVENTS: Record<string, string> = {
  backup: 'Backup ok', backup_failed: 'Backup failed', prune: 'Old backups removed', download: 'Backup downloaded',
  kek_download: 'KEK downloaded', reauth_failed: 'Wrong password',
}
const who = (a: Actor | null) => (a ? a.name ?? 'a deleted user' : 'unknown')

const blobText = (b: Blob) => new Promise<string>((ok, no) => {
  const r = new FileReader()
  r.onload = () => ok(String(r.result))
  r.onerror = () => no(r.error)
  r.readAsText(b)
})

/** What the server said, also when the body arrived as a Blob (a failed download). */
async function failure(e: unknown): Promise<string> {
  const data = (e as { response?: { data?: unknown } })?.response?.data
  if (data instanceof Blob) {
    try {
      const body = JSON.parse(await blobText(data))
      // FastAPI nests a dict raised as detail: {detail: {detail, code}}.
      const d = body?.detail
      const msg = typeof d === 'string' ? d : d?.detail
      if (typeof msg === 'string' && msg) return msg
    } catch { /* not JSON: use the generic text */ }
    return 'The download was refused.'
  }
  return apiError(e, 'The download failed.')
}

type Target = { kind: 'zip'; item: BackupItem } | { kind: 'kek' }

/** Asks the admin for their own password, then downloads the file. The password lives only in this dialog. */
function ReauthDialog({ target, onClose, onDone }: { target: Target; onClose: () => void; onDone: () => void }) {
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const dialog = useDialog<HTMLDivElement>({ onDismiss: onClose })
  const titleId = useId()
  const fieldId = useId()
  const zip = target.kind === 'zip'
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!password || busy) return
    setBusy(true)
    setError('')
    const url = zip ? `/api/admin/backups/${encodeURIComponent(target.item.name)}/download` : '/api/admin/kek/download'
    const fallback = zip ? `${target.item.name}.zip` : 'ponder-kek.key'
    try {
      const r = await axios.post(url, { password }, { responseType: 'blob', timeout: 600000 })
      const href = URL.createObjectURL(r.data as Blob)
      const a = document.createElement('a')
      a.href = href
      a.download = /filename="?([^";]+)"?/.exec(String(r.headers?.['content-disposition'] ?? ''))?.[1] ?? fallback
      document.body.appendChild(a)
      a.click()
      a.remove()
      setTimeout(() => URL.revokeObjectURL(href), 60_000)   // revoked at once, some browsers cut the save
      onDone()
      onClose()
    } catch (err) {
      setError(await failure(err))
    } finally {
      setPassword('')
      setBusy(false)
    }
  }
  return (
    <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby={titleId}
         style={{ border: '1px solid #c9ccc6', borderRadius: 8, padding: 12, background: 'white', maxWidth: 520, display: 'grid', gap: 8 }}>
      <h3 id={titleId} style={{ margin: 0, fontSize: 14, color: INK }}>{zip ? `Download backup ${target.item.name}` : 'Download the KEK'}</h3>
      <p style={note}>
        {zip ? 'The zip holds the databases and the erasure ledger. It does not hold the KEK.'
          : 'The KEK is the key that opens the saved API keys. It is a separate file: store it apart from the zip.'}
        {' '}Enter your own password to continue.
      </p>
      <form onSubmit={submit} style={{ display: 'grid', gap: 8 }}>
        <label htmlFor={fieldId} style={{ fontSize: 13 }}>Your password</label>
        <input id={fieldId} type="password" autoComplete="current-password" value={password}
               onChange={(e) => setPassword(e.target.value)} style={{ padding: '4px 8px', fontSize: 13 }} />
        <div aria-live="polite">{error && <Alert>{error}</Alert>}</div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="submit" style={btn} disabled={busy || !password}>{busy ? 'Downloading.' : 'Download'}</button>
          <button type="button" style={btn} onClick={onClose}>Cancel</button>
        </div>
      </form>
    </div>
  )
}

export default function MaintenancePanel() {
  const { data, error, busy, reload } = usePart('maintenance', normaliseMaintenance)
  const b = data?.backup
  const last = b?.last
  const [confirming, setConfirming] = useState(false)
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null)
  const [target, setTarget] = useState<Target | null>(null)
  const backUp = async () => {
    setConfirming(false)
    setRunning(true)
    setResult(null)
    try {
      const r = await axios.post('/api/admin/backup', {}, { timeout: 600000 })
      const d = r.data ?? {}
      const pruned = Array.isArray(d.pruned) ? d.pruned.length : 0
      setResult({ ok: true, text: `Backup ${d.directory ?? ''} done, ${typeof d.size_bytes === 'number' ? formatBytes(d.size_bytes) : 'size unknown'}. ${pruned} old ${pruned === 1 ? 'backup' : 'backups'} removed.` })
    } catch (e) {
      const status = (e as { response?: { status?: number } })?.response?.status
      const why = apiError(e, 'The backup failed.')
      setResult({ ok: false, text: status === 409 ? `Another backup is already running. Try again when it ends. ${why}` : `The backup failed. ${why}` })
    } finally {
      setRunning(false)
      reload()
    }
  }
  const backupRow = () => {
    if (!b) return null
    if (!last) return <Marked level="bad" word="No backup on record" />
    const age = last.age_s == null ? 'age unknown' : agoSecs(last.age_s)
    const detail = [utcDateTime(last.at), last.label, last.size_bytes != null ? formatBytes(last.size_bytes) : null,
                    last.files != null ? `${formatInt(last.files)} files` : null].filter(Boolean).join(', ')
    return <Marked level={b.level} word={`${age} (${detail})`} />
  }
  return (
    <>
      <Toolbar busy={busy} asOf={data?.generated_at} onRefresh={reload} />
      {error && <Alert>{error}</Alert>}
      {b?.last_attempt && !b.last_attempt.ok && (
        <Alert>The last backup failed ({utcDateTime(b.last_attempt.at) || 'time unknown'}): {b.last_attempt.error ?? 'no reason given'}</Alert>
      )}
      {!data && !error && <Loading />}
      {data && b && (
        <>
          <Section title="Backups">
            <DataTable caption="Backups" head={['Item', 'Value']}
                       rows={[
                         ['Last backup', backupRow()],
                         ['Backups on record', b.count == null ? <Unknown why="The backups folder could not be read." /> : formatInt(b.count)],
                         ['Next backup', 'No schedule configured. Backups are taken manually.'],
                         ['Retention', b.retention_days == null ? <Unknown why="The server did not say." /> : `${b.retention_days} days`],
                       ]} />
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
              {confirming ? (
                <>
                  <span role="alert" style={{ fontSize: 13 }}>Take a backup now?</span>
                  <button type="button" style={btn} onClick={() => void backUp()}>Yes, back up</button>
                  <button type="button" style={btn} onClick={() => setConfirming(false)}>Cancel</button>
                </>
              ) : (
                <button type="button" style={btn} disabled={running} onClick={() => setConfirming(true)}>{running ? 'Backing up.' : 'Back up now'}</button>
              )}
              <button type="button" style={btn} onClick={() => setTarget({ kind: 'kek' })}>Download KEK</button>
            </div>
            <p style={note}>The KEK is a separate file from the backup zip. Store it apart from the zip: together they open the saved API keys.</p>
            <div aria-live="polite">{result && (result.ok ? <p style={{ margin: 0, fontSize: 13 }}>{result.text}</p> : <Alert>{result.text}</Alert>)}</div>
            {target && <ReauthDialog target={target} onClose={() => setTarget(null)} onDone={reload} />}
            <DataTable caption="Backup list" head={['Backup', 'Taken', 'Size', 'Files', 'Downloads', 'Last download', '']}
                       right={[2, 3, 4]} empty="No backups listed."
                       rows={b.items.map((i) => [
                         i.name, utcDateTime(i.created_at) || 'unknown',
                         i.size_bytes == null ? <Unknown why="Size not read." /> : formatBytes(i.size_bytes),
                         i.files == null ? <Unknown why="Not read." /> : formatInt(i.files),
                         formatInt(i.download_count),
                         i.last_downloaded_at ? `${utcDateTime(i.last_downloaded_at)} by ${who(i.last_downloaded_by)}` : 'never',
                         <button key="d" type="button" style={btn} aria-label={`Download zip of ${i.name}`}
                                 onClick={() => setTarget({ kind: 'zip', item: i })}>Download zip</button>,
                       ])} />
            <DataTable caption="Backup history" head={['When', 'Event', 'Who', 'Backup', 'Detail']} empty="No backup events yet."
                       rows={b.history.map((h) => [
                         utcDateTime(h.at) || 'unknown',
                         <Marked key="e" level={h.event === 'backup_failed' || h.event === 'reauth_failed' ? 'bad' : h.event === 'backup' ? 'ok' : 'off'} word={EVENTS[h.event] ?? h.event} />,
                         who(h.actor), h.backup ?? '', h.detail ?? '',
                       ])} />
          </Section>
          <Section title="Database">
            {data.database ? (
              <DataTable caption="Database files" head={['File', 'Size']} right={[1]}
                         rows={[
                           ...data.database.files.map((f) => [ROLES[f.role] ?? f.role, f.size_bytes == null ? <Unknown why="The file could not be read." /> : formatBytes(f.size_bytes)]),
                           ['Total', data.database.total_bytes == null ? <Unknown why="No file could be read." /> : formatBytes(data.database.total_bytes)],
                         ]} />
            ) : <p style={note}>in-memory database</p>}
          </Section>
          <Section title="Reference data">
            <DataTable caption="Reference data" head={['Item', 'State']}
                       rows={[
                         ['AOP-Wiki snapshot', data.snapshot
                           ? `release ${data.snapshot.release_date ?? 'unknown'}, retrieved ${utcDate(data.snapshot.retrieved_at) || 'unknown'}${data.snapshot.retrieved_at ? ` (${ago(data.snapshot.retrieved_at, Date.parse(data.generated_at ?? '') || Date.now())})` : ''}`
                           : 'No snapshot registered'],
                         ['Price table', data.price_table.as_of
                           ? `as of ${data.price_table.as_of}${data.price_table.stale ? ', old: estimates may be off' : ''}`
                           : <Unknown why="No price table date is available." />],
                       ]} />
          </Section>
        </>
      )}
      <About>
        <p style={note}>A backup counts when its manifest exists and can be read. It was copied intact at creation time and is not re-verified here. Only the default backups folder is seen.</p>
        <p style={note}>
          Backup age warns above {b?.warn_days ?? 7} days and is marked bad above {b?.bad_days ?? 30} days or with no backup. These limits are provisional.
        </p>
      </About>
    </>
  )
}
