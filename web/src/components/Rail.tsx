import type { Anime, Platform, Recommendation } from '../api'
import AnimeCard from './AnimeCard'
import type { Opened } from './AnimeDetails'

type Props = {
  anime: (Anime | Recommendation)[]
  generic?: string // leave it out to show no reasons at all
  platform: Platform
  onOpen: (opened: Opened) => void
}

/** The cards of a section: on a phone they slide sideways, on a computer they are a grid. */
export default function Rail({ anime, generic, platform, onOpen }: Props) {
  return (
    <ul className="rail">
      {anime.map((item) => (
        <li key={item.id}>
          <AnimeCard
            anime={item}
            generic={generic}
            onOpen={() => onOpen({ anime: item, generic, platform })}
          />
        </li>
      ))}
    </ul>
  )
}
