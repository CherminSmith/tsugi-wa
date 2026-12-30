// AniList details, asked from the user's own browser. AniList allows few questions per minute
// to each connection: from our server, all the users together would share that limit.

import type { Anime, Details } from './api'

const URL = 'https://graphql.anilist.co'
const QUERY = `
  query ($id: Int) {
    Media(idMal: $id, type: ANIME) {
      siteUrl description averageScore genres format episodes duration
    }
  }
`

type Media = {
  siteUrl: string
  description: string | null
  averageScore: number | null
  genres: string[]
  format: string | null
  episodes: number | null
  duration: number | null
}

/** AniList writes HTML and hides spoilers between ~! and !~. We want plain text without them. */
function plainText(description: string): string {
  const html = description.replace(/~!.*?!~/gs, '').replace(/\s*<br\s*\/?>\s*/gi, '\n')
  const text = new DOMParser().parseFromString(html, 'text/html').body.textContent ?? ''
  return text.replace(/\n{2,}/g, '\n').trim().replace(/\n/g, '\n\n')
}

/** Details of an anime in AniList, or null if AniList doesn't have it. */
export async function fetchAnilistDetails(
  anime: Anime,
  signal: AbortSignal,
): Promise<Details | null> {
  let response: Response
  try {
    response = await fetch(URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ query: QUERY, variables: { id: anime.id } }),
      signal,
    })
  } catch {
    throw new Error('No hemos podido conectar con AniList. Prueba otra vez en un rato.')
  }
  if (response.status === 404) return null
  if (response.status === 429) {
    throw new Error('AniList pide ir más despacio. Espera un minuto y vuelve a abrir la ficha.')
  }
  if (!response.ok) {
    throw new Error('AniList no responde ahora mismo. Prueba otra vez en un rato.')
  }
  const media: Media = (await response.json()).data.Media
  return {
    source: 'anilist',
    url: media.siteUrl,
    synopsis: media.description ? plainText(media.description) : null,
    genres: media.genres,
    score: media.averageScore,
    type: media.format?.toLowerCase() ?? null,
    episodes: media.episodes,
    minutes: media.duration,
  }
}
