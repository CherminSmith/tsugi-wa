"""Client for the AniList API (GraphQL)."""

import requests

URL = 'https://graphql.anilist.co'
QUERY = '''
query ($name: String) {
  MediaListCollection(userName: $name, type: ANIME) {
    lists { entries { status score(format: POINT_10) media { idMal } } }
  }
}
'''
# AniList status -> MAL status
STATUSES = {
    'COMPLETED': 'completed',
    'REPEATING': 'completed',
    'CURRENT':'watching',
    'PAUSED': 'on_hold',
    'DROPPED': 'dropped',
    'PLANNING': 'plan_to_watch'
}

def get_anilist_animelist(username: str) -> list[dict]:
    """Return a user's public anime list in the same format as get_user_animelist().

    Raises requests.HTTPError if the user doesn't exist (404).
    """
    response = requests.post(
        URL, json={'query': QUERY, 'variables': {'name': username}}, timeout=30)
    response.raise_for_status()
    listas = response.json()['data']['MediaListCollection']['lists']

    return[
        {
            'node': {'id': entry['media']['idMal']},
            'list_status': {
                'status': STATUSES[entry['status']],
                'score': entry['score'],
            },
        }
        for lista in listas
        for entry in lista['entries']
        if entry['media']['idMal'] is not None # anime that MAL doesn't have
    ]
