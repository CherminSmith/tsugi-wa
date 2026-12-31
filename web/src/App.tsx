import { useState } from 'react'
import AnimeDetails from './components/AnimeDetails'
import type { Opened } from './components/AnimeDetails'
import Tabs from './components/Tabs'
import TitleMode from './components/TitleMode'
import UserMode from './components/UserMode'
import WakeUpNotice from './components/WakeUpNotice'

type Mode = 'user' | 'title'

export default function App() {
  const [mode, setMode] = useState<Mode>('user')
  const [opened, setOpened] = useState<Opened | null>(null)

  return (
    <>
      <header>
        <p className="brand">
          <img src="/logo.svg" alt="" width="63" height="22" />
          Tsugi wa?
        </p>
        <Tabs<Mode>
          className="modes"
          label="How do you want to search"
          options={[
            { name: 'user', label: 'From my list' },
            { name: 'title', label: 'From one anime' },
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
        Data from MyAnimeList and AniList. We are not part of either of them.{' '}
        <a href="/privacy.html">Privacy</a>
      </footer>

      <WakeUpNotice />

      {opened && (
        <AnimeDetails key={opened.anime.id} opened={opened} onClose={() => setOpened(null)} />
      )}
    </>
  )
}
