import { useState } from 'react'
import type { Reason, Recommendation } from '../api'

const STATUS_TEXT = { pending: 'En pendientes', paused: 'En pausa' }

export default function AnimeCard({ anime }: { anime: Recommendation }) {
  return (
    <article className="card">
      <a href={`https://myanimelist.net/anime/${anime.id}`} target="_blank" rel="noreferrer">
        <div className="poster">
          <Picture url={anime.picture} />
          {anime.status && <span className="status">{STATUS_TEXT[anime.status]}</span>}
        </div>
        <h3>{anime.name}</h3>
      </a>
      {anime.year && <p className="year">{anime.year}</p>}
      {anime.reason && <ReasonText reason={anime.reason} />}
    </article>
  )
}

/** The cover, or a plain box if there is none or it doesn't load. */
function Picture({ url }: { url: string | null }) {
  const [failed, setFailed] = useState(false)
  if (!url || failed) return <div className="no-picture" />
  // alt is empty: the name is already written next to it
  return <img src={url} alt="" loading="lazy" onError={() => setFailed(true)} />
}

function ReasonText({ reason }: { reason: Reason }) {
  const names = reason.anime.map((a) => a.name)
  return (
    <div className="reason">
      <div className="reason-covers">
        {reason.anime.map((a) => (
          <Picture key={a.id} url={a.picture} />
        ))}
      </div>
      <p>
        {reason.type === 'votes' ? 'Lo recomiendan fans de ' : 'Suele gustar a fans de '}
        <strong>{names[0]}</strong>
        {names[1] && (
          <>
            {' '}
            y <strong>{names[1]}</strong>
          </>
        )}
      </p>
    </div>
  )
}
