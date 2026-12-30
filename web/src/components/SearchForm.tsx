import { useState } from 'react'
import type { SubmitEvent } from 'react'
import type { Platform } from '../api'

const STORAGE_KEY = 'last-search'

/** The last search, saved only in this phone or browser. */
function loadLastSearch(): { platform: Platform; username: string } {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}')
    return {
      platform: saved.platform === 'anilist' ? 'anilist' : 'mal',
      username: typeof saved.username === 'string' ? saved.username : '',
    }
  } catch {
    return { platform: 'mal', username: '' }
  }
}

type Props = {
  loading: boolean
  onSearch: (platform: Platform, username: string) => void
}

export default function SearchForm({ loading, onSearch }: Props) {
  const [last] = useState(loadLastSearch)
  const [platform, setPlatform] = useState<Platform>(last.platform)
  const [username, setUsername] = useState(last.username)

  function submit(event: SubmitEvent) {
    event.preventDefault() // without this, the browser reloads the page
    const name = username.trim()
    if (!name) return
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ platform, username: name }))
    } catch {
      // private mode: it only means we won't remember the name
    }
    onSearch(platform, name)
  }

  return (
    <form className="search" onSubmit={submit}>
      <fieldset className="platforms">
        <legend className="visually-hidden">¿Dónde tienes tu lista?</legend>
        {(['mal', 'anilist'] as const).map((option) => (
          <label key={option}>
            <input
              type="radio"
              name="platform"
              checked={platform === option}
              onChange={() => setPlatform(option)}
            />
            <span>{option === 'mal' ? 'MyAnimeList' : 'AniList'}</span>
          </label>
        ))}
      </fieldset>

      <div className="search-row">
        <input
          type="text"
          aria-label="Tu usuario"
          placeholder="Tu usuario"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          required
        />
        <button type="submit" disabled={loading}>
          {loading ? 'Buscando…' : 'Recomendar'}
        </button>
      </div>
    </form>
  )
}
