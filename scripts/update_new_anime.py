"""Update the anime data of the app: new seasons, links and tables.

Run it from the root of the project, once per season or whenever you want fresh votes:

    uv run python scripts/update_new_anime.py

If something looks wrong it stops before touching the files of the app.
"""

import json
import shutil
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from fetch_new_links import (
    NEW_ANIME, OUTPUT as NEW_LINKS, download_links, load_candidate_ids, load_client_id,
    load_done_ids, load_frontier_ids)

from mal_anime_recommender.catalogue import build, candidates, keep_new
from mal_anime_recommender.mal_api import SEASON_FIELDS, get_season
from mal_anime_recommender.new_anime import last_seasons, seasons_until
from mal_anime_recommender.update import data_problems, pending_links

RAW = Path('data')/'raw'
DURATIONS = RAW/'new_durations.parquet'
ARTIFACTS = Path('artifacts')
STAGING = ARTIFACTS/'staging'    # new tables, until we check them
PREVIOUS = ARTIFACTS/'previous'  # tables of the last run, in case we want to go back
DURATION_FIELDS = ['num_episodes', 'average_episode_duration']
SEASONS_TO_REFRESH = 4  # their votes still change a lot
MAX_ERRORS = 5
SECONDS_BETWEEN_SEASONS = 1


def stop_if(problemas: list[str]) -> None:
    if problemas:
        raise SystemExit('PARADO, la app no se ha tocado. Han bajado demasiado:\n  '
                         + '\n  '.join(problemas))


def save(tabla: pd.DataFrame, path: Path) -> None:
    """Write to a temporary file first, so a crash never leaves half a file."""
    temporal = path.with_suffix('.tmp')
    tabla.to_parquet(temporal, index=False)
    temporal.replace(path)


def update_seasons(client_id: str) -> None:
    """Step 1: every anime since 2021, with its current score and users."""
    filas = []
    for year, season in seasons_until(date.today()):
        filas.extend(get_season(
            year, season, client_id, fields=','.join([SEASON_FIELDS, *DURATION_FIELDS])))
        time.sleep(SECONDS_BETWEEN_SEASONS)

    todas = pd.DataFrame(filas).drop_duplicates(subset='id')
    nuevos = keep_new(todas.drop(columns=DURATION_FIELDS))
    antes = len(pd.read_parquet(NEW_ANIME, columns=['id']))
    print(f'  {antes:,} -> {len(nuevos):,} animes', flush=True)
    stop_if(data_problems({'temporadas': antes}, {'temporadas': len(nuevos)}))

    save(nuevos, NEW_ANIME)
    save(todas[['id', *DURATION_FIELDS]], DURATIONS)


def keep_last_links() -> None:
    """Remove the old line of each anime we downloaded again."""
    ultimas = {}
    with open(NEW_LINKS) as f:
        for linea in f:
            anime_id = json.loads(linea)['anime_id']
            ultimas[anime_id] = linea
    temporal = NEW_LINKS.with_suffix('.tmp')
    temporal.write_text(''.join(ultimas.values()))
    temporal.replace(NEW_LINKS)


def update_links(client_id: str) -> None:
    """Step 2: links of the new anime, and again those of the last seasons."""
    recientes = last_seasons(candidates(pd.read_parquet(NEW_ANIME)), SEASONS_TO_REFRESH)
    renovar = set(recientes['anime_id'])
    fallos = 0

    # Every round can discover more anime of the same sagas
    while True:
        necesarios = set(load_candidate_ids()) | load_frontier_ids()
        pendientes = pending_links(necesarios, load_done_ids(), renovar)
        if not pendientes or fallos:
            break
        print(f'  {len(pendientes):,} por descargar', flush=True)
        fallos += download_links(pendientes, client_id, max_errors=MAX_ERRORS)
        renovar = set()  # only once
    keep_last_links()
    if fallos:
        print(f'  {fallos} no se han podido descargar: vuelve a lanzar el script otro día')


def update_tables() -> None:
    """Steps 3 and 4: build the tables apart, check them and replace the ones of the app."""
    shutil.rmtree(STAGING, ignore_errors=True)
    item_ids = np.load(ARTIFACTS/'item_item_full'/'item_ids.npy').tolist()
    ahora = build(RAW, item_ids, STAGING, pd.Timestamp.now())
    antes = {
        nombre: len(pd.read_parquet(ARTIFACTS/f'{nombre}.parquet'))
        for nombre in ahora if (ARTIFACTS/f'{nombre}.parquet').exists()
    }
    for nombre, filas in ahora.items():
        print(f'  {nombre}: {antes.get(nombre, 0):,} -> {filas:,}')
    stop_if(data_problems(antes, ahora))

    shutil.rmtree(PREVIOUS, ignore_errors=True)
    PREVIOUS.mkdir()
    for nuevo in STAGING.iterdir():
        actual = ARTIFACTS/nuevo.name
        if actual.exists():
            actual.rename(PREVIOUS/nuevo.name)
        nuevo.rename(actual)
    STAGING.rmdir()


def main() -> None:
    client_id = load_client_id()
    print('1/3 Temporadas', flush=True)
    update_seasons(client_id)
    print('2/3 Enlaces y votos', flush=True)
    update_links(client_id)
    print('3/3 Tablas', flush=True)
    update_tables()
    print('Listo. Reinicia la app para ver los datos nuevos.')


if __name__ == '__main__':
    main()
