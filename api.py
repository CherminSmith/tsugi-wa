"""API of the recommender: other apps ask, it answers with data."""

import os
import tomllib
from pathlib import Path
from typing import Annotated, Literal

import requests
from fastapi import FastAPI, HTTPException
from fastapi import Path as PathParam

from mal_anime_recommender.anilist_api import get_anilist_animelist
from mal_anime_recommender.engine import AnimeEngine
from mal_anime_recommender.mal_api import (
    get_user_animelist, paused_ids, pending_ids, split_animelist)

Platform = Literal['mal', 'anilist']
# The name goes inside a MAL address: only letters, numbers, _ and -
Username = Annotated[str, PathParam(pattern=r'^[A-Za-z0-9_-]{2,30}$')]

app = FastAPI(title='Anime Recommender')
motor = AnimeEngine()  # only once, when the server starts


def load_client_id() -> str:
    """The MAL key: an environment variable in a server, the secrets file at home."""
    if 'MAL_CLIENT_ID' in os.environ:
        return os.environ['MAL_CLIENT_ID']
    with open(Path('.streamlit')/'secrets.toml', 'rb') as f:
        return tomllib.load(f)['MAL_CLIENT_ID']


def leer_lista(platform: Platform, username: str) -> list[dict]:
    """Read the user's list now. We never store it: MAL doesn't allow it."""
    try:
        if platform == 'anilist':
            return get_anilist_animelist(username)
        return get_user_animelist(username, load_client_id())
    except requests.HTTPError as e:
        status = e.response.status_code
        if status == 404:
            raise HTTPException(404, 'Ese usuario no existe o su perfil es privado') from e
        if status == 403 and platform == 'mal':
            raise HTTPException(403, 'La lista de este usuario es privada') from e
        raise HTTPException(502, 'No se pudo leer la lista, prueba en un rato') from e
    except requests.RequestException as e:  # timeouts, no connection...
        raise HTTPException(502, 'No se pudo leer la lista, prueba en un rato') from e


def ficha(anime_id: int) -> dict:
    """What a screen needs to show an anime."""
    fecha = motor.fechas.get(anime_id)
    return {
        'id': int(anime_id),
        'name': motor.nombres[anime_id],
        'year': fecha.year if fecha is not None else None,
        'picture': motor.imagenes.get(anime_id),
    }


@app.get('/titles/{anime_id}')
def por_titulo(anime_id: int) -> list[dict]:
    """Anime similar to one title."""
    if anime_id not in motor.nombres.index:
        raise HTTPException(status_code=404, detail='No conocemos ese anime')
    return [ficha(a) for a in motor.recomendar_titulo(anime_id)]


@app.get('/users/{platform}/{username}')
def por_usuario(platform: Platform, username: Username) -> dict:
    """Every section for a user. A section without anime comes as an empty list."""
    entries = leer_lista(platform, username)
    liked, en_lista = split_animelist(entries)
    respuesta = {'total': len(en_lista), 'liked': len(liked), 'sections': {}}
    if not liked & set(motor.modelo_contenido.item_ids):
        return respuesta  # nothing to start from

    continuar, descubrir = motor.recomendar_usuario(entries)
    empezar = motor.recomendar_pendientes(entries)
    novedades = motor.recomendar_novedades(entries, {*descubrir, *continuar, *empezar})

    pendientes, pausados = pending_ids(entries), paused_ids(entries)

    def tarjeta(anime_id: int, seccion: str) -> dict:
        """status: whether the user already has it in the list, to show a notice.

        reason: which liked anime lead to it. In 'continue' the reason is the saga itself.
        """
        estado = (
            'pending' if anime_id in pendientes else 'paused' if anime_id in pausados else None)
        motivo = motor.motivos(anime_id, liked) if seccion != 'continue' else None
        if motivo is not None:
            tipo, animes = motivo
            motivo = {'type': tipo, 'anime': [ficha(a) for a in animes]}
        return {**ficha(anime_id), 'status': estado, 'reason': motivo}

    secciones = {
        'discover': descubrir, 'continue': continuar, 'pending': empezar, 'new': novedades}
    respuesta['sections'] = {
        nombre: [tarjeta(a, nombre) for a in ids] for nombre, ids in secciones.items()}
    return respuesta
