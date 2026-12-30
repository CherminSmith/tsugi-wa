import type { Platform } from './api'

const STORAGE_KEY = 'last-search'

type LastSearch = { platform: Platform; username: string }

/** The last search, saved only in this phone or browser. */
export function loadLastSearch(): LastSearch {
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

export function saveLastSearch(search: LastSearch) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(search))
  } catch {
    // private mode: it only means we won't remember the name
  }
}
