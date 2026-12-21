"""Item-item collaborative filtering with cosine similarity."""

from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.preprocessing import normalize


class ItemItemRecommender:
    """Recommends anime similar to the ones a user liked.

    Two anime are similar when the same users liked both (cosine similarity
    between their columns in the user x anime matrix).
    """

    def __init__(self) -> None:
        self.S: np.ndarray | None = None          # similarity matrix (n_items x n_items)
        self.item_ids: np.ndarray | None = None   # position -> MAL anime_id
        self.item_pos: pd.Index | None = None     # MAL anime_id -> position

    def fit(self, train: pd.DataFrame) -> "ItemItemRecommender":
        """Build the similarity matrix from a DataFrame of positives (user_id, anime_id)."""
        user_codes, user_ids = pd.factorize(train["user_id"])
        item_codes, item_ids = pd.factorize(train["anime_id"])

        X = sp.csr_matrix(
            (np.ones(len(train), dtype=np.float32), (user_codes, item_codes)),
            shape=(len(user_ids), len(item_ids)),
        )
        Xn = normalize(X, axis=0)
        S = (Xn.T @ Xn).toarray()
        np.fill_diagonal(S, 0)

        self.S = S
        self.item_ids = np.asarray(item_ids)
        self.item_pos = pd.Index(item_ids)
        return self

    def recommend(self, vistos_usuario: set, k: int = 10) -> list:
        """Return the k anime_ids most similar to the ones the user liked."""
        idx = self.item_pos.get_indexer(list(vistos_usuario))
        idx = idx[idx >= 0]  # ignore anime the model doesn't know (-1)

        scores = self.S[idx].sum(axis=0)
        scores[idx] = -np.inf
        top = np.argsort(scores)[::-1][:k]
        return self.item_ids[top].tolist()

    def save(self, folder: Path) -> None:
        """Save the trained model to a folder."""
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "similarity.npy", self.S)
        np.save(folder / "item_ids.npy", self.item_ids)

    @classmethod
    def load(cls, folder: Path) -> "ItemItemRecommender":
        """Load a model previously saved with save()."""
        model = cls()
        model.S = np.load(folder / "similarity.npy")
        model.item_ids = np.load(folder / "item_ids.npy")
        model.item_pos = pd.Index(model.item_ids)
        return model
