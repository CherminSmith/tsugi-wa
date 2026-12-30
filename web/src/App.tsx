import { useState } from 'react'
import { fetchRecommendations } from './api'
import type { Platform, SectionName, UserResponse } from './api'
import LoadingSections from './components/LoadingSections'
import SearchForm from './components/SearchForm'
import Section from './components/Section'

// The order on the screen
const SECTIONS: { name: SectionName; title: string; subtitle: string }[] = [
  { name: 'discover', title: 'Descubre', subtitle: 'Historias que aún no tienes en tu lista' },
  { name: 'continue', title: 'Continúa tus sagas', subtitle: 'Lo que toca después de lo que has visto' },
  { name: 'pending', title: 'Empieza algo de tus pendientes', subtitle: 'Lo que más te pega de lo que ya tenías apuntado' },
  { name: 'new', title: 'Novedades', subtitle: 'Historias nuevas de las dos últimas temporadas' },
]

// The screen is always in exactly one of these states
type State =
  | { step: 'start' }
  | { step: 'loading' }
  | { step: 'error'; message: string }
  | { step: 'done'; username: string; data: UserResponse }

export default function App() {
  const [state, setState] = useState<State>({ step: 'start' })

  async function search(platform: Platform, username: string) {
    setState({ step: 'loading' })
    try {
      const data = await fetchRecommendations(platform, username)
      setState({ step: 'done', username, data })
    } catch (error) {
      setState({ step: 'error', message: (error as Error).message })
    }
  }

  return (
    <>
      <header className="header">
        <h1>¿Qué anime veo ahora?</h1>
        <p>Leemos tu lista pública y te decimos qué ver, y por qué. No guardamos tu lista.</p>
        <SearchForm loading={state.step === 'loading'} onSearch={search} />
      </header>

      <main aria-busy={state.step === 'loading'}>
        {state.step === 'loading' && <LoadingSections />}

        {state.step === 'error' && (
          <p className="message" role="alert">
            {state.message}
          </p>
        )}

        {state.step === 'done' && <Results username={state.username} data={state.data} />}
      </main>

      <footer className="footer">
        Datos de anime de MyAnimeList. No somos parte de MyAnimeList ni de AniList.
      </footer>
    </>
  )
}

function Results({ username, data }: { username: string; data: UserResponse }) {
  const visible = SECTIONS.filter(({ name }) => data.sections[name]?.length)

  if (visible.length === 0) {
    return (
      <p className="message">
        Aún no podemos recomendarte nada: necesitamos algún anime con un 8 o más en tu lista. Pon
        nota a tus favoritos y vuelve.
      </p>
    )
  }

  return (
    <>
      <p className="summary" role="status">
        <strong>{username}</strong>: {data.total.toLocaleString('es')} animes en tu lista,{' '}
        {data.liked.toLocaleString('es')} con un 8 o más.
      </p>
      {visible.map(({ name, title, subtitle }) => (
        <Section key={name} title={title} subtitle={subtitle} anime={data.sections[name]!} />
      ))}
    </>
  )
}
