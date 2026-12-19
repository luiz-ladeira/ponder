/** A back-link label such as "← KERs", the arrow drawn but not read aloud. */
export default function BackLabel({ text }: { text: string }) {
  if (!text.startsWith('← ')) return <>{text}</>
  return <><span aria-hidden="true">← </span>{text.slice(2)}</>
}
