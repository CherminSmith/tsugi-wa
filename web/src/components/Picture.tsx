import { useState } from 'react'

/** The cover, or a plain box if there is none or it doesn't load. */
export default function Picture({ url }: { url: string | null }) {
  const [failed, setFailed] = useState(false)
  if (!url || failed) return <div className="no-picture" />
  // alt is empty: the name is always written next to it
  return <img src={url} alt="" loading="lazy" onError={() => setFailed(true)} />
}
