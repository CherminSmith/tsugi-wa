"""Offline evaluation of recommenders: precision@k, recall@k and catalog coverage."""

from collections.abc import Callable

import numpy as np
import pandas as pd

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
