import { useEffect, useState } from 'react'

/** The value, but only after it has stopped changing for `delay` ms. Stops a slider from firing a request per pixel. */
export function useDebounced<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(id)
  }, [value, delay])
  return debounced
}
