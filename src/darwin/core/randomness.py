"""Independent reproducible generators."""

import random

import numpy as np


def seeded_generators(seed: int):
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**32:
        raise ValueError("invalid seed")
    return random.Random(seed), np.random.default_rng(seed)
