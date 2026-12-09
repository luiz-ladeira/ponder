/**
 * The Ponder link mark, alive to the pointer.
 *
 * Geometry is the delivered mark, unchanged: loops at (27.5,50) r 12.5 and
 * (72,50) r 14, a bridge between their facing extremities, stroke 7, rotated
 * -25 degrees. At rest the discs sit at scale 1, which is pixel-identical to
 * the static filled mark, so the logo at rest is the logo.
 *
 * On hover or keyboard focus it breathes: the two events trade weight slowly
 * in sine-eased opposite phase, offset so they are not a mechanical mirror of
 * each other, while the whole mark sways a couple of degrees. Leaving settles
 * it from wherever the motion had reached rather than snapping back. Nothing
 * happens on click — a logo is not a button.
 */
import { useEffect, useRef } from 'react'

const PATH_D = 'M40.0,50 A12.5,12.5 0 0 1 15.0,50 A12.5,12.5 0 0 1 40.0,50 '
             + 'L58.0,50 A14.0,14.0 0 0 1 86.0,50 A14.0,14.0 0 0 1 58.0,50'

/** Sine-like easing: no hard edge at either end of the swing. */
const SOFT = 'cubic-bezier(.37,0,.63,1)'
const REST = { up: 'scale(1)', dn: 'scale(1)', g: 'rotate(-25deg)' }

export default function PonderMark({ size = 100, ink = '#1f2328', label = 'Ponder' }: {
  size?: number
  ink?: string
  label?: string
}) {
  const host = useRef<HTMLSpanElement>(null)

  useEffect(() => {
    const el = host.current
    if (!el) return
    const g = el.querySelector('.pm-g') as SVGGElement | null
    const up = el.querySelector('.pm-up') as SVGCircleElement | null
    const dn = el.querySelector('.pm-dn') as SVGCircleElement | null
    if (!g || !up || !dn) return
    const calm = matchMedia('(prefers-reduced-motion: reduce)')
    let living: Animation[] = []

    function breathe() {
      if (calm.matches || living.length || !g || !up || !dn) return
      living = [
        up.animate([{ transform: 'scale(.91)' }, { transform: 'scale(1.11)' }],
          { duration: 3200, easing: SOFT, iterations: Infinity, direction: 'alternate' }),
        dn.animate([{ transform: 'scale(1.10)' }, { transform: 'scale(.92)' }],
          { duration: 3200, easing: SOFT, iterations: Infinity, direction: 'alternate',
            delay: -520 }),
        g.animate([{ transform: 'rotate(-26.3deg)' }, { transform: 'rotate(-23.7deg)' }],
          { duration: 5200, easing: SOFT, iterations: Infinity, direction: 'alternate',
            delay: -1300 }),
      ]
    }

    // settle from wherever it had reached, so nothing snaps
    function settle() {
      if (!living.length || !g || !up || !dn) return
      const from: [Element, string, string][] = [
        [up, getComputedStyle(up).transform, REST.up],
        [dn, getComputedStyle(dn).transform, REST.dn],
        [g, getComputedStyle(g).transform, REST.g],
      ]
      living.forEach((a) => a.cancel())
      living = []
      for (const [node, now, to] of from) {
        if (now && now !== 'none') {
          node.animate([{ transform: now }, { transform: to }],
            { duration: 900, easing: 'cubic-bezier(.22,.7,.3,1)' })
        }
      }
    }

    el.addEventListener('pointerenter', breathe)
    el.addEventListener('pointerleave', settle)
    el.addEventListener('focus', breathe)
    el.addEventListener('blur', settle)
    return () => {
      el.removeEventListener('pointerenter', breathe)
      el.removeEventListener('pointerleave', settle)
      el.removeEventListener('focus', breathe)
      el.removeEventListener('blur', settle)
      living.forEach((a) => a.cancel())
    }
  }, [])

  return (
    <span ref={host} className="pmark" tabIndex={0} role="img" aria-label={label}
          style={{ width: size, height: size }}>
      <style>{`
        .pmark{display:inline-block;line-height:0;border-radius:12px;outline:none;
         -webkit-tap-highlight-color:transparent}
        .pmark:focus-visible{box-shadow:0 0 0 2px #3f464c}
        .pmark svg{width:100%;height:100%;overflow:visible}
        .pm-g{transform-box:view-box;transform-origin:50% 50%;transform:rotate(-25deg)}
        .pm-ev{transform-box:fill-box;transform-origin:center}
        @media (prefers-reduced-motion:reduce){.pm-g,.pm-ev{animation:none!important}}
      `}</style>
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <g className="pm-g" fill="none" stroke={ink} strokeLinecap="round">
          <path className="pm-bridge" d={PATH_D} strokeWidth={7} />
          <circle className="pm-ev pm-up" cx={27.5} cy={50} r={12.5} fill={ink} stroke="none" />
          <circle className="pm-ev pm-dn" cx={72.0} cy={50} r={14.0} fill={ink} stroke="none" />
        </g>
      </svg>
    </span>
  )
}
