import { useEffect, useState } from 'react'

type ApiStatus = 'checking' | 'connected' | 'unavailable'

const STATUS_TEXT: Record<ApiStatus, string> = {
  checking: 'Checking the local API…',
  connected: 'Connected to the local API.',
  unavailable: 'Cannot reach the local API. Is the backend running?',
}

export function App() {
  const [status, setStatus] = useState<ApiStatus>('checking')

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health', { signal: controller.signal })
      .then((response) => setStatus(response.ok ? 'connected' : 'unavailable'))
      .catch(() => {
        if (!controller.signal.aborted) setStatus('unavailable')
      })
    return () => controller.abort()
  }, [])

  return (
    <main>
      <h1>Allot</h1>
      <p role="status">{STATUS_TEXT[status]}</p>
    </main>
  )
}
