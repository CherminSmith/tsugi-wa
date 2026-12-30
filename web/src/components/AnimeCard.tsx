import type { Anime, Recommendation } from '../api'
import Picture from './Picture'
import ReasonText from './ReasonText'

const STATUS_TEXT = { pending: 'En pendientes', paused: 'En pausa' }

type Props = {
  anime: Anime | Recommendation
  generic?: string
  onOpen: () => void
}

export default function AnimeCard({ anime, generic, onOpen }: Props) {
  // By title there is no list, so there is no status or reason either
  const status = 'status' in anime ? anime.status : null
  const reason = 'reason' in anime ? anime.reason : null
  return (
    <article className="card">
      <button type="button" className="card-button" onClick={onOpen}>
        <span className="poster">
          <Picture url={anime.picture} />
          {status && <span className="status">{STATUS_TEXT[status]}</span>}
        </span>
        <span className="card-name">{anime.name}</span>
      </button>
      {anime.year && <p className="year">{anime.year}</p>}
      {generic && <ReasonText reason={reason} generic={generic} />}
    </article>
  )
}
