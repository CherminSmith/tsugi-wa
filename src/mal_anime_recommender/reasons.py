"""Why we recommend an anime: which anime the user liked lead to it."""

import pandas as pd

from mal_anime_recommender.item_item import ItemItemRecommender
from mal_anime_recommender.pending import new_sagas

MIN_WEIGHT = 0.03 # below this, the model's reasons look random

def reasons_by_votes(
    recs: pd.DataFrame, anime_id: int, liked: set[int], franquicia: dict[int, int], k: int= 2
) -> list[int]:
    """Liked anime whose fans recommend this one, most voted first."""
    enlaces = recs[(recs['recommended_id'] == anime_id) & recs['anime_id'].isin(liked)]
    ranking = enlaces.sort_values('votes', ascending=False)['anime_id'].tolist()
    return new_sagas(ranking, set(), franquicia)[:k]


def reasons_by_audience(
    modelo: ItemItemRecommender, anime_id: int, liked: set[int],
    franquicia: dict[int, int], k: int = 2
) -> list[int]:
     """Liked anime that add more points to this one in the model."""
     if anime_id not in modelo.item_pos:
         return []
     conocidos = [a for a in liked if a in modelo.item_pos]
     filas = modelo.item_pos.get_indexer(conocidos)
     columna = modelo.item_pos.get_loc(anime_id)

     aporte = pd.Series(modelo.S[filas, columna], index=conocidos)
     aporte = aporte[aporte >= MIN_WEIGHT].sort_values(ascending=False)
     return new_sagas(aporte.index.tolist(), set(), franquicia)[:k]
