"""Download related anime and recommendations for new anime (resumable)."""

import json
import time
import tomllib
from pathlib import Path

import pandas as pd
import requests

from mal_anime_recommender.mal_api import get_anime_links

NEW_ANIME = Path('data')/'raw'/'new_anime.parquet'
OUTPUT = Path('data')/'raw'/'new_anime_links.jsonl'
OLD_LINKS = Path('data')/'raw'/'related_anime.jsonl'
TIPOS_FRANQUICIA = {
    'sequel', 'prequel', 'side_story', 'parent_story', 'summary',
    'full_story', 'alternative_version', 'alternative_setting', 'spin_off'
}
SECONDS_BETWEEN_REQUESTS = 1
SECONDS_AFTER_ERROR = 30


def load_client_id() -> str:
    with open(Path('.streamlit')/'secrets.toml','rb') as f:
        return tomllib.load(f)['MAL_CLIENT_ID']


def load_candidate_ids() -> list[int]:
    """New anime worth recommending: same filter as notebook 11."""
    nuevos = pd.read_parquet(NEW_ANIME)
    buenos = nuevos[
        nuevos['media_type'].isin(['tv', 'movie', 'ona'])
        & (nuevos['num_list_users'] >= 20_000)
        & (nuevos['mean'] >= 7)
    ]
    return buenos['id'].tolist()


def load_done_ids() -> set[int]:
    """anime_ids already saved in OUTPUT, so we can resume."""
    if not OUTPUT.exists():
        return set()
    with open(OUTPUT) as f:
        return {json.loads(line)['anime_id'] for line in f}


def load_frontier_ids() -> set[int]:
    """Anime of the same sagas whose links we have not downloaded yet.

    Without them a saga can be split in two (season 1 -> OVA -> season 2).
    Every run can discover new ones: run the script until nothing is pending.
    """
    if not OUTPUT.exists():
        return set()

    vecinos = set()
    with open(OUTPUT) as f:
        for line in f:
            for related_id, relation_type in json.loads(line)['related']:
                if relation_type in TIPOS_FRANQUICIA:
                    vecinos.add(related_id)

    with open(OLD_LINKS) as f:
        antiguos = {json.loads(line)['anime_id'] for line in f}
    return vecinos - antiguos


def main() -> None:
    client_id = load_client_id()
    anime_ids = sorted(set(load_candidate_ids()) | load_frontier_ids())
    done = load_done_ids()
    pending = [a for a in anime_ids if a not in done]
    print(f'{len(done):,} ya descargados, {len(pending):,} pendientes', flush=True)

    with open(OUTPUT, 'a') as f:
        for i, anime_id in enumerate(pending, start=1):
            try:
                links = get_anime_links(anime_id, client_id)
                status = 200
            except requests.HTTPError as e:
                status = e.response.status_code
                if status != 404:
                    print(f'{anime_id}: error {status}, se reintentará en otra ejecución', flush=True)
                    time.sleep(SECONDS_AFTER_ERROR)
                    continue
                # el anime ya no existe en MAL: lo guardamos vacío
                links = {'related': [], 'recommendations': []}
            except requests.RequestException as e: # timeouts, sin conexión...
                print(f'{anime_id}: {type(e).__name__}, se reintentará', flush=True)
                time.sleep(SECONDS_AFTER_ERROR)
                continue

            registro = {'anime_id': anime_id, 'status': status, **links}
            f.write(json.dumps(registro)+ '\n')
            f.flush()

            if i % 100 == 0:
                print(f'{i:,}/{len(pending):,}', flush=True)
            time.sleep(SECONDS_BETWEEN_REQUESTS)


if __name__ == '__main__':
    main()
