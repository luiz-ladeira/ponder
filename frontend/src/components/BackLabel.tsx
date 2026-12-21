/** A back-link label such as "← KERs". The accessible name keeps the arrow so it matches the visible text. */
export default function BackLabel({ text }: { text: string }) {
  if (!text.startsWith('← ')) return <>{text}</>
  return <>{text}</>
}
