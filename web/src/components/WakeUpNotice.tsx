import { useEffect, useState } from 'react'
import { waitForServer } from '../api'

const PATIENCE = 1500 // ms. An awake server answers long before

/** Wakes the server up when the page opens, and says so if it takes a while. */
export default function WakeUpNotice() {
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => setSlow(true), PATIENCE)
    waitForServer(controller.signal)
      .catch(() => {}) // if something is wrong, the search will say it
      .finally(() => {
        clearTimeout(timer)
        if (!controller.signal.aborted) setSlow(false)
      })
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [])

  return (
    <div role="status">
      {slow && <p className="notice">Waking up the recommender. It takes a few seconds…</p>}
    </div>
  )
}
