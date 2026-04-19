from __future__ import annotations

from app.core.models import CheckResult, Task
from app.core.sql_analyzer import analyze_sql
from app.core.sql_checker import check_solution
from app.core.sql_explainer import explain_sql_error, generate_task_recommendations
from app.core.sql_linter import lint_sql
from app.core.sql_topic_mistakes import get_topic_learning_warnings


def build_feedback(task: Task, user_sql: str) -> CheckResult:
    result = check_solution(task, user_sql)
    result.analyzer_hints = analyze_sql(user_sql, task)
    result.lint_issues = lint_sql(user_sql)

    friendly_error = None
    if not result.user_result.success:
        friendly_error = explain_sql_error(result.user_result.error)

    result.metadata['friendly_error'] = friendly_error
    result.metadata['recommendations'] = generate_task_recommendations(task, user_sql, result)
    result.metadata['topic_learning_warnings'] = get_topic_learning_warnings(task, user_sql, result)

    score = result.score

    if result.is_correct:
        score = max(70, score - len(result.lint_issues) * 4)
    elif result.user_result.success:
        score = max(5, score - len(result.lint_issues) * 2)

    result.score = int(score)
    return result