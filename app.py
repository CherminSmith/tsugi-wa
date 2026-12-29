from pathlib import Path

import pandas as pd
import streamlit as st
import requests

from mal_anime_recommender.anilist_api import get_anilist_animelist
from mal_anime_recommender.content_based import ContentRecommender
from mal_anime_recommender.franchises import (
    last_seen_dates, merge_rankings, next_in_line, next_sequel, saga_entry, split_by_franchise)
from mal_anime_recommender.item_item import ItemItemRecommender
from mal_anime_recommender.mal_api import (
    get_user_animelist, paused_ids, pending_ids, split_animelist, watching_ids)
from mal_anime_recommender.new_anime import (
    last_seasons, rank_by_votes, rank_new_anime, rank_similar_anime, user_recommendations)
from mal_anime_recommender.pending import new_sagas, rank_pending

ARTIFACTS = Path('artifacts')/'item_item_full'
EASE = Path('artifacts')/'ease'
CONTENT_BASED = Path('artifacts')/'content_based'
NEW_ANIME = Path('artifacts')/'new_anime.parquet'
SAGAS = Path('artifacts')/'sagas.parquet'
USER_RECS = Path('artifacts')/'user_recs.parquet'
RELATIONS = Path('artifacts')/'relations.parquet'
MINOR_EXTRAS = Path('artifacts')/'minor_extras.parquet'
ALPHA_USUARIO = 0.15  # tuned in notebook 13
PESO_POPULARIDAD_TITULO = 0.25  # judged by eye: with 1, popular anime beat similar ones
FIRST_NEW_YEAR = 2021  # the ratings dataset ends around 2020

@st.cache_resource
def load_model() -> ItemItemRecommender:
    """Cosine similarity: which anime share audience with one title."""
    return ItemItemRecommender.load(ARTIFACTS)
@st.cache_resource
def load_user_model() -> ItemItemRecommender:
    """EASE weights (notebook 13): better for a whole list, 0.222 vs 0.150 of hits."""
    return ItemItemRecommender.load(EASE, alpha=ALPHA_USUARIO)
@st.cache_resource
def load_content_model() -> ContentRecommender:
    return ContentRecommender.load(CONTENT_BASED)
@st.cache_data
def load_new_anime() -> pd.DataFrame:
    """Anime since 2021 that we can recommend."""
    return pd.read_parquet(NEW_ANIME)
@st.cache_data
def load_anime_names() -> pd.Series:
    tabla = pd.read_parquet(SAGAS).dropna(subset=['name'])
    return tabla.set_index('anime_id')['name']
@st.cache_data
def load_franchises() -> dict[int, int]:
    tabla = pd.read_parquet(SAGAS)
    return dict(zip(tabla['anime_id'], tabla['franchise_id']))
@st.cache_data
def load_lines() -> dict[int, int]:
    """Story line of each anime: only prequels and sequels, not remakes (unlike franchises)."""
    tabla = pd.read_parquet(SAGAS)
    return dict(zip(tabla['anime_id'], tabla['line_id']))
@st.cache_data
def load_minor_extras() -> set[int]:
    """Short 1-episode extras and music videos: we never recommend them."""
    return set(pd.read_parquet(MINOR_EXTRAS)['anime_id'])
@st.cache_data
def load_line_order() -> dict[int, list[int]]:
    """Anime of each story line by air date: TV if there is any, otherwise ONA or movies."""
    tabla = pd.read_parquet(SAGAS).dropna(subset=['start_date'])
    tabla = tabla[~tabla['anime_id'].isin(load_minor_extras())]
    # Same air date: our candidates go first (e.g. the main series before its comedy shorts)
    tabla['candidato'] = tabla['anime_id'].isin(load_new_anime()['anime_id'])
    tabla = tabla.sort_values(['start_date', 'candidato'], ascending=[True, False])
    orden = {}
    for tipo in ['movie', 'ona', 'tv']:  # the last one wins: TV
        orden |= tabla[tabla['type'] == tipo].groupby('line_id')['anime_id'].agg(list).to_dict()
    return orden
@st.cache_data
def load_dates() -> dict[int, pd.Timestamp]:
    tabla = pd.read_parquet(SAGAS).dropna(subset=['start_date'])
    return dict(zip(tabla['anime_id'], tabla['start_date']))
@st.cache_data
def load_recent_ids() -> set[int]:
    """Anime released since FIRST_NEW_YEAR."""
    tabla = pd.read_parquet(SAGAS)
    return set(tabla.loc[tabla['start_date'].dt.year >= FIRST_NEW_YEAR, 'anime_id'])
