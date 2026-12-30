"""Client for the MyAnimeList API v2."""

import time

import requests

BASE_URL = "https://api.myanimelist.net/v2"
PAGE_SIZE = 1000
SECONDS_BETWEEN_PAGES = 1
LIKED_THRESHOLD = 8
POSITIVE_STATUSES = {'watching','completed','on_hold'}
SEASON_PAGE_SIZE = 500  # maximum allowed by the season endpoint
SEASON_FIELDS = ('genres,synopsis,mean,num_list_users,media_type,start_season,start_date,rating,'
                 'alternative_titles')
DETAIL_FIELDS = 'synopsis,genres,mean,media_type,num_episodes,average_episode_duration'


def _get_all_pages(url: str, client_id: str, params: dict) -> list[dict]:
    """Return the 'data' entries of every page of a MAL endpoint."""
    headers = {"X-MAL-CLIENT-ID": client_id}
    entries = []

    while url is not None:
        response = requests.get(url, headers=headers, params=params, timeout=30)
        response.raise_for_status()
        page = response.json()

        entries.extend(page['data'])
        url = page['paging'].get('next')
        params = None  # the 'next' url already includes them

        if url is not None:
            time.sleep(SECONDS_BETWEEN_PAGES)

    return entries


def get_user_animelist(username: str, client_id: str) -> list[dict]:
    """Return every entry of a user's public anime list, following pagination.

    Raises requests.HTTPError if the user doesn't exist (404) or the list is private.
    """
    url = f"{BASE_URL}/users/{username}/animelist"
    params = {'fields': 'list_status', 'limit': PAGE_SIZE, 'nsfw': 'true'}
    return _get_all_pages(url, client_id, params)


def split_animelist(entries: list[dict], threshold: int = LIKED_THRESHOLD) -> tuple[set, set]:
    """Return (liked anime_ids, all anime_ids in the list) from get_user_animelist()
    output."""
    liked, en_lista = set(), set()

    for entry in entries:
        anime_id = entry['node']['id']
        status = entry['list_status']['status']
        score = entry['list_status']['score']

        en_lista.add(anime_id)
        if score >= threshold and status in POSITIVE_STATUSES:
            liked.add(anime_id)

    return liked, en_lista


def pending_ids(entries: list[dict]) -> set[int]:
    """Return the anime_ids of the user's 'plan to watch' list."""
    return {
        entry['node']['id']
        for entry in entries
        if entry['list_status']['status'] == 'plan_to_watch'
    }


def watching_ids(entries: list[dict]) -> set[int]:
    """Return the anime_ids the user is watching now."""
    return {
        entry['node']['id']
        for entry in entries
        if entry['list_status']['status'] == 'watching'
    }


def paused_ids(entries: list[dict]) -> set[int]:
    """Return the anime_ids the user has on hold."""
    return {
        entry['node']['id']
        for entry in entries
        if entry['list_status']['status'] == 'on_hold'
    }


def get_related_anime(anime_id: int, client_id: str) -> list[tuple[int,str]]:
    """Return (related anime_id, relation_type) pairs for one anime.

    Raises requests.HTTPError if the anime doesn't exist (404).
    """
    url = f'{BASE_URL}/anime/{anime_id}'
    headers = {"X-MAL-CLIENT-ID": client_id}
    params = {'fields': 'related_anime'}

    response = requests.get(url, headers=headers, params=params, timeout=10)
    response.raise_for_status()
    datos = response.json()

    return [(rel['node']['id'], rel['relation_type']) for rel in datos.get('related_anime',[])]


def get_anime_links(anime_id: int, client_id: str) -> dict[str, list[tuple]]:
    """Return the related anime and the user recommendations of one anime.

    'related': (anime_id, relation_type) pairs.
    'recommendations': (anime_id, number of votes) pairs.
    Raises requests.HTTPError if the anime doesn't exist (404).
    """
    url = f'{BASE_URL}/anime/{anime_id}'
    headers = {"X-MAL-CLIENT-ID": client_id}
    params = {'fields': 'related_anime,recommendations', 'nsfw': 'true'}

    response = requests.get(url, headers=headers, params=params, timeout=10)
    response.raise_for_status()
    datos = response.json()

    return {
        'related': [(rel['node']['id'], rel['relation_type'])
                    for rel in datos.get('related_anime', [])],
        'recommendations': [(rec['node']['id'], rec['num_recommendations'])
                            for rec in datos.get('recommendations', [])],
    }


def get_anime_details(anime_id: int, client_id: str) -> dict:
    """Return synopsis, genres, score and episodes of one anime.

    Raises requests.HTTPError if the anime doesn't exist (404).
    """
    response = requests.get(
        f'{BASE_URL}/anime/{anime_id}', headers={'X-MAL-CLIENT-ID': client_id},
        params={'fields': DETAIL_FIELDS, 'nsfw': 'true'}, timeout=10)
    response.raise_for_status()
    return response.json()


def get_season(
    year: int, season: str, client_id: str, fields: str = SEASON_FIELDS
) -> list[dict]:
    """Return the anime airing in a season ('winter', 'spring', 'summer' or 'fall')."""
    url = f"{BASE_URL}/anime/season/{year}/{season}"
    # Without nsfw, MAL silently hides anime like Lycoris Recoil or Suzume
    params = {'fields': fields, 'limit': SEASON_PAGE_SIZE, 'nsfw': 'true'}
    return [entry['node'] for entry in _get_all_pages(url, client_id, params)]
