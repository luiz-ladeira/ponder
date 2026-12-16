/**
 * UX-08 — one dialog behaviour, used by every overlay.
 *
 * The finding: `AboutPanel` and `AdminEditModal` declared `role="dialog"` and
 * `aria-modal="true"` with no focus trap, no initial focus and no focus
 * return, `PlatformPanel` declared neither, and both export dropdowns closed
 * on `onMouseLeave` alone. A keyboard user could not close any of them, and a
 * touch user could not close the dropdowns at all.
 *
 * `aria-modal="true"` is a promise to assistive technology that the rest of
 * the page is inert. This hook is what makes the promise true. It is applied
 * by SidePanel, AboutPanel, PlatformPanel, AccountMenu and AdminEditModal;
 * a new overlay is not finished until it uses it. (The export dropdowns are
 * not dialogs and use `useMenuDismiss` below.) Attach `ref` and `onKeyDown`
 * to the element with `role="dialog"` and give that element `tabIndex={-1}`:
 * a click on inert text inside the overlay then leaves focus in it, so Escape
 * still reaches the handler instead of going to <body>.
 *
 *  - focus moves into the overlay when it opens;
 *  - Tab and Shift+Tab cycle inside it and never reach the page behind;
 *  - focus returns to whatever opened it when it closes;
 *  - Escape asks to dismiss, and the caller decides whether that closes.
 *
 * WCAG 2.2: 2.1.2 No Keyboard Trap (the cycle has an exit, Escape), 2.4.3
 * Focus Order, 2.4.11 Focus Not Obscured, 4.1.2 Name, Role, Value.
 */
import { useCallback, useEffect, useRef } from 'react'

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',')

/**
 * The controls inside `root`, in tab order.
 *
 * Visibility is judged by attributes rather than by layout: jsdom reports no
 * layout at all, and a trap that only works in a browser is a trap nobody
 * tests.
 */
export function focusableWithin(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE))
    .filter((el) => !el.hasAttribute('hidden')
      && el.getAttribute('aria-hidden') !== 'true'
      && !el.closest('[hidden]'))
}

export interface DialogHandle<T extends HTMLElement> {
  /** Attach to the overlay element that carries `role="dialog"`. */
  ref: React.RefObject<T>
  /** Attach to the same element. Handles Escape and the Tab cycle. */
  onKeyDown: (e: React.KeyboardEvent) => void
  /** Move focus to the first control inside, or to the overlay itself. */
  focusFirst: () => void
}

export function useDialog<T extends HTMLElement>({ onDismiss, active = true }: {
  /** Escape was pressed. The caller decides what that means. */
  onDismiss: () => void
  /** False while the overlay is not shown, so nothing is trapped. */
  active?: boolean
}): DialogHandle<T> {
  const ref = useRef<T>(null)
  const opener = useRef<Element | null>(null)
  // Held in a ref so the effect below does not re-run, and re-focus the
  // overlay, every time the caller re-renders with a new closure.
  const dismiss = useRef(onDismiss)
  dismiss.current = onDismiss

  const focusFirst = useCallback(() => {
    const root = ref.current
    if (!root) return
    const first = focusableWithin(root)[0]
    if (first) first.focus()
    else {
      // An overlay with nothing to focus still takes focus itself, so the
      // reading position moves into it and Escape reaches this handler.
      root.setAttribute('tabindex', '-1')
      root.focus()
    }
  }, [])

  useEffect(() => {
    if (!active) return
    opener.current = document.activeElement
    focusFirst()
    const pullBack = (e: FocusEvent) => {
      const root = ref.current
      if (!root) return
      const target = e.target as Node | null
      if (target && !root.contains(target)) focusFirst()
    }
    // Focus can enter the page behind by means other than Tab — a click, a
    // browser control, a script. The cycle below handles the keyboard; this
    // handles the rest.
    document.addEventListener('focusin', pullBack)
    return () => {
      document.removeEventListener('focusin', pullBack)
      const back = opener.current
      if (back instanceof HTMLElement && document.contains(back)) back.focus()
    }
  }, [active, focusFirst])

  const onKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      e.stopPropagation()
      dismiss.current()
      return
    }
    if (e.key !== 'Tab') return
    const root = ref.current
    if (!root) return
    const items = focusableWithin(root)
    if (items.length === 0) { e.preventDefault(); return }
    const first = items[0]
    const last = items[items.length - 1]
    const here = document.activeElement
    if (e.shiftKey && (here === first || !root.contains(here))) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && (here === last || !root.contains(here))) {
      e.preventDefault()
      first.focus()
    }
  }, [])

  return { ref, onKeyDown, focusFirst }
}

/**
 * The dropdown half of UX-08: a menu closes on Escape, on an outside click
 * and when focus leaves it, with no pointer event required.
 *
 * Returned rather than applied, so a trigger keeps its own `aria-haspopup`
 * and `aria-expanded` where a reader can see them in the markup.
 */
export function useMenuDismiss(open: boolean, close: () => void, ids: {
  menu: React.RefObject<HTMLElement>
  trigger: React.RefObject<HTMLElement>
}) {
  const shut = useRef(close)
  shut.current = close
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        shut.current()
        ids.trigger.current?.focus()
      }
    }
    const outside = (e: Event) => {
      const t = e.target as Node | null
      if (!t) return
      if (ids.menu.current?.contains(t) || ids.trigger.current?.contains(t)) return
      shut.current()
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', outside)
    document.addEventListener('focusin', outside)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', outside)
      document.removeEventListener('focusin', outside)
    }
  }, [open, ids.menu, ids.trigger])
}
