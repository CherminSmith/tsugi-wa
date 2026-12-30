"""The recommender: loads the artifacts once and answers for any list or title.

It knows nothing about screens, so the Streamlit app and the API share it.
"""

from pathlib import Path

import pandas as pd

from mal_anime_recommender.content_based import ContentRecommender
from mal_anime_recommender.franchises import (
    last_seen_dates, merge_rankings, next_in_line, next_sequel, saga_entry, split_by_franchise)
from mal_anime_recommender.item_item import ItemItemRecommender
from mal_anime_recommender.mal_api import paused_ids, pending_ids, split_animelist, watching_ids
from mal_anime_recommender.new_anime import (
    last_seasons, rank_by_votes, rank_new_anime, rank_similar_anime, user_recommendations)
from mal_anime_recommender.pending import new_sagas, rank_pending
from mal_anime_recommender.reasons import reasons_by_audience, reasons_by_votes
from mal_anime_recommender.search import AnimeSearch

ALPHA_USUARIO = 0.15  # tuned in notebook 13
PESO_POPULARIDAD_TITULO = 0.25  # judged by eye: with 1, popular anime beat similar ones
FIRST_NEW_YEAR = 2021  # the ratings dataset ends around 2020


def _related(tabla: pd.DataFrame, tipo: str) -> dict[int, set[int]]:
    """Related anime of each anime. tipo: 'sequel' or 'version' (remakes, recaps...)."""
    return tabla[tabla['tipo'] == tipo].groupby('anime_id')['related_id'].agg(set).to_dict()


