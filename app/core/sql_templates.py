from __future__ import annotations

from collections import OrderedDict

from app.core.models import Task


TOPIC_TEMPLATE_MAP: dict[str, OrderedDict[str, str]] = {
    'select': OrderedDict({
        'Базовый SELECT': """SELECT
    id,
    name
FROM employees;""",
        'SELECT с ORDER BY': """SELECT
    id,
    name,
    salary
FROM employees
ORDER BY id;""",
    }),
    'where': OrderedDict({
        'WHERE по числу': """SELECT
    id,
    name,
    salary
FROM employees
WHERE salary > 100000;""",
        'WHERE по тексту': """SELECT
    id,
    name
FROM employees
WHERE name = 'Анна';""",
    }),
    'order_by': OrderedDict({
        'ORDER BY по убыванию': """SELECT
    name,
    salary
FROM employees
ORDER BY salary DESC;""",
        'ORDER BY с LIMIT': """SELECT
    name,
    salary
FROM employees
ORDER BY salary DESC
LIMIT 3;""",
    }),
    'joins': OrderedDict({
        'INNER JOIN': """SELECT
    e.name,
    d.title
FROM employees e
JOIN departments d ON e.department_id = d.id;""",
        'LEFT JOIN': """SELECT
    e.name,
    d.title
FROM employees e
LEFT JOIN departments d ON e.department_id = d.id;""",
    }),
    'group_by': OrderedDict({
        'GROUP BY + COUNT': """SELECT
    department_id,
    COUNT(*) AS total_employees
FROM employees
GROUP BY department_id;""",
        'GROUP BY + AVG': """SELECT
    department_id,
    AVG(salary) AS avg_salary
FROM employees
GROUP BY department_id;""",
    }),
    'having': OrderedDict({
        'HAVING после GROUP BY': """SELECT
    department_id,
    COUNT(*) AS total_employees
FROM employees
GROUP BY department_id
HAVING COUNT(*) >= 2;""",
    }),
    'subquery': OrderedDict({
        'Подзапрос в WHERE': """SELECT
    name,
    salary
FROM employees
WHERE salary > (
    SELECT AVG(salary)
    FROM employees
);""",
    }),
    'cte': OrderedDict({
        'CTE': """WITH employee_stats AS (
    SELECT
        department_id,
        AVG(salary) AS avg_salary
    FROM employees
    GROUP BY department_id
)
SELECT *
FROM employee_stats;""",
    }),
    'window_functions': OrderedDict({
        'ROW_NUMBER': """SELECT
    name,
    department_id,
    salary,
    ROW_NUMBER() OVER (PARTITION BY department_id ORDER BY salary DESC) AS rn
FROM employees;""",
        'SUM OVER': """SELECT
    name,
    salary,
    SUM(salary) OVER (ORDER BY id) AS running_total
FROM employees;""",
    }),
    'exists': OrderedDict({
        'EXISTS': """SELECT
    d.title
FROM departments d
WHERE EXISTS (
    SELECT 1
    FROM employees e
    WHERE e.department_id = d.id
);""",
    }),
}


GENERIC_TEMPLATES = OrderedDict({
    'Пустой шаблон': '-- Напиши решение здесь\n',
    'SELECT ... FROM': 'SELECT\n    *\nFROM table_name;\n',
})


def build_default_sql(task: Task) -> str:
    lines = [
        f'-- Задача: {task.title}',
        f'-- Тема: {task.topic}',
        '-- Напиши решение ниже',
        '',
    ]
    topic_templates = TOPIC_TEMPLATE_MAP.get(task.topic)
    if topic_templates:
        lines.append(next(iter(topic_templates.values())))
    else:
        lines.append('SELECT 1 AS demo;')
    return '\n'.join(lines)


def get_templates_for_task(task: Task) -> OrderedDict[str, str]:
    templates = OrderedDict(GENERIC_TEMPLATES)
    for name, sql in TOPIC_TEMPLATE_MAP.get(task.topic, {}).items():
        templates[name] = sql
    templates['Эталонное решение'] = task.solution_sql.strip() + '\n'
    return templates


def get_sandbox_templates(task: Task) -> OrderedDict[str, str]:
    templates = OrderedDict({
        'Показать все данные': 'SELECT *\nFROM employees;\n',
        'Первые 5 строк': 'SELECT *\nFROM employees\nLIMIT 5;\n',
        'План для твоего запроса': '-- Напиши запрос и включи флажок EXPLAIN\nSELECT *\nFROM employees;\n',
    })
    for name, sql in TOPIC_TEMPLATE_MAP.get(task.topic, {}).items():
        templates[name] = sql.strip() + '\n'
    return templates