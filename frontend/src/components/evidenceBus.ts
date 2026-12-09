/**
 * A one-purpose channel between an inline evidence marker and the evidence panel.
 *
 * The marker is rendered deep inside the narrative, the panel is a sibling of the
 * whole content area, and the only thing they exchange is "centre these
 * statements". Threading a callback down through every narrative renderer would
 * touch a dozen components to carry one function; a React context would re-render
 * the entire narrative on each click, which is the opposite of what a panel scroll
 * should cost.
 *
 * So: a module-level subscription with exactly two operations and no state worth
 * inspecting. If this ever needs to carry more than a focus request, it should
 * become a context instead — the point of keeping it this small is that the
 * decision stays reversible.
 */
export type EvidenceFocus = {
  /** Statements to bring into view; the first one is centred. */
  statementIds: string[]
  /** The topic whose narrative the marker sits in, so the panel can open it. */
  topicKey: string
}

type Listener = (focus: EvidenceFocus) => void

const listeners = new Set<Listener>()

/** Ask the evidence panel to centre these statements. Safe when no panel is open. */
export function focusEvidence(focus: EvidenceFocus): void {
  listeners.forEach((fn) => fn(focus))
}

/** Subscribe the panel. Returns the unsubscribe, for useEffect cleanup. */
export function onFocusEvidence(fn: Listener): () => void {
  listeners.add(fn)
  return () => { listeners.delete(fn) }
}

/**
 * Broadcast that a statement's accepted/rejected status changed.
 *
 * Validating from the panel changes the admitted evidence set, which makes the
 * evaluation stale and the stale banner is rendered by a different component.
 * Rather than have the panel reach into the evaluation panel's state, it says
 * what happened and whoever is showing that state reloads it.
 */
const statementListeners = new Set<() => void>()

export function notifyStatementsChanged(): void {
  statementListeners.forEach((fn) => fn())
}

export function onStatementsChanged(fn: () => void): () => void {
  statementListeners.add(fn)
  return () => { statementListeners.delete(fn) }
}
