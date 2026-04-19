from __future__ import annotations

import re
from typing import Any

from sqlglot import exp, parse_one

from app.core.models import CheckResult, Task


def explain_sql_error(error_text: str | None) -> dict[str, Any] | None:
    if not error_text:
        return None

    text = error_text.strip()
    lower = text.lower()

    title = 'Ошибка выполнения SQL'
    message = 'Запрос не выполнился. Проверь синтаксис и имена таблиц или столбцов.'
    tips: list[str] = []

    if 'table with name' in lower and 'does not exist' in lower:
        match = re.search(r'table with name\s+"?([a-zA-Z_][\w]*)"?', text, re.IGNORECASE)
        table_name = match.group(1) if match else 'неизвестная_таблица'

        title = 'Не найдена таблица'
        message = (
            f'Запрос обращается к таблице `{table_name}`, но такой таблицы нет '
            'в текущем наборе учебных данных.'
        )
        tips = [
            'Проверь имя таблицы в FROM или JOIN.',
            'Посмотри схему задачи: названия таблиц указаны в блоке "Показать схему и данные".',
            'Если используешь алиасы, убедись, что сама таблица названа правильно.',
        ]

    elif (
        ('referenced column' in lower and 'not found' in lower)
        or ('column' in lower and 'does not exist' in lower)
    ):
        match = re.search(r'column\s+"?([a-zA-Z_][\w]*)"?', text, re.IGNORECASE)
        column_name = match.group(1) if match else 'неизвестный_столбец'

        title = 'Не найден столбец'
        message = (
            f'Запрос обращается к столбцу `{column_name}`, но такого столбца нет '
            'в текущих таблицах или он указан с ошибкой.'
        )
        tips = [
            'Проверь имя столбца в SELECT, WHERE, ORDER BY, GROUP BY или JOIN.',
            'Если столбец находится в другой таблице, укажи правильный алиас, например `e.name`.',
            'Сверь названия столбцов со схемой задачи.',
        ]

    elif 'must appear in the group by clause' in lower:
        title = 'Проблема с GROUP BY'
        message = (
            'В запросе есть агрегатные функции, но не все обычные столбцы добавлены в GROUP BY.'
        )
        tips = [
            'Если ты используешь AVG, COUNT, SUM и другие агрегаты, все неагрегированные поля нужно перечислить в GROUP BY.',
            'Проверь столбцы в SELECT: либо агрегируй их, либо добавь в GROUP BY.',
        ]

    elif 'syntax error' in lower or 'parser error' in lower:
        token_match = re.search(r'syntax error at or near "?([^"\n]+)"?', text, re.IGNORECASE)
        token = token_match.group(1) if token_match else None

        title = 'Синтаксическая ошибка'
        if token:
            message = f'SQL содержит синтаксическую ошибку рядом с `{token}`.'
        else:
            message = 'SQL содержит синтаксическую ошибку.'
        tips = [
            'Проверь запятые между столбцами.',
            'Проверь порядок частей запроса: SELECT → FROM → WHERE → GROUP BY → HAVING → ORDER BY.',
            'Убедись, что все скобки и кавычки закрыты.',
        ]

    elif 'ambiguous' in lower and 'column' in lower:
        title = 'Неоднозначный столбец'
        message = (
            'Один и тот же столбец встречается в нескольких таблицах, поэтому SQL не понимает, какой именно использовать.'
        )
        tips = [
            'Укажи алиас таблицы перед столбцом, например `e.id` или `d.id`.',
            'Особенно это важно в JOIN-запросах.',
        ]

    elif 'no function matches' in lower or 'cannot compare' in lower:
        title = 'Неподходящие типы данных'
        message = (
            'В запросе сравниваются или передаются в функцию значения неподходящих типов.'
        )
        tips = [
            'Проверь, не сравниваешь ли текст с числом.',
            'Проверь аргументы функций и выражений.',
        ]

    return {
        'title': title,
        'message': message,
        'tips': tips,
        'raw_error': text,
    }


