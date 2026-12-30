"""Build the tables of the app from the raw MAL data (it used to be notebook 11)."""

from pathlib import Path

import pandas as pd

from mal_anime_recommender.content_based import ContentRecommender
from mal_anime_recommender.franchises import connected_groups

FIRST_YEAR = 2021
MIN_USERS = 20_000
MIN_SCORE = 7
MIN_VOTES = 3
MIN_MINUTES = 40        # specials, OVA and ONA, adding up all their episodes
MIN_MINUTES_MOVIE = 20

LINE = ['sequel', 'prequel']
STORY = LINE + ['side_story', 'parent_story', 'summary', 'full_story']
VERSION = ['alternative_version', 'summary', 'full_story']
FRANCHISE = STORY + ['alternative_version', 'alternative_setting', 'spin_off']


def load_links(*paths: Path) -> pd.DataFrame:
    """Links of each anime. If one was downloaded again, the last download wins."""
    links = pd.concat([pd.read_json(path, lines=True) for path in paths])
    return links.drop_duplicates('anime_id', keep='last')


def load_relations(links: pd.DataFrame) -> pd.DataFrame:
    """One row per link: anime_id, related_id, relation_type."""
    rel = links[['anime_id', 'related']].explode('related').dropna()
    rel['related_id'] = rel['related'].str[0].astype(int)
    rel['relation_type'] = rel['related'].str[1]
    return rel[['anime_id', 'related_id', 'relation_type']]


def keep_new(seasons: pd.DataFrame) -> pd.DataFrame:
    """Anime first aired since FIRST_YEAR, without hentai."""
    seasons = seasons.assign(year=seasons['start_season'].str['year'])
    return seasons[(seasons['year'] >= FIRST_YEAR) & (seasons['rating'] != 'rx')]


def candidates(nuevos: pd.DataFrame) -> pd.DataFrame:
    """New anime worth recommending: known and with a good score."""
    buenos = nuevos[
        nuevos['media_type'].isin(['tv', 'movie', 'ona'])
        & (nuevos['num_list_users'] >= MIN_USERS)
        & (nuevos['mean'] >= MIN_SCORE)
    ]
    return pd.DataFrame({
        'anime_id': buenos['id'],
        'name': buenos['title'],
        'num_list_users': buenos['num_list_users'],
        'mean': buenos['mean'],
        'year': buenos['year'].astype(int),
        'season': buenos['start_season'].str['season'],
        'picture': buenos['main_picture'].str['medium'],
    })


def all_anime(nuevos: pd.DataFrame, viejos: pd.DataFrame, sinopsis: pd.DataFrame) -> pd.DataFrame:
    """Old + new catalogue, with the columns that ContentRecommender needs."""
    columnas = ['MAL_ID', 'Name', 'Genres', 'sypnopsis']
    nuevos = nuevos.rename(columns={'id': 'MAL_ID', 'title': 'Name', 'synopsis': 'sypnopsis'})
    nuevos['Genres'] = (
        nuevos['genres']
        .map(lambda gs: ', '.join(g['name'] for g in gs), na_action='ignore')
        .fillna('Unknown')
    )
    viejos = viejos[['MAL_ID', 'Name', 'Genres']].merge(
        sinopsis[['MAL_ID', 'sypnopsis']], on='MAL_ID', how='left')
    return (
        pd.concat([viejos, nuevos[columnas]])
        .drop_duplicates(subset='MAL_ID', keep='last')
        .reset_index(drop=True)
    )


def types_and_dates(nuevos: pd.DataFrame, viejos: pd.DataFrame) -> pd.DataFrame:
    """anime_id, type and start_date of every anime with a known date."""
    antiguos = pd.DataFrame({
        'anime_id': viejos['MAL_ID'],
        'type': viejos['Type'],
        'start_date': viejos['Aired'].str.split(' to ').str[0],
    })
    recientes = nuevos[['id', 'media_type', 'start_date']].rename(
        columns={'id': 'anime_id', 'media_type': 'type'})
    info = pd.concat([antiguos, recientes]).drop_duplicates('anime_id', keep='last')
    info['type'] = info['type'].str.lower()
    info['start_date'] = pd.to_datetime(info['start_date'], format='mixed', errors='coerce')
    return info.dropna(subset=['start_date'])


def _same_saga(a: str, b: str) -> bool:
    """One name contains the other, and it is not a crossover."""
    a, b = a.lower(), b.lower()
    if any(cruce in nombre for nombre in (a, b) for cruce in (' x ', ' vs ')):
        return False
    return a in b or b in a


def join_other_links(sagas: pd.DataFrame, rel: pd.DataFrame) -> pd.Series:
    """franchise_id after joining sagas linked as 'other' with similar names."""
    nombre = sagas.dropna(subset=['name']).set_index('anime_id')['name']
    saga = sagas.set_index('anime_id')['franchise_id']
    otras = rel[
        (rel['relation_type'] == 'other')
        & rel['anime_id'].isin(nombre.index)
        & rel['related_id'].isin(nombre.index)
    ]
    unir = otras[[
        _same_saga(nombre[a], nombre[b]) for a, b in zip(otras['anime_id'], otras['related_id'])
    ]]
    # Here the nodes are whole sagas, not anime
    pares = pd.DataFrame({
        'anime_id': unir['anime_id'].map(saga), 'related_id': unir['related_id'].map(saga)})
    return sagas['franchise_id'].map(connected_groups(pares, sagas['franchise_id'].unique()))


