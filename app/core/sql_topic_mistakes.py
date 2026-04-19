from __future__ import annotations

import re
from typing import Any

from sqlglot import exp, parse_one

from app.core.models import CheckResult, Task


AGG_PATTERN = re.compile(r'\b(COUNT|SUM|AVG|MIN|MAX)\s*\(', re.IGNORECASE)
WINDOW_FUNC_PATTERN = re.compile(
    r'\b(ROW_NUMBER|RANK|DENSE_RANK|LAG|LEAD|SUM|AVG|COUNT|MIN|MAX)\s*\(',
    re.IGNORECASE,
)


def _safe_parse(sql: str):
    try:
        return parse_one(sql)
    except Exception:
        return None


def _has_aggregate(sql: str) -> bool:
    return bool(AGG_PATTERN.search(sql))


def _has_window_function(sql: str) -> bool:
    return bool(re.search(r'\bOVER\s*\(', sql, re.IGNORECASE))


def _has_distinct(sql: str) -> bool:
    return bool(re.search(r'\bDISTINCT\b', sql, re.IGNORECASE))


def _where_contains_aggregate(sql: str) -> bool:
    where_match = re.search(
        r'\bWHERE\b(?P<body>.*?)(\bGROUP\s+BY\b|\bHAVING\b|\bORDER\s+BY\b|$)',
        sql,
        re.IGNORECASE | re.DOTALL,
    )
    if not where_match:
        return False
    return _has_aggregate(where_match.group('body'))


def _get_select_expressions(tree) -> list[Any]:
    if tree is None:
        return []
    select_node = tree.find(exp.Select)
    if not select_node:
        return []
    return list(getattr(select_node, 'expressions', []) or [])


def _expression_has_aggregate(expression: Any) -> bool:
    try:
        return next(expression.find_all(exp.AggFunc), None) is not None
    except Exception:
        return False


def _expression_is_plain_column(expression: Any) -> bool:
    if expression is None:
        return False
    if isinstance(expression, exp.Column):
        return True

    try:
        if isinstance(expression, exp.Alias):
            return isinstance(expression.this, exp.Column)
    except Exception:
        return False

    return False


def _has_join_without_condition(tree) -> bool:
    if tree is None:
        return False

    for join in tree.find_all(exp.Join):
        on_expr = join.args.get('on')
        using_expr = join.args.get('using')
        kind = str(join.args.get('kind') or '').upper()

        if kind == 'CROSS':
            continue

        if on_expr is None and using_expr is None:
            return True

    return False


def _window_has_partition(tree) -> bool:
    if tree is None:
        return False

    for window in tree.find_all(exp.Window):
        partition = window.args.get('partition_by')
        if partition:
            return True
    return False


def _window_has_order(tree) -> bool:
    if tree is None:
        return False

    for window in tree.find_all(exp.Window):
        order = window.args.get('order')
        if order:
            return True
    return False


