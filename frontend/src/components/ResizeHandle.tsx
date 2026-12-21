/**
 * A vertical handle on the right edge of a panel: drag it, or focus it and use the arrow
 * keys, to change the panel's width. Double-click, Home or Enter put the default back; End
 * makes it widest. Used by the console panel and the KER workspace's side panel (SideNav).
 */
import { useId, useState } from 'react'

export default function ResizeHandle({ width, min, max, step = 16, initial, label, onChange }: {
  width: number
  min: number
  max: number
  /** Pixels per arrow key. */
  step?: number
  /** The width a double-click restores. */
  initial: number
  label: string
  onChange: (px: number) => void
}) {
  const [lit, setLit] = useState(false)
  const help = useId()
  const set = (px: number) => onChange(Math.max(min, Math.min(max, Math.round(px))))

  const startDrag = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault()
    const handle = e.currentTarget
    const x0 = e.clientX
    const w0 = width
    handle.setPointerCapture?.(e.pointerId)
    setLit(true)
    const move = (ev: PointerEvent) => set(w0 + ev.clientX - x0)
    const up = (ev: PointerEvent) => {
      handle.releasePointerCapture?.(ev.pointerId)
      handle.removeEventListener('pointermove', move)
      handle.removeEventListener('pointerup', up)
      setLit(false)
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', up)
  }

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') set(width - step)
    else if (e.key === 'ArrowRight') set(width + step)
    else if (e.key === 'Home' || e.key === 'Enter') set(initial)
    else if (e.key === 'End') set(max)
    else return
    e.preventDefault()
  }

  // A 24px strip to grab; the line drawn inside it shows on focus and while dragging.
  return (
    <div role="separator" aria-orientation="vertical" aria-label={label}
      aria-valuenow={width} aria-valuemin={min} aria-valuemax={max} aria-valuetext={`${width} pixels`}
      aria-describedby={help}
      tabIndex={0} title="Drag to resize · arrow keys · double-click to reset"
      onPointerDown={startDrag} onDoubleClick={() => set(initial)} onKeyDown={onKey}
      onFocus={() => setLit(true)} onBlur={() => setLit(false)}
      style={{ position: 'absolute', top: 0, right: -12, width: 24, height: '100%', outline: 'none',
               cursor: 'col-resize', touchAction: 'none', zIndex: 5,
               display: 'flex', justifyContent: 'center' }}>
      <span id={help} hidden>
        Left and right arrow keys change the width, Home or Enter restores the default, End makes it widest.
      </span>
      <span aria-hidden="true" style={{ width: 3, height: '100%', background: lit ? '#1f2328' : 'transparent' }} />
    </div>
  )
}
