"""Download related anime and user recommendations for every anime of the item-item (resumable)."""

import json
import time
import tomllib
from pathlib import Path

import numpy as np
import requests

from mal_anime_recommender.mal_api import get_anime_links

MODEL = Path('artifacts')/'item_item_full'
OUTPUT = Path('data')/'raw'/'old_anime_links.jsonl'
SECONDS_BETWEEN_REQUESTS = 1
SECONDS_AFTER_ERROR = 30


def load_client_id() -> str:
    with open(Path('.streamlit')/'secrets.toml', 'rb') as f:
        return tomllib.load(f)['MAL_CLIENT_ID']


def load_anime_ids() -> list[int]:
    """Every anime of the item-item, most popular first (so we can stop at any time)."""
    item_ids = np.load(MODEL/'item_ids.npy')
    popularity = np.load(MODEL/'popularity.npy')
    orden = np.argsort(popularity)[::-1]
    return item_ids[orden].tolist()


def load_done_ids() -> set[int]:
    """anime_ids already saved in OUTPUT, so we can resume."""
    if not OUTPUT.exists():
        return set()
    with open(OUTPUT) as f:
        return {json.loads(line)['anime_id'] for line in f}


def main() -> None:
    client_id = load_client_id()
    done = load_done_ids()
    pending = [a for a in load_anime_ids() if a not in done]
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
            except requests.RequestException as e:  # timeouts, sin conexión...
                print(f'{anime_id}: {type(e).__name__}, se reintentará en otra ejecución', flush=True)
                time.sleep(SECONDS_AFTER_ERROR)
                continue

            registro = {'anime_id': anime_id, 'status': status, **links}
            f.write(json.dumps(registro) + '\n')
            f.flush()

            if i % 100 == 0:
                print(f'{i:,}/{len(pending):,}', flush=True)
            time.sleep(SECONDS_BETWEEN_REQUESTS)


if __name__ == '__main__':
    main()
