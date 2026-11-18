"""Umabot: a screen-reading bot for Umamusume: Pretty Derby (Steam, Global)."""

import os

# One BLAS thread (ADR 0007, golden round 2). The bot's numpy matrix products are small (the glyph matcher's, ~1-2
# MFLOP each); OpenBLAS's thread team made each one 10-100x slower while the game and ONNX Runtime held the cores.
# OpenBLAS reads this when numpy loads, so it is set here, before anything imports numpy; an explicit setting wins.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

__version__ = "0.2.1"
