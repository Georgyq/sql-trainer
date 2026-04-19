
from __future__ import annotations

from collections import Counter

from app.core.models import CheckResult, ExecutionResult, Task
from app.core.sql_executor import execute_sql
from app.core.utils import normalize_rows



def _format_row(row: list) -> str:
    return ', '.join(repr(cell) for cell in row)



def compare_results_detailed(
    user_result: ExecutionResult,
    expected_result: ExecutionResult,
    ordered: bool,
) -> tuple[bool, list[str]]:
    details: list[str] = []

    if not user_result.success or not expected_result.success:
        details.append('Не удалось сравнить результаты из-за ошибки выполнения.')
        return False, details

    user_columns = user_result.columns
    expected_columns = expected_result.columns

    if user_columns != expected_columns:
        details.append(
            f'Не совпадают столбцы. Ожидались {expected_columns}, получены {user_columns}.'
        )
        return False, details

    user_rows = normalize_rows(user_result.rows, ordered=ordered)
    expected_rows = normalize_rows(expected_result.rows, ordered=ordered)

    if user_rows == expected_rows:
        return True, details

    if len(user_rows) != len(expected_rows):
        details.append(
            f'Не совпадает количество строк: ожидалось {len(expected_rows)}, получено {len(user_rows)}.'
        )

    if ordered:
        for index, (expected_row, user_row) in enumerate(zip(expected_rows, user_rows), start=1):
            if expected_row != user_row:
                details.append(
                    f'Первая разница в строке {index}: ожидалось [{_format_row(expected_row)}], '
                    f'получено [{_format_row(user_row)}].'
                )
                break

        if len(expected_rows) > len(user_rows):
            details.append(
                f'Не хватает строк, начиная с: [{_format_row(expected_rows[len(user_rows)])}].'
            )
        elif len(user_rows) > len(expected_rows):
            details.append(
                f'Есть лишние строки, начиная с: [{_format_row(user_rows[len(expected_rows)])}].'
            )
    else:
        expected_counter = Counter(_format_row(row) for row in expected_rows)
        user_counter = Counter(_format_row(row) for row in user_rows)

        missing_rows = list((expected_counter - user_counter).elements())
        extra_rows = list((user_counter - expected_counter).elements())

        if missing_rows:
            details.append(f'Отсутствуют ожидаемые строки, например: [{missing_rows[0]}].')
        if extra_rows:
            details.append(f'Есть лишние строки, например: [{extra_rows[0]}].')

    if not details:
        details.append('Результат не совпал, но точную причину определить не удалось.')

    return False, details



def _run_case(
    *,
    name: str,
    user_sql: str,
    schema_sql: str,
    seed_sql: str,
    solution_sql: str,
    ordered: bool,
    explain: bool = False,
) -> tuple[bool, list[str], ExecutionResult, ExecutionResult | None]:
    user_result = execute_sql(
        user_sql,
        schema_sql=schema_sql,
        seed_sql=seed_sql,
        explain=explain,
    )

    if not user_result.success:
        return False, [f'Запрос не выполнился: {user_result.error}'], user_result, None

    expected_result = execute_sql(
        solution_sql,
        schema_sql=schema_sql,
        seed_sql=seed_sql,
        explain=False,
    )

    is_match, details = compare_results_detailed(user_result, expected_result, ordered=ordered)
    return is_match, details, user_result, expected_result



def check_solution(task: Task, user_sql: str, *, include_plan: bool = True) -> CheckResult:
    case_results: list[dict] = []
    mismatch_details: list[str] = []

    total_tests = 1 + len(task.test_cases)
    passed_tests = 0

    main_passed, main_details, main_user_result, main_expected_result = _run_case(
        name='Основной тест',
        user_sql=user_sql,
        schema_sql=task.schema_sql,
        seed_sql=task.seed_sql,
        solution_sql=task.solution_sql,
        ordered=task.check.ordered,
        explain=include_plan,
    )

    case_results.append(
        {
            'name': 'Основной тест',
            'passed': main_passed,
            'details': main_details,
        }
    )

    if main_passed:
        passed_tests += 1
    else:
        mismatch_details.extend([f'Основной тест: {detail}' for detail in main_details])

    if main_user_result.success:
        for test_case in task.test_cases:
            schema_sql = test_case.schema_sql or task.schema_sql
            solution_sql = test_case.solution_sql or task.solution_sql

            case_passed, case_details, _, _ = _run_case(
                name=test_case.name,
                user_sql=user_sql,
                schema_sql=schema_sql,
                seed_sql=test_case.seed_sql,
                solution_sql=solution_sql,
                ordered=task.check.ordered,
                explain=False,
            )

            case_results.append(
                {
                    'name': test_case.name,
                    'passed': case_passed,
                    'details': case_details,
                }
            )

            if case_passed:
                passed_tests += 1
            else:
                mismatch_details.extend([f'{test_case.name}: {detail}' for detail in case_details])

    is_correct = passed_tests == total_tests and main_user_result.success

    if not main_user_result.success:
        message = 'Запрос не выполнился. Исправь SQL-ошибку и попробуй снова.'
        score = 0
        reason = 'execution_error'
    elif is_correct:
        message = f'Решение корректно: пройдены все тесты ({passed_tests}/{total_tests}).'
        score = 100
        reason = 'match'
    else:
        message = f'Пройдено тестов: {passed_tests}/{total_tests}. Решение нужно доработать.'
        score = round((passed_tests / total_tests) * 100)
        reason = 'partial_match' if passed_tests > 0 else 'result_mismatch'

    return CheckResult(
        is_correct=is_correct,
        score=score,
        message=message,
        user_result=main_user_result,
        expected_result=main_expected_result,
        metadata={
            'reason': reason,
            'test_results': case_results,
        },
        passed_tests=passed_tests,
        total_tests=total_tests,
        mismatch_details=mismatch_details,
    )