class AnimeEngine:
    """Every recommendation of the app, from the files in the artifacts folder."""

    def __init__(self, artifacts: Path = Path('artifacts')) -> None:
        # Cosine similarity: which anime share audience with one title
        self.modelo = ItemItemRecommender.load(artifacts/'item_item_full')
        # EASE weights (notebook 13): better for a whole list, 0.222 vs 0.150 of hits
        self.modelo_usuario = ItemItemRecommender.load(artifacts/'ease', alpha=ALPHA_USUARIO)
        self.modelo_contenido = ContentRecommender.load(artifacts/'content_based')
        # Anime since 2021 that we can recommend
        self.nuevos = pd.read_parquet(artifacts/'new_anime.parquet')
        # What MAL users recommend to fans of each anime, best first
        self.recs_usuarios = pd.read_parquet(artifacts/'user_recs.parquet')
        # Short 1-episode extras and music videos: we never recommend them
        self.extras = set(pd.read_parquet(artifacts/'minor_extras.parquet')['anime_id'])

        sagas = pd.read_parquet(artifacts/'sagas.parquet')
        con_nombre = sagas.dropna(subset=['name'])
        con_fecha = sagas.dropna(subset=['start_date'])
        self.nombres = con_nombre.set_index('anime_id')['name']
        self.franquicias = dict(zip(sagas['anime_id'], sagas['franchise_id']))
        # Story line: only prequels and sequels, not remakes (unlike franchises)
        self.lineas = dict(zip(sagas['anime_id'], sagas['line_id']))
        self.fechas = dict(zip(con_fecha['anime_id'], con_fecha['start_date']))
        self.recientes = set(
            sagas.loc[sagas['start_date'].dt.year >= FIRST_NEW_YEAR, 'anime_id'])
        self.peliculas = set(sagas.loc[sagas['type'] == 'movie', 'anime_id'])

        imagenes = pd.read_parquet(artifacts/'pictures.parquet')
        self.imagenes = dict(zip(imagenes['anime_id'], imagenes['picture']))

        # Titles we have recommendations for
        titulos = pd.read_parquet(artifacts/'search_names.parquet')
        elegibles = set(self.modelo.item_ids) | set(self.nuevos['anime_id'])
        self.buscador = AnimeSearch(titulos[titulos['anime_id'].isin(elegibles)])

        relaciones = pd.read_parquet(artifacts/'relations.parquet')
        self.versiones = _related(relaciones, 'version')
        self._todas_secuelas = _related(relaciones, 'sequel')
        self._todo_el_orden = self._line_order(con_fecha)
        self._hoy: pd.Timestamp | None = None
        self._actualizar_fecha()

    def _line_order(self, tabla: pd.DataFrame) -> dict[int, list[int]]:
        """Anime of each story line by air date: TV if there is any, otherwise ONA or movies."""
        tabla = tabla[~tabla['anime_id'].isin(self.extras)]
        # Same air date: our candidates go first (e.g. the main series before its comedy shorts)
        tabla = tabla.assign(candidato=tabla['anime_id'].isin(self.nuevos['anime_id']))
        tabla = tabla.sort_values(['start_date', 'candidato'], ascending=[True, False])
        orden = {}
        for tipo in ['movie', 'ona', 'tv']:  # the last one wins: TV
            orden |= tabla[tabla['type'] == tipo].groupby('line_id')['anime_id'].agg(list).to_dict()
        return orden

    def _actualizar_fecha(self) -> None:
        """Leave out what hasn't aired yet. A server runs for days, so we check it every time."""
        hoy = pd.Timestamp.today().normalize()
        if hoy == self._hoy:
            return
        sin_estrenar = {a for a, fecha in self.fechas.items() if fecha > hoy}
        self.no_recomendables = self.extras | sin_estrenar
        self.orden = {
            linea: [a for a in ids if a not in sin_estrenar]
            for linea, ids in self._todo_el_orden.items()}
        self.secuelas = {a: ids - sin_estrenar for a, ids in self._todas_secuelas.items()}
        self.secuelas_pelicula = {a: ids & self.peliculas for a, ids in self.secuelas.items()}
        self._hoy = hoy

    def separar(self, ranking: list[int], liked: set[int], en_lista: set[int]) -> tuple[list[int], list[int]]:
        """Split a whole ranking into (continuar, descubrir).

        1 anime per saga, starting each story line at its first unseen series.
        """
        ranking = [a for a in ranking if a not in self.no_recomendables]
        continuar, descubrir = split_by_franchise(
            ranking, liked, en_lista, self.franquicias, k=len(ranking))
        return tuple(
            [saga_entry(a, self.lineas, self.orden, en_lista) for a in ids]
            for ids in (continuar, descubrir)
        )

    def solo_recientes(self, ids: list[int]) -> list[int]:
        """If the first anime to watch is older than 2021, the item-item already knows it."""
        return [a for a in ids if a in self.recientes]

    def nota_por_saga(self, entries: list[dict]) -> dict[int, int]:
        """Return the user's mean score of each saga, rounded."""
        notas = {}
        for entry in entries:
            saga, nota = self.franquicias.get(entry['node']['id']), entry['list_status']['score']
            if saga is not None and nota > 0:
                notas.setdefault(saga, []).append(nota)
        return {saga: round(sum(n) / len(n)) for saga, n in notas.items()}

    def recomendar_usuario(self, entries: list[dict]) -> tuple[list[int], list[int]]:
        """Return (continuar, descubrir): the EASE model plus the anime it doesn't know (2021+)."""
        self._actualizar_fecha()
        liked, en_lista = split_animelist(entries)
        pausados = paused_ids(entries) - self.extras
        vistos = en_lista - pending_ids(entries)
        # Main series win over extras: Kizumonogatari (2016 movies) is a prequel, not the latest entry
        principales = {a for ids in self.orden.values() for a in ids}
        ultimas = (last_seen_dates(vistos, self.franquicias, self.fechas)
                   | last_seen_dates(vistos & principales, self.franquicias, self.fechas))
        otras_versiones = {v for a in vistos for v in self.versiones.get(a, set())}
        # Sagas the user is watching now: nothing to recommend until they finish
        viendo = {self.franquicias[a] for a in watching_ids(entries) if a in self.franquicias}
        # Sagas whose latest entry is on hold: that is the one to resume
        en_pausa = {
            self.franquicias[a]: a for a in pausados
            if a in self.franquicias and a in self.fechas and self.fechas[a] == ultimas[self.franquicias[a]]
        }
        vistos_por_saga = {}
        for a in vistos - pausados:
            vistos_por_saga.setdefault(self.franquicias.get(a), set()).add(a)

        def siguiente(anime_id: int) -> int | None:
            """Next series of the saga, or the movie that continues the story before it.

            Without series left, its next direct sequel (movie, OVA or special).
            If the latest entry is on hold, that one. None while watching the saga.
            """
            saga = self.franquicias.get(anime_id)
            if saga in viendo:
                return None
            if saga in en_pausa:
                return en_pausa[saga]
            ultima = ultimas.get(saga)
            vistos_saga = vistos_por_saga.get(saga, set())
            candidato = next_in_line(anime_id, self.lineas, self.orden, self.fechas, ultima, otras_versiones)
            if candidato is None:
                candidato = next_sequel(vistos_saga, self.secuelas, self.fechas, ultima, otras_versiones)
            else:
                # Made in Abyss: movie 3 goes before the second season
                pelicula = next_sequel(
                    vistos_saga, self.secuelas_pelicula, self.fechas, ultima, otras_versiones)
                if pelicula is not None and self.fechas[pelicula] < self.fechas[candidato]:
                    candidato = pelicula
            return candidato

        def separar_usuario(ranking: list[int]) -> tuple[list[int], list[int]]:
            """Like separar(), but sagas only go forward from the latest anime seen.

            Plan to watch and on hold can continue a saga, but they are not a discovery.
            """
            ranking = [a for a in ranking if a not in self.no_recomendables]
            continuar, _ = split_by_franchise(
                ranking, liked, vistos - pausados, self.franquicias, k=len(ranking))
            _, descubrir = split_by_franchise(ranking, liked, en_lista, self.franquicias, k=len(ranking))
            siguientes = [siguiente(a) for a in continuar]
            return (
                [a for a in siguientes if a is not None],
                [saga_entry(a, self.lineas, self.orden, en_lista) for a in descubrir],
            )

        # Empty if the user only likes anime the model doesn't know (e.g. since 2021)
        conocidos = liked & set(self.modelo_usuario.item_ids)
        ranking = (
            self.modelo_usuario.recommend(conocidos, k=len(self.modelo_usuario.item_ids)) if conocidos else [])
        continuar, descubrir = separar_usuario(ranking)

        ranking_nuevos = rank_new_anime(self.modelo_contenido, self.nuevos, liked, vistos)
        continuar_nuevos, _ = separar_usuario(ranking_nuevos)
        # What MAL users recommend to fans of the liked anime: 0.67 of hits vs 0.46 by content
        _, descubrir_nuevos = separar_usuario(rank_by_votes(self.recs_usuarios, self.nuevos, liked, vistos))
        # These slots are for what EASE doesn't know: it already ranks early 2021 (e.g. Horimiya)
        descubrir_nuevos = [a for a in descubrir_nuevos if a not in self.modelo_usuario.item_pos]

        # Sagas the user rated best go first; ties follow the order of the models
        notas = self.nota_por_saga(entries)
        puestos = {}
        for lista in (continuar, continuar_nuevos):
            for puesto, a in enumerate(lista):
                puestos[a] = min(puesto, puestos.get(a, puesto))
        # The models never rank liked anime, so one on hold with a good score goes in here
        for a in liked & set(en_pausa.values()):
            if self.franquicias[a] not in viendo:
                puestos.setdefault(a, len(puestos))
        # 1 per saga: each model may continue a different line. Series and movies win over specials
        por_saga = {}
        for a in sorted(puestos, key=lambda a: (a not in principales and a not in self.peliculas, puestos[a])):
            por_saga.setdefault(self.franquicias[a], a)
        continuar = sorted(por_saga.values(), key=lambda a: (-notas[self.franquicias[a]], puestos[a]))

        return (
            merge_rankings(continuar, [], self.franquicias, n_nuevos=0),
            merge_rankings(descubrir, self.solo_recientes(descubrir_nuevos), self.franquicias),
        )

    def recomendar_pendientes(self, entries: list[dict]) -> list[int]:
        """Which new stories to start from the user's plan to watch, best first."""
        self._actualizar_fecha()
        liked, en_lista = split_animelist(entries)
        pendientes = pending_ids(entries)
        vistos = en_lista - pendientes
        disponibles = pendientes - self.no_recomendables

        conocidos = rank_pending(self.modelo_usuario, liked, disponibles)
        recien_llegados = [
            a for a in rank_by_votes(self.recs_usuarios, self.nuevos, liked, vistos)
            if a in disponibles and a not in self.modelo_usuario.item_pos
        ]
        # Each saga starts at the beginning, even if the pending one is a later season
        conocidos, recien_llegados = (
            [saga_entry(a, self.lineas, self.orden, vistos) for a in new_sagas(ranking, vistos, self.franquicias)]
            for ranking in (conocidos, recien_llegados)
        )
        return merge_rankings(conocidos, recien_llegados, self.franquicias)

    def recomendar_novedades(self, entries: list[dict], ya_salen: set[int], k: int = 5) -> list[int]:
        """New stories of the last two seasons, best first. ya_salen: shown in other sections."""
        self._actualizar_fecha()
        liked, en_lista = split_animelist(entries)
        vistos = en_lista - pending_ids(entries)

        ranking = [
            a for a in rank_by_votes(self.recs_usuarios, last_seasons(self.nuevos), liked, vistos)
            if a not in self.no_recomendables
            and a not in ya_salen
            and saga_entry(a, self.lineas, self.orden, set()) == a  # no later seasons of an older story
        ]
        return new_sagas(ranking, vistos, self.franquicias)[:k]

    def recomendar_titulo(self, anime_id: int) -> list[int]:
        """What MAL users recommend goes first; our models fill the remaining slots."""
        self._actualizar_fecha()
        elegido = {anime_id}
        _, de_usuarios = self.separar(user_recommendations(self.recs_usuarios, anime_id), elegido, elegido)

        ranking_nuevos = rank_new_anime(
            self.modelo_contenido, self.nuevos, elegido, elegido, PESO_POPULARIDAD_TITULO)
        _, relleno = self.separar(ranking_nuevos, elegido, elegido)
        relleno = self.solo_recientes(relleno)

        if anime_id in self.modelo.item_pos and anime_id in self.modelo_contenido.item_ids:
            _, parecidos = self.separar(
                rank_similar_anime(self.modelo, self.modelo_contenido, anime_id), elegido, elegido)
            relleno = merge_rankings(parecidos, relleno, self.franquicias)

        return merge_rankings(de_usuarios, relleno, self.franquicias, n_nuevos=0)

    def motivos(self, anime_id: int, liked: set[int]) -> tuple[str, list[int]] | None:
        """Why we recommend an anime: (type, liked anime). None if we don't have a good reason.

        'votes': MAL users recommend it to fans of those anime. They explain it better.
        'audience': people who liked those anime usually like this one.
        """
        votos = reasons_by_votes(self.recs_usuarios, anime_id, liked, self.franquicias)
        if votos:
            return 'votes', votos
        publico = reasons_by_audience(self.modelo_usuario, anime_id, liked, self.franquicias)
        if publico:
            return 'audience', publico
        return None

    def con_anio(self, anime_id: int) -> str:
        """Name and year, e.g. 'Sousou no Frieren (2023)'."""
        if anime_id in self.fechas:
            return f'{self.nombres[anime_id]} ({self.fechas[anime_id].year})'
        return self.nombres[anime_id]
