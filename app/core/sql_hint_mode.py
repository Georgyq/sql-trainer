from __future__ import annotations

import re
from collections import OrderedDict
from typing import Any


CREATE_TABLE_PATTERN = re.compile(
    r'CREATE\s+TABLE\s+([a-zA-Z_][\w]*)\s*\((.*?)\);',
    re.IGNORECASE | re.DOTALL,
)


def _singularize(table_name: str) -> str:
    if table_name.endswith('ies'):
        return table_name[:-3] + 'y'
    if table_name.endswith('s'):
        return table_name[:-1]
    return table_name


def _extract_schema_map(schema_sql: str) -> dict[str, list[str]]:
    schema_map: dict[str, list[str]] = {}

    for match in CREATE_TABLE_PATTERN.finditer(schema_sql):
        table_name = match.group(1)
        raw_columns = match.group(2)

        columns: list[str] = []
        for line in raw_columns.splitlines():
            cleaned = line.strip().rstrip(',')
            if not cleaned:
                continue

            column_name = cleaned.split()[0]
            if column_name.upper() in {'PRIMARY', 'FOREIGN', 'CONSTRAINT'}:
                continue

            columns.append(column_name)

        schema_map[table_name] = columns

    return schema_map


def _infer_relationships(schema_map: dict[str, list[str]]) -> list[str]:
    relations: list[str] = []

    for table_name, columns in schema_map.items():
        for column in columns:
            if not column.endswith('_id') or column == 'id':
                continue

            for other_table, other_columns in schema_map.items():
                if other_table == table_name:
                    continue
                if 'id' not in other_columns:
                    continue

                other_singular = _singularize(other_table)
                if column == f'{other_singular}_id':
                    relations.append(f'`{table_name}.{column}` → `{other_table}.id`')

    # убрать дубликаты
    seen = set()
    unique_relations: list[str] = []
    for rel in relations:
        if rel not in seen:
            unique_relations.append(rel)
            seen.add(rel)

    return unique_relations


def _guess_needed_clauses(topic: str) -> list[str]:
    mapping = {
        'select': ['SELECT', 'FROM'],
        'where': ['SELECT', 'FROM', 'WHERE'],
        'order_by': ['SELECT', 'FROM', 'ORDER BY'],
        'joins': ['SELECT', 'FROM', 'JOIN', 'ON'],
        'group_by': ['SELECT', 'FROM', 'GROUP BY'],
        'having': ['SELECT', 'FROM', 'GROUP BY', 'HAVING'],
        'subquery': ['SELECT', 'FROM', 'подзапрос'],
        'cte': ['WITH', 'SELECT', 'FROM'],
        'exists': ['SELECT', 'FROM', 'EXISTS'],
        'window_functions': ['SELECT', 'OVER(...)'],
    }
    return mapping.get(topic, ['SELECT', 'FROM'])


def _topic_gentle_tip(topic: str) -> str:
    mapping = {
        'select': 'Сначала определи, какие столбцы нужно вывести.',
        'where': 'Сначала подумай, какие строки должны остаться после фильтрации.',
        'order_by': 'Подумай, важен ли в задаче порядок строк.',
        'joins': 'Подумай, из какой таблицы берутся основные данные и какую таблицу нужно присоединить.',
        'group_by': 'Если требуется среднее, сумма или количество по группам, вероятно нужна группировка.',
        'having': 'Если нужно фильтровать уже сгруппированные результаты, одной секции WHERE недостаточно.',
        'subquery': 'Возможно, сначала нужно вычислить промежуточное значение, а потом сравнить с ним.',
        'cte': 'Попробуй мысленно разбить запрос на два этапа: промежуточный результат и финальный SELECT.',
        'exists': 'Подумай, нужно ли получать данные из второй таблицы или только проверить факт наличия строк.',
        'window_functions': 'Если нужно сохранить все строки и добавить вычисление поверх них, скорее всего нужна оконная функция.',
    }
    return mapping.get(topic, 'Начни с таблиц, нужных полей и логики отбора строк.')


def _topic_specific_plan(topic: str) -> list[str]:
    mapping = {
        'select': [
            'Определи нужные столбцы.',
            'Выбери таблицу-источник.',
            'Составь SELECT без лишних полей.',
            'Если порядок важен, добавь ORDER BY.',
        ],
        'where': [
            'Определи таблицу-источник.',
            'Выбери нужные столбцы.',
            'Запиши условие фильтрации в WHERE.',
            'Если порядок важен, добавь ORDER BY.',
        ],
        'order_by': [
            'Выбери нужные столбцы.',
            'Определи поле сортировки.',
            'Реши, нужна сортировка по возрастанию или убыванию.',
            'Добавь ORDER BY.',
        ],
        'joins': [
            'Определи, какие поля нужны из каждой таблицы.',
            'Выбери основную таблицу в FROM.',
            'Присоедини вторую таблицу через JOIN.',
            'Свяжи таблицы по ключам в ON.',
            'Выведи только нужные поля.',
            'Добавь ORDER BY, если порядок нужен.',
        ],
        'group_by': [
            'Определи, по какому признаку формируются группы.',
            'Определи, какая агрегатная функция нужна.',
            'Выведи поле группировки и агрегат.',
            'Добавь GROUP BY по полю группировки.',
            'Добавь ORDER BY при необходимости.',
        ],
        'having': [
            'Сначала сформируй группы через GROUP BY.',
            'Посчитай нужный агрегат.',
            'Отфильтруй группы через HAVING.',
            'Выведи только нужные поля.',
        ],
        'subquery': [
            'Определи, что должен вернуть внутренний запрос.',
            'Отдельно мысленно составь подзапрос.',
            'Подставь его во внешний запрос.',
            'Проверь, возвращает ли подзапрос одно значение или набор строк.',
        ],
        'cte': [
            'Выдели промежуточный результат.',
            'Оформи его в WITH с понятным именем.',
            'Во внешнем запросе обратись к CTE как к обычной таблице.',
            'Выведи финальные поля.',
        ],
        'exists': [
            'Определи внешнюю таблицу.',
            'Во внутреннем запросе проверь наличие связанной строки.',
            'Свяжи внутренний и внешний запрос по ключу.',
            'Используй EXISTS.',
        ],
        'window_functions': [
            'Определи, какое вычисление нужно добавить к каждой строке.',
            'Выбери оконную функцию.',
            'Реши, нужен ли PARTITION BY.',
            'Реши, нужен ли ORDER BY внутри OVER(...).',
            'Проверь, что исходные строки не теряются.',
        ],
    }
    return mapping.get(topic, [
        'Определи таблицы.',
        'Определи нужные поля.',
        'Определи условия.',
        'Собери запрос по частям.',
    ])


