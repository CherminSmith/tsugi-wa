import { useEffect, useRef, useState } from 'react'
import { fetchDetails, PLATFORM_NAMES } from '../api'
import type { Anime, Details, Platform, Recommendation } from '../api'
import { genreName, typeName } from '../spanish'
import Picture from './Picture'
import ReasonText from './ReasonText'

export type Opened = {
  anime: Anime | Recommendation
  generic?: string
  platform: Platform
}

/** What the anime is about, on top of the page. It closes with the button, Esc or outside. */
export default function AnimeDetails({ opened, onClose }: { opened: Opened; onClose: () => void }) {
  const { anime, generic, platform } = opened
  const dialog = useRef<HTMLDialogElement>(null)
  const [details, setDetails] = useState<Details | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    dialog.current?.showModal()
    const controller = new AbortController()
    fetchDetails(anime, platform, controller.signal)
      .then(setDetails)
      .catch((problem: Error) => {
        if (!controller.signal.aborted) setError(problem.message)
      })
    return () => controller.abort()
  }, [anime, platform])

  return (
    <dialog
      ref={dialog}
      className="details"
      aria-labelledby="details-name"
      onClose={onClose} // Esc
      onClick={(event) => {
        // The dialog itself is only touched outside of its content
        if (event.target === dialog.current) onClose()
      }}
    >
      <div className="details-content">
        <div className="details-top">
          <Picture url={anime.picture} />
          <div>
            <h2 id="details-name">{anime.name}</h2>
            {details && <Facts details={details} year={anime.year} />}
          </div>
        </div>

        {generic && (
          <ReasonText reason={'reason' in anime ? anime.reason : null} generic={generic} />
        )}

        {!details && !error && <p role="status">Buscando de qué va…</p>}
        {error && <p role="alert">{error}</p>}
        {details && <Synopsis details={details} />}

        <div className="details-actions">
          <button type="button" onClick={onClose}>
            Cerrar
          </button>
          {details && (
            <a href={details.url} target="_blank" rel="noreferrer">
              Ver y añadir en {PLATFORM_NAMES[details.source]}
            </a>
          )}
        </div>
      </div>
    </dialog>
  )
}

function Facts({ details, year }: { details: Details; year: number | null }) {
  const { source, type, episodes, minutes, score } = details
  const facts = [
    type && typeName(type),
    year,
    // A film has one episode: its length is what matters
    episodes && type !== 'movie' && `${episodes} ${episodes === 1 ? 'episodio' : 'episodios'}`,
    minutes && `${minutes} min`,
  ].filter(Boolean)
  // Each site writes its scores in its own way: 8,78 and 87 %
  const scoreText =
    source === 'mal' ? score?.toLocaleString('es', { minimumFractionDigits: 2 }) : `${score} %`
  return (
    <>
      <p className="facts">{facts.join(' · ')}</p>
      {score && (
        <p className="score">
          <strong>{scoreText}</strong> en {PLATFORM_NAMES[source]}
        </p>
      )}
    </>
  )
}

function Synopsis({ details }: { details: Details }) {
  const site = PLATFORM_NAMES[details.source]
  return (
    <>
      {details.genres.length > 0 && <p>{details.genres.map(genreName).join(', ')}</p>}
      {details.synopsis ? (
        <>
          <h3>Sinopsis de {site}, en inglés</h3>
          <p className="synopsis" lang="en">
            {details.synopsis}
          </p>
        </>
      ) : (
        <p>{site} aún no tiene sinopsis de este anime.</p>
      )}
    </>
  )
}
