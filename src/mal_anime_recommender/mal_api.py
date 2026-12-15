"""Client for the MyAnimeList API v2."""

import time

import requests

BASE_URL = "https://api.myanimelist.net/v2"
PAGE_SIZE = 1000
SECONDS_BETWEEN_PAGES = 1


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

