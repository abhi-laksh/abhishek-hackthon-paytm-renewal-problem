import { useCallback, useEffect, useState } from 'react'

import { errorMessage } from '@/lib/api'

export interface AsyncState<T> {
  data: T | null
  error: string | null
  loading: boolean
  retry: () => void
}

// Runs `load` whenever `key` changes. Stale responses (from an older key) are ignored.
// Pass key = null to skip loading.
type LoadState<T> = Omit<AsyncState<T>, 'retry'>

export function useAsync<T>(key: string | null, load: () => Promise<T>): AsyncState<T> {
  const [state, setState] = useState<LoadState<T>>({ data: null, error: null, loading: key !== null })
  const [attempt, setAttempt] = useState(0)
  const retry = useCallback(() => setAttempt((n) => n + 1), [])

  useEffect(() => {
    if (key === null) {
      setState({ data: null, error: null, loading: false })
      return
    }
    let active = true
    setState({ data: null, error: null, loading: true })
    load().then(
      (data) => {
        if (active) setState({ data, error: null, loading: false })
      },
      (err: unknown) => {
        if (active) setState({ data: null, error: errorMessage(err), loading: false })
      },
    )
    return () => {
      active = false
    }
    // `load` is recreated each render; `key` captures everything it depends on.
  }, [key, attempt])

  return { ...state, retry }
}
