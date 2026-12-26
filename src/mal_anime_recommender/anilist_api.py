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

# One AniList entry that MAL splits: MAL id -> the parts AniList doesn't have
JOINED = {
    51367: [53273],  # JoJo Part 6: Stone Ocean Part 2
    50953: [51366],  # Bastard!!
    36369: [36370, 36371],  # Ginga Eiyuu Densetsu: Seiran
}

def get_anilist_animelist(username: str) -> list[dict]:
    """Return a user's public anime list in the same format as get_user_animelist().

    Raises requests.HTTPError if the user doesn't exist (404).
    """
    response = requests.post(
        URL, json={'query': QUERY, 'variables': {'name': username}}, timeout=30)
    response.raise_for_status()
    listas = response.json()['data']['MediaListCollection']['lists']

    entries = [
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
    partes = [
        {'node': {'id': parte}, 'list_status': entry['list_status']}
        for entry in entries
        for parte in JOINED.get(entry['node']['id'], [])
    ]
    return entries + partes
