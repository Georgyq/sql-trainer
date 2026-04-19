from pathlib import Path

import streamlit as st

from app.core.config import APP_TITLE
from app.core.storage import get_overview_stats, init_storage


def main() -> None:
    st.set_page_config(
        page_title=APP_TITLE,
        page_icon='🧠',
        layout='wide',
        initial_sidebar_state='expanded',
    )

    init_storage()

    st.title('🧠 SQL Trainer')
    st.caption('Тренажёр по SQL с задачами, теорией, песочницей и анализом решений.')

    stats = get_overview_stats()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric('Всего попыток', stats['total_attempts'])
    col2.metric('Решено задач', stats['solved_tasks'])
    col3.metric('Успешность', f"{stats['success_rate']}%")
    col4.metric('Тем в базе', stats['topics_count'])

    st.markdown('---')

    left, right = st.columns([1.2, 1])
    with left:
        st.subheader('Что уже есть в каркасе')
        st.markdown(
            '''
- страница с задачами и проверкой решения;
- выполнение SQL на учебной базе DuckDB;
- сравнение результата с эталонным решением;
- AST-анализ запроса через SQLGlot;
- lint-проверка через SQLFluff;
- песочница для свободных экспериментов;
- сохранение попыток и простая статистика.
            '''
        )

        st.subheader('С чего начать')
        st.markdown(
            '''
1. Открой страницу **Тренажёр**.
2. Выбери задачу.
3. Напиши SQL-запрос.
4. Нажми **Проверить решение**.
5. Посмотри результат, ошибки и подсказки.
            '''
        )

    with right:
        st.subheader('Структура проекта')
        structure = '''sql-trainer/
├─ app.py
├─ app/core/
├─ pages/
├─ content/tasks/
├─ content/lessons/
└─ data/'''
        st.code(structure, language='text')

        st.info(
            'Добавляй новые задачи через YAML-файлы в content/tasks/, '
            'а новые уроки — в content/lessons/.'
        )

    st.markdown('---')
    st.subheader('Локальный запуск')
    st.code('pip install -r requirements.txt\nstreamlit run app.py', language='bash')


if __name__ == '__main__':
    main()
