from pathlib import Path

import pandas as pd
import streamlit as st
import requests

from mal_anime_recommender.franchises import saga_entry, split_by_franchise
from mal_anime_recommender.item_item import ItemItemRecommender
from mal_anime_recommender.mal_api import get_user_animelist, split_animelist

ARTIFACTS = Path('artifacts')/'item_item_full'
DATA_RAW = Path('data')/'raw'
ALPHA_USUARIO = 0.15  # tuned in notebook 10
ALPHA_TITULO = 0.25   # one single anime: penalize popularity more

@st.cache_resource
def load_model() -> ItemItemRecommender:
    return ItemItemRecommender.load(ARTIFACTS, alpha=ALPHA_USUARIO)
@st.cache_data
def load_anime_names() -> pd.Series:
    anime = pd.read_csv(DATA_RAW/'anime.csv', usecols=['MAL_ID', 'Name'])
    return anime.set_index('MAL_ID')['Name']
@st.cache_data
def load_franchises() -> dict[int, int]:
    tabla = pd.read_parquet(Path('artifacts')/'franchises.parquet')
    return dict(zip(tabla['anime_id'], tabla['franchise_id']))
@st.cache_data
def load_tv_order() -> dict[int, list[int]]:
    """TV anime of each saga, sorted by air date."""
    tabla = pd.read_parquet(Path('artifacts')/'franchises.parquet')
    tv = tabla[(tabla['type'] == 'TV') &
               tabla['start_date'].notna()].sort_values('start_date')
    return tv.groupby('franchise_id')['anime_id'].agg(list).to_dict()
@st.cache_data(ttl=3600)
def fetch_animelist(username: str) -> list[dict]:
    client_id = st.secrets['MAL_CLIENT_ID']
    return get_user_animelist(username, client_id)


modelo = load_model()
nombres = load_anime_names()
franquicias = load_franchises()
orden_tv = load_tv_order()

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
        recs = [saga_entry(a, franquicias, orden_tv, elegido) for a in recs]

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

        conocidos = liked & set(modelo.item_ids)
        if not conocidos:
            st.warning('No conocemos ninguno de los animes que te gustaron (nota ≥ 8), así que aún no podemos recomendarte nada.')
            st.stop()


        ranking = modelo.recommend(conocidos, k=len(modelo.item_ids))
        continuar, descubrir = split_by_franchise(ranking, liked, en_lista, franquicias)
        continuar = [saga_entry(a, franquicias, orden_tv, en_lista) for a in continuar]
        descubrir = [saga_entry(a, franquicias, orden_tv, en_lista) for a in descubrir]

        st.subheader('Descubre')
        for i, rec_id in enumerate(descubrir, start=1):
            st.write(f'{i}. {nombres[rec_id]}')

        st.subheader('Continúa tus sagas')
        for i, rec_id in enumerate(continuar, start=1):
            st.write(f'{i}. {nombres[rec_id]}')
