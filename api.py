"""API of the recommender: other apps ask, it answers with data.

If the web is built (npm run build in web/), it also serves it: a single program for everything.
"""

import os
import tomllib
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Literal

import requests
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mal_anime_recommender.anilist_api import get_anilist_animelist
from mal_anime_recommender.limits import RateLimit
from mal_anime_recommender.mal_api import (
    get_anime_details, get_user_animelist, paused_ids, pending_ids, split_animelist)

if TYPE_CHECKING:
    from mal_anime_recommender.engine import AnimeEngine

Platform = Literal['mal', 'anilist']
# The name goes inside a MAL address: only letters, numbers, _ and -
Username = Annotated[str, Field(pattern=r'^[A-Za-z0-9_-]{2,30}$')]


class Usuario(BaseModel):
    """Whose list to read. It goes in the body (POST): servers write addresses in their logs."""

    platform: Platform
    username: Username


WEB = Path('web')/'dist'

POR_VISITANTE = RateLimit(120)  # everything: the search box asks while you type
LISTAS_POR_VISITANTE = RateLimit(10)
# What we ask to each site, for all visitors together. AniList cuts us off at 30
POR_WEB = {'mal': RateLimit(60), 'anilist': RateLimit(25)}


def cargar_motor() -> 'AnimeEngine':
    from mal_anime_recommender.engine import AnimeEngine  # pandas and company take seconds

    return AnimeEngine()


# It loads in the background, so the web shows up at once even if the server was asleep
_motor = ThreadPoolExecutor(1).submit(cargar_motor)


def motor() -> 'AnimeEngine':
    """The recommender. The first requests wait here until it has loaded."""
    return _motor.result()


def visitante(request: Request) -> str:
    """The address of who is asking."""
    if 'K_SERVICE' in os.environ:  # Cloud Run: Google writes it last, the rest can be made up
        return request.headers.get('x-forwarded-for', '').split(',')[-1].strip()
    return request.client.host


def comprobar(limite: RateLimit, clave: str) -> None:
    if not limite.allow(clave):
        raise HTTPException(429, 'Too many requests, wait a minute')


def limite_general(quien: Annotated[str, Depends(visitante)]) -> None:
    comprobar(POR_VISITANTE, quien)


def limite_listas(quien: Annotated[str, Depends(visitante)]) -> None:
    comprobar(LISTAS_POR_VISITANTE, quien)


app = FastAPI(title='Anime Recommender')
router = APIRouter(prefix='/api', dependencies=[Depends(limite_general)])


def load_client_id() -> str:
    """The MAL key: an environment variable in a server, the secrets file at home."""
    if 'MAL_CLIENT_ID' in os.environ:
        return os.environ['MAL_CLIENT_ID']
    with open(Path('.streamlit')/'secrets.toml', 'rb') as f:
        return tomllib.load(f)['MAL_CLIENT_ID']


def leer_lista(platform: Platform, username: str) -> list[dict]:
    """Read the user's list now. We never store it: MAL doesn't allow it."""
    comprobar(POR_WEB[platform], platform)
    try:
        if platform == 'anilist':
            return get_anilist_animelist(username)
        return get_user_animelist(username, load_client_id())
    except requests.HTTPError as e:
        status = e.response.status_code
        if status == 404:
            raise HTTPException(404, 'That user does not exist or the profile is private') from e
        if status == 403 and platform == 'mal':
            raise HTTPException(403, 'The list of this user is private') from e
        raise HTTPException(502, 'Could not read the list, try again in a while') from e
    except requests.RequestException as e:  # timeouts, no connection...
        raise HTTPException(502, 'Could not read the list, try again in a while') from e


def ficha(anime_id: int) -> dict:
    """What a screen needs to show an anime."""
    fecha = motor().fechas.get(anime_id)
    return {
        'id': int(anime_id),
        'name': motor().nombres[anime_id],
        'year': fecha.year if fecha is not None else None,
        'picture': motor().imagenes.get(anime_id),
    }


@router.get('/ready')
def preparado() -> dict:
    """Answers when the recommender has loaded: the web asks when it opens."""
    motor()
    return {'ready': True}


@router.get('/titles/{anime_id}')
def por_titulo(anime_id: int) -> list[dict]:
    """Anime similar to one title."""
    if anime_id not in motor().nombres.index:
        raise HTTPException(status_code=404, detail='We do not know that anime')
    return [ficha(a) for a in motor().recomendar_titulo(anime_id)]


@router.get('/search')
def buscar(q: Annotated[str, Query(min_length=2, max_length=100)]) -> list[dict]:
    """Anime whose name looks like the text, for the search box."""
    return [ficha(a) for a in motor().buscador.search(q)]


@lru_cache(maxsize=2000)
def detalles_mal(anime_id: int) -> dict:
    """Remember the last ones: the same popular anime are opened again and again."""
    comprobar(POR_WEB['mal'], 'mal')
    return get_anime_details(anime_id, load_client_id())


@router.get('/anime/{anime_id}')
def detalles(anime_id: int) -> dict:
    """What an anime is about. We ask MAL now, so the score is always up to date."""
    if anime_id not in motor().nombres.index:
        raise HTTPException(status_code=404, detail='We do not know that anime')
    try:
        datos = detalles_mal(anime_id)
    except requests.RequestException as e:
        raise HTTPException(502, 'Could not read the details on MyAnimeList') from e
    segundos = datos.get('average_episode_duration') or 0
    return {
        **ficha(anime_id),
        'synopsis': datos.get('synopsis') or None,
        'genres': [g['name'] for g in datos.get('genres', [])],
        'score': datos.get('mean'),
        'type': datos.get('media_type'),
        'episodes': datos.get('num_episodes') or None,  # 0 = MAL doesn't know
        'minutes': round(segundos / 60) or None,
    }


@router.post('/recommendations', dependencies=[Depends(limite_listas)])
def por_usuario(usuario: Usuario) -> dict:
    """Every section for a user. A section without anime comes as an empty list."""
    entries = leer_lista(usuario.platform, usuario.username)
    liked, en_lista = split_animelist(entries)
    respuesta = {'total': len(en_lista), 'liked': len(liked), 'sections': {}}
    if not liked & set(motor().modelo_contenido.item_ids):
        return respuesta  # nothing to start from

    continuar, descubrir = motor().recomendar_usuario(entries)
    empezar = motor().recomendar_pendientes(entries)
    novedades = motor().recomendar_novedades(entries, {*descubrir, *continuar, *empezar})

    pendientes, pausados = pending_ids(entries), paused_ids(entries)

    def tarjeta(anime_id: int, seccion: str) -> dict:
        """status: whether the user already has it in the list, to show a notice.

        reason: which liked anime lead to it. In 'continue' the reason is the saga itself.
        """
        estado = (
            'pending' if anime_id in pendientes else 'paused' if anime_id in pausados else None)
        motivo = motor().motivos(anime_id, liked) if seccion != 'continue' else None
        if motivo is not None:
            tipo, animes = motivo
            motivo = {'type': tipo, 'anime': [ficha(a) for a in animes]}
        return {**ficha(anime_id), 'status': estado, 'reason': motivo}

    secciones = {
        'discover': descubrir, 'continue': continuar, 'pending': empezar, 'new': novedades}
    respuesta['sections'] = {
        nombre: [tarjeta(a, nombre) for a in ids] for nombre, ids in secciones.items()}
    return respuesta


app.include_router(router)
if WEB.exists():  # the last one: it answers everything that isn't /api
    app.mount('/', StaticFiles(directory=WEB, html=True))
