from __future__ import annotations

import sqlite3
from datetime import datetime

from app.core.config import DB_PATH
from app.core.content_loader import load_tasks
from app.core.models import CheckResult, Task


SCHEMA_SQL = '''
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    title TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    is_correct INTEGER NOT NULL,
    score INTEGER NOT NULL,
    query_text TEXT NOT NULL,
    error_text TEXT,
    created_at TEXT NOT NULL
);
'''


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.executescript(SCHEMA_SQL)
    return connection


def init_storage() -> None:
    with _connect():
        pass


def save_attempt(task: Task, query_text: str, result: CheckResult) -> None:
    with _connect() as connection:
        connection.execute(
            '''
            INSERT INTO attempts (
                task_id, title, topic, difficulty,
                is_correct, score, query_text, error_text, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                task.id,
                task.title,
                task.topic,
                task.difficulty,
                int(result.is_correct),
                result.score,
                query_text,
                result.user_result.error,
                datetime.utcnow().isoformat(timespec='seconds'),
            ),
        )


def get_recent_attempts(limit: int = 20) -> list[dict]:
    with _connect() as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            '''
            SELECT task_id, title, topic, difficulty, is_correct, score, error_text, created_at
            FROM attempts
            ORDER BY id DESC
            LIMIT ?
            ''',
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_attempts_for_task(task_id: str, limit: int = 10) -> list[dict]:
    with _connect() as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            '''
            SELECT title, topic, difficulty, is_correct, score, error_text, query_text, created_at
            FROM attempts
            WHERE task_id = ?
            ORDER BY id DESC
            LIMIT ?
            ''',
            (task_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def get_task_progress_map() -> dict[str, dict]:
    with _connect() as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            '''
            SELECT
                task_id,
                MAX(is_correct) AS is_solved,
                MAX(score) AS best_score,
                COUNT(*) AS attempts_count,
                MAX(created_at) AS last_attempt_at
            FROM attempts
            GROUP BY task_id
            '''
        ).fetchall()

    progress_map: dict[str, dict] = {}
    for row in rows:
        progress_map[row['task_id']] = {
            'is_solved': bool(row['is_solved']),
            'best_score': int(row['best_score'] or 0),
            'attempts_count': int(row['attempts_count'] or 0),
            'last_attempt_at': row['last_attempt_at'],
        }
    return progress_map


def get_topic_stats() -> list[dict]:
    with _connect() as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            '''
            SELECT
                topic,
                COUNT(*) AS attempts_count,
                ROUND(AVG(score), 1) AS avg_score,
                ROUND(AVG(is_correct) * 100, 1) AS success_rate
            FROM attempts
            GROUP BY topic
            ORDER BY attempts_count DESC, topic
            '''
        ).fetchall()
    return [dict(row) for row in rows]


def get_difficulty_stats() -> list[dict]:
    with _connect() as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            '''
            SELECT
                difficulty,
                COUNT(*) AS attempts_count,
                ROUND(AVG(score), 1) AS avg_score,
                ROUND(AVG(is_correct) * 100, 1) AS success_rate
            FROM attempts
            GROUP BY difficulty
            ORDER BY difficulty
            '''
        ).fetchall()
    return [dict(row) for row in rows]


def get_progress_table() -> list[dict]:
    tasks = load_tasks()
    progress_map = get_task_progress_map()

    rows: list[dict] = []
    for task in tasks:
        progress = progress_map.get(
            task.id,
            {
                'is_solved': False,
                'best_score': 0,
                'attempts_count': 0,
                'last_attempt_at': None,
            },
        )

        rows.append(
            {
                'task_id': task.id,
                'title': task.title,
                'topic': task.topic,
                'difficulty': task.difficulty,
                'is_solved': 'Да' if progress['is_solved'] else 'Нет',
                'best_score': progress['best_score'],
                'attempts_count': progress['attempts_count'],
                'last_attempt_at': progress['last_attempt_at'],
            }
        )

    rows.sort(
        key=lambda item: (
            item['is_solved'] == 'Да',
            item['difficulty'],
            item['topic'],
            item['title'],
        )
    )
    return rows


def get_overview_stats() -> dict:
    tasks = load_tasks()
    total_tasks = len(tasks)

    with _connect() as connection:
        total_attempts = connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
        solved_tasks = connection.execute(
            'SELECT COUNT(DISTINCT task_id) FROM attempts WHERE is_correct = 1'
        ).fetchone()[0]
        correct_attempts = connection.execute(
            'SELECT COUNT(*) FROM attempts WHERE is_correct = 1'
        ).fetchone()[0]
        avg_score = connection.execute(
            'SELECT ROUND(AVG(score), 1) FROM attempts'
        ).fetchone()[0]
        topics_touched = connection.execute(
            'SELECT COUNT(DISTINCT topic) FROM attempts'
        ).fetchone()[0]

    success_rate = round((correct_attempts / total_attempts) * 100, 1) if total_attempts else 0.0
    completion_rate = round((solved_tasks / total_tasks) * 100, 1) if total_tasks else 0.0

    return {
        'total_attempts': total_attempts,
        'solved_tasks': solved_tasks,
        'success_rate': success_rate,
        'topics_count': len({task.topic for task in tasks}),
        'total_tasks': total_tasks,
        'completion_rate': completion_rate,
        'avg_score': float(avg_score or 0),
        'topics_touched': int(topics_touched or 0),
    }