import requests
import streamlit as st

from mal_anime_recommender.anilist_api import get_anilist_animelist
from mal_anime_recommender.engine import AnimeEngine
from mal_anime_recommender.mal_api import (
    get_user_animelist, paused_ids, pending_ids, split_animelist)


@st.cache_resource
def load_engine() -> AnimeEngine:
    return AnimeEngine()


@st.cache_data(ttl=3600)
def fetch_animelist(plataforma: str, username: str) -> list[dict]:
    if plataforma == 'AniList':
        return get_anilist_animelist(username)
    client_id = st.secrets['MAL_CLIENT_ID']
    return get_user_animelist(username, client_id)


motor = load_engine()

st.title('Anime Recommender')

tab_titulo, tab_usuario = st.tabs(['Por título', 'Por usuario'])

with tab_titulo:
    opciones = sorted(set(motor.modelo.item_ids) | set(motor.nuevos['anime_id']), key=lambda a: motor.nombres[a])
    anime_id = st.selectbox(
        'Elige un anime que te haya gustado',
        options=opciones,
        format_func=lambda a: motor.nombres[a],
        index=None,
        placeholder='Escribe para buscar...'
    )

    if anime_id is not None:
        recs = motor.recomendar_titulo(anime_id)

        for i, rec_id in enumerate(recs, start=1):
            st.write(f'{i}. {motor.con_anio(rec_id)}')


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

        if not liked & set(motor.modelo_contenido.item_ids):
            st.warning('No conocemos ninguno de los animes que te gustaron (nota ≥ 8), así que aún no podemos recomendarte nada.')
            st.stop()

        continuar, descubrir = motor.recomendar_usuario(entries)
        pendientes, pausados = pending_ids(entries), paused_ids(entries)

        st.subheader('Descubre')
        for i, rec_id in enumerate(descubrir, start=1):
            st.write(f'{i}. {motor.con_anio(rec_id)}')

        if continuar:
            st.subheader('Continúa tus sagas')
            for i, rec_id in enumerate(continuar, start=1):
                aviso = ''
                if rec_id in pendientes:
                    aviso = ' · *en tus pendientes*'
                elif rec_id in pausados:
                    aviso = ' · *lo tienes en pausa*'
                st.write(f'{i}. {motor.con_anio(rec_id)}{aviso}')

        empezar = motor.recomendar_pendientes(entries)
        if empezar:
            st.subheader('Empieza algo de tus pendientes')
            for i, rec_id in enumerate(empezar, start=1):
                st.write(f'{i}. {motor.con_anio(rec_id)}')

        novedades = motor.recomendar_novedades(entries, {*descubrir, *continuar, *empezar})
        if novedades:
            st.subheader('Novedades')
            for i, rec_id in enumerate(novedades, start=1):
                aviso = ' · *en tus pendientes*' if rec_id in pendientes else ''
                st.write(f'{i}. {motor.con_anio(rec_id)}{aviso}')
