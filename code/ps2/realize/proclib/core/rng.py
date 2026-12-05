import hashlib

import numpy as np


def rng(cat: str, seed: int) -> np.random.Generator:
    return np.random.default_rng(int(hashlib.sha1(f"{cat}:{int(seed)}".encode()).hexdigest()[:8], 16))
