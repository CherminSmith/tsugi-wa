// Everything about talking to our Python API. The types copy what api.py answers.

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

const PLATFORM_NAMES: Record<Platform, string> = { mal: 'MyAnimeList', anilist: 'AniList' }

function errorMessage(status: number, platform: Platform, username: string): string {
  const site = PLATFORM_NAMES[platform]
  if (status === 404) {
    return `No encontramos a «${username}» en ${site}. Revisa el nombre y que el perfil sea público.`
  }
  if (status === 403) {
    return `La lista de «${username}» es privada. Hazla pública en ${site} y vuelve a probar.`
  }
  if (status === 422) {
    return 'El usuario solo puede llevar letras, números, guiones y guiones bajos.'
  }
  if (status === 502) {
    return `No hemos podido leer la lista en ${site}. Prueba otra vez en un rato.`
  }
  return 'Algo ha fallado por nuestra parte. Prueba otra vez en un rato.'
}

/** Ask for every section of a user. Throws an Error with a message ready to show. */
export async function fetchRecommendations(
  platform: Platform,
  username: string,
): Promise<UserResponse> {
  let response: Response
  try {
    response = await fetch(`/api/users/${platform}/${encodeURIComponent(username)}`)
  } catch {
    throw new Error('No hay conexión. Comprueba tu internet y vuelve a probar.')
  }
  if (!response.ok) {
    throw new Error(errorMessage(response.status, platform, username))
  }
  return response.json()
}
