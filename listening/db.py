"""SQLite storage for consent records and similarity ratings."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS participants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    age INTEGER NOT NULL,
    music_years REAL NOT NULL,
    mixing_years REAL NOT NULL,
    jazz_listening TEXT NOT NULL,
    hearing TEXT NOT NULL,
    playback TEXT NOT NULL,
    participant_code TEXT NOT NULL DEFAULT '',
    comprehension_passed INTEGER NOT NULL DEFAULT 0,
    finished INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS trials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    participant_id INTEGER NOT NULL,
    trial_index INTEGER NOT NULL,
    sum_file TEXT NOT NULL,
    x_file TEXT NOT NULL,
    x_condition TEXT NOT NULL,
    y_file TEXT NOT NULL,
    y_condition TEXT NOT NULL,
    similarity_overall INTEGER,
    similarity_tonal INTEGER,
    similarity_dynamics INTEGER,
    similarity_space INTEGER,
    attribution TEXT,
    comment TEXT NOT NULL DEFAULT '',
    submitted_at TEXT,
    UNIQUE(participant_id, trial_index),
    FOREIGN KEY(participant_id) REFERENCES participants(id)
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db(path: Path) -> None:
    with connect(path) as connection:
        connection.executescript(SCHEMA)


def create_participant(path: Path, fields: dict[str, object]) -> int:
    with connect(path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO participants (
                age, music_years, mixing_years, jazz_listening, hearing, playback, participant_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fields["age"],
                fields["music_years"],
                fields["mixing_years"],
                fields["jazz_listening"],
                fields["hearing"],
                fields["playback"],
                fields["participant_code"],
            ),
        )
        return int(cursor.lastrowid)


def mark_comprehension(path: Path, participant_id: int) -> None:
    with connect(path) as connection:
        connection.execute(
            "UPDATE participants SET comprehension_passed = 1 WHERE id = ?",
            (participant_id,),
        )


def participant(path: Path, participant_id: int) -> sqlite3.Row | None:
    with connect(path) as connection:
        return connection.execute(
            "SELECT * FROM participants WHERE id = ?",
            (participant_id,),
        ).fetchone()


def insert_plan(path: Path, participant_id: int, plans: list[object]) -> None:
    with connect(path) as connection:
        existing = connection.execute(
            "SELECT COUNT(*) AS n FROM trials WHERE participant_id = ?",
            (participant_id,),
        ).fetchone()
        if existing["n"]:
            return
        connection.executemany(
            """
            INSERT INTO trials (
                participant_id, trial_index, sum_file, x_file, x_condition, y_file, y_condition
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    participant_id,
                    plan.trial_index,
                    plan.sum_file,
                    plan.x_file,
                    plan.x_condition,
                    plan.y_file,
                    plan.y_condition,
                )
                for plan in plans
            ],
        )


def trial(path: Path, participant_id: int, trial_index: int) -> sqlite3.Row | None:
    with connect(path) as connection:
        return connection.execute(
            "SELECT * FROM trials WHERE participant_id = ? AND trial_index = ?",
            (participant_id, trial_index),
        ).fetchone()


def save_response(path: Path, participant_id: int, trial_index: int, fields: dict[str, object]) -> None:
    with connect(path) as connection:
        connection.execute(
            """
            UPDATE trials
            SET similarity_overall = ?,
                similarity_tonal = ?,
                similarity_dynamics = ?,
                similarity_space = ?,
                attribution = ?,
                comment = ?,
                submitted_at = CURRENT_TIMESTAMP
            WHERE participant_id = ? AND trial_index = ? AND submitted_at IS NULL
            """,
            (
                fields["similarity_overall"],
                fields["similarity_tonal"],
                fields["similarity_dynamics"],
                fields["similarity_space"],
                fields["attribution"],
                fields["comment"],
                participant_id,
                trial_index,
            ),
        )
        remaining = connection.execute(
            """
            SELECT COUNT(*) AS n FROM trials
            WHERE participant_id = ? AND submitted_at IS NULL
            """,
            (participant_id,),
        ).fetchone()
        if remaining["n"] == 0:
            connection.execute(
                "UPDATE participants SET finished = 1 WHERE id = ?",
                (participant_id,),
            )


def export_rows(path: Path) -> list[sqlite3.Row]:
    with connect(path) as connection:
        return connection.execute(
            """
            SELECT
                p.id AS participant_id,
                p.created_at,
                p.age,
                p.music_years,
                p.mixing_years,
                p.jazz_listening,
                p.hearing,
                p.playback,
                p.participant_code,
                p.finished,
                t.trial_index,
                t.sum_file,
                t.x_file,
                t.x_condition,
                t.y_file,
                t.y_condition,
                t.similarity_overall,
                t.similarity_tonal,
                t.similarity_dynamics,
                t.similarity_space,
                t.attribution,
                t.comment,
                t.submitted_at
            FROM trials t
            JOIN participants p ON p.id = t.participant_id
            ORDER BY p.id, t.trial_index
            """
        ).fetchall()
