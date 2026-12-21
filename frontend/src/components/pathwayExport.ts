/**
 * NU-11: the pathway as SVG, and as PNG.
 *
 * The figure is scripted: `buildPathwaySvg` (aop/pathwaySvg.ts) writes the SVG
 * from the record, and `svgToPng` rasterises that string through a canvas. No
 * model is involved and the on-screen drawing is not read.
 *
 * `pathwaySvg` and `pathwayPng` below serialise a live `<svg>` element. They
 * are the older route, kept only until their last caller moves to the scripted
 * one.
 */

export type PathwayExportMeta = {
  title: string
  /** One line naming the source, release and checksum. */
  provenance: string
}

const XMLNS = 'http://www.w3.org/2000/svg'

/** Serialise a live `<svg>` element into a standalone SVG document. */
export function pathwaySvg(source: SVGSVGElement, meta: PathwayExportMeta): string {
  const svg = source.cloneNode(true) as SVGSVGElement
  svg.setAttribute('xmlns', XMLNS)
  svg.setAttribute('xmlns:xlink', 'http://www.w3.org/1999/xlink')
  if (!svg.getAttribute('viewBox')) {
    const { width, height } = sizeOf(source)
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`)
  }
  const title = document.createElementNS(XMLNS, 'title')
  title.textContent = meta.title
  const desc = document.createElementNS(XMLNS, 'desc')
  desc.textContent =
    `${meta.title}. ${meta.provenance}. Produced in Ponder; a proposal for ` +
    'human submission, not an AOP-Wiki record.'
  svg.insertBefore(desc, svg.firstChild)
  svg.insertBefore(title, svg.firstChild)

  const footer = document.createElementNS(XMLNS, 'text')
  const { height } = sizeOf(source)
  footer.setAttribute('x', '8')
  footer.setAttribute('y', String(height - 6))
  footer.setAttribute('font-size', '9')
  footer.setAttribute('fill', '#555')
  footer.textContent = meta.provenance
  svg.appendChild(footer)

  return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(svg)
}

function sizeOf(el: SVGSVGElement): { width: number; height: number } {
  const box = typeof el.getBoundingClientRect === 'function' ? el.getBoundingClientRect() : null
  const width = Number(el.getAttribute('width')) || (box && box.width) || 960
  const height = Number(el.getAttribute('height')) || (box && box.height) || 540
  return { width, height }
}

/** Rasterise the serialised SVG. Resolves to a PNG blob. */
export async function pathwayPng(
  source: SVGSVGElement, meta: PathwayExportMeta, scale = 2,
): Promise<Blob> {
  const markup = pathwaySvg(source, meta)
  const { width, height } = sizeOf(source)
  const url = URL.createObjectURL(new Blob([markup], { type: 'image/svg+xml' }))
  try {
    const image = await loadImage(url)
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(width * scale)
    canvas.height = Math.round(height * scale)
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('This browser did not provide a 2D canvas context.')
    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
    return await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error('PNG encoding failed.')),
                    'image/png')
    })
  } finally {
    URL.revokeObjectURL(url)
  }
}

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('The pathway SVG could not be rasterised.'))
    img.src = url
  })
}

/** Hand a produced file to the browser under a named file name. */
export function download(content: Blob | string, filename: string, type: string): void {
  const blob = typeof content === 'string' ? new Blob([content], { type }) : content
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

/** The file name for a pathway figure. Never `sample.svg`. */
export function pathwayFilename(aopId: string, version: number, ext: 'svg' | 'png'): string {
  const safe = String(aopId).replace(/[^A-Za-z0-9_.-]/g, '_')
  return `ponder-aop-${safe}-v${version}-pathway.${ext}`
}

/** Hand a Blob to the browser under a file name. */
export function downloadBlob(blob: Blob, filename: string): void {
  download(blob, filename, blob.type)
}

/** Rasterise an SVG string (as `buildPathwaySvg` returns) to a PNG blob. */
export async function svgToPng(svg: string, scale = 2): Promise<Blob> {
  const m = /<svg[^>]*\swidth="(\d+(?:\.\d+)?)"[^>]*\sheight="(\d+(?:\.\d+)?)"/.exec(svg)
  const width = m ? Number(m[1]) : 960
  const height = m ? Number(m[2]) : 540
  const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }))
  try {
    const image = await loadImage(url)
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(width * scale)
    canvas.height = Math.round(height * scale)
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('This browser did not provide a 2D canvas context.')
    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
    return await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('PNG encoding failed.'))),
                    'image/png')
    })
  } finally {
    URL.revokeObjectURL(url)
  }
}