def build_help_levels(task) -> OrderedDict[str, list[dict[str, Any]]]:
    schema_map = _extract_schema_map(task.schema_sql)
    table_names = list(schema_map.keys())
    relations = _infer_relationships(schema_map)
    clauses = _guess_needed_clauses(task.topic)

    tables_text = (
        '\n'.join(f'- `{table}`: {", ".join(columns)}' for table, columns in schema_map.items())
        if schema_map else
        'Схема не распознана автоматически, посмотри блок со схемой задачи.'
    )

    relations_text = (
        '\n'.join(f'- {item}' for item in relations)
        if relations else
        'Явные связи не определены автоматически. Их нужно вывести из условия и названий полей.'
    )

    gentle_steps = [
        {
            'title': 'Шаг 1. Что нужно получить?',
            'body': (
                'Сначала ответь себе на три вопроса:\n'
                '- какие столбцы должны быть в результате;\n'
                '- какие строки должны попасть в результат;\n'
                '- важен ли порядок строк.'
            ),
        },
        {
            'title': 'Шаг 2. Общая мысль по теме',
            'body': _topic_gentle_tip(task.topic),
        },
        {
            'title': 'Шаг 3. Нужные части SQL',
            'body': 'Скорее всего, здесь понадобятся:\n' + '\n'.join(f'- `{item}`' for item in clauses),
        },
    ]

    medium_steps = [
        {
            'title': 'Шаг 1. Какие таблицы участвуют',
            'body': (
                f'Судя по схеме, в задаче могут пригодиться такие таблицы:\n\n{tables_text}'
            ),
        },
        {
            'title': 'Шаг 2. Подумай о структуре',
            'body': (
                'Не пиши запрос целиком сразу. Сначала составь каркас:\n'
                + '\n'.join(f'- `{item}`' for item in clauses)
            ),
        },
        {
            'title': 'Шаг 3. Возможные связи',
            'body': (
                'Если задача требует связи таблиц, проверь такие кандидаты:\n\n'
                f'{relations_text}'
            ),
        },
        {
            'title': 'Шаг 4. Подсказка по теме',
            'body': _topic_gentle_tip(task.topic),
        },
    ]

    strong_steps = [
        {
            'title': 'Шаг 1. Почти готовая логика',
            'body': (
                'Собери решение по шагам:\n'
                + '\n'.join(f'- {item}' for item in _topic_specific_plan(task.topic))
            ),
        },
        {
            'title': 'Шаг 2. Какие таблицы и поля проверить',
            'body': tables_text,
        },
        {
            'title': 'Шаг 3. Связи между таблицами',
            'body': relations_text,
        },
        {
            'title': 'Шаг 4. Типичная ошибка',
            'body': (
                'Перед проверкой спроси себя: не делаю ли я типичную ошибку для этой темы? '
                'Например, неверный JOIN, пропущенный GROUP BY, HAVING вместо WHERE или наоборот, '
                'отсутствие PARTITION BY/ORDER BY в оконной функции.'
            ),
        },
    ]

    if task.hints:
        for idx, hint in enumerate(task.hints, start=5):
            strong_steps.append(
                {
                    'title': f'Шаг {idx}. Дополнительная подсказка',
                    'body': hint,
                }
            )

    plan_steps = [
        {
            'title': 'План решения',
            'body': 'Решай задачу в таком порядке:\n' + '\n'.join(
                f'{index}. {item}' for index, item in enumerate(_topic_specific_plan(task.topic), start=1)
            ),
        },
        {
            'title': 'Контрольный чек-лист',
            'body': (
                '- Я использовал правильные таблицы.\n'
                '- Я выбрал нужные столбцы.\n'
                '- Если есть JOIN, то ON написан правильно.\n'
                '- Если есть агрегаты, я проверил GROUP BY и HAVING.\n'
                '- Если важен порядок строк, я добавил ORDER BY.\n'
                '- Если это оконная задача, я проверил OVER(...), PARTITION BY и ORDER BY.'
            ),
        },
        {
            'title': 'Финальная самопроверка',
            'body': (
                'Прочитай условие ещё раз и спроси себя: '
                'мой запрос действительно решает задачу, или просто даёт похожий результат на тестовых данных?'
            ),
        },
    ]

    return OrderedDict({
        'Лёгкая подсказка': gentle_steps,
        'Средняя подсказка': medium_steps,
        'Сильная подсказка': strong_steps,
        'План решения': plan_steps,
    })