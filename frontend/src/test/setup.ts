/**
 * Test environment shims.
 *
 * jsdom implements neither EventSource (the progress stream) nor
 * ResizeObserver (the pathway measures its own lanes). Both are stubbed to
 * inert objects rather than mocked with behaviour: no test here asserts
 * anything about streaming or about measured geometry, and a stub that did
 * something would invite one to.
 *
 * localStorage needs a third shim. Node 22 defines a global `localStorage`
 * that throws unless the process was started with --localstorage-file, and it
 * shadows the one jsdom provides; session.ts reads the token from it on
 * import, so without this every test file ends in an unhandled rejection.
 */
import { afterEach } from 'vitest'
import { cleanup } from '@testing-library/react'

class InertEventSource {
  onopen: ((e: unknown) => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onerror: ((e: unknown) => void) | null = null
  constructor(public url: string) {}
  close() { /* nothing to close */ }
}

class InertResizeObserver {
  observe() { /* no layout in jsdom */ }
  unobserve() { /* no layout in jsdom */ }
  disconnect() { /* no layout in jsdom */ }
}

class MemoryStorage {
  private store = new Map<string, string>()
  get length() { return this.store.size }
  key(i: number) { return Array.from(this.store.keys())[i] ?? null }
  getItem(k: string) { return this.store.has(k) ? this.store.get(k)! : null }
  setItem(k: string, v: string) { this.store.set(k, String(v)) }
  removeItem(k: string) { this.store.delete(k) }
  clear() { this.store.clear() }
}

const g = globalThis as unknown as Record<string, unknown>
g.EventSource = InertEventSource
g.ResizeObserver = InertResizeObserver

function storageUsable(): boolean {
  try {
    const s = (globalThis as unknown as { localStorage?: Storage }).localStorage
    if (!s) return false
    s.getItem('ponder.probe')
    return true
  } catch {
    return false
  }
}

if (!storageUsable()) {
  Object.defineProperty(globalThis, 'localStorage', {
    value: new MemoryStorage(), configurable: true, writable: true,
  })
}

// Same for sessionStorage (list filters, the page a back link returns to).
try { sessionStorage.getItem('ponder.probe') } catch {
  Object.defineProperty(globalThis, 'sessionStorage', {
    value: new MemoryStorage(), configurable: true, writable: true,
  })
}

// jsdom has <dialog> but not showModal/close: open the element and fire the close event.
const dialogProto = HTMLDialogElement.prototype
if (!dialogProto.showModal) {
  dialogProto.showModal = function (this: HTMLDialogElement) { this.setAttribute('open', '') }
  dialogProto.close = function (this: HTMLDialogElement) {
    this.removeAttribute('open'); this.dispatchEvent(new Event('close'))
  }
}

afterEach(() => { cleanup(); try { sessionStorage.clear() } catch { /* none */ } })
