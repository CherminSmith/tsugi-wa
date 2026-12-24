"""Content-based recommender: genres + synopsis (TF-IDF)."""

from pathlib import Path
import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


class ContentRecommender:
    """Recommends anime with genres and synopsis similar to the ones a user liked."""

    def __init__(self, peso_generos: float=0.5) -> None:
        self.peso_generos = peso_generos
        self.F: sp.csr_matrix | None = None # one row per anime, one column per feature
        self.item_ids: np.ndarray | None = None
        self.item_pos: pd.Index | None = None


    def fit(self, anime: pd.DataFrame) -> 'ContentRecommender':
        """Build the feature matrix from a DataFrame with MAL_ID, Genres and sypnopsis."""
        generos = anime['Genres'].str.get_dummies(sep=', ').drop(columns='Unknown')
        G = normalize(sp.csr_matrix(generos.to_numpy(dtype=np.float32)), axis=1)

        texto = anime['sypnopsis'].fillna('')
        texto = texto.where(~texto.str.startswith('No synopsis'), '')
        T = TfidfVectorizer(stop_words='english', min_df=5,
                            dtype=np.float32).fit_transform(texto)

        peso_g = np.sqrt(self.peso_generos)
        peso_t = np.sqrt(1 - self.peso_generos)
        self.F = sp.hstack([peso_g * G, peso_t * T]).tocsr()

        self.item_ids = anime['MAL_ID'].to_numpy()
        self.item_pos = pd.Index(self.item_ids)
        return self

    def scores(self, vistos_usuario: set) -> pd.Series:
        """Return the similarity of every anime (anime_id -> score) to the user's profile."""
        idx = self.item_pos.get_indexer(list(vistos_usuario))
        idx = idx[idx >= 0] # ignore unknown anime (-1)

        perfil = np.asarray(self.F[idx].sum(axis=0)).ravel()
        return pd.Series(self.F @ perfil, index=self.item_ids)

    def recommend(self, vistos_usuario: set, k: int = 10) -> list:
        """Return the k anime_ids closest to the user's profile."""
        puntos = self.scores(vistos_usuario)
        puntos[puntos.index.isin(list(vistos_usuario))] = -np.inf
        top = np.argsort(puntos.to_numpy())[::-1][:k]
        return self.item_ids[top].tolist()

    def save(self, folder: Path) -> None:
         """Save the trained model to a folder."""
         folder.mkdir(parents=True, exist_ok=True)
         sp.save_npz(folder / 'features.npz', self.F )
         np.save(folder / 'item_ids.npy', self.item_ids )

    @classmethod
    def load(cls, folder: Path) -> 'ContentRecommender':
        """Load a model previously saved with save()."""
        model = cls()
        model.F = sp.load_npz(folder / 'features.npz')
        model.item_ids = np.load(folder / 'item_ids.npy')
        model.item_pos = pd.Index(model.item_ids)
        return model
