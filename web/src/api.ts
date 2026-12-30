// Everything about talking to our Python API. The types copy what api.py answers.

import { fetchAnilistDetails } from './anilist'

export type Platform = 'mal' | 'anilist'

export type Anime = {
  id: number
  name: string
  year: number | null
  picture: string | null
}

export type Reason = {
  type: 'votes' | 'audience'
  anime: Anime[]
}

export type Recommendation = Anime & {
  status: 'pending' | 'paused' | null
  reason: Reason | null
}

export type SectionName = 'discover' | 'continue' | 'pending' | 'new'

export type UserResponse = {
  total: number
  liked: number
  // Empty if we don't know any anime that the user liked
  sections: Partial<Record<SectionName, Recommendation[]>>
}

export type Details = {
  source: Platform // where it all comes from: we always name it and link to it
  url: string
  synopsis: string | null
  genres: string[]
  score: number | null // 0-10 in MyAnimeList, 0-100 in AniList
  type: string | null
  episodes: number | null
  minutes: number | null
}

export const PLATFORM_NAMES: Record<Platform, string> = { mal: 'MyAnimeList', anilist: 'AniList' }
const OUR_FAULT = 'Algo ha fallado por nuestra parte. Prueba otra vez en un rato.'

/** Ask our API. messages: what to say for each error code. */
async function get<T>(
  path: string,
  messages: Record<number, string>,
  signal?: AbortSignal,
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, { signal })
  } catch {
    throw new Error('No hay conexión. Comprueba tu internet y vuelve a probar.')
  }
  if (!response.ok) throw new Error(messages[response.status] ?? OUR_FAULT)
  return response.json()
}

/** Every section of a user. */
export function fetchRecommendations(platform: Platform, username: string) {
  const site = PLATFORM_NAMES[platform]
  return get<UserResponse>(`/users/${platform}/${encodeURIComponent(username)}`, {
    403: `La lista de «${username}» es privada. Hazla pública en ${site} y vuelve a probar.`,
    404: `No encontramos a «${username}» en ${site}. Revisa el nombre y que el perfil sea público.`,
    422: 'El usuario solo puede llevar letras, números, guiones y guiones bajos.',
    502: `No hemos podido leer la lista en ${site}. Prueba otra vez en un rato.`,
  })
}

/** Anime whose name looks like the text. */
export function searchAnime(text: string, signal: AbortSignal) {
  return get<Anime[]>(`/search?q=${encodeURIComponent(text)}`, {}, signal)
}

/** Anime similar to one title. */
export function fetchSimilar(id: number) {
  return get<Anime[]>(`/titles/${id}`, {})
}

/** What an anime is about, from the site that the user uses. */
export async function fetchDetails(
  anime: Anime,
  platform: Platform,
  signal: AbortSignal,
): Promise<Details> {
  if (platform === 'anilist') {
    const details = await fetchAnilistDetails(anime, signal)
    if (details) return details
    // AniList doesn't have a few anime that MyAnimeList has: show that one instead
  }
  const details = await get<Omit<Details, 'source' | 'url'>>(
    `/anime/${anime.id}`,
    { 502: 'MyAnimeList no responde ahora mismo. Prueba otra vez en un rato.' },
    signal,
  )
  return { ...details, source: 'mal', url: `https://myanimelist.net/anime/${anime.id}` }
}
