import { useState } from 'react'
import AnimeDetails from './components/AnimeDetails'
import type { Opened } from './components/AnimeDetails'
import Tabs from './components/Tabs'
import TitleMode from './components/TitleMode'
import UserMode from './components/UserMode'

type Mode = 'user' | 'title'

export default function App() {
  const [mode, setMode] = useState<Mode>('user')
  const [opened, setOpened] = useState<Opened | null>(null)

  return (
    <>
      <header>
        <Tabs<Mode>
          className="modes"
          label="Cómo quieres buscar"
          options={[
            { name: 'user', label: 'Con tu lista' },
            { name: 'title', label: 'Con un anime' },
          ]}
          selected={mode}
          onSelect={setMode}
        />
      </header>

      {/* Both stay alive, only one is shown: changing mode doesn't lose the results */}
      <main hidden={mode !== 'user'}>
        <UserMode onOpen={setOpened} />
      </main>
      <main hidden={mode !== 'title'}>
        <TitleMode onOpen={setOpened} />
      </main>

      <footer className="footer">
        Datos de MyAnimeList y AniList. No somos parte de ninguna de las dos.
      </footer>

      {opened && (
        <AnimeDetails key={opened.anime.id} opened={opened} onClose={() => setOpened(null)} />
      )}
    </>
  )
}
