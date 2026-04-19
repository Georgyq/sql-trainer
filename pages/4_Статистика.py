from __future__ import annotations

import pandas as pd
import streamlit as st

from app.core.storage import (
    get_difficulty_stats,
    get_overview_stats,
    get_progress_table,
    get_recent_attempts,
    get_topic_stats,
)


st.set_page_config(page_title='Статистика · SQL Trainer', page_icon='📊', layout='wide')
st.title('Статистика пользователя')

stats = get_overview_stats()

m1, m2, m3, m4 = st.columns(4)
m1.metric('Всего попыток', stats['total_attempts'])
m2.metric('Решено задач', f"{stats['solved_tasks']} / {stats['total_tasks']}")
m3.metric('Успешность', f"{stats['success_rate']}%")
m4.metric('Средний балл', stats['avg_score'])

m5, m6 = st.columns(2)
m5.metric('Покрытие базы задач', f"{stats['completion_rate']}%")
m6.metric('Тем, где были попытки', stats['topics_touched'])

tab1, tab2, tab3, tab4 = st.tabs([
    'Последние попытки',
    'По темам',
    'По сложности',
    'Прогресс по задачам',
])

with tab1:
    attempts = get_recent_attempts(limit=50)
    if attempts:
        df = pd.DataFrame(attempts)
        df['is_correct'] = df['is_correct'].map({1: 'Да', 0: 'Нет'})
        df = df.rename(
            columns={
                'title': 'Задача',
                'topic': 'Тема',
                'difficulty': 'Сложность',
                'is_correct': 'Верно',
                'score': 'Балл',
                'error_text': 'Ошибка',
                'created_at': 'Дата',
            }
        )
        st.dataframe(df, width='stretch')
    else:
        st.info('Попыток пока нет.')

with tab2:
    topic_stats = get_topic_stats()
    if topic_stats:
        df = pd.DataFrame(topic_stats).rename(
            columns={
                'topic': 'Тема',
                'attempts_count': 'Попытки',
                'avg_score': 'Средний балл',
                'success_rate': 'Успешность, %',
            }
        )
        st.dataframe(df, width='stretch')

        st.markdown('#### Попытки по темам')
        st.bar_chart(df.set_index('Тема')['Попытки'])

        st.markdown('#### Средний балл по темам')
        st.bar_chart(df.set_index('Тема')['Средний балл'])
    else:
        st.info('Недостаточно данных по темам.')

with tab3:
    difficulty_stats = get_difficulty_stats()
    if difficulty_stats:
        df = pd.DataFrame(difficulty_stats).rename(
            columns={
                'difficulty': 'Сложность',
                'attempts_count': 'Попытки',
                'avg_score': 'Средний балл',
                'success_rate': 'Успешность, %',
            }
        )
        st.dataframe(df, width='stretch')

        st.markdown('#### Попытки по сложности')
        st.bar_chart(df.set_index('Сложность')['Попытки'])
    else:
        st.info('Недостаточно данных по сложности.')

with tab4:
    progress_rows = get_progress_table()
    df = pd.DataFrame(progress_rows).rename(
        columns={
            'task_id': 'ID',
            'title': 'Задача',
            'topic': 'Тема',
            'difficulty': 'Сложность',
            'is_solved': 'Решена',
            'best_score': 'Лучший балл',
            'attempts_count': 'Попытки',
            'last_attempt_at': 'Последняя попытка',
        }
    )

    show_only_unsolved = st.checkbox('Показать только нерешённые', value=False)
    if show_only_unsolved:
        df = df[df['Решена'] == 'Нет']

    st.dataframe(df, width='stretch')