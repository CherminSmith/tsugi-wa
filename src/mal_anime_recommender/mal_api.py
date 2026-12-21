"""Client for the MyAnimeList API v2."""

import time

import requests

BASE_URL = "https://api.myanimelist.net/v2"
PAGE_SIZE = 1000
SECONDS_BETWEEN_PAGES = 1
LIKED_THRESHOLD = 8
POSITIVE_STATUSES = {'watching','completed','on_hold'}


def get_user_animelist(username: str, client_id: str) -> list[dict]:
    """Return every entry of a user's public anime list, following pagination.

    Raises requests.HTTPError if the user doesn't exist (404) or the list is private.
    """

    url = f"{BASE_URL}/users/{username}/animelist"
    headers = {"X-MAL-CLIENT-ID": client_id}
    params = {'fields' : 'list_status', 'limit' : PAGE_SIZE, 'nsfw' : 'true'}

    all_anime = []

    while url is not None:
        response = requests.get(url, headers = headers, params = params, timeout = 10)
        response.raise_for_status()
        page = response.json()

        all_anime.extend(page['data'])
        url = page['paging'].get('next')
        params = None

        if url is not None:
            time.sleep(SECONDS_BETWEEN_PAGES)

    return all_anime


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
