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
    label: 'Discover',
    subtitle: 'Stories that aren’t on your list yet',
    generic: 'Fits your list as a whole',
  },
  {
    name: 'continue',
    label: 'Continue',
    subtitle: 'What comes after what you have watched',
    generic: 'Continues a story you liked',
  },
  {
    name: 'pending',
    label: 'Planned',
    subtitle: 'Where to start with your plan to watch',
    generic: 'Fits your list as a whole',
  },
  {
    name: 'new',
    label: 'New',
    subtitle: 'New stories from the last two seasons',
    generic: 'Among the most watched and best rated right now',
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
        <h1>What anime should I watch next?</h1>
        <p>We read your public list and tell you what to watch, and why. We don’t store your list.</p>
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
          Change user
        </button>
      </div>

      {section ? (
        <>
          <Tabs
            className="tabs"
            label="Sections"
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
          We can’t recommend anything yet: we need an anime with a score of 8 or more on your list.
          Rate your favorites and come back.
        </p>
      )}
    </>
  )
}
