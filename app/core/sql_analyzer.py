
from __future__ import annotations

from typing import List

from sqlglot import exp, parse_one

from app.core.models import Task



def analyze_sql(sql: str, task: Task | None = None) -> list[str]:
    hints: List[str] = []

    try:
        tree = parse_one(sql, read='duckdb')
    except Exception as error:
        return [f'Не удалось разобрать SQL для AST-анализа: {error}']

    selects = list(tree.find_all(exp.Select))
    joins = list(tree.find_all(exp.Join))
    order_bys = list(tree.find_all(exp.Order))
    distincts = list(tree.find_all(exp.Distinct))
    group_bys = list(tree.find_all(exp.Group))
    havings = list(tree.find_all(exp.Having))
    ctes = list(tree.find_all(exp.CTE))
    windows = list(tree.find_all(exp.Window))
    subqueries = list(tree.find_all(exp.Subquery))

    for select in selects:
        for projection in select.expressions:
            if isinstance(projection, exp.Star) or projection.find(exp.Star):
                hints.append('Лучше не использовать SELECT * в учебных задачах: перечисляй нужные поля явно.')
                break

    if distincts:
        hints.append('Проверь, нужен ли DISTINCT: иногда он скрывает ошибку в JOIN или логике запроса.')

    if len(joins) >= 3:
        hints.append('Запрос использует несколько JOIN: проверь читаемость и необходимость каждого соединения.')

    if task and task.check.ordered and not order_bys:
        hints.append('В этой задаче важен порядок строк. Скорее всего нужен ORDER BY.')

    if task and task.topic == 'group_by' and not group_bys:
        hints.append('Для этой задачи почти наверняка нужен GROUP BY.')

    if task and task.topic == 'having' and not havings:
        hints.append('Сначала группировка, потом HAVING: проверь фильтрацию агрегатов.')

    if task and task.topic == 'cte' and not ctes:
        hints.append('Попробуй решить задачу через WITH ... AS (...).')

    if task and task.topic == 'window_functions' and not windows:
        hints.append('Для этой задачи ожидается оконная функция OVER (...).')

    if task and task.topic == 'subquery' and not subqueries:
        hints.append('Подумай, не нужен ли здесь вложенный SELECT.')

    if not hints:
        hints.append('Структура запроса выглядит нормально. Теперь смотри на результат и план выполнения.')

    return hints
