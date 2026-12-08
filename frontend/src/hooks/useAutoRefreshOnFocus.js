import { useEffect, useRef } from 'react'

/**
 * Re-run a data loader whenever the browser tab regains focus or becomes visible,
 * keeping Client and Freelancer tabs synchronized with latest backend database values.
 */
export function useAutoRefreshOnFocus(callback, deps = []) {
  const cbRef = useRef(callback)
  cbRef.current = callback

  useEffect(() => {
    const handleRefresh = () => {
      if (document.visibilityState === 'visible') {
        cbRef.current?.()
      }
    }
    window.addEventListener('focus', handleRefresh)
    document.addEventListener('visibilitychange', handleRefresh)
    return () => {
      window.removeEventListener('focus', handleRefresh)
      document.removeEventListener('visibilitychange', handleRefresh)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
}
