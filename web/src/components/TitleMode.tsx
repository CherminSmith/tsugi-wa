import { useEffect, useState } from 'react'
import { fetchSimilar, searchAnime } from '../api'
import type { Anime } from '../api'
import { loadLastSearch } from '../lastSearch'
import type { Opened } from './AnimeDetails'
import LoadingRail from './LoadingRail'
import Picture from './Picture'
import Rail from './Rail'

const MIN_LETTERS = 2
const WAIT_MS = 200 // after the last key, so we don't ask for every letter

type State =
  | { step: 'searching' }
  | { step: 'loading' }
  | { step: 'error'; message: string }
  | { step: 'done'; chosen: Anime; similar: Anime[] }

export default function TitleMode({ onOpen }: { onOpen: (opened: Opened) => void }) {
  const [text, setText] = useState('')
  const [state, setState] = useState<State>({ step: 'searching' })

  async function choose(anime: Anime) {
    setText(anime.name)
    setState({ step: 'loading' })
    try {
      setState({ step: 'done', chosen: anime, similar: await fetchSimilar(anime.id) })
    } catch (error) {
      setState({ step: 'error', message: (error as Error).message })
    }
  }

  return (
    <>
      <div className="intro">
        <h1>¿Algo como…?</h1>
        <p>Escribe un anime que te haya gustado y te decimos cuál ver después.</p>
        <input
          className="title-input"
          type="search"
          aria-label="Nombre del anime"
          placeholder="Death Note, Frieren…"
          value={text}
          onChange={(event) => {
            setText(event.target.value)
            setState({ step: 'searching' })
          }}
          autoCorrect="off"
          spellCheck={false}
        />
      </div>

      {state.step === 'searching' && <Suggestions text={text.trim()} onChoose={choose} />}
      {state.step === 'loading' && <LoadingRail />}
      {state.step === 'error' && (
        <p className="message" role="alert">
          {state.message}
        </p>
      )}
      {state.step === 'done' && (
        <>
          <h2>Si te gustó {state.chosen.name}</h2>
          {/* Nobody chooses a site here: the one of their last search, or MyAnimeList */}
          <Rail
            anime={state.similar}
            platform={loadLastSearch().platform}
            onOpen={onOpen}
          />
        </>
      )}
    </>
  )
}

function Suggestions({ text, onChoose }: { text: string; onChoose: (anime: Anime) => void }) {
  // We save for which text they are, so we never show the ones of an older text as final
  const [found, setFound] = useState<{ text: string; anime: Anime[] }>({ text: '', anime: [] })
  const [error, setError] = useState('')

  useEffect(() => {
    if (text.length < MIN_LETTERS) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const anime = await searchAnime(text, controller.signal)
        if (controller.signal.aborted) return
        setFound({ text, anime })
        setError('')
      } catch (problem) {
        if (!controller.signal.aborted) setError((problem as Error).message)
      }
    }, WAIT_MS)
    // React calls this when the text changes: forget the previous question
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [text])

  if (text.length < MIN_LETTERS) return null
  if (error) {
    return (
      <p className="message" role="alert">
        {error}
      </p>
    )
  }
  if (found.text === text && found.anime.length === 0) {
    return <p className="message">No conocemos ningún anime con ese nombre. Prueba con otro.</p>
  }
  return (
    <ul className="suggestions">
      {found.anime.map((anime) => (
        <li key={anime.id}>
          <button type="button" onClick={() => onChoose(anime)}>
            <Picture url={anime.picture} />
            <span>
              {anime.name}
              {anime.year && <small>{anime.year}</small>}
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}