def story_lines(sagas: pd.DataFrame, rel: pd.DataFrame) -> pd.Series:
    """line_id: anime linked by sequels. Without a series, the line of the main story."""
    linea = sagas['anime_id'].map(
        connected_groups(rel[rel['relation_type'].isin(LINE)], sagas['anime_id']))
    historia = sagas['anime_id'].map(
        connected_groups(rel[rel['relation_type'].isin(STORY)], sagas['anime_id']))

    tabla = sagas.assign(line_id=linea, story_id=historia)
    series = tabla[tabla['type'].isin(['tv', 'ona'])].sort_values('start_date')
    primera = series.groupby('story_id')['line_id'].first()
    sin_serie = ~linea.isin(series['line_id'])
    return linea.mask(sin_serie, historia.map(primera)).fillna(linea).astype(int)


def saga_table(
    nodos: pd.Index, enlaces_saga: pd.DataFrame, rel: pd.DataFrame,
    todos: pd.DataFrame, info: pd.DataFrame,
) -> pd.DataFrame:
    """anime_id, franchise_id, name, type, start_date and line_id."""
    franquicia = connected_groups(enlaces_saga, nodos)
    sagas = franquicia.rename_axis('anime_id').reset_index(name='franchise_id')
    nombres = todos[['MAL_ID', 'Name']].rename(columns={'MAL_ID': 'anime_id', 'Name': 'name'})
    sagas = sagas.merge(nombres.merge(info, on='anime_id', how='left'), on='anime_id', how='left')
    sagas['line_id'] = story_lines(sagas, rel)
    sagas['franchise_id'] = join_other_links(sagas, rel)
    return sagas


def user_recs(links: pd.DataFrame, sagas: pd.DataFrame, hoy: pd.Timestamp) -> pd.DataFrame:
    """What MAL users recommend, both ways: 'A recommends B' also means 'B recommends A'."""
    recs = links[['anime_id', 'recommendations']].explode('recommendations').dropna()
    recs['recommended_id'] = recs['recommendations'].str[0].astype(int)
    recs['votes'] = recs['recommendations'].str[1].astype(int)
    recs = recs[['anime_id', 'recommended_id', 'votes']]
    alreves = recs.rename(columns={'anime_id': 'recommended_id', 'recommended_id': 'anime_id'})
    # Each side can have a different age: keep the one with more votes
    recs = (
        pd.concat([recs, alreves])
        .sort_values('votes', ascending=False, kind='stable')
        .drop_duplicates(['anime_id', 'recommended_id'])
    )

    con_nombre = sagas.dropna(subset=['name'])
    recs = recs[
        recs['anime_id'].isin(con_nombre['anime_id'])
        & recs['recommended_id'].isin(con_nombre['anime_id'])
        & (recs['votes'] >= MIN_VOTES)
    ]
    # Votes per year since both anime exist (at least 1 year)
    estreno = con_nombre.set_index('anime_id')['start_date']
    desde = pd.concat(
        [recs['anime_id'].map(estreno), recs['recommended_id'].map(estreno)], axis=1).max(axis=1)
    anios = (hoy - desde).dt.days / 365.25
    recs['votes_per_year'] = recs['votes'] / anios.clip(lower=1)
    return recs.sort_values('votes_per_year', ascending=False)


def total_minutes(viejos: pd.DataFrame, duraciones: pd.DataFrame) -> pd.Series:
    """Minutes of all the episodes of each anime (index = anime_id)."""
    viejos = viejos.set_index('MAL_ID')  # as text: "1 hr. 54 min."
    horas = viejos['Duration'].str.extract(r'(\d+) hr')[0].astype(float).fillna(0)
    minutos = viejos['Duration'].str.extract(r'(\d+) min')[0].astype(float).fillna(0)
    antiguos = (horas * 60 + minutos) * pd.to_numeric(viejos['Episodes'], errors='coerce')

    duraciones = duraciones.set_index('id')  # in seconds
    recientes = duraciones['average_episode_duration'] / 60 * duraciones['num_episodes']

    total = pd.concat([recientes, antiguos])
    total = total[~total.index.duplicated()]
    return total[total > 0]  # 0 = MAL doesn't know


def minor_extras(sagas: pd.DataFrame, minutos: pd.Series) -> pd.DataFrame:
    """Anime we never recommend: short extras and music videos."""
    sagas = sagas.dropna(subset=['name', 'start_date'])
    duracion = sagas['anime_id'].map(minutos)
    menor = (
        (sagas['type'].isin(['ova', 'special', 'tv_special', 'ona']) & (duracion < MIN_MINUTES))
        | (sagas['type'].isin(['ova', 'special', 'tv_special']) & duracion.isna())
        | (sagas['type'].eq('movie') & (duracion < MIN_MINUTES_MOVIE))
        | sagas['type'].isin(['music', 'cm', 'pv'])
    )
    return sagas.loc[menor, ['anime_id']]


