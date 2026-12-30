import { useId } from 'react'
import type { Recommendation } from '../api'
import AnimeCard from './AnimeCard'

type Props = {
  title: string
  subtitle: string
  anime: Recommendation[]
}

export default function Section({ title, subtitle, anime }: Props) {
  const titleId = useId()
  return (
    <section className="section" aria-labelledby={titleId}>
      <h2 id={titleId}>{title}</h2>
      <p className="subtitle">{subtitle}</p>
      <ul className="rail">
        {anime.map((item) => (
          <li key={item.id}>
            <AnimeCard anime={item} />
          </li>
        ))}
      </ul>
    </section>
  )
}
