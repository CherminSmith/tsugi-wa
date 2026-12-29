"""Rank anime released after the ratings dataset (2021 onwards)."""

import numpy as np
import pandas as pd

from datetime import date

from mal_anime_recommender.content_based import ContentRecommender
from mal_anime_recommender.item_item import ItemItemRecommender

PESO_POPULARIDAD = 1  # chosen in the cold-start simulation
PESO_CONTENIDO = 1    # tuned with what MAL users recommend: 39.5% of hits vs 25.6% without it
PESO_NOTA = 1         # blind test: the new anime they rejected had low scores
ORDEN_TEMPORADAS = {'winter': 0, 'spring': 1, 'summer': 2, 'fall': 3}

def _standardize(x: pd.Series) -> pd.Series:
    """Rescale to mean 0 and standard deviation 1 (all zeros if every value is equal)."""
    if x.std() > 0:
        return (x - x.mean()) / x.std()
    return x * 0


def rank_new_anime(
    modelo: ContentRecommender,
    candidatos: pd.DataFrame,
    liked: set[int],
    en_lista: set[int],
    peso_popularidad: float = PESO_POPULARIDAD
) -> list[int]:
    """Return the candidates not in the user's list, best first (similarity + popularity)."""
    disponibles = candidatos[~candidatos['anime_id'].isin(en_lista)].set_index('anime_id')

    parecido = modelo.scores(liked).loc[disponibles.index]
    popularidad = np.log1p(disponibles['num_list_users'])

    puntos = _standardize(parecido) + peso_popularidad * _standardize(popularidad)
    return puntos.sort_values(ascending=False).index.tolist()


def rank_similar_anime(
    item_item: ItemItemRecommender,
    contenido: ContentRecommender,
    anime_id: int,
) -> list[int]:
    """Rank the anime both models know by similarity to one title (same audience + same theme)."""
    publico = item_item.scores({anime_id})
    tema = contenido.scores({anime_id})
    comunes = publico.index.intersection(tema.index).drop(anime_id)

    puntos = _standardize(publico[comunes]) + PESO_CONTENIDO * _standardize(tema[comunes])
    return puntos.sort_values(ascending=False).index.tolist()


def user_recommendations(recs: pd.DataFrame, anime_id: int) -> list[int]:
     """Return what MAL users recommend to fans of an anime, best first."""
     return recs.loc[recs['anime_id'] == anime_id, 'recommended_id'].tolist()


def rank_by_votes(
    recs: pd.DataFrame,
    candidatos: pd.DataFrame,
    liked: set[int],
    en_lista: set[int],
    peso_popularidad: float = PESO_POPULARIDAD,
    peso_nota: float = PESO_NOTA
) -> list[int]:
    """Rank the candidates by the votes that link them to anime the user liked."""
    disponibles = candidatos[~candidatos['anime_id'].isin(en_lista)].set_index('anime_id')

    recs = recs.assign(fuerza=np.log1p(recs['votes']))
    de_mis_gustos = recs[recs['recommended_id'].isin(liked)]
    suma = de_mis_gustos.groupby('anime_id')['fuerza'].sum()
    cuantas = recs.groupby('anime_id').size()

    votos = suma / (1 + np.log1p(cuantas))
    votos = votos.reindex(disponibles.index).fillna(0)
    popularidad = np.log1p(disponibles['num_list_users'])

    nota = disponibles['mean']
    puntos = (
        _standardize(votos)
        + peso_popularidad * _standardize(popularidad)
        + peso_nota * _standardize(nota)
    )
    return puntos.sort_values(ascending=False).index.tolist()


def last_seasons(candidatos: pd.DataFrame, temporadas: int = 2) -> pd.DataFrame:
    """Return the anime of the latest seasons we have data for."""
    numero = candidatos['year'] * 4 + candidatos['season'].map(ORDEN_TEMPORADAS)
    return candidatos[numero > numero.max() - temporadas]


def seasons_until(hoy: date, desde: int = 2021) -> list[tuple[int, str]]:
    """Return every (year, season) from the year 'desde' to the current season."""
    actual = hoy.year * 4 + (hoy.month - 1) // 3
    todas = [
        (year, season)
        for year in range(desde, hoy.year + 1)
        for season in ORDEN_TEMPORADAS
    ]
    return [
        (year, season) for year, season in todas
        if year * 4 + ORDEN_TEMPORADAS[season] <= actual
    ]
