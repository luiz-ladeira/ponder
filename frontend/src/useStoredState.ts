import { useEffect, useState, type Dispatch, type SetStateAction } from 'react'

/**
 * `useState` that survives the component unmounting, for list filters.
 *
 * Opening an item leaves the console and Back remounts the list; sessionStorage
 * keeps the search text and sort for the length of the browser tab with no
 * routing change. A null key means "do not remember".
 */
export function useStoredState<T>(key: string | null, initial: T): [T, Dispatch<SetStateAction<T>>] {
  const [value, setValue] = useState<T>(() => {
    if (!key) return initial
    try {
      const s = sessionStorage.getItem(`ponder.filter.${key}`)
      if (s === null) return initial
      const v = JSON.parse(s)
      // A value of another shape (an old format, a hand edit) would break the list that reads it.
      const sameShape = Array.isArray(initial) ? Array.isArray(v) : typeof v === typeof initial && (v === null) === (initial === null)
      return sameShape ? (v as T) : initial
    } catch { return initial }
  })
  useEffect(() => {
    if (!key) return
    try { sessionStorage.setItem(`ponder.filter.${key}`, JSON.stringify(value)) } catch { /* storage full or blocked */ }
  }, [key, value])
  return [value, setValue]
}
