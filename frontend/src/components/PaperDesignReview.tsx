/**
 * The short review list of paper designs (statement engine P4), for administrators.
 *
 * A paper whose study design is disputed or unverified shows the sentence that
 * justified it beside three dropdowns of closed choices. One click confirms the
 * design (as shown or as corrected); it belongs to the paper, so it holds in every
 * project. Nothing here scores a paper.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { paperUrl } from '../links'
import { apiError } from '../session'

type Option = { code: string; label: string }
type Field = 'record_type' | 'system' | 'design'
type Paper = {
  pmcid: string; pmid?: string | null; doi?: string | null
  record_type: string; system: string | null; design: string | null
  design_status: string; design_quote?: string | null
}
type Listing = { papers: Paper[]; options: Record<Field, Option[]> }

const FIELDS: { key: Field; label: string }[] = [
  { key: 'record_type', label: 'Record type' },
  { key: 'system', label: 'System studied' },
  { key: 'design', label: 'Design' },
]

export default function PaperDesignReview() {
  const [data, setData] = useState<Listing | null>(null)
  const [choice, setChoice] = useState<Record<string, Partial<Record<Field, string>>>>({})
  const [error, setError] = useState('')

  const load = () =>
    axios.get('/api/admin/papers/review')
      .then((r) => setData(r.data))
      .catch((e) => setError(apiError(e)))
  useEffect(() => { load() }, [])

  if (!data || !data.papers.length) return null

  const confirm = (p: Paper) => {
    // Only what the reviewer changed is sent; a plain click confirms the row as shown.
    axios.post(`/api/admin/papers/${encodeURIComponent(p.pmcid)}/confirm`, choice[p.pmcid] || {})
      .then(() => load())
      .catch((e) => setError(apiError(e)))
  }

  return (
    <details open style={{ border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px',
                           margin: '0 0 14px', background: '#fbfbfa' }}>
      <summary style={{ cursor: 'pointer', fontSize: 13.5, fontWeight: 600 }}>
        Study designs to check ({data.papers.length})
      </summary>
      <p style={{ fontSize: 12, color: '#6b7178', margin: '6px 0 10px' }}>
        The design of these papers could not be settled automatically. Check the sentence,
        correct a choice if needed, then confirm. A confirmed design holds in every project.
      </p>
      {error && <p role="alert" style={{ color: '#8d3621', fontSize: 12.5 }}>{error}</p>}
      {data.papers.map((p) => (
        <div key={p.pmcid} style={{ borderTop: '1px solid #e4e5e0', padding: '8px 0' }}>
          <div style={{ fontSize: 12.5, marginBottom: 4 }}>
            <a href={paperUrl(p.pmcid, p.pmid, p.doi)} target="_blank" rel="noreferrer">{p.pmcid}</a>
            <span style={{ marginLeft: 8, color: '#7a5a12' }}>{p.design_status}</span>
          </div>
          <blockquote style={{ fontSize: 12.5, fontStyle: 'italic', color: '#3f464c', margin: '0 0 6px',
                                borderLeft: '3px solid #c9ccc6', paddingLeft: 8 }}>
            {p.design_quote || 'No verified sentence was found in the text.'}
          </blockquote>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
            {FIELDS.map(({ key, label }) => (
              <label key={key} style={{ fontSize: 12, color: '#6b7178', display: 'flex', flexDirection: 'column' }}>
                {label}
                <select
                  value={choice[p.pmcid]?.[key] ?? p[key] ?? ''}
                  onChange={(e) => setChoice((c) => ({ ...c, [p.pmcid]: { ...c[p.pmcid], [key]: e.target.value || null } }))}
                  style={{ fontSize: 13, padding: '4px 6px', borderRadius: 6, border: '1px solid #c9ccc6' }}
                >
                  {key !== 'record_type' && <option value="">(none)</option>}
                  {data.options[key].map((o) => <option key={o.code} value={o.code}>{o.label}</option>)}
                </select>
              </label>
            ))}
            <button type="button" onClick={() => confirm(p)}
                    style={{ fontSize: 12.5, padding: '5px 12px', borderRadius: 7, border: '1px solid #35611f',
                             background: '#d9e8cf', color: '#35611f', cursor: 'pointer' }}>
              Confirm
            </button>
          </div>
        </div>
      ))}
    </details>
  )
}
