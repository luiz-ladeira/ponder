import { Fragment, type ReactNode } from 'react'
// The notice is the file in docs/legal, bundled at build time: no endpoint, and
// no second copy to drift. The text is shown as written, [COUNSEL] marks included.
import NOTICE from '../../../docs/legal/PRIVACY_NOTICE.md?raw'
import Footer from './Footer'

// Inline: **bold**, *italic*, `code`, [text](url). A relative link points at
// another file of docs/legal, which has no page here, so only its text is kept.
function inline(text: string): ReactNode[] {
  const out: ReactNode[] = []
  const re = /\*\*(.+?)\*\*|\*(.+?)\*|`(.+?)`|\[(.+?)\]\((.+?)\)/g
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index))
    const k = out.length
    if (m[1] !== undefined) out.push(<strong key={k}>{inline(m[1])}</strong>)
    else if (m[2] !== undefined) out.push(<em key={k}>{inline(m[2])}</em>)
    else if (m[3] !== undefined) out.push(<code key={k}>{m[3]}</code>)
    else if (/^https?:/.test(m[5])) out.push(<a key={k} href={m[5]} target="_blank" rel="noopener noreferrer">{m[4]}</a>)
    else out.push(m[4])
    last = re.lastIndex
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

const cells = (row: string) => row.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())

/** Headings, paragraphs, block quotes, rules and tables: what the notice uses. */
export function renderMarkdown(md: string): ReactNode[] {
  const lines = md.split('\n')
  const out: ReactNode[] = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    const k = out.length
    const h = /^(#{1,3}) (.*)/.exec(line)
    if (!line.trim()) { i++ }
    else if (h) {
      const Tag = `h${h[1].length}` as 'h1' | 'h2' | 'h3'
      out.push(<Tag key={k}>{inline(h[2])}</Tag>); i++
    } else if (/^---+$/.test(line.trim())) { out.push(<hr key={k} />); i++ }
    else if (line.startsWith('|')) {
      const rows: string[] = []
      while (i < lines.length && lines[i].startsWith('|')) rows.push(lines[i++])
      const [head, , ...body] = rows
      out.push(
        <div key={k} className="pv-scroll"><table>
          <thead><tr>{cells(head).map((c, j) => <th key={j}>{inline(c)}</th>)}</tr></thead>
          <tbody>{body.map((r, j) => <tr key={j}>{cells(r).map((c, n) => <td key={n}>{inline(c)}</td>)}</tr>)}</tbody>
        </table></div>)
    } else {
      const quote = line.startsWith('>')
      const para: string[] = []
      while (i < lines.length && lines[i].trim() && !/^(#|\||---)/.test(lines[i])
        && lines[i].startsWith('>') === quote) para.push(lines[i++].replace(/^>\s?/, ''))
      const text = inline(para.join(' '))
      out.push(quote ? <blockquote key={k}>{text}</blockquote> : <p key={k}>{text}</p>)
    }
  }
  return out
}

const CSS = `
.pv{max-width:820px;margin:0 auto;padding:24px 20px 56px;color:#1f2328;line-height:1.55;font-size:14px}
.pv h1{font-size:24px;margin:16px 0 8px}.pv h2{font-size:18px;margin:26px 0 6px}.pv h3{font-size:15px;margin:20px 0 4px}
.pv p{margin:8px 0}.pv hr{border:0;border-top:1px solid #e4e5e0;margin:18px 0}
.pv blockquote{margin:12px 0;padding:8px 14px;font-style:italic;border-radius:4px;background:#f6f7f4}
.pv-scroll{overflow-x:auto;margin:12px 0}
.pv table{border-collapse:collapse;font-size:12.5px;min-width:100%}
.pv th,.pv td{border:1px solid #e4e5e0;padding:6px 8px;text-align:left;vertical-align:top}
.pv th{background:#f6f7f4}
.pv-back{background:none;border:1px solid #c9ccc6;border-radius:6px;padding:5px 12px;font:inherit;cursor:pointer;color:#1f2328}
`

/** The Privacy notice, at #/privacy. Open to visitors who are not signed in. */
export default function PrivacyPage() {
  // Back returns to where the reader came from; a pasted link has nowhere to go back to.
  const back = () => { if (window.history.length > 1) window.history.back(); else window.location.hash = '#/' }
  return (
    <Fragment>
      <style>{CSS}</style>
      <main aria-label="Privacy notice" className="pv">
        <button type="button" className="pv-back" onClick={back}>← Back</button>
        {renderMarkdown(NOTICE)}
      </main>
      <Footer />
    </Fragment>
  )
}
