"""Split recommendations by franchise."""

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
        saga = franquicia[anime_id]
        if anime_id in en_lista or saga in usadas:
            continue

        if saga in sagas_gustadas:
            continuar.append(anime_id)
            usadas.add(saga)
        elif saga not in sagas_en_lista:
            descubrir.append(anime_id)
            usadas.add(saga)

    return continuar[:k], descubrir[:k]
