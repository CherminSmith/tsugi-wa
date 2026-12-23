"""Offline evaluation of recommenders: precision@k, recall@k and catalog coverage."""

from collections.abc import Callable

import numpy as np
import pandas as pd

from mal_anime_recommender.franchises import split_by_franchise

# A recommender receives the set of anime the user has seen (train) and k,
# and returns a list of k anime_ids ordered from most to least recommended.
Recommender = Callable[[set, int], list]


def evaluate(
    recommend_fn: Recommender,
    vistos: pd.Series,
    escondidos: pd.Series,
    n_catalogo: int,
    k: int = 10,
) -> dict:
    """Evaluate a recommender against the hidden (test) items of every user.

    vistos: Series user_id -> set of anime_ids in train.
    escondidos: Series user_id -> set of anime_ids in test.
    n_catalogo: number of anime that could be recommended (for coverage).
    """
    precisions, recalls = [], []
    recomendados = set()

    for user_id, ocultos in escondidos.items():
        recs = recommend_fn(vistos[user_id], k)
        aciertos = len(set(recs) & ocultos)

        precisions.append(aciertos / k)
        recalls.append(aciertos / len(ocultos))
        recomendados.update(recs)

    return {
        "precision": float(np.mean(precisions)),
        "recall": float(np.mean(recalls)),
        "coverage": len(recomendados) / n_catalogo,
    }


def discovery(
    recommend_fn: Recommender, franquicia: dict[int, int], n_candidatos: int = 500
) -> Recommender:
    """Wrap a recommender so it only returns new sagas (max 1 anime per saga)."""

    def recommend(vistos: set, k: int=10) -> list:
        ranking = recommend_fn(vistos, n_candidatos)
        _, descubrir = split_by_franchise(ranking, vistos, vistos, franquicia, k)
        return descubrir

    return recommend


def keep_new_sagas(
    vistos: pd.Series, escondidos: pd.Series, franquicia: dict[int, int]
) -> pd.Series:
    """Remove from escondidos the anime of sagas the user already knows."""
    nuevos = {}
    for user_id, ocultos in escondidos.items():
        sagas_vistas = {franquicia.get(a, -a) for a in vistos[user_id]}
        quedan = {a for a in ocultos if franquicia.get(a, -a) not in sagas_vistas}
        if quedan:
            nuevos[user_id] = quedan
    return pd.Series(nuevos)
