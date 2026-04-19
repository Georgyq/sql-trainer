from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.core.config import LESSONS_DIR, TASKS_DIR
from app.core.models import Lesson, Task


def _iter_yaml_files(directory: Path) -> list[Path]:
    return sorted(directory.rglob('*.yaml'))


def _normalize_string_list(values: list[Any] | None) -> list[str]:
    normalized: list[str] = []

    for item in values or []:
        if isinstance(item, str):
            normalized.append(item)
        elif isinstance(item, dict):
            parts = [f'{key}: {value}' for key, value in item.items()]
            normalized.append('; '.join(parts))
        else:
            normalized.append(str(item))

    return normalized


def _normalize_int_list(values: list[Any] | None) -> list[int]:
    normalized: list[int] = []
    for item in values or []:
        try:
            normalized.append(int(item))
        except Exception:
            continue
    return normalized


def _normalize_task_data(data: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(data)
    normalized['hints'] = _normalize_string_list(normalized.get('hints', []))
    return normalized


def _normalize_example(example: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(example)
    normalized['key_points'] = _normalize_string_list(normalized.get('key_points', []))
    return normalized


def _normalize_section(section: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(section)
    normalized['important_points'] = _normalize_string_list(normalized.get('important_points', []))
    normalized['pitfalls'] = _normalize_string_list(normalized.get('pitfalls', []))
    normalized['checklist'] = _normalize_string_list(normalized.get('checklist', []))

    raw_examples = normalized.get('examples', []) or []
    normalized['examples'] = [
        _normalize_example(example) if isinstance(example, dict) else example
        for example in raw_examples
    ]
    return normalized


def _normalize_quiz_question(question: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(question)
    normalized['options'] = _normalize_string_list(normalized.get('options', []))
    normalized['correct_answers'] = _normalize_int_list(normalized.get('correct_answers', []))
    return normalized


def _normalize_lesson_data(data: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(data)

    normalized['learning_goals'] = _normalize_string_list(normalized.get('learning_goals', []))
    normalized['quick_reference'] = _normalize_string_list(normalized.get('quick_reference', []))
    normalized['common_mistakes'] = _normalize_string_list(normalized.get('common_mistakes', []))
    normalized['interview_notes'] = _normalize_string_list(normalized.get('interview_notes', []))

    raw_sections = normalized.get('sections', []) or []
    normalized['sections'] = [
        _normalize_section(section) if isinstance(section, dict) else section
        for section in raw_sections
    ]

    raw_examples = normalized.get('examples', []) or []
    normalized['examples'] = [
        _normalize_example(example) if isinstance(example, dict) else example
        for example in raw_examples
    ]

    raw_quiz = normalized.get('quiz', []) or []
    normalized['quiz'] = [
        _normalize_quiz_question(question) if isinstance(question, dict) else question
        for question in raw_quiz
    ]

    return normalized


@lru_cache(maxsize=1)
def load_tasks() -> list[Task]:
    tasks: list[Task] = []
    for path in _iter_yaml_files(TASKS_DIR):
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
        data = _normalize_task_data(data)
        tasks.append(Task(**data))
    return tasks


@lru_cache(maxsize=1)
def load_lessons() -> list[Lesson]:
    lessons: list[Lesson] = []
    for path in _iter_yaml_files(LESSONS_DIR):
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
        data = _normalize_lesson_data(data)
        lessons.append(Lesson(**data))
    return lessons


def get_task_by_id(task_id: str) -> Task | None:
    return next((task for task in load_tasks() if task.id == task_id), None)


def get_topics() -> list[str]:
    return sorted({task.topic for task in load_tasks()})