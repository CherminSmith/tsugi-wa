"""Find an anime by its name, in Japanese or English, even if it isn't written exactly."""

import unicodedata

import pandas as pd


def normalize_name(texto: str) -> str:
    """Lower case, without accents or symbols: 'Re:Zero' -> 're zero'."""
    sin_tildes = ''.join(
        c for c in unicodedata.normalize('NFKD', texto) if not unicodedata.combining(c))
    limpio = ''.join(c if c.isalnum() else ' ' for c in sin_tildes.casefold())
    return ' '.join(limpio.split())


class AnimeSearch:
    """Searches in a table with anime_id, name, english and users."""

    def __init__(self, tabla: pd.DataFrame) -> None:
        # The best known go first; every search keeps this order
        tabla = tabla.sort_values('users', ascending=False)
        self.ids = tabla['anime_id'].to_numpy()
        # The space at the start lets us look for whole words: ' zero' is in ' re zero'
        self.nombres = [
            (' ' + tabla[columna].map(normalize_name)).tolist() for columna in ('name', 'english')]

    def search(self, texto: str, k: int = 8) -> list[int]:
        """Return up to k anime: names that start like the text, then words, then any part."""
        buscado = normalize_name(texto)
        if not buscado:
            return []
        junto = buscado.replace(' ', '')
        grupos = ([], [], [])
        for anime_id, *nombres in zip(self.ids, *self.nombres):
            if any(n.startswith(' ' + buscado) for n in nombres):
                grupos[0].append(int(anime_id))
            elif any(' ' + buscado in n for n in nombres):
                grupos[1].append(int(anime_id))
            elif any(junto in n.replace(' ', '') for n in nombres):
                grupos[2].append(int(anime_id))
        return [a for grupo in grupos for a in grupo][:k]
