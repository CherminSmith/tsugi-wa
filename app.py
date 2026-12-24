from pathlib import Path

import pandas as pd
import streamlit as st
import requests

from mal_anime_recommender.content_based import ContentRecommender
from mal_anime_recommender.franchises import merge_rankings, saga_entry, split_by_franchise
from mal_anime_recommender.item_item import ItemItemRecommender
from mal_anime_recommender.mal_api import get_user_animelist, split_animelist
from mal_anime_recommender.new_anime import rank_new_anime

ARTIFACTS = Path('artifacts')/'item_item_full'
CONTENT_BASED = Path('artifacts')/'content_based'
NEW_ANIME = Path('artifacts')/'new_anime.parquet'
SAGAS = Path('artifacts')/'sagas.parquet'
ALPHA_USUARIO = 0.15  # tuned in notebook 10
ALPHA_TITULO = 0.25   # one single anime: penalize popularity more
FIRST_NEW_YEAR = 2021  # the ratings dataset ends around 2020

@st.cache_resource
def load_model() -> ItemItemRecommender:
    return ItemItemRecommender.load(ARTIFACTS, alpha=ALPHA_USUARIO)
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
def load_saga_order() -> dict[int, list[int]]:
    """Series of each saga by air date: TV if there is any, otherwise ONA."""
    tabla = pd.read_parquet(SAGAS).dropna(subset=['start_date']).sort_values('start_date')
    tv = tabla[tabla['type'] == 'tv'].groupby('franchise_id')['anime_id'].agg(list).to_dict()
    ona = tabla[tabla['type'] == 'ona'].groupby('franchise_id')['anime_id'].agg(list).to_dict()
    return {**ona, **tv}  # the last one wins: TV
@st.cache_data
def load_recent_ids() -> set[int]:
    """Anime released since FIRST_NEW_YEAR."""
    tabla = pd.read_parquet(SAGAS)
    return set(tabla.loc[tabla['start_date'].dt.year >= FIRST_NEW_YEAR, 'anime_id'])
@st.cache_data(ttl=3600)
def fetch_animelist(username: str) -> list[dict]:
    client_id = st.secrets['MAL_CLIENT_ID']
    return get_user_animelist(username, client_id)


modelo = load_model()
modelo_contenido = load_content_model()
nuevos = load_new_anime()
nombres = load_anime_names()
franquicias = load_franchises()
orden = load_saga_order()
recientes = load_recent_ids()

st.title('Anime Recommender')

tab_titulo, tab_usuario = st.tabs(['Por título', 'Por usuario'])

with tab_titulo:
    opciones = sorted(modelo.item_ids, key=lambda a: nombres[a])
    anime_id = st.selectbox(
        'Elige un anime que te haya gustado',
        options=opciones,
        format_func=lambda a: nombres[a],
        index=None,
        placeholder='Escribe para buscar...'
    )

    if anime_id is not None:
        elegido = {anime_id}
        ranking = modelo.recommend(elegido, k=len(modelo.item_ids), alpha=ALPHA_TITULO)
        _, recs = split_by_franchise(ranking, elegido, elegido, franquicias)
        recs = [saga_entry(a, franquicias, orden, elegido) for a in recs]

        for i, rec_id in enumerate(recs, start=1):
            st.write(f'{i}. {nombres[rec_id]}')


with tab_usuario:
    username = st.text_input('Tu usuario de MyAnimeList')

    if st.button('Recomendar') and username:
        try:
            entries = fetch_animelist(username)
        except requests.HTTPError as e:
            if e.response.status_code == 404:
                st.error(f'No existe ningún usuario "{username}" en MyAnimeList.')
            elif e.response.status_code == 403:
                st.error('La lista de este usuario es privada. Hazla pública en MAL para usar el recomendador.')
            else:
                st.error('No se pudo consultar MyAnimeList. Inténtalo de nuevo en un rato.')
            st.stop()

        liked, en_lista = split_animelist(entries)
        st.caption(f'{len(en_lista)} animes en tu lista, {len(liked)} te gustaron (nota ≥ 8)')

        if not liked & set(modelo_contenido.item_ids):
            st.warning('No conocemos ninguno de los animes que te gustaron (nota ≥ 8), así que aún no podemos recomendarte nada.')
            st.stop()

        # Empty if the user only likes anime the item-item doesn't know (e.g. since 2021)
        conocidos = liked & set(modelo.item_ids)
        ranking = modelo.recommend(conocidos, k=len(modelo.item_ids)) if conocidos else []
        continuar, descubrir = split_by_franchise(ranking, liked, en_lista, franquicias)
        continuar = [saga_entry(a, franquicias, orden, en_lista) for a in continuar]
        descubrir = [saga_entry(a, franquicias, orden, en_lista) for a in descubrir]

        # Anime since 2021: the item-item doesn't know them, so they get their own slots
        ranking_nuevos = rank_new_anime(modelo_contenido, nuevos, liked, en_lista)
        continuar_nuevos, descubrir_nuevos = split_by_franchise(
            ranking_nuevos, liked, en_lista, franquicias, k=len(ranking_nuevos))
        continuar_nuevos = [saga_entry(a, franquicias, orden, en_lista) for a in continuar_nuevos]
        descubrir_nuevos = [saga_entry(a, franquicias, orden, en_lista) for a in descubrir_nuevos]
        # If the next anime to watch is older than 2021, leave it to the item-item
        continuar_nuevos = [a for a in continuar_nuevos if a in recientes]
        descubrir_nuevos = [a for a in descubrir_nuevos if a in recientes]
        continuar = merge_rankings(continuar, continuar_nuevos, franquicias)
        descubrir = merge_rankings(descubrir, descubrir_nuevos, franquicias)

        st.subheader('Descubre')
        for i, rec_id in enumerate(descubrir, start=1):
            st.write(f'{i}. {nombres[rec_id]}')

        if continuar:
            st.subheader('Continúa tus sagas')
            for i, rec_id in enumerate(continuar, start=1):
                st.write(f'{i}. {nombres[rec_id]}')
