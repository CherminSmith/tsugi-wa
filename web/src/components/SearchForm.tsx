import { useState } from 'react'
import type { SubmitEvent } from 'react'
import type { Platform } from '../api'
import { loadLastSearch, saveLastSearch } from '../lastSearch'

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
    saveLastSearch({ platform, username: name })
    onSearch(platform, name)
  }

  return (
    <form className="search" onSubmit={submit}>
      <fieldset className="platforms">
        <legend className="visually-hidden">Where is your list?</legend>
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
          aria-label="Your username"
          placeholder="Your username"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          required
        />
        <button type="submit" disabled={loading}>
          {loading ? 'Searching…' : 'Recommend'}
        </button>
      </div>
    </form>
  )
}
