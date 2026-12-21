/**
 * The AOP's export formats as a page, built like the KER workspace's Export:
 * the report and bundle files the server writes, plus the pathway diagram
 * drawn in the browser from the record (no model call).
 */
import { useState } from 'react'
import { aopReportHref } from '../../aop/api'
import { buildPathwaySvg } from '../../aop/pathwaySvg'
import { type AopEvaluationRecord } from '../../aop/types'
import { standardExportItems, srOnly } from '../ExportMenu'
import { download, pathwayFilename, svgToPng } from '../pathwayExport'

const box: React.CSSProperties = {
  display: 'block', width: '100%', boxSizing: 'border-box', textAlign: 'left', textDecoration: 'none',
  border: '1px solid #e4e5e0', borderRadius: 8, padding: '10px 14px', marginBottom: 8,
  background: 'white', font: 'inherit',
}

export default function AopExport({ record, canExport }: {
  record: AopEvaluationRecord
  canExport: boolean
}) {
  const [error, setError] = useState<string | null>(null)
  const base = `/api/aop/${encodeURIComponent(record.id)}`
  const stem = `AOP-${record.aop_id}-v${record.version}`
  const files = standardExportItems({
    base, stem, txtHref: aopReportHref(record.id, 'md'), logHref: `${base}/session-log`,
  })
  const reason = canExport ? undefined : 'Exporting needs export rights in this project.'

  const diagram = async (ext: 'svg' | 'png') => {
    setError(null)
    try {
      const svg = buildPathwaySvg(record)
      const name = pathwayFilename(record.aop_id, record.version, ext)
      if (ext === 'svg') download(svg, name, 'image/svg+xml')
      else download(await svgToPng(svg), name, 'image/png')
    } catch {
      setError('The diagram could not be written. Try again in a moment.')
    }
  }

  const title = (text: string, note: string) => (
    <>
      <div style={{ fontSize: 13, fontWeight: 600, color: reason ? '#9aa0a6' : '#3f464c' }}>{text}</div>
      <div style={{ fontSize: 12, color: '#6b7178', marginTop: 2, lineHeight: 1.55 }}>{note}</div>
      {reason && <div style={{ fontSize: 12, color: '#7d5200', marginTop: 4 }}>{reason}</div>}
    </>
  )

  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem', maxWidth: 720 }}>
      <h2 style={{ fontSize: '1.15rem', margin: '0 0 4px' }}>Export</h2>
      <p style={{ fontSize: 12.5, color: '#6b7178', marginBottom: 14, lineHeight: 1.6 }}>
        Each file is generated from the stored AOP assessment at download time, so it reflects the
        relationship assessments as they stand now.
      </p>
      {!reason && (
        <p style={{ margin: '0 0 12px' }}>
          <a href={`${base}/report.html`} target="_blank" rel="noreferrer"
             style={{ fontSize: 13, color: '#3f464c' }}>
            View full report<span style={srOnly}> (opens in a new tab)</span></a>
        </p>
      )}
      {files.map((it) => reason ? (
        <div key={it.id} aria-disabled="true" style={{ ...box, background: '#fcfcfb', cursor: 'not-allowed' }}>
          {title(it.title, it.note)}
        </div>
      ) : (
        <a key={it.id} href={it.href} {...(it.download ? { download: it.download } : {})} style={box}>
          {title(it.title, it.note)}
        </a>
      ))}
      {([['svg', 'Pathway diagram (SVG)', 'The pathway as a vector drawing, with a note on where it comes from.'],
         ['png', 'Pathway diagram (PNG)', 'The same drawing as an image.']] as const).map(([ext, name, note]) => (
        <button key={ext} type="button" disabled={!!reason} onClick={() => void diagram(ext)}
          style={{ ...box, cursor: reason ? 'not-allowed' : 'pointer', background: reason ? '#fcfcfb' : 'white' }}>
          {title(name, note)}
        </button>
      ))}
      {error && <div role="alert" style={{ fontSize: 12.5, color: '#8d3621' }}>{error}</div>}
    </div>
  )
}
