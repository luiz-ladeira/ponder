/**
 * The AOP page: the sections of an AOP page in AOP-Wiki order, each with its
 * subsections, built by the server from the assessment.
 *
 * The server builds every `html` fragment from escaped text, so it is rendered
 * as markup inside a contained block. A subsection with nothing in it says so.
 */
import { useEffect, useState } from 'react'
import { apiError } from '../../session'
import { fetchAopPage } from '../../aop/api'
import { type AopPage } from '../../aop/types'
import styles from './AopPageView.module.css'

const isEmpty = (html: string) => html.replace(/<[^>]*>/g, '').trim() === ''

function Body({ html }: { html: string }) {
  if (isEmpty(html)) return <p style={{ fontSize: 12.5, color: '#6b7178', margin: 0 }}>Not completed</p>
  return <div className={styles.body} style={{ fontSize: 12.5, color: '#2b3136', lineHeight: 1.75 }}
    dangerouslySetInnerHTML={{ __html: html }} />
}

export default function AopPageView({ aopEvalId }: { aopEvalId: string }) {
  const [page, setPage] = useState<AopPage | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let live = true
    setPage(null); setError(null)
    fetchAopPage(aopEvalId)
      .then((p) => { if (live) setPage(p) })
      .catch((e) => { if (live) setError(apiError(e, 'The AOP page could not be read.')) })
    return () => { live = false }
  }, [aopEvalId])

  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem', maxWidth: 860 }}>
      <h2 style={{ fontSize: '1.15rem', margin: '0 0 4px' }}>AOP page</h2>
      <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 14px' }}>
        The sections of the AOP-Wiki page, in its order. The abstract, the development strategy and
        the diagram are on the AOP overview.
      </p>
      {error && (
        <div role="alert" style={{
          padding: '8px 12px', background: '#f3d0c3', border: '1px solid #e8b89a',
          borderRadius: 8, color: '#8d3621', fontSize: 12.5,
        }}>{error}</div>
      )}
      {!page && !error && <p style={{ fontSize: 13, color: '#6b7178' }}>Loading the AOP page…</p>}
      {page && page.sections.length === 0 && (
        <p style={{ fontSize: 12.5, color: '#6b7178' }}>This AOP page has no sections yet.</p>
      )}
      {page?.sections.map((sec) => (
        <section key={sec.id} data-testid={`page-section-${sec.id}`}
          style={{ borderTop: '1px solid #e4e5e0', padding: '14px 0' }}>
          <h3 style={{ fontSize: 14, margin: '0 0 6px' }}>{sec.title}</h3>
          {sec.subsections.length === 0 ? (
            <Body html={sec.html} />
          ) : (
            <>
              {!isEmpty(sec.html) && <Body html={sec.html} />}
              {sec.subsections.map((sub) => (
                <div key={sub.id} data-testid={`page-subsection-${sub.id}`} style={{ margin: '10px 0 0' }}>
                  <h4 style={{ fontSize: 12.5, margin: '0 0 2px', color: '#3f464c' }}>{sub.title}</h4>
                  <Body html={sub.html} />
                </div>
              ))}
            </>
          )}
        </section>
      ))}
    </div>
  )
}
