"""Copy the two big models in half precision (float16): half the size and half the memory.

The Dockerfile uses it. Usage: python scripts/shrink_models.py <artifacts> <output>
"""

import shutil
import sys
from pathlib import Path

import numpy as np

MODELS = ['ease', 'item_item_full']


def main(artifacts: Path, output: Path) -> None:
    for name in MODELS:
        (output/name).mkdir(parents=True, exist_ok=True)
        S = np.load(artifacts/name/'similarity.npy', mmap_mode='r')
        np.save(output/name/'similarity.npy', S.astype(np.float16))
        for other in ['item_ids.npy', 'popularity.npy']:
            shutil.copy(artifacts/name/other, output/name/other)


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