@st.cache_data
def load_movie_ids() -> set[int]:
    tabla = pd.read_parquet(SAGAS)
    return set(tabla.loc[tabla['type'] == 'movie', 'anime_id'])
@st.cache_data
def load_user_recs() -> pd.DataFrame:
    """What MAL users recommend to fans of each anime, best first."""
    return pd.read_parquet(USER_RECS)
@st.cache_data
def load_relations(tipo: str) -> dict[int, set[int]]:
    """Related anime of each anime. tipo: 'sequel' or 'version' (remakes, recaps...)."""
    tabla = pd.read_parquet(RELATIONS)
    return tabla[tabla['tipo'] == tipo].groupby('anime_id')['related_id'].agg(set).to_dict()
@st.cache_data(ttl=3600)
def fetch_animelist(plataforma: str, username: str) -> list[dict]:
    if plataforma == 'AniList':
        return get_anilist_animelist(username)
    client_id = st.secrets['MAL_CLIENT_ID']
    return get_user_animelist(username, client_id)


modelo = load_model()
modelo_usuario = load_user_model()
modelo_contenido = load_content_model()
nuevos = load_new_anime()
nombres = load_anime_names()
franquicias = load_franchises()
lineas = load_lines()
extras = load_minor_extras()
fechas = load_dates()
# Out of the cache: it changes every day
sin_estrenar = {a for a, fecha in fechas.items() if fecha > pd.Timestamp.today()}
no_recomendables = extras | sin_estrenar
orden = {
    linea: [a for a in ids if a not in sin_estrenar] for linea, ids in load_line_order().items()}
recientes = load_recent_ids()
recs_usuarios = load_user_recs()
secuelas = {a: ids - sin_estrenar for a, ids in load_relations('sequel').items()}
peliculas = load_movie_ids()
secuelas_pelicula = {a: ids & peliculas for a, ids in secuelas.items()}
versiones = load_relations('version')


def separar(ranking: list[int], liked: set[int], en_lista: set[int]) -> tuple[list[int], list[int]]:
    """Split a whole ranking into (continuar, descubrir).

    1 anime per saga, starting each story line at its first unseen series.
    """
    ranking = [a for a in ranking if a not in no_recomendables]
    continuar, descubrir = split_by_franchise(
        ranking, liked, en_lista, franquicias, k=len(ranking))
    return tuple(
        [saga_entry(a, lineas, orden, en_lista) for a in ids]
        for ids in (continuar, descubrir)
    )


def solo_recientes(ids: list[int]) -> list[int]:
    """If the first anime to watch is older than 2021, the item-item already knows it."""
    return [a for a in ids if a in recientes]


def nota_por_saga(entries: list[dict]) -> dict[int, int]:
    """Return the user's mean score of each saga, rounded."""
    notas = {}
    for entry in entries:
        saga, nota = franquicias.get(entry['node']['id']), entry['list_status']['score']
        if saga is not None and nota > 0:
            notas.setdefault(saga, []).append(nota)
    return {saga: round(sum(n) / len(n)) for saga, n in notas.items()}


