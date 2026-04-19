from __future__ import annotations

import streamlit as st

from app.core.content_loader import load_lessons
from app.core.sql_executor import execute_sql
from app.ui.components import render_execution_result


def _grade_from_percent(percent: float) -> int:
    if percent >= 90:
        return 5
    if percent >= 75:
        return 4
    if percent >= 60:
        return 3
    return 2


def _format_correct_answers(options: list[str], correct_indices: list[int]) -> str:
    values = []
    for idx in correct_indices:
        if 0 <= idx < len(options):
            values.append(options[idx])
    return ', '.join(values) if values else 'Нет данных'


st.set_page_config(page_title='Теория · SQL Trainer', page_icon='📘', layout='wide')
st.title('Теория SQL')

lessons = load_lessons()
if not lessons:
    st.error('Уроки не найдены. Проверь папку content/lessons/.')
    st.stop()

topics = ['Все'] + sorted({lesson.topic for lesson in lessons})

c1, c2 = st.columns([1.2, 1.8])
selected_topic = c1.selectbox('Фильтр по теме', topics)
search_text = c2.text_input('Поиск по названию урока', placeholder='Например: JOIN, GROUP BY, оконные функции')

filtered_lessons = []
for lesson in lessons:
    if selected_topic != 'Все' and lesson.topic != selected_topic:
        continue
    if search_text and search_text.lower() not in lesson.title.lower():
        continue
    filtered_lessons.append(lesson)

if not filtered_lessons:
    st.warning('По выбранным фильтрам уроки не найдены.')
    st.stop()

lesson_map = {lesson.id: lesson for lesson in filtered_lessons}
lesson_ids = [lesson.id for lesson in filtered_lessons]


def format_lesson(lesson_id: str) -> str:
    lesson = lesson_map[lesson_id]
    return f'{lesson.title} [{lesson.topic}]'


selected_lesson_id = st.selectbox(
    'Выбери урок',
    options=lesson_ids,
    format_func=format_lesson,
)
lesson = lesson_map[selected_lesson_id]

st.subheader(lesson.title)
st.caption(f'Тема: {lesson.topic}')

if lesson.summary:
    st.info(lesson.summary)

if lesson.learning_goals:
    with st.expander('Что ты должен понять после урока', expanded=True):
        for goal in lesson.learning_goals:
            st.markdown(f'- {goal}')

tabs = st.tabs(['Теория', 'Живые примеры', 'Ошибки и советы', 'Шпаргалка', 'Тест'])

with tabs[0]:
    if lesson.body:
        st.markdown(lesson.body)

    if lesson.schema_sql or lesson.seed_sql:
        with st.expander('Учебная схема и данные для этого урока'):
            if lesson.schema_sql:
                st.markdown('**Schema SQL**')
                st.code(lesson.schema_sql, language='sql')
            if lesson.seed_sql:
                st.markdown('**Seed SQL**')
                st.code(lesson.seed_sql, language='sql')

    if lesson.sections:
        for section_index, section in enumerate(lesson.sections, start=1):
            st.markdown('---')
            st.markdown(f'## {section_index}. {section.title}')
            st.markdown(section.theory)

            if section.syntax:
                st.markdown('**Синтаксис / шаблон**')
                st.code(section.syntax, language='sql')

            if section.important_points:
                st.markdown('**Что важно запомнить**')
                for item in section.important_points:
                    st.markdown(f'- {item}')

            if section.examples:
                st.markdown('**Примеры внутри раздела**')
                for example_index, example in enumerate(section.examples, start=1):
                    with st.expander(f'Пример {section_index}.{example_index}: {example.title}'):
                        if example.description:
                            st.write(example.description)
                        st.code(example.sql, language='sql')
                        if example.explanation:
                            st.write(example.explanation)
                        if example.key_points:
                            st.markdown('**Что заметить в примере**')
                            for point in example.key_points:
                                st.markdown(f'- {point}')

            if section.pitfalls:
                st.markdown('**Типичные ошибки**')
                for item in section.pitfalls:
                    st.markdown(f'- {item}')

            if section.checklist:
                st.markdown('**Мини-чек-лист**')
                for item in section.checklist:
                    st.markdown(f'- {item}')

with tabs[1]:
    st.markdown('### Интерактивные SQL-примеры')

    live_examples = []

    for section in lesson.sections:
        for example in section.examples:
            live_examples.append((section.title, example))

    for example in lesson.examples:
        live_examples.append(('Дополнительные примеры', example))

    if not live_examples:
        st.info('Для этого урока пока нет живых примеров.')
    else:
        for idx, (section_title, example) in enumerate(live_examples, start=1):
            st.markdown('---')
            st.markdown(f'#### {idx}. {example.title}')
            st.caption(f'Раздел: {section_title}')

            if example.description:
                st.write(example.description)

            st.code(example.sql, language='sql')

            b1, b2 = st.columns([1.2, 4])

            run_key = f'run_lesson_example_{lesson.id}_{idx}'
            state_key = f'lesson_example_result_{lesson.id}_{idx}'

            if b1.button('Выполнить пример', key=run_key, width='stretch'):
                st.session_state[state_key] = execute_sql(
                    example.sql,
                    schema_sql=lesson.schema_sql,
                    seed_sql=lesson.seed_sql,
                    explain=True,
                )

            if example.explanation:
                b2.write(example.explanation)

            if example.key_points:
                st.markdown('**Что важно увидеть после запуска**')
                for point in example.key_points:
                    st.markdown(f'- {point}')

            if example.expected_result_note:
                st.markdown(f'**Ожидаемый смысл результата:** {example.expected_result_note}')

            if state_key in st.session_state:
                render_execution_result(st.session_state[state_key], 'Результат примера')

