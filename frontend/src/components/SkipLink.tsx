import { useState } from 'react'

// First focusable element of each shell: hidden until it has keyboard focus.
// The target <main> needs id="main" and tabIndex={-1}.
export default function SkipLink({ target = 'main' }: { target?: string }) {
  const [shown, setShown] = useState(false)
  return (
    <a
      href={`#${target}`}
      onClick={(e) => {
        e.preventDefault()
        document.getElementById(target)?.focus()
      }}
      onFocus={() => setShown(true)}
      onBlur={() => setShown(false)}
      style={{
        position: 'absolute', left: 8, top: shown ? 8 : -100, zIndex: 1000,
        padding: '6px 12px', background: '#fff', color: '#1f2328',
        border: '2px solid #1f2328', borderRadius: 4, fontSize: 13,
      }}
    >
      Skip to main content
    </a>
  )
}
