"""Rank anime released after the ratings dataset (2021 onwards)."""

import numpy as np
import pandas as pd

from mal_anime_recommender.content_based import ContentRecommender

PESO_POPULARIDAD = 1  # chosen in the cold-start simulation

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


def user_recommendations(recs: pd.DataFrame, anime_id: int) -> list[int]:
     """Return what MAL users recommend to fans of an anime, best first."""
     return recs.loc[recs['anime_id'] == anime_id, 'recommended_id'].tolist()
