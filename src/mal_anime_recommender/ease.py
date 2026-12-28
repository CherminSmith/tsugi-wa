"""EASE: item-item weights that don't count the same clue twice."""

import numpy as np
from scipy.linalg import inv

def ease_weights(S: np.ndarray, popularity: np.ndarray, lam: float) -> np.ndarray:
    """Return the weights (from liked anime, to candidate) from the cosine similarity.

    lam: how much we distrust coincidences with few fans.
    """
    # Undo the cosine: G = how many fans each pair of anime shares
    raiz = np.sqrt(popularity.astype(np.float64))
    G = S * raiz[:, None]
    G *= raiz
    np.fill_diagonal(G, popularity + lam)

    P = inv(G, assume_a='pos', overwrite_a=True)
    P /=-np.diag(P) # each column by its own diagonal
    np.fill_diagonal(P, 0)
    return P.astype(np.float32)
