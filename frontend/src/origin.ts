/** Where a workspace's back link returns. Kept in sessionStorage, which a browser can block: a failure means "no origin". */
export const ORIGIN_KEY = 'ponder.origin'
export const FROM_KEY = 'ponder.from'

export function readStored(key: string): string {
  try { return sessionStorage.getItem(key) || '' } catch { return '' }
}

export function writeStored(key: string, value: string): void {
  try { sessionStorage.setItem(key, value) } catch { /* storage blocked or full: the back link falls back to Projects */ }
}