def recomendar_usuario(entries: list[dict]) -> tuple[list[int], list[int]]:
    """Return (continuar, descubrir): the EASE model plus the anime it doesn't know (2021+)."""
    liked, en_lista = split_animelist(entries)
    pausados = paused_ids(entries) - extras
    vistos = en_lista - pending_ids(entries)
    # Main series win over extras: Kizumonogatari (2016 movies) is a prequel, not the latest entry
    principales = {a for ids in orden.values() for a in ids}
    ultimas = (last_seen_dates(vistos, franquicias, fechas)
               | last_seen_dates(vistos & principales, franquicias, fechas))
    otras_versiones = {v for a in vistos for v in versiones.get(a, set())}
    # Sagas the user is watching now: nothing to recommend until they finish
    viendo = {franquicias[a] for a in watching_ids(entries) if a in franquicias}
    # Sagas whose latest entry is on hold: that is the one to resume
    en_pausa = {
        franquicias[a]: a for a in pausados
        if a in franquicias and a in fechas and fechas[a] == ultimas[franquicias[a]]
    }
    vistos_por_saga = {}
    for a in vistos - pausados:
        vistos_por_saga.setdefault(franquicias.get(a), set()).add(a)

    def siguiente(anime_id: int) -> int | None:
        """Next series of the saga, or the movie that continues the story before it.

        Without series left, its next direct sequel (movie, OVA or special).
        If the latest entry is on hold, that one. None while watching the saga.
        """
        saga = franquicias.get(anime_id)
        if saga in viendo:
            return None
        if saga in en_pausa:
            return en_pausa[saga]
        ultima = ultimas.get(saga)
        vistos_saga = vistos_por_saga.get(saga, set())
        candidato = next_in_line(anime_id, lineas, orden, fechas, ultima, otras_versiones)
        if candidato is None:
            candidato = next_sequel(vistos_saga, secuelas, fechas, ultima, otras_versiones)
        else:
            # Made in Abyss: movie 3 goes before the second season
            pelicula = next_sequel(
                vistos_saga, secuelas_pelicula, fechas, ultima, otras_versiones)
            if pelicula is not None and fechas[pelicula] < fechas[candidato]:
                candidato = pelicula
        return candidato

    def separar_usuario(ranking: list[int]) -> tuple[list[int], list[int]]:
        """Like separar(), but sagas only go forward from the latest anime seen.

        Plan to watch and on hold can continue a saga, but they are not a discovery.
        """
        ranking = [a for a in ranking if a not in no_recomendables]
        continuar, _ = split_by_franchise(
            ranking, liked, vistos - pausados, franquicias, k=len(ranking))
        _, descubrir = split_by_franchise(ranking, liked, en_lista, franquicias, k=len(ranking))
        siguientes = [siguiente(a) for a in continuar]
        return (
            [a for a in siguientes if a is not None],
            [saga_entry(a, lineas, orden, en_lista) for a in descubrir],
        )

    # Empty if the user only likes anime the model doesn't know (e.g. since 2021)
    conocidos = liked & set(modelo_usuario.item_ids)
    ranking = (
        modelo_usuario.recommend(conocidos, k=len(modelo_usuario.item_ids)) if conocidos else [])
    continuar, descubrir = separar_usuario(ranking)

    ranking_nuevos = rank_new_anime(modelo_contenido, nuevos, liked, vistos)
    continuar_nuevos, _ = separar_usuario(ranking_nuevos)
    # What MAL users recommend to fans of the liked anime: 0.67 of hits vs 0.46 by content
    _, descubrir_nuevos = separar_usuario(rank_by_votes(recs_usuarios, nuevos, liked, vistos))
    # These slots are for what EASE doesn't know: it already ranks early 2021 (e.g. Horimiya)
    descubrir_nuevos = [a for a in descubrir_nuevos if a not in modelo_usuario.item_pos]

    # Sagas the user rated best go first; ties follow the order of the models
    notas = nota_por_saga(entries)
    puestos = {}
    for lista in (continuar, continuar_nuevos):
        for puesto, a in enumerate(lista):
            puestos[a] = min(puesto, puestos.get(a, puesto))
    # The models never rank liked anime, so one on hold with a good score goes in here
    for a in liked & set(en_pausa.values()):
        if franquicias[a] not in viendo:
            puestos.setdefault(a, len(puestos))
    # 1 per saga: each model may continue a different line. Series and movies win over specials
    por_saga = {}
    for a in sorted(puestos, key=lambda a: (a not in principales and a not in peliculas, puestos[a])):
        por_saga.setdefault(franquicias[a], a)
    continuar = sorted(por_saga.values(), key=lambda a: (-notas[franquicias[a]], puestos[a]))

    return (
        merge_rankings(continuar, [], franquicias, n_nuevos=0),
        merge_rankings(descubrir, solo_recientes(descubrir_nuevos), franquicias),
    )


def recomendar_pendientes(entries: list[dict]) -> list[int]:
    """Which new stories to start from the user's plan to watch, best first."""
    liked, en_lista = split_animelist(entries)
    pendientes = pending_ids(entries)
    vistos = en_lista - pendientes
    disponibles = pendientes - no_recomendables

    conocidos = rank_pending(modelo_usuario, liked, disponibles)
    recien_llegados = [
        a for a in rank_by_votes(recs_usuarios, nuevos, liked, vistos)
        if a in disponibles and a not in modelo_usuario.item_pos
    ]
    # Each saga starts at the beginning, even if the pending one is a later season
    conocidos, recien_llegados = (
        [saga_entry(a, lineas, orden, vistos) for a in new_sagas(ranking, vistos, franquicias)]
        for ranking in (conocidos, recien_llegados)
    )
    return merge_rankings(conocidos, recien_llegados, franquicias)


