"""API of the recommender: other apps ask, it answers with data."""

from fastapi import FastAPI, HTTPException

from mal_anime_recommender.engine import AnimeEngine

app = FastAPI(title='Anime Recommender')
motor = AnimeEngine()  # only once, when the server starts


def ficha(anime_id: int) -> dict:
    """What a screen needs to show an anime."""
    fecha = motor.fechas.get(anime_id)
    return {
        'id': anime_id,
        'name': motor.nombres[anime_id],
        'year': fecha.year if fecha is not None else None,
    }


@app.get('/titles/{anime_id}')
def por_titulo(anime_id: int) -> list[dict]:
    """Anime similar to one title."""
    if anime_id not in motor.nombres.index:
        raise HTTPException(status_code=404, detail='No conocemos ese anime')
    return [ficha(a) for a in motor.recomendar_titulo(anime_id)]