def sequels_and_versions(
    rel: pd.DataFrame, sagas: pd.DataFrame, extras: pd.DataFrame
) -> pd.DataFrame:
    """anime_id, related_id and tipo: 'sequel' or 'version' (remakes, recaps...)."""
    rel = rel.rename(columns={'relation_type': 'tipo'})
    alreves = rel.rename(columns={'anime_id': 'related_id', 'related_id': 'anime_id'})
    # "B is the prequel of A" also means "A is the sequel of B"
    secuelas = pd.concat([rel[rel['tipo'] == 'sequel'], alreves[alreves['tipo'] == 'prequel']])
    validos = set(sagas.dropna(subset=['name', 'start_date'])['anime_id']) - set(extras['anime_id'])
    secuelas = secuelas[secuelas['related_id'].isin(validos)]

    versiones = pd.concat([rel, alreves])
    versiones = versiones[versiones['tipo'].isin(VERSION)]
    tabla = pd.concat([secuelas.assign(tipo='sequel'), versiones.assign(tipo='version')])
    return tabla.drop_duplicates().reset_index(drop=True)


def pictures(nuevos: pd.DataFrame, antiguas: Path, sagas: pd.DataFrame) -> pd.DataFrame:
    """anime_id and picture (its address in MAL) of every anime of the app that has one."""
    registros = pd.read_json(antiguas, lines=True)['pictures']
    viejas = {int(a): imagen for registro in registros for a, imagen in registro.items()}
    recientes = {
        a: imagen.get('large') or imagen.get('medium')
        for a, imagen in zip(nuevos['id'], nuevos['main_picture']) if imagen
    }
    tabla = pd.DataFrame((viejas | recientes).items(), columns=['anime_id', 'picture'])
    con_nombre = sagas.dropna(subset=['name'])['anime_id']
    return tabla[tabla['anime_id'].isin(con_nombre)].dropna().reset_index(drop=True)


def search_names(nuevos: pd.DataFrame, viejos: pd.DataFrame, sagas: pd.DataFrame) -> pd.DataFrame:
    """What the search box needs: name, English name ('' if unknown) and number of users."""
    antiguos = pd.DataFrame({
        'anime_id': viejos['MAL_ID'],
        'name': viejos['Name'],
        'english': viejos['English name'].replace('Unknown', ''),
        'users': viejos['Members'],
    })
    recientes = pd.DataFrame({
        'anime_id': nuevos['id'],
        'name': nuevos['title'],
        'english': nuevos['alternative_titles'].str['en'].fillna(''),
        'users': nuevos['num_list_users'],
    })
    tabla = pd.concat([antiguos, recientes]).drop_duplicates('anime_id', keep='last')
    con_nombre = sagas.dropna(subset=['name'])['anime_id']
    return tabla[tabla['anime_id'].isin(con_nombre)].reset_index(drop=True)


def build(raw: Path, item_ids: list[int], output: Path, hoy: pd.Timestamp) -> dict[str, int]:
    """Write every table of the app in output. Return the number of rows of each one."""
    nuevos = pd.read_parquet(raw/'new_anime.parquet')
    viejos = pd.read_csv(raw/'anime.csv')
    links = load_links(raw/'new_anime_links.jsonl', raw/'old_anime_links.jsonl')
    rel = load_relations(links)

    buenos = candidates(nuevos)
    todos = all_anime(nuevos, viejos, pd.read_csv(raw/'anime_with_synopsis.csv'))

    enlaces_saga = pd.concat([
        load_relations(load_links(raw/'related_anime.jsonl')),
        load_relations(load_links(raw/'new_anime_links.jsonl')),
    ])
    enlaces_saga = enlaces_saga[enlaces_saga['relation_type'].isin(FRANCHISE)]
    nodos = pd.Index(sorted(
        {*item_ids, *buenos['anime_id'], *enlaces_saga['anime_id'], *enlaces_saga['related_id']}))

    sagas = saga_table(nodos, enlaces_saga, rel, todos, types_and_dates(nuevos, viejos))
    extras = minor_extras(
        sagas, total_minutes(viejos, pd.read_parquet(raw/'new_durations.parquet')))
    tablas = {
        'new_anime': buenos,
        'sagas': sagas,
        'user_recs': user_recs(links, sagas, hoy),
        'minor_extras': extras,
        'relations': sequels_and_versions(rel, sagas, extras),
        'search_names': search_names(nuevos, viejos, sagas),
        'pictures': pictures(nuevos, raw/'old_pictures.jsonl', sagas),
    }

    output.mkdir(parents=True, exist_ok=True)
    for nombre, tabla in tablas.items():
        tabla.to_parquet(output/f'{nombre}.parquet', index=False)
    ContentRecommender(peso_generos=0.5).fit(todos).save(output/'content_based')
    return {nombre: len(tabla) for nombre, tabla in tablas.items()}