with tabs[2]:
    if lesson.common_mistakes:
        st.markdown('### Частые ошибки')
        for item in lesson.common_mistakes:
            st.markdown(f'- {item}')
    else:
        st.info('Для этого урока пока не заполнен блок типичных ошибок.')

    if lesson.interview_notes:
        st.markdown('### Что полезно уметь объяснить своими словами')
        for item in lesson.interview_notes:
            st.markdown(f'- {item}')

with tabs[3]:
    if lesson.quick_reference:
        st.markdown('### Короткая шпаргалка')
        for item in lesson.quick_reference:
            st.markdown(f'- {item}')
    else:
        st.info('Шпаргалка для этого урока пока не заполнена.')

with tabs[4]:
    st.markdown('### Проверка по теме')

    if not lesson.quiz:
        st.info('Для этого урока тест пока не добавлен.')
    else:
        st.caption(
            'После прохождения теста ты получишь баллы, процент и оценку по пятибалльной шкале.'
        )

        form_key = f'lesson_quiz_form_{lesson.id}'
        result_key = f'lesson_quiz_result_{lesson.id}'

        with st.form(form_key):
            user_answers: list = []

            for q_index, question in enumerate(lesson.quiz, start=1):
                st.markdown('---')
                st.markdown(f'**Вопрос {q_index}. {question.prompt}**')

                if question.multiple:
                    selected_options = st.multiselect(
                        'Выбери один или несколько вариантов',
                        options=question.options,
                        key=f'quiz_multi_{lesson.id}_{q_index}',
                    )
                    selected_indices = [
                        idx for idx, option in enumerate(question.options) if option in selected_options
                    ]
                    user_answers.append(selected_indices)
                else:
                    options_with_placeholder = ['— выбери вариант —'] + question.options
                    selected_value = st.selectbox(
                        'Выбери один вариант',
                        options=options_with_placeholder,
                        key=f'quiz_single_{lesson.id}_{q_index}',
                    )

                    if selected_value == '— выбери вариант —':
                        user_answers.append([])
                    else:
                        user_answers.append([question.options.index(selected_value)])

            submitted = st.form_submit_button('Проверить тест', width='stretch')

        if submitted:
            total_points = sum(max(1, question.points) for question in lesson.quiz)
            earned_points = 0
            detailed_results = []

            for question, user_answer in zip(lesson.quiz, user_answers):
                correct_set = set(question.correct_answers)
                user_set = set(user_answer)
                is_correct = user_set == correct_set
                if is_correct:
                    earned_points += max(1, question.points)

                detailed_results.append(
                    {
                        'prompt': question.prompt,
                        'is_correct': is_correct,
                        'user_answer': _format_correct_answers(question.options, list(user_set)),
                        'correct_answer': _format_correct_answers(question.options, question.correct_answers),
                        'explanation': question.explanation,
                        'points': question.points,
                    }
                )

            percent = round((earned_points / total_points) * 100, 1) if total_points else 0.0
            grade = _grade_from_percent(percent)

            st.session_state[result_key] = {
                'earned_points': earned_points,
                'total_points': total_points,
                'percent': percent,
                'grade': grade,
                'details': detailed_results,
            }

        if result_key in st.session_state:
            result = st.session_state[result_key]

            m1, m2, m3 = st.columns(3)
            m1.metric('Баллы', f"{result['earned_points']} / {result['total_points']}")
            m2.metric('Процент', f"{result['percent']}%")
            m3.metric('Оценка', result['grade'])

            if result['grade'] == 5:
                st.success('Отлично. Тема усвоена очень хорошо.')
            elif result['grade'] == 4:
                st.success('Хороший результат. Материал в целом понятен.')
            elif result['grade'] == 3:
                st.warning('Базовое понимание есть, но тему стоит повторить.')
            else:
                st.error('Тему лучше пройти ещё раз и затем повторить тест.')

            st.markdown('### Разбор ответов')
            for idx, item in enumerate(result['details'], start=1):
                with st.expander(f"Вопрос {idx}: {'✅ Верно' if item['is_correct'] else '❌ Неверно'}"):
                    st.write(item['prompt'])
                    st.markdown(f"**Твой ответ:** {item['user_answer'] or 'Нет ответа'}")
                    st.markdown(f"**Правильный ответ:** {item['correct_answer']}")
                    if item['explanation']:
                        st.markdown(f"**Пояснение:** {item['explanation']}")