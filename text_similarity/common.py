"""
Shared helpers for the text-similarity diffusion experiment.

The script reads the project SQLite database at the path given by the
TWEETS_DB_PATH environment variable, defaulting to ./tweets.db.

Unit of analysis: in-network panel-to-panel reply+quote engagement edges where
both source and target tweets are coded with non-null primary_frame.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

def _resolve_db_path() -> str:
    env = os.environ.get("TWEETS_DB_PATH")
    if env:
        return env
    here = Path(__file__).parent
    candidates = [here / "tweets.db", here.parent / "tweets.db", Path("./tweets.db")]
    for c in candidates:
        if c.exists():
            return str(c)
    return str(candidates[0])  

DB_PATH = _resolve_db_path()
OUT_DIR = Path(__file__).parent / "outputs"
OUT_DIR.mkdir(exist_ok=True)


@contextmanager
def db():
    """Read-only SQLite connection to the project database."""
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        yield con
    finally:
        con.close()


ENGAGEMENT_BOTH_FRAMED_WHERE = """
    a1.is_in_panel_v31 = 1
    AND a2.is_in_panel_v31 = 1
    AND e.edge_type IN ('reply', 'quote')
    AND fc1.primary_frame IS NOT NULL
    AND fc2.primary_frame IS NOT NULL
"""


def setup_matplotlib():
    """Standard matplotlib configuration for academic figures."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
        "font.family": "serif",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
    })
    return plt
