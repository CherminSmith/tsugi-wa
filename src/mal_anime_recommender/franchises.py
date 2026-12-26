"""Split recommendations by franchise."""

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components


def split_by_franchise(
    ranking: list[int],
    liked: set[int],
    en_lista: set[int],
    franquicia: dict[int, int],
    k: int = 10,
) -> tuple[list[int], list[int]]:
    """Return (continuar, descubrir): sagas the user likes vs new ones,

    max 1 anime per saga."""
    sagas_gustadas = {franquicia[a] for a in liked if a in franquicia}
    sagas_en_lista = {franquicia[a] for a in en_lista if a in franquicia}

    continuar, descubrir = [], []
    usadas = set() # sagas que ya tienen un anime recomendado

    for anime_id in ranking:
        saga = franquicia.get(anime_id, -anime_id)  # sin saga conocida: es su propia saga
        if anime_id in en_lista or saga in usadas:
            continue

        if saga in sagas_gustadas:
            continuar.append(anime_id)
            usadas.add(saga)
        elif saga not in sagas_en_lista:
            descubrir.append(anime_id)
            usadas.add(saga)

    return continuar[:k], descubrir[:k]


def saga_entry(
    anime_id: int,
    franquicia: dict[int, int],
    orden_tv: dict[int, list[int]],
    en_lista: set[int],
) -> int:
    """Return the anime to start or continue a saga.

    First TV anime not in the user's list, or anime_id if there is none.
    """
    saga = franquicia.get(anime_id, -anime_id)  # sin saga conocida: es su propia saga
    for candidato in orden_tv.get(saga, []):
        if candidato not in en_lista:
            return candidato
    return anime_id


def merge_rankings(
    principal: list[int],
    nuevos: list[int],
    franquicia: dict[int, int],
    k: int = 10,
    n_nuevos: int = 3,
) -> list[int]:
    """Return k anime: the best of principal plus n_nuevos from nuevos, 1 per saga."""
    elegidos = principal[:k - n_nuevos]
    sagas = {franquicia.get(a, -a) for a in elegidos}

    # Si se acaban los nuevos, seguimos con el resto del principal
    for anime_id in nuevos + principal[k - n_nuevos:]:
        if len(elegidos) == k:
            break
        saga = franquicia.get(anime_id, -anime_id) # sin saga conocida: es su propia saga
        if saga in sagas:
            continue
        elegidos.append(anime_id)
        sagas.add(saga)

    return elegidos


def connected_groups(aristas: pd.DataFrame, nodos: pd.Series) -> pd.Series:
    """Return the group of each anime (index = anime_id): linked anime share a group."""
    nodos = pd.Index(nodos)
    aristas = aristas[aristas['anime_id'].isin(nodos) & aristas['related_id'].isin(nodos)]

    origen = nodos.get_indexer(aristas['anime_id'])
    destino = nodos.get_indexer(aristas['related_id'])
    grafo = sp.csr_matrix(
        (np.ones(len(aristas)), (origen, destino)), shape=(len(nodos), len(nodos)))

    _, etiquetas = connected_components(grafo, directed=False)
    return pd.Series(etiquetas, index=nodos)


