/** The export page: the server files, plus the pathway diagram written in the browser. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const exports = vi.hoisted(() => ({
  download: vi.fn(), svgToPng: vi.fn(async () => new Blob(['png'])),
}))
vi.mock('../../pathwayExport', async (orig) => ({
  ...(await orig<typeof import('../../pathwayExport')>()),
  download: exports.download, svgToPng: exports.svgToPng,
}))
vi.mock('../../../aop/pathwaySvg', () => ({ buildPathwaySvg: () => '<svg width="10" height="10"></svg>' }))

import AopExport from '../AopExport'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'

const record = () => JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord

beforeEach(() => { exports.download.mockReset(); exports.svgToPng.mockClear() })

describe('AopExport', () => {
  it('links the report and bundle files of this AOP', () => {
    const rec = record()
    render(<AopExport record={rec} canExport />)
    const base = `/api/aop/${encodeURIComponent(rec.id)}`
    expect(screen.getByRole('link', { name: /^PDF/ }).getAttribute('href')).toBe(`${base}/report.pdf`)
    expect(screen.getByRole('link', { name: /Workspace bundle/ }).getAttribute('href')).toBe(`${base}/export.zip`)
    expect(screen.getByRole('link', { name: /View full report/ }).getAttribute('href')).toBe(`${base}/report.html`)
  })

  it('writes the diagram as SVG and as PNG', async () => {
    render(<AopExport record={record()} canExport />)
    fireEvent.click(screen.getByRole('button', { name: /Pathway diagram \(SVG\)/ }))
    expect(exports.download).toHaveBeenCalledWith(expect.stringContaining('<svg'), expect.stringMatching(/\.svg$/), 'image/svg+xml')
    fireEvent.click(screen.getByRole('button', { name: /Pathway diagram \(PNG\)/ }))
    await waitFor(() => expect(exports.download).toHaveBeenCalledWith(expect.any(Blob), expect.stringMatching(/\.png$/), 'image/png'))
  })

  it('shows every item disabled with the reason when the reader may not export', () => {
    render(<AopExport record={record()} canExport={false} />)
    expect(screen.queryByRole('link', { name: /^PDF/ })).toBeNull()
    expect((screen.getByRole('button', { name: /Pathway diagram \(SVG\)/ }) as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getAllByText(/needs export rights/).length).toBeGreaterThan(1)
  })
})
