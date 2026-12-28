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


def new_sagas(
    ranking: list[int],
    vistos: set[int],
    franquicia: dict[int, int]
) -> list[int]:
    """Keep the best anime of each saga the user has not started."""
    empezadas = {franquicia.get(a, -a) for a in vistos}
    elegidos = []

    for anime_id in ranking:
        saga = franquicia.get(anime_id, -anime_id)
        if saga in empezadas:
            continue
        elegidos.append(anime_id)
        empezadas.add(saga)

    return elegidos
