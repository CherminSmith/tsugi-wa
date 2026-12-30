import { useState } from 'react'
import { fetchRecommendations } from '../api'
import type { Platform, SectionName, UserResponse } from '../api'
import type { Opened } from './AnimeDetails'
import LoadingRail from './LoadingRail'
import Rail from './Rail'
import SearchForm from './SearchForm'
import Tabs from './Tabs'

// The order on the screen. generic: what a card says when we have no concrete reason
const SECTIONS: { name: SectionName; label: string; subtitle: string; generic: string }[] = [
  {
    name: 'discover',
    label: 'Descubre',
    subtitle: 'Historias que aún no tienes en tu lista',
    generic: 'Encaja con el conjunto de tu lista',
  },
  {
    name: 'continue',
    label: 'Sagas',
    subtitle: 'Lo que toca después de lo que has visto',
    generic: 'Sigue una saga que te gustó',
  },
  {
    name: 'pending',
    label: 'Pendientes',
    subtitle: 'Por dónde empezar lo que ya tenías apuntado',
    generic: 'Encaja con el conjunto de tu lista',
  },
  {
    name: 'new',
    label: 'Novedades',
    subtitle: 'Historias nuevas de las dos últimas temporadas',
    generic: 'De lo más visto y mejor valorado de estos meses',
  },
]

// The screen is always in exactly one of these states
type State =
  | { step: 'start' }
  | { step: 'loading' }
  | { step: 'error'; message: string }
  | { step: 'done'; platform: Platform; username: string; data: UserResponse }

export default function UserMode({ onOpen }: { onOpen: (opened: Opened) => void }) {
  const [state, setState] = useState<State>({ step: 'start' })

  async function search(platform: Platform, username: string) {
    setState({ step: 'loading' })
    try {
      const data = await fetchRecommendations(platform, username)
      setState({ step: 'done', platform, username, data })
    } catch (error) {
      setState({ step: 'error', message: (error as Error).message })
    }
  }

  if (state.step === 'done') {
    return <Results {...state} onOpen={onOpen} onBack={() => setState({ step: 'start' })} />
  }

  return (
    <>
      <div className="intro">
        <h1>¿Qué anime veo ahora?</h1>
        <p>Leemos tu lista pública y te decimos qué ver, y por qué. No guardamos tu lista.</p>
        <SearchForm loading={state.step === 'loading'} onSearch={search} />
      </div>
      {state.step === 'loading' && <LoadingRail />}
      {state.step === 'error' && (
        <p className="message" role="alert">
          {state.message}
        </p>
      )}
    </>
  )
}

type ResultsProps = {
  platform: Platform
  username: string
  data: UserResponse
  onOpen: (opened: Opened) => void
  onBack: () => void
}

function Results({ platform, username, data, onOpen, onBack }: ResultsProps) {
  const visible = SECTIONS.filter(({ name }) => data.sections[name]?.length)
  const [selected, setSelected] = useState<SectionName>(visible[0]?.name ?? 'discover')
  const section = visible.find(({ name }) => name === selected)

  return (
    <>
      <div className="user-bar">
        <h1>{username}</h1>
        <button type="button" className="text-button" onClick={onBack}>
          Cambiar usuario
        </button>
      </div>

      {section ? (
        <>
          <Tabs
            className="tabs"
            label="Secciones"
            options={visible}
            selected={selected}
            onSelect={setSelected}
          />
          <p className="subtitle">{section.subtitle}</p>
          {/* key: each section starts at its first card */}
          <Rail
            key={selected}
            anime={data.sections[selected]!}
            generic={section.generic}
            platform={platform}
            onOpen={onOpen}
          />
        </>
      ) : (
        <p className="message">
          Aún no podemos recomendarte nada: necesitamos algún anime con un 8 o más en tu lista.
          Pon nota a tus favoritos y vuelve.
        </p>
      )}
    </>
  )
}
