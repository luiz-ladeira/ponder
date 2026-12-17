/**
 * The short review list of claim matches (statement engine P7), for reviewers.
 *
 * A new claim that a judge called the same as an existing statement, under the
 * same conditions, waits here. Confirm adds its paper to the existing statement;
 * reject keeps it standalone. Nothing here scores a claim.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { paperUrl } from '../links'
import { apiError } from '../session'

type Quote = { pmcid: string; quote: string; section_xpath?: string | null }
type Entry = {
  id: string; score?: number | null; confidence?: number | null
  new: Quote & { public_id?: string | null; claim: string }
  target: { public_id?: string | null; claim: string; papers: Quote[] }
}

export default function ClaimReviewQueue() {
  const [queue, setQueue] = useState<Entry[] | null>(null)
  const [error, setError] = useState('')

  const load = () =>
    axios.get('/api/claim-links/queue')
      .then((r) => setQueue(r.data.queue || []))
      .catch((e) => setError(apiError(e)))
  useEffect(() => { load() }, [])

  if (!queue || !queue.length) return null

  const decide = (id: string, action: 'confirm' | 'reject') =>
    axios.post(`/api/claim-links/${encodeURIComponent(id)}/${action}`)
      .then(() => load())
      .catch((e) => setError(apiError(e)))

  return (
    <details open style={{ border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px',
                           margin: '0 0 14px', background: '#fbfbfa' }}>
      <summary style={{ cursor: 'pointer', fontSize: 13.5, fontWeight: 600 }}>
        Claims to match ({queue.length})
      </summary>
      <p style={{ fontSize: 12, color: '#6b7178', margin: '6px 0 10px' }}>
        A judge found each new claim to say the same as an existing statement. Confirm to
        add its paper to that statement, or reject to keep it separate.
      </p>
      {error && <p role="alert" style={{ color: '#8d3621', fontSize: 12.5 }}>{error}</p>}
      {queue.map((q) => (
        <div key={q.id} style={{ borderTop: '1px solid #e4e5e0', padding: '8px 0' }}>
          <p style={{ fontSize: 12.5, margin: '0 0 4px' }}>
            <strong>New</strong> {q.new.public_id}: {q.new.claim}
          </p>
          <blockquote style={{ fontSize: 12, fontStyle: 'italic', color: '#3f464c', margin: '0 0 6px',
                                borderLeft: '3px solid #c9ccc6', paddingLeft: 8 }}>
            <a href={paperUrl(q.new.pmcid)} target="_blank" rel="noreferrer">{q.new.pmcid}</a>
            {': '}{q.new.quote}
          </blockquote>
          <p style={{ fontSize: 12.5, margin: '0 0 4px' }}>
            <strong>Existing</strong> {q.target.public_id}: {q.target.claim}
          </p>
          <ul style={{ margin: '0 0 6px', paddingLeft: 18, fontSize: 12, color: '#3f464c' }}>
            {q.target.papers.map((p) => (
              <li key={p.pmcid}>
                <a href={paperUrl(p.pmcid)} target="_blank" rel="noreferrer">{p.pmcid}</a>
                {': '}{p.quote}
              </li>
            ))}
          </ul>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" onClick={() => decide(q.id, 'confirm')}
                    style={{ padding: '4px 10px', fontSize: 12, fontWeight: 600, borderRadius: 4,
                             border: 'none', background: '#35611f', color: 'white', cursor: 'pointer' }}>
              Confirm same
            </button>
            <button type="button" onClick={() => decide(q.id, 'reject')}
                    style={{ padding: '4px 10px', fontSize: 12, fontWeight: 600, borderRadius: 4,
                             border: 'none', background: '#e4e5e0', color: '#4b5157', cursor: 'pointer' }}>
              Keep separate
            </button>
          </div>
        </div>
      ))}
    </details>
  )
}
