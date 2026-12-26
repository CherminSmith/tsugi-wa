"""Rank the user's plan to watch list."""

from mal_anime_recommender.item_item import ItemItemRecommender


def rank_pending(
    modelo: ItemItemRecommender,
    liked: set[int],
    pendientes: set[int]
) -> list[int]:
     """Return the pending anime the model knows, best first."""
     puntos = modelo.scores(liked, alpha=modelo.alpha)
     conocidos = [a for a in pendientes if a in modelo.item_pos]
     return puntos[conocidos].sort_values(ascending=False).index.tolist()