def recomendar_novedades(entries: list[dict], ya_salen: set[int], k: int = 5) -> list[int]:
    """New stories of the last two seasons, best first. ya_salen: shown in other sections."""
    liked, en_lista = split_animelist(entries)
    vistos = en_lista - pending_ids(entries)

    ranking = [
        a for a in rank_by_votes(recs_usuarios, last_seasons(nuevos), liked, vistos)
        if a not in no_recomendables
        and a not in ya_salen
        and saga_entry(a, lineas, orden, set()) == a  # no later seasons of an older story
    ]
    return new_sagas(ranking, vistos, franquicias)[:k]


def recomendar_titulo(anime_id: int) -> list[int]:
    """What MAL users recommend goes first; our models fill the remaining slots."""
    elegido = {anime_id}
    _, de_usuarios = separar(user_recommendations(recs_usuarios, anime_id), elegido, elegido)

    ranking_nuevos = rank_new_anime(
        modelo_contenido, nuevos, elegido, elegido, PESO_POPULARIDAD_TITULO)
    _, relleno = separar(ranking_nuevos, elegido, elegido)
    relleno = solo_recientes(relleno)

    if anime_id in modelo.item_pos and anime_id in modelo_contenido.item_ids:
        _, parecidos = separar(
            rank_similar_anime(modelo, modelo_contenido, anime_id), elegido, elegido)
        relleno = merge_rankings(parecidos, relleno, franquicias)

    return merge_rankings(de_usuarios, relleno, franquicias, n_nuevos=0)


def con_anio(anime_id: int) -> str:
    """Name and year, e.g. 'Sousou no Frieren (2023)'."""
    if anime_id in fechas:
        return f'{nombres[anime_id]} ({fechas[anime_id].year})'
    return nombres[anime_id]


st.title('Anime Recommender')

tab_titulo, tab_usuario = st.tabs(['Por título', 'Por usuario'])

with tab_titulo:
    opciones = sorted(set(modelo.item_ids) | set(nuevos['anime_id']), key=lambda a: nombres[a])
    anime_id = st.selectbox(
        'Elige un anime que te haya gustado',
        options=opciones,
        format_func=lambda a: nombres[a],
        index=None,
        placeholder='Escribe para buscar...'
    )

    if anime_id is not None:
        recs = recomendar_titulo(anime_id)

        for i, rec_id in enumerate(recs, start=1):
            st.write(f'{i}. {con_anio(rec_id)}')


with tab_usuario:
    plataforma = st.radio('¿Dónde tienes tu lista?', ['MyAnimeList', 'AniList'], horizontal=True)
    username = st.text_input('Tu usuario')

    if st.button('Recomendar') and username:
        try:
            entries = fetch_animelist(plataforma, username)
        except requests.HTTPError as e:
            if e.response.status_code == 404:
                st.error(f'No existe ningún usuario "{username}" en {plataforma}.')
            elif e.response.status_code == 403:
                st.error(f'La lista de este usuario es privada. Hazla pública en {plataforma} para usar el recomendador.')
            else:
                st.error(f'No se pudo consultar {plataforma}. Inténtalo de nuevo en un rato.')
            st.stop()

        liked, en_lista = split_animelist(entries)
        st.caption(f'{len(en_lista)} animes en tu lista, {len(liked)} te gustaron (nota ≥ 8)')

        if not liked & set(modelo_contenido.item_ids):
            st.warning('No conocemos ninguno de los animes que te gustaron (nota ≥ 8), así que aún no podemos recomendarte nada.')
            st.stop()

        continuar, descubrir = recomendar_usuario(entries)
        pendientes, pausados = pending_ids(entries), paused_ids(entries)

        st.subheader('Descubre')
        for i, rec_id in enumerate(descubrir, start=1):
            st.write(f'{i}. {con_anio(rec_id)}')

        if continuar:
            st.subheader('Continúa tus sagas')
            for i, rec_id in enumerate(continuar, start=1):
                aviso = ''
                if rec_id in pendientes:
                    aviso = ' · *en tus pendientes*'
                elif rec_id in pausados:
                    aviso = ' · *lo tienes en pausa*'
                st.write(f'{i}. {con_anio(rec_id)}{aviso}')

        empezar = recomendar_pendientes(entries)
        if empezar:
            st.subheader('Empieza algo de tus pendientes')
            for i, rec_id in enumerate(empezar, start=1):
                st.write(f'{i}. {con_anio(rec_id)}')

        novedades = recomendar_novedades(entries, {*descubrir, *continuar, *empezar})
        if novedades:
            st.subheader('Novedades')
            for i, rec_id in enumerate(novedades, start=1):
                aviso = ' · *en tus pendientes*' if rec_id in pendientes else ''
                st.write(f'{i}. {con_anio(rec_id)}{aviso}')
