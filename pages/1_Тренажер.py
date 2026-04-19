from __future__ import annotations

import pandas as pd
import streamlit as st

from app.core.content_loader import load_tasks
from app.core.sql_feedback import build_feedback
from app.core.sql_hint_mode import build_help_levels
from app.core.sql_templates import build_default_sql, get_templates_for_task
from app.core.storage import get_attempts_for_task, get_task_progress_map, save_attempt
from app.ui.components import render_feedback, render_stepwise_hints, render_task_card


st.set_page_config(page_title='Тренажёр · SQL Trainer', page_icon='🧠', layout='wide')
st.title('Тренажёр SQL-задач')

all_tasks = load_tasks()
if not all_tasks:
    st.error('Задачи не найдены. Проверь папку content/tasks/.')
    st.stop()

progress_map = get_task_progress_map()

total_tasks = len(all_tasks)
solved_tasks_count = sum(
    1 for task in all_tasks if progress_map.get(task.id, {}).get('is_solved', False)
)
attempted_tasks_count = sum(
    1 for task in all_tasks if progress_map.get(task.id, {}).get('attempts_count', 0) > 0
)

m1, m2, m3 = st.columns(3)
m1.metric('Всего задач', total_tasks)
m2.metric('Решено', solved_tasks_count)
m3.metric('С попытками', attempted_tasks_count)

difficulties = ['Все'] + sorted({task.difficulty for task in all_tasks})
topics = ['Все'] + sorted({task.topic for task in all_tasks})

f1, f2, f3 = st.columns([1, 1, 1.2])
selected_difficulty = f1.selectbox('Сложность', difficulties)
selected_topic = f2.selectbox('Тема', topics)
only_unsolved = f3.checkbox('Показывать только нерешённые задачи', value=False)

filtered_tasks = []
for task in all_tasks:
    progress = progress_map.get(task.id, {})
    is_solved = progress.get('is_solved', False)

    if selected_difficulty != 'Все' and task.difficulty != selected_difficulty:
        continue
    if selected_topic != 'Все' and task.topic != selected_topic:
        continue
    if only_unsolved and is_solved:
        continue

    filtered_tasks.append(task)

if not filtered_tasks:
    st.warning('Нет задач под выбранные фильтры.')
    st.stop()

task_by_id = {task.id: task for task in filtered_tasks}


def format_task_label(task_id: str) -> str:
    task = task_by_id[task_id]
    progress = progress_map.get(task_id, {})
    attempts_count = progress.get('attempts_count', 0)
    best_score = progress.get('best_score', 0)
    is_solved = progress.get('is_solved', False)

    if is_solved:
        status_icon = '✅'
    elif attempts_count > 0:
        status_icon = '🕒'
    else:
        status_icon = '⬜'

    extra = []
    if attempts_count > 0:
        extra.append(f'попыток: {attempts_count}')
        extra.append(f'лучший балл: {best_score}')

    suffix = f" · {' · '.join(extra)}" if extra else ''
    return f'{status_icon} {task.title} [{task.id}]{suffix}'


task_ids = [task.id for task in filtered_tasks]

selected_task_id = st.session_state.get('selected_task_id')
if selected_task_id not in task_ids:
    selected_task_id = task_ids[0]
    st.session_state['selected_task_id'] = selected_task_id

selected_index = task_ids.index(selected_task_id)

selected_task_id = st.selectbox(
    'Выбери задачу',
    options=task_ids,
    index=selected_index,
    format_func=format_task_label,
)
st.session_state['selected_task_id'] = selected_task_id

current_index = task_ids.index(selected_task_id)
task = task_by_id[selected_task_id]
task_progress = progress_map.get(
    task.id,
    {'is_solved': False, 'best_score': 0, 'attempts_count': 0, 'last_attempt_at': None},
)

n1, n2, n3 = st.columns(3)

prev_disabled = current_index == 0
next_disabled = current_index == len(task_ids) - 1

next_unsolved_index = None
for idx in range(current_index + 1, len(task_ids)):
    next_task_progress = progress_map.get(task_ids[idx], {})
    if not next_task_progress.get('is_solved', False):
        next_unsolved_index = idx
        break

if n1.button('← Предыдущая задача', disabled=prev_disabled, width='stretch'):
    st.session_state['selected_task_id'] = task_ids[current_index - 1]
    st.rerun()

if n2.button('Следующая задача →', disabled=next_disabled, width='stretch'):
    st.session_state['selected_task_id'] = task_ids[current_index + 1]
    st.rerun()

if n3.button(
    'Следующая нерешённая',
    disabled=next_unsolved_index is None,
    width='stretch',
):
    st.session_state['selected_task_id'] = task_ids[next_unsolved_index]
    st.rerun()

status_text = 'решена' if task_progress['is_solved'] else 'пока не решена'
st.caption(
    f'Статус: {status_text} · '
    f'Попыток: {task_progress["attempts_count"]} · '
    f'Лучший балл: {task_progress["best_score"]}'
)

