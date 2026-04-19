
from __future__ import annotations

import streamlit as st

from app.core.content_loader import load_tasks
from app.core.sql_analyzer import analyze_sql
from app.core.sql_executor import execute_sql
from app.core.sql_linter import lint_sql
from app.core.sql_templates import get_sandbox_templates
from app.ui.components import render_execution_result


st.set_page_config(page_title='Песочница · SQL Trainer', page_icon='🧪', layout='wide')
st.title('SQL-песочница')
st.caption('Свободный режим: можно выполнять запросы на учебных наборах данных.')

tasks = load_tasks()
task_map = {f"{task.title} [{task.id}]": task for task in tasks}
selected_label = st.selectbox('Набор данных', list(task_map))
task = task_map[selected_label]

st.markdown('### Доступная схема')
st.code(task.schema_sql, language='sql')

sandbox_key = f'sandbox_sql_{task.id}'
templates = get_sandbox_templates(task)
if sandbox_key not in st.session_state:
    st.session_state[sandbox_key] = next(iter(templates.values()))

template_name = st.selectbox('Шаблон запроса', list(templates.keys()), key=f'sandbox_tpl_{task.id}')

c1, c2, c3 = st.columns(3)
if c1.button('Подставить шаблон', key=f'sandbox_apply_{task.id}', width='stretch'):
    st.session_state[sandbox_key] = templates[template_name]
if c2.button('Очистить', key=f'sandbox_clear_{task.id}', width='stretch'):
    st.session_state[sandbox_key] = ''
show_plan = c3.checkbox('Показать EXPLAIN', value=True, key=f'sandbox_explain_{task.id}')

st.text_area('SQL-запрос', height=300, key=sandbox_key)
sql = st.session_state[sandbox_key]

run_clicked = st.button('Выполнить запрос', type='primary', width='stretch')
if run_clicked:
    result = execute_sql(sql, task, explain=show_plan)
    render_execution_result(result)

    st.markdown('### AST-анализ')
    for hint in analyze_sql(sql, task):
        st.markdown(f'- {hint}')

    st.markdown('### SQL lint')
    issues = lint_sql(sql)
    if issues:
        for issue in issues:
            prefix = f'{issue.code}: ' if issue.code else ''
            st.markdown(f'- {prefix}{issue.description}')
    else:
        st.success('Lint-замечаний нет.')
