"""Pieces of the script that updates the anime data."""

def pending_links(necesarios: set[int], hechos: set[int], renovar: set[int]) -> list[int]:
    """Anime whose links we must download: the new ones and the recent ones again."""
    al_dia = hechos - renovar
    return sorted(necesarios - al_dia)

def data_problems(
    antes: dict[str, int], ahora: dict[str, int], max_caida: float = 0.05
) -> list[str]:
    """Return the tables that lost too many rows. Empty list: safe to replace the files."""
    problemas = []
    for nombre, filas in antes.items():
        nuevas = ahora.get(nombre, 0)
        if nuevas < filas * (1 - max_caida):
            problemas.append(f'{nombre}: {filas} -> {nuevas}')
    return problemas
