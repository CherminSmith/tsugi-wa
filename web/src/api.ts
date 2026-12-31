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
const TOO_MANY = 'Too many requests at once. Wait a minute and try again.'
const OUR_FAULT = 'Something went wrong on our side. Try again in a while.'

/** Ask our API. messages: what to say for each error code. body: data to send with a POST. */
async function ask<T>(
  path: string,
  messages: Record<number, string>,
  signal?: AbortSignal,
  body?: object,
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      signal,
      ...(body && {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    })
  } catch {
    throw new Error('No connection. Check your internet and try again.')
  }
  if (response.status === 429) throw new Error(TOO_MANY)
  if (!response.ok) throw new Error(messages[response.status] ?? OUR_FAULT)
  return response.json()
}

/** Answers when the server is awake: it sleeps when nobody visits it. */
export function waitForServer(signal: AbortSignal) {
  return ask<{ ready: boolean }>('/ready', {}, signal)
}

/** Every section of a user. */
export function fetchRecommendations(platform: Platform, username: string) {
  const site = PLATFORM_NAMES[platform]
  const messages = {
    403: `The list of “${username}” is private. Make it public on ${site} and try again.`,
    404: `We can’t find “${username}” on ${site}. Check the name, and that the profile is public.`,
    422: 'A username can only have letters, numbers, hyphens and underscores.',
    502: `We couldn’t read the list on ${site}. Try again in a while.`,
  }
  // In the body, not in the address: servers write the addresses in their logs
  return ask<UserResponse>('/recommendations', messages, undefined, { platform, username })
}

/** Anime whose name looks like the text. */
export function searchAnime(text: string, signal: AbortSignal) {
  return ask<Anime[]>(`/search?q=${encodeURIComponent(text)}`, {}, signal)
}

/** Anime similar to one title. */
export function fetchSimilar(id: number) {
  return ask<Anime[]>(`/titles/${id}`, {})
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
  const details = await ask<Omit<Details, 'source' | 'url'>>(
    `/anime/${anime.id}`,
    { 502: 'MyAnimeList isn’t answering right now. Try again in a while.' },
    signal,
  )
  return { ...details, source: 'mal', url: `https://myanimelist.net/anime/${anime.id}` }
}
