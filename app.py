from pathlib import Path

import pandas as pd
import streamlit as st

from mal_anime_recommender.item_item import ItemItemRecommender

ARTIFACTS = Path('artifacts')/'item_item'
DATA_RAW = Path('data')/'raw'

@st.cache_resource
def load_model() -> ItemItemRecommender:
        return ItemItemRecommender.load(ARTIFACTS, alpha=0.25)
@st.cache_data
def load_anime_names() -> pd.Series:
    anime = pd.read_csv(DATA_RAW/'anime.csv', usecols=['MAL_ID', 'Name'])
    return anime.set_index('MAL_ID')['Name']


modelo = load_model()
nombres = load_anime_names()

st.title('Anime Recommender')
st.subheader('Por título')

opciones = sorted(modelo.item_ids, key=lambda a: nombres[a])
anime_id = st.selectbox(
    'Elige un anime que te haya gustado',
    options=opciones,
    format_func=lambda a: nombres[a],
    index=None,
    placeholder='Escribe para buscar...'
)

if anime_id is not None:
    recs = modelo.recommend({anime_id}, k=10)
    for i, rec_id in enumerate(recs, start=1):
        st.write(f'{i}. {nombres[rec_id]}')