def _safe_parse(sql: str):
    try:
        return parse_one(sql)
    except Exception:
        return None


def generate_task_recommendations(
    task: Task,
    user_sql: str,
    result: CheckResult,
) -> list[str]:
    recommendations: list[str] = []

    tree = _safe_parse(user_sql)
    upper_sql = user_sql.upper()

    has_order_by = bool(tree.find(exp.Order)) if tree else False
    has_group_by = bool(tree.find(exp.Group)) if tree else False
    has_having = bool(tree.find(exp.Having)) if tree else False
    has_join = bool(tree.find(exp.Join)) if tree else False
    has_where = bool(tree.find(exp.Where)) if tree else False
    has_cte = bool(tree.find(exp.With)) if tree else False
    has_window = bool(tree.find(exp.Window)) if tree else False
    has_exists = bool(tree.find(exp.Exists)) if tree else False
    has_distinct = bool(tree.find(exp.Distinct)) if tree else False

    if task.check.ordered and not has_order_by and result.user_result.success:
        recommendations.append(
            'Для этой задачи важен устойчивый порядок строк. Добавь `ORDER BY`.'
        )

    if task.topic == 'group_by' and not has_group_by:
        recommendations.append(
            'В этой задаче нужен `GROUP BY`, потому что требуется группировка данных.'
        )

    if task.topic == 'having' and not has_group_by:
        recommendations.append(
            'Сначала сгруппируй данные через `GROUP BY`, а затем фильтруй группы.'
        )

    if task.topic == 'having' and not has_having:
        recommendations.append(
            'Для фильтрации уже сгруппированных результатов здесь нужен `HAVING`.'
        )

    if task.topic == 'joins' and not has_join:
        recommendations.append(
            'Эта задача рассчитана на соединение таблиц. Используй `JOIN`.'
        )

    if task.topic == 'where' and not has_where:
        recommendations.append(
            'Похоже, здесь нужна фильтрация строк через `WHERE`.'
        )

    if task.topic == 'cte' and not has_cte:
        recommendations.append(
            'Попробуй оформить промежуточный результат через `WITH` (CTE).'
        )

    if task.topic == 'window_functions' and not has_window:
        recommendations.append(
            'В этой задаче ожидается оконная функция с `OVER (...)`.'
        )

    if task.topic == 'exists' and not has_exists:
        recommendations.append(
            'Здесь удобно использовать `EXISTS`, чтобы проверить наличие связанных строк.'
        )

    if has_distinct and task.topic not in {'select'}:
        recommendations.append(
            '`DISTINCT` может скрывать логическую ошибку в `JOIN` или фильтрации. Проверь, нужен ли он действительно.'
        )

    mismatch_text = ' '.join(result.mismatch_details)

    if 'Не совпадают столбцы' in mismatch_text:
        recommendations.append(
            'Проверь состав и порядок столбцов в `SELECT`: они должны соответствовать условию задачи.'
        )

    if (
        'Не совпадает количество строк' in mismatch_text
        or 'Отсутствуют ожидаемые строки' in mismatch_text
        or 'Есть лишние строки' in mismatch_text
    ):
        recommendations.append(
            'Проверь условия в `WHERE`, связь таблиц в `JOIN` и возможные дубликаты.'
        )

    if 'Первая разница в строке' in mismatch_text and task.check.ordered and not has_order_by:
        recommendations.append(
            'Похоже, данные совпадают не по порядку. Добавь точный `ORDER BY`.'
        )

    if not result.user_result.success and 'GROUP BY' in upper_sql and 'HAVING' not in upper_sql and task.topic == 'having':
        recommendations.append(
            'Если фильтруешь агрегаты после группировки, используй `HAVING`, а не `WHERE`.'
        )

    # убираем дубликаты, сохраняя порядок
    unique_recommendations: list[str] = []
    seen = set()
    for item in recommendations:
        if item not in seen:
            unique_recommendations.append(item)
            seen.add(item)

    return unique_recommendations