render_task_card(task)

help_levels = build_help_levels(task)
help_level_names = list(help_levels.keys())

selected_help_level = st.selectbox(
    'Уровень помощи',
    help_level_names,
    key=f'help_level_{task.id}',
)

level_descriptions = {
    'Лёгкая подсказка': 'Только направление мысли, без сильных спойлеров.',
    'Средняя подсказка': 'Подсказывает структуру решения и нужные части SQL.',
    'Сильная подсказка': 'Почти ведёт к решению, но не показывает готовый SQL.',
    'План решения': 'Даёт пошаговый план и чек-лист.',
}
st.caption(level_descriptions.get(selected_help_level, ''))

current_steps = help_levels[selected_help_level]

hint_mode_key = f'hint_mode_visible_{task.id}'
hint_progress_key = f'hint_progress_{task.id}_{selected_help_level}'

if hint_mode_key not in st.session_state:
    st.session_state[hint_mode_key] = False
if hint_progress_key not in st.session_state:
    st.session_state[hint_progress_key] = 0

st.markdown('---')
st.markdown('## Режим помощи')

hm1, hm2, hm3 = st.columns([1.2, 1.2, 2.6])

if hm1.button(
    'Показать подсказки',
    key=f'show_hints_{task.id}',
    width='stretch',
):
    st.session_state[hint_mode_key] = True

if hm2.button(
    'Сбросить шаги',
    key=f'reset_hints_{task.id}_{selected_help_level}',
    width='stretch',
):
    st.session_state[hint_progress_key] = 0
    st.session_state[hint_mode_key] = False
    st.rerun()

hm3.caption(
    'Подсказки открываются постепенно. Можно выбрать более мягкий или более сильный уровень помощи.'
)

if st.session_state[hint_mode_key]:
    hx1, hx2 = st.columns([1.2, 3.8])

    if hx1.button(
        'Открыть следующий шаг',
        key=f'next_hint_{task.id}_{selected_help_level}',
        width='stretch',
        disabled=st.session_state[hint_progress_key] >= len(current_steps),
    ):
        st.session_state[hint_progress_key] += 1
        st.rerun()

    remaining = max(0, len(current_steps) - st.session_state[hint_progress_key])
    hx2.caption(f'Осталось закрытых шагов: {remaining}')

    render_stepwise_hints(
        task=task,
        steps=current_steps,
        visible_count=st.session_state[hint_progress_key],
    )

st.markdown('---')

state_key = f'sql_{task.id}'
default_sql = build_default_sql(task)
if state_key not in st.session_state:
    st.session_state[state_key] = default_sql

templates = get_templates_for_task(task)
template_name = st.selectbox(
    'Шаблон для редактора',
    list(templates.keys()),
    key=f'template_selector_{task.id}',
)

a1, a2, a3 = st.columns(3)
if a1.button('Применить шаблон', key=f'apply_template_{task.id}', width='stretch'):
    st.session_state[state_key] = templates[template_name]
if a2.button('Сбросить к стартовому шаблону', key=f'reset_template_{task.id}', width='stretch'):
    st.session_state[state_key] = default_sql
if a3.button('Очистить редактор', key=f'clear_editor_{task.id}', width='stretch'):
    st.session_state[state_key] = ''

st.text_area(
    'SQL-запрос',
    height=300,
    key=state_key,
    help='Можно использовать шаблон, а потом доработать его под задачу.',
)
user_sql = st.session_state[state_key]

left, right = st.columns(2)
run_clicked = left.button('Проверить решение', type='primary', width='stretch')
show_answer_clicked = right.button('Показать эталонный SQL', width='stretch')

if show_answer_clicked:
    st.code(task.solution_sql, language='sql')
    if task.explanation:
        st.info(task.explanation)

if run_clicked:
    if not user_sql.strip():
        st.warning('Введи SQL-запрос перед проверкой.')
    else:
        result = build_feedback(task, user_sql)
        save_attempt(task, user_sql, result)
        render_feedback(result)

        if result.is_correct:
            st.success('Задача сохранена как решённая.')
        else:
            st.info('Попытка сохранена. Можешь доработать запрос и проверить снова.')

st.markdown('---')
st.markdown('### Последние попытки по этой задаче')

task_attempts = get_attempts_for_task(task.id, limit=8)
if task_attempts:
    df = pd.DataFrame(task_attempts)
    df['is_correct'] = df['is_correct'].map({1: 'Да', 0: 'Нет'})
    df = df.rename(
        columns={
            'created_at': 'Дата',
            'is_correct': 'Верно',
            'score': 'Балл',
            'error_text': 'Ошибка',
            'query_text': 'SQL',
        }
    )
    st.dataframe(
        df[['Дата', 'Верно', 'Балл', 'Ошибка', 'SQL']],
        width='stretch',
    )
else:
    st.info('По этой задаче ещё нет попыток.')