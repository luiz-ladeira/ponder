/**
 * NU-11: each item downloads a non-empty, sensibly named file, and a user
 * without rights sees why the item is disabled.
 *
 * The second clause is the one the old menus failed: they replaced the whole
 * menu body with one sentence, so the items themselves were invisible.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import ExportMenu, { standardExportItems } from '../ExportMenu'
import { pathwayFilename, pathwaySvg } from '../pathwayExport'

const items = [
  { id: 'report-md', href: '/api/aop/1/report?format=md',
    download: 'AOP-42-v1-report.md', title: 'AOP report (Markdown)', note: 'A note.' },
  { id: 'bundle-zip', href: '/api/aop/1/export.zip',
    download: 'ponder-aop-42-v1-bundle.zip', title: 'Workspace bundle (.zip)',
    note: 'Another note.' },
]

describe('ExportMenu', () => {
  it('names the file every item downloads', () => {
    render(<ExportMenu items={items} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    for (const item of items) {
      const link = screen.getByTestId(`export-${item.id}`)
      expect(link.getAttribute('download')).toBe(item.download)
      expect(item.download).not.toMatch(/^sample\./)
      expect(item.download).toMatch(/^[\w.-]+$/)
    }
  })

  it('shows every item with its reason when the user may not export', () => {
    render(<ExportMenu items={items} disabledReason="Exporting needs export rights in this project." />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    for (const item of items) {
      expect(screen.getByTestId(`export-${item.id}`).getAttribute('aria-disabled')).toBe('true')
      expect(screen.getByTestId(`export-disabled-${item.id}`).textContent)
        .toContain('needs export rights')
    }
    // The items are still listed: a hidden item teaches nothing.
    expect(screen.getByText('AOP report (Markdown)')).toBeTruthy()
  })

  it('disables one item on its own reason while the others stay live', () => {
    render(<ExportMenu items={[
      ...items,
      { id: 'pathway-svg', title: 'Pathway diagram (.svg)', note: 'A diagram.',
        download: 'ponder-aop-42-v1-pathway.svg',
        disabledReason: 'The pathway figure is not exportable yet: the diagram draws its arrows in SVG and its key events as HTML cards.',
        onSelect: () => {} },
    ]} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    expect(screen.getByTestId('export-pathway-svg').getAttribute('aria-disabled')).toBe('true')
    expect(screen.getByTestId('export-report-md').getAttribute('aria-disabled')).toBeNull()
    expect(screen.getByTestId('export-disabled-pathway-svg').textContent)
      .toContain('not exportable yet')
  })

  it('runs an in-browser export when the item has one', async () => {
    const onSelect = vi.fn()
    render(<ExportMenu items={[{ id: 'png', title: 'Pathway (.png)', note: 'n',
                                 download: 'x.png', onSelect }]} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    fireEvent.click(screen.getByTestId('export-png'))
    expect(onSelect).toHaveBeenCalled()
  })

  it('carries no "proposals" paragraph and no item that opens a print page', () => {
    render(<ExportMenu items={items} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
    expect(screen.getByRole('menu').textContent).not.toMatch(/Exports are proposals/)
    expect(screen.getByRole('menu').querySelector('[target]')).toBeNull()
  })

  it('puts View full report beside Export, in a new tab', () => {
    render(<ExportMenu reportHref="/api/evaluation/e-1/report.html" items={items} />)
    const link = screen.getByRole('link', { name: /View full report/ })
    expect(link.getAttribute('href')).toBe('/api/evaluation/e-1/report.html')
    expect(link.getAttribute('target')).toBe('_blank')
  })
})

describe('standardExportItems', () => {
  const std = standardExportItems({ base: '/api/ke-eval/k1', stem: 'KE-398-v2',
    txtHref: '/api/ke-eval/k1/report?format=md', logHref: '/api/ke-eval/k1/session-log' })

  it('lists PDF, text, session log and the bundle, each with a named file', () => {
    expect(std.map((i) => i.id)).toEqual(['pdf', 'txt', 'log', 'zip'])
    expect(std.map((i) => i.download)).toEqual(
      ['KE-398-v2.pdf', 'KE-398-v2.txt', 'KE-398-v2-session-log.txt', 'KE-398-v2-bundle.zip'])
    expect(std[0].href).toBe('/api/ke-eval/k1/report.pdf')
    expect(std[3].href).toBe('/api/ke-eval/k1/export.zip')
    expect(std[3].note).toBe('txt, PDF, log and README')
  })

  it('leaves the log out for an item that keeps none', () => {
    const noLog = standardExportItems({ base: '/api/aop/a1', stem: 'AOP-42', txtHref: '/x' })
    expect(noLog.map((i) => i.id)).toEqual(['pdf', 'txt', 'zip'])
  })
})

describe('pathway export', () => {
  it('names the file after the AOP and the version, never sample', () => {
    expect(pathwayFilename('42', 3, 'svg')).toBe('ponder-aop-42-v3-pathway.svg')
    expect(pathwayFilename('user:ab/cd', 1, 'png')).toBe('ponder-aop-user_ab_cd-v1-pathway.png')
  })

  it('produces a standalone, non-empty SVG carrying its provenance', () => {
    const host = document.createElement('div')
    host.innerHTML = '<svg width="200" height="100"><rect width="10" height="10"/></svg>'
    const svg = host.querySelector('svg') as SVGSVGElement
    const out = pathwaySvg(svg, { title: 'AOP 42', provenance: 'snapshot abc123' })
    expect(out.length).toBeGreaterThan(100)
    expect(out).toContain('<?xml version="1.0"')
    expect(out).toContain('xmlns="http://www.w3.org/2000/svg"')
    expect(out).toContain('<title>AOP 42</title>')
    expect(out).toContain('snapshot abc123')
    expect(out).toContain('not an AOP-Wiki record')
  })
})