def get_topic_learning_warnings(
    task: Task,
    user_sql: str,
    result: CheckResult,
) -> list[dict[str, Any]]:
    tree = _safe_parse(user_sql)
    upper_sql = user_sql.upper()

    has_join = bool(tree.find(exp.Join)) if tree else False
    has_group_by = bool(tree.find(exp.Group)) if tree else False
    has_having = bool(tree.find(exp.Having)) if tree else False
    has_where = bool(tree.find(exp.Where)) if tree else False
    has_cte = bool(tree.find(exp.With)) if tree else False
    has_window = _has_window_function(user_sql)
    has_distinct = _has_distinct(user_sql)
    has_aggregate = _has_aggregate(user_sql)

    mismatch_text = ' '.join(result.mismatch_details)

    warnings: list[dict[str, Any]] = []

    def add_warning(title: str, why: str, fix: list[str], example: str | None = None) -> None:
        warnings.append(
            {
                'title': title,
                'why': why,
                'fix': fix,
                'example': example,
            }
        )

    if task.topic == 'joins':
        if not has_join:
            add_warning(
                title='Запрос не соединяет таблицы',
                why='Для задачи по JOIN обычно нужно связать две таблицы, иначе часть нужных данных просто недоступна.',
                fix=[
                    'Добавь JOIN между таблицами.',
                    'Проверь, какие поля связывают таблицы: обычно внешний ключ и первичный ключ.',
                    'После JOIN укажи условие через ON.',
                ],
                example='SELECT e.name, d.title FROM employees e JOIN departments d ON e.department_id = d.id;',
            )

        if _has_join_without_condition(tree):
            add_warning(
                title='JOIN без условия ON',
                why='Если соединить таблицы без ON, можно получить декартово произведение и огромное число лишних строк.',
                fix=[
                    'После JOIN обязательно укажи ON.',
                    'Проверь, что связываешь правильные поля, например e.department_id = d.id.',
                ],
                example='... JOIN departments d ON e.department_id = d.id',
            )

        if has_join and (
            'Есть лишние строки' in mismatch_text
            or 'Не совпадает количество строк' in mismatch_text
            or 'Отсутствуют ожидаемые строки' in mismatch_text
        ):
            add_warning(
                title='Возможна ошибка в условии соединения',
                why='Для JOIN одна из самых частых учебных ошибок — неверная связь таблиц, из-за чего появляются дубликаты или пропадают строки.',
                fix=[
                    'Проверь поля в ON.',
                    'Убедись, что соединяешь id с внешним ключом, а не два несвязанных столбца.',
                    'Посмотри, не нужен ли другой тип соединения: INNER JOIN или LEFT JOIN.',
                ],
            )

        if has_distinct:
            add_warning(
                title='DISTINCT может скрывать ошибку JOIN',
                why='Новички часто добавляют DISTINCT, чтобы убрать дубликаты, хотя дубликаты появились из-за неправильного JOIN.',
                fix=[
                    'Сначала проверь условие ON.',
                    'Убедись, что каждая строка соединяется корректно.',
                    'Используй DISTINCT только когда он действительно нужен по смыслу задачи.',
                ],
            )

    if task.topic == 'group_by':
        if has_aggregate and not has_group_by:
            add_warning(
                title='Есть агрегаты, но нет GROUP BY',
                why='Если запрос должен считать показатели по группам, одних COUNT/AVG/SUM недостаточно — нужна группировка.',
                fix=[
                    'Добавь GROUP BY по полям, по которым нужно собрать группы.',
                    'Проверь, какие обычные столбцы ты выводишь рядом с агрегатами.',
                ],
                example='SELECT department_id, AVG(salary) FROM employees GROUP BY department_id;',
            )

        select_expressions = _get_select_expressions(tree)
        plain_columns = [expr for expr in select_expressions if _expression_is_plain_column(expr)]
        aggregate_columns = [expr for expr in select_expressions if _expression_has_aggregate(expr)]

        if has_group_by and plain_columns and aggregate_columns and 'Не совпадают столбцы' in mismatch_text:
            add_warning(
                title='Проверь, какие поля выводятся рядом с агрегатами',
                why='Частая учебная ошибка — вывести лишний столбец, который не соответствует логике группировки.',
                fix=[
                    'Оставь в SELECT только поля группировки и агрегаты.',
                    'Проверь, что каждая колонка в SELECT либо агрегирована, либо участвует в GROUP BY.',
                ],
            )

        if has_distinct and has_group_by:
            add_warning(
                title='DISTINCT рядом с GROUP BY обычно лишний',
                why='GROUP BY уже формирует уникальные группы, и DISTINCT часто не нужен.',
                fix=[
                    'Проверь, нужен ли DISTINCT после GROUP BY.',
                    'Если задача на агрегацию по группам, чаще всего достаточно одного GROUP BY.',
                ],
            )

    if task.topic == 'having':
        if not has_group_by:
            add_warning(
                title='Пропущен GROUP BY перед HAVING-задачей',
                why='HAVING работает с группами, поэтому сначала данные нужно сгруппировать.',
                fix=[
                    'Сначала используй GROUP BY.',
                    'Только после этого фильтруй группы через HAVING.',
                ],
                example='SELECT department_id, COUNT(*) FROM employees GROUP BY department_id HAVING COUNT(*) >= 2;',
            )

        if has_group_by and not has_having:
            add_warning(
                title='Фильтрация групп не вынесена в HAVING',
                why='Если нужно отфильтровать уже сгруппированные результаты, WHERE не подходит.',
                fix=[
                    'Условия по COUNT/AVG/SUM перенеси в HAVING.',
                    'WHERE используй только для фильтрации строк до группировки.',
                ],
            )

        if _where_contains_aggregate(user_sql):
            add_warning(
                title='Агрегат используется в WHERE',
                why='COUNT, AVG, SUM и другие агрегаты нельзя корректно фильтровать в WHERE после группировки.',
                fix=[
                    'Перенеси условие с агрегатом в HAVING.',
                    'WHERE оставь для обычной фильтрации строк до GROUP BY.',
                ],
            )

    if task.topic == 'cte':
        if not has_cte:
            add_warning(
                title='CTE не используется',
                why='В задаче на CTE обычно ожидается промежуточный именованный результат через WITH.',
                fix=[
                    'Оформи промежуточный запрос через WITH.',
                    'Дай CTE понятное имя.',
                    'Потом обратись к нему в основном SELECT.',
                ],
                example='WITH employee_stats AS (SELECT department_id, AVG(salary) AS avg_salary FROM employees GROUP BY department_id) SELECT * FROM employee_stats;',
            )

        if has_cte and 'SELECT *' in upper_sql:
            add_warning(
                title='SELECT * внутри учебной CTE-задачи лучше избегать',
                why='В учебных задачах важно явно понимать, какие поля попадают в промежуточный результат.',
                fix=[
                    'Перечисли нужные столбцы явно.',
                    'Сразу задай понятные имена вычисляемым полям через AS.',
                ],
            )

        if has_cte and has_distinct:
            add_warning(
                title='Проверь, не маскирует ли DISTINCT проблему в CTE',
                why='Иногда ошибка не в том, что нужны уникальные строки, а в том, что CTE собирает данные не так, как задумано.',
                fix=[
                    'Проверь логику внутри WITH.',
                    'Убедись, что группировка или соединение сделаны правильно до использования DISTINCT.',
                ],
            )

    if task.topic == 'window_functions':
        if not has_window:
            add_warning(
                title='Нет оконной функции',
                why='Для задач на оконные функции нужен OVER(...), иначе запрос решает другую задачу.',
                fix=[
                    'Добавь оконную функцию с OVER(...).',
                    'Подумай, нужна ли разбивка по группам через PARTITION BY.',
                    'Проверь, нужен ли порядок строк внутри окна через ORDER BY.',
                ],
                example='ROW_NUMBER() OVER (PARTITION BY department_id ORDER BY salary DESC)',
            )

        if not has_window and has_group_by:
            add_warning(
                title='GROUP BY подменяет оконную функцию',
                why='Новички часто используют GROUP BY там, где нужно сохранить строки и просто добавить вычисляемый показатель.',
                fix=[
                    'Если нужно оставить каждую исходную строку, не группируй данные.',
                    'Используй оконную функцию поверх строк, а не GROUP BY.',
                ],
            )

        if has_window and not _window_has_partition(tree):
            add_warning(
                title='Возможно, не хватает PARTITION BY',
                why='Без PARTITION BY окно считается по всей таблице, хотя в учебных задачах часто нужно считать отдельно по отделам или категориям.',
                fix=[
                    'Проверь условие: возможно, расчёт нужен внутри группы.',
                    'Добавь PARTITION BY, если ранжирование или накопление должно идти отдельно по каждой группе.',
                ],
            )

        if has_window and not _window_has_order(tree):
            add_warning(
                title='Возможно, не хватает ORDER BY внутри OVER(...)',
                why='Для ROW_NUMBER, RANK, LAG, LEAD и накопительных расчётов порядок строк внутри окна очень важен.',
                fix=[
                    'Добавь ORDER BY внутрь OVER(...).',
                    'Проверь, по какому столбцу должно идти ранжирование или накопление.',
                ],
            )

    # универсальная подсветка для нескольких тем
    if task.topic in {'joins', 'group_by', 'having', 'cte', 'window_functions'}:
        if not result.user_result.success and 'Синтаксическая ошибка' in str(result.metadata.get('friendly_error', {})):
            add_warning(
                title='Сначала исправь синтаксис, потом логику',
                why='Когда есть синтаксическая ошибка, невозможно корректно оценить, правильно ли решена задача по теме.',
                fix=[
                    'Проверь запятые, скобки и порядок секций запроса.',
                    'Добейся, чтобы запрос хотя бы выполнялся, а потом уже сверяй результат.',
                ],
            )

    # удаляем дубликаты по title
    unique: list[dict[str, Any]] = []
    seen_titles = set()
    for item in warnings:
        title = item.get('title')
        if title not in seen_titles:
            unique.append(item)
            seen_titles.add(title)

    return unique