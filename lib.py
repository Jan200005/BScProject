"""
lib.py
======
Shared helpers for every analysis phase in this repo. Lives at the repo root;
each phase's scripts import from it via `sys.path` set up at the top of the
script:

    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from lib import db, FRAMES_ORDERED, ...

Defines: paths, the canonical universe filter, the canonical edge-frame query,
frame labels and clusters, the event timeline, database access helper,
findings-markdown helpers, and matplotlib styling.
"""
from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent
DB_PATH = REPO_ROOT / "tweets.db"


def phase_output_dir(script_file: str) -> Path:
    """Return (and create) the output/ folder for the calling script's phase."""
    out = Path(script_file).resolve().parent / "output"
    out.mkdir(parents=True, exist_ok=True)
    return out


def phase_findings_path(script_file: str) -> Path:
    return phase_output_dir(script_file) / "findings.md"


# ---------------------------------------------------------------------------
# Canonical analytical universe. Used by every script that pulls from tweets.db.
# Change here and everything downstream stays consistent.
# ---------------------------------------------------------------------------
UNIVERSE_WHERE = """
    a.is_in_panel_v31 = 1
    AND t.is_retweet = 0
    AND t.created_at >= '2022-01-01'
    AND t.created_at <  '2026-05-01'
"""


# ---------------------------------------------------------------------------
# Canonical edge-frame query (§4.5).
#
# Unit of analysis: in-network panel-to-panel direct engagement edges. Reply
# or quote tweets where both source and target authors are in the v3.1 panel
# and both tweets carry a non-null primary frame.
#
# IMPORTANT: there is no source_user != target_user restriction. Self-replies
# and thread continuations are included. This is what produces the thesis's
# n = 1,864 figure (1,267 replies + 597 quotes).
# ---------------------------------------------------------------------------
EDGE_FRAME_QUERY = """
    SELECT
        e.edge_type,
        e.source_user, a1.panel_country AS source_country,
        e.target_user, a2.panel_country AS target_country,
        e.source_created_at, e.target_created_at,
        e.lag_seconds,
        fc1.primary_frame AS source_frame,
        fc2.primary_frame AS target_frame,
        fc1.secondary_frames AS source_secondaries,
        fc2.secondary_frames AS target_secondaries,
        e.source_tweet_id, e.target_tweet_id
    FROM edges e
    JOIN authors a1 ON e.source_user_id = a1.user_id AND a1.is_in_panel_v31=1
    JOIN authors a2 ON LOWER(e.target_user) = LOWER(a2.username) AND a2.is_in_panel_v31=1
    JOIN frame_codes fc1 ON fc1.tweet_id = e.source_tweet_id AND fc1.error IS NULL
    JOIN frame_codes fc2 ON fc2.tweet_id = e.target_tweet_id AND fc2.error IS NULL
    WHERE e.edge_type IN ('quote', 'reply')
      AND fc1.primary_frame IS NOT NULL
      AND fc2.primary_frame IS NOT NULL
"""


# ---------------------------------------------------------------------------
# Frames
# ---------------------------------------------------------------------------
FRAMES_ORDERED = [f"F{i:02d}" for i in range(1, 20)]

FRAME_LABELS = {
    "F01": "F01 Replacement", "F02": "F02 Migration burden", "F03": "F03 Migration crime",
    "F04": "F04 Islam threat", "F05": "F05 Sovereignty", "F06": "F06 Patriotism",
    "F07": "F07 Anti-elite", "F08": "F08 Anti-media", "F09": "F09 NGO/Soros",
    "F10": "F10 Anti-woke", "F11": "F11 Climate-as-warfare", "F12": "F12 Family",
    "F13": "F13 Free speech", "F14": "F14 Ukraine/NATO", "F15": "F15 Foreign allies",
    "F16": "F16 Russia/China", "F17": "F17 Mobilization", "F18": "F18 Victory",
    "F19": "F19 Israel-Iran",
}

FRAME_CLUSTERS = {
    "Sovereignty/Nation": ["F01", "F02", "F03", "F04", "F05", "F06"],
    "Elite/System":       ["F07", "F08", "F09"],
    "Ideology/Culture":   ["F10", "F12", "F13"],
    "Climate":            ["F11"],
    "Geopolitics":        ["F14", "F15", "F16", "F19"],
    "Mobilization":       ["F17", "F18"],
}


# ---------------------------------------------------------------------------
# Event timeline used by 05_case_studies/01_event_case_studies.py.
# (event_id, anchor_date, label, focal_frame, days_before, days_after)
# ---------------------------------------------------------------------------
EVENTS = [
    ("solingen",   "2024-08-23", "Solingen knife attack",  "F03", 14, 30),
    ("trump_win",  "2024-11-06", "Trump wins US election", "F15", 14, 30),
]


# ---------------------------------------------------------------------------
# Database access
# ---------------------------------------------------------------------------
@contextmanager
def db():
    """Read-only connection to tweets.db."""
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"tweets.db not found at {DB_PATH}. "
            f"Place the database file at the repo root."
        )
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        yield con
    finally:
        con.close()


def country_panel_sizes() -> dict[str, int]:
    """How many v3.1 panel members per country."""
    with db() as con:
        rows = con.execute("""
            SELECT panel_country, COUNT(*) FROM authors
            WHERE is_in_panel_v31 = 1 AND panel_country IS NOT NULL
            GROUP BY panel_country
        """).fetchall()
    return dict(rows)


# ---------------------------------------------------------------------------
# Findings markdown
# ---------------------------------------------------------------------------
def reset_findings(script_file: str) -> None:
    """Delete the phase's findings.md so a fresh run_all starts clean."""
    path = phase_findings_path(script_file)
    if path.exists():
        path.unlink()


def append_finding(script_file: str, header: str, section_title: str, body: str) -> None:
    """Append a section to the phase's findings.md (creates the file if missing).

    The first call writes the `header` as the file's H1 title. Subsequent calls
    only append the section.
    """
    path = phase_findings_path(script_file)
    new = not path.exists()
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write(f"# {header}\n\n"
                    f"Auto-generated by the scripts in this directory; "
                    f"re-running the scripts rewrites this file from scratch.\n\n")
        f.write(f"## {section_title}\n\n{body.strip()}\n\n")


# ---------------------------------------------------------------------------
# Matplotlib styling
# ---------------------------------------------------------------------------
def setup_matplotlib():
    """Consistent chart styling across the repo."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
    })
    return plt
