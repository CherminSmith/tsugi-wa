"""Download the picture address of the anime older than 2021.

Run it from the root of the project. If it stops, run it again: it continues where it was.

    uv run python scripts/fetch_old_pictures.py

The new anime don't need it: update_new_anime.py already brings their pictures.
"""

import json
import time
from pathlib import Path

import pandas as pd
import requests
from fetch_new_links import NEW_ANIME, load_client_id

from mal_anime_recommender.mal_api import BASE_URL, get_season
from mal_anime_recommender.new_anime import ORDEN_TEMPORADAS

SAGAS = Path('artifacts')/'sagas.parquet'
OUTPUT = Path('data')/'raw'/'old_pictures.jsonl'
FIRST_YEAR, LAST_YEAR = 1960, 2020
SECONDS_BETWEEN_REQUESTS = 1
SECONDS_AFTER_ERROR = 10


def load_done() -> tuple[set[str], set[int]]:
    """Return the seasons already downloaded and the anime we already asked for."""
    temporadas, animes = set(), set()
    if OUTPUT.exists():
        with open(OUTPUT) as f:
            for linea in f:
                registro = json.loads(linea)
                temporadas.add(registro['season'])
                animes.update(int(a) for a in registro['pictures'])
    return temporadas, animes


def picture(node: dict) -> str | None:
    """The big picture if there is one."""
    imagen = node.get('main_picture') or {}
    return imagen.get('large') or imagen.get('medium')


def get_picture(anime_id: int, client_id: str) -> str | None:
    """Ask for one anime. None if it no longer exists or has no picture."""
    response = requests.get(
        f'{BASE_URL}/anime/{anime_id}', headers={'X-MAL-CLIENT-ID': client_id},
        params={'fields': 'main_picture', 'nsfw': 'true'}, timeout=30)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return picture(response.json())


def main() -> None:
    client_id = load_client_id()
    sagas = pd.read_parquet(SAGAS).dropna(subset=['name'])
    necesarios = set(sagas['anime_id']) - set(pd.read_parquet(NEW_ANIME)['id'])
    temporadas_hechas, animes_hechos = load_done()
    fallos = 0

    with open(OUTPUT, 'a') as f:
        def guardar(temporada: str | None, imagenes: dict[int, str | None]) -> None:
            f.write(json.dumps({'season': temporada, 'pictures': imagenes}) + '\n')
            f.flush()
            animes_hechos.update(imagenes)

        # First whole seasons: hundreds of anime in each request
        for year in range(FIRST_YEAR, LAST_YEAR + 1):
            for season in ORDEN_TEMPORADAS:
                nombre = f'{year} {season}'
                if nombre in temporadas_hechas:
                    continue
                try:
                    nodos = get_season(year, season, client_id, fields='id')
                except requests.RequestException as e:
                    print(f'{nombre}: {type(e).__name__}, se reintentará en otra ejecución')
                    fallos += 1
                    time.sleep(SECONDS_AFTER_ERROR)
                    continue
                guardar(nombre, {n['id']: picture(n) for n in nodos if n['id'] in necesarios})
                time.sleep(SECONDS_BETWEEN_REQUESTS)
            if year % 10 == 0:
                print(f'{year}: {len(animes_hechos):,}/{len(necesarios):,}', flush=True)

        # Then, one by one, the few that MAL has in no season
        sueltos = sorted(necesarios - animes_hechos)
        print(f'{len(sueltos):,} sueltos', flush=True)
        for i, anime_id in enumerate(sueltos, start=1):
            try:
                guardar(None, {anime_id: get_picture(anime_id, client_id)})
            except requests.RequestException as e:
                print(f'{anime_id}: {type(e).__name__}, se reintentará en otra ejecución')
                fallos += 1
                time.sleep(SECONDS_AFTER_ERROR)
                continue
            if i % 100 == 0:
                print(f'{i:,}/{len(sueltos):,}', flush=True)
            time.sleep(SECONDS_BETWEEN_REQUESTS)

    print(f'Listo: {len(animes_hechos & necesarios):,}/{len(necesarios):,}, {fallos} fallos')


if __name__ == '__main__':
    main()
