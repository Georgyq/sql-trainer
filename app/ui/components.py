from __future__ import annotations

import pandas as pd
import streamlit as st

from app.core.models import CheckResult, ExecutionResult, Task


def render_task_card(task: Task) -> None:
    st.subheader(task.title)
    st.caption(f'Тема: {task.topic} · Сложность: {task.difficulty}')
    st.write(task.description)

    with st.expander('Показать схему и данные'):
        st.markdown('**Schema SQL**')
        st.code(task.schema_sql, language='sql')
        st.markdown('**Seed SQL**')
        st.code(task.seed_sql, language='sql')

    if task.hints:
        with st.expander('Подсказки'):
            for hint in task.hints:
                st.markdown(f'- {hint}')

    if task.test_cases:
        st.info(f'Для задачи есть скрытые тесты: {len(task.test_cases)} шт.')


def render_stepwise_hints(task: Task, steps: list[dict], visible_count: int) -> None:
    st.markdown('### Пошаговая подсказка')
    st.caption(
        'Открывай шаги по одному. Старайся не читать всё сразу, чтобы действительно решить задачу самостоятельно.'
    )

    total_steps = len(steps)
    st.progress(visible_count / total_steps if total_steps else 0.0)
    st.caption(f'Открыто шагов: {visible_count} из {total_steps}')

    if visible_count == 0:
        st.info('Подсказки пока скрыты. Нажми кнопку «Открыть следующий шаг».')
        return

    for step in steps[:visible_count]:
        with st.expander(step.get('title', 'Подсказка'), expanded=True):
            st.write(step.get('body', ''))


def render_execution_result(result: ExecutionResult, title: str = 'Результат выполнения') -> None:
    st.markdown(f'### {title}')
    if result.success:
        st.success(f'Запрос выполнен за {result.query_ms} мс')
        if result.columns:
            df = pd.DataFrame(result.rows, columns=result.columns)
            st.dataframe(df, width='stretch')
        else:
            st.info('Запрос выполнен, но не вернул табличный результат.')

        if result.plan:
            with st.expander('План выполнения'):
                st.code('\n'.join(result.plan), language='text')
    else:
        st.error(result.error or 'Неизвестная ошибка выполнения.')


def render_feedback(result: CheckResult) -> None:
    st.markdown('### Итог проверки')

    col1, col2, col3 = st.columns([1, 1, 2])

    with col1:
        if result.is_correct:
            st.success('Верно')
        else:
            st.warning('Пока не верно')

    with col2:
        st.metric('Оценка', result.score)

    with col3:
        st.metric('Тесты', f'{result.passed_tests}/{result.total_tests}')

    st.write(result.message)

    friendly_error = result.metadata.get('friendly_error')
    if friendly_error:
        st.markdown('### Понятное объяснение ошибки')
        st.error(friendly_error.get('title', 'Ошибка'))
        st.write(friendly_error.get('message', ''))
        tips = friendly_error.get('tips') or []
        if tips:
            st.markdown('**Что проверить:**')
            for tip in tips:
                st.markdown(f'- {tip}')

    topic_learning_warnings = result.metadata.get('topic_learning_warnings') or []
    if topic_learning_warnings:
        st.markdown('### Типичные учебные ошибки по теме')
        for item in topic_learning_warnings:
            with st.expander(f"⚠️ {item.get('title', 'Учебная ошибка')}"):
                st.write(item.get('why', ''))
                fixes = item.get('fix') or []
                if fixes:
                    st.markdown('**Как исправить:**')
                    for fix in fixes:
                        st.markdown(f'- {fix}')
                example = item.get('example')
                if example:
                    st.markdown('**Пример:**')
                    st.code(example, language='sql')

    recommendations = result.metadata.get('recommendations') or []
    if recommendations:
        st.markdown('### Рекомендации')
        for item in recommendations:
            st.markdown(f'- {item}')

    render_execution_result(result.user_result, 'Результат пользователя')

    if result.expected_result:
        with st.expander('Ожидаемый результат'):
            render_execution_result(result.expected_result, 'Эталонный результат')

    if result.mismatch_details:
        st.markdown('### Что не совпало')
        for detail in result.mismatch_details[:10]:
            st.markdown(f'- {detail}')

    test_results = result.metadata.get('test_results', [])
    if test_results:
        with st.expander('Результаты всех тестов'):
            for item in test_results:
                icon = '✅' if item.get('passed') else '❌'
                st.markdown(f'**{icon} {item.get("name", "Тест")}**')
                details = item.get('details') or []
                if details:
                    for detail in details:
                        st.markdown(f'- {detail}')

    if result.analyzer_hints:
        st.markdown('### Подсказки анализатора')
        for hint in result.analyzer_hints:
            st.markdown(f'- {hint}')

    if result.lint_issues:
        st.markdown('### Замечания по качеству SQL')
        for issue in result.lint_issues:
            line_text = ''
            if issue.line_no is not None:
                line_text = f' (строка {issue.line_no}, позиция {issue.line_pos})'
            prefix = f'[{issue.code}] ' if issue.code else ''
            st.markdown(f'- {prefix}{issue.description}{line_text}')