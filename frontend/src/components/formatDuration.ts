/** A length of time in the words a reader expects: "under a minute", "6 min", "1 h 5 min". */
export function formatDuration(seconds: number): string {
  const mins = Math.round(seconds / 60)
  if (mins < 1) return 'under a minute'
  if (mins < 60) return `${mins} min`
  return `${Math.floor(mins / 60)} h ${mins % 60} min`
}
