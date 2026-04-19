from __future__ import annotations

import time
from typing import Optional

from app.core.db_factory import build_connection
from app.core.models import ExecutionResult, Task



def execute_sql(
    sql: str,
    task: Optional[Task] = None,
    *,
    schema_sql: str = '',
    seed_sql: str = '',
    explain: bool = False,
) -> ExecutionResult:
    start = time.perf_counter()
    connection = None

    try:
        connection = build_connection(task, schema_sql=schema_sql, seed_sql=seed_sql)
        cursor = connection.execute(sql)

        columns = [column[0] for column in (cursor.description or [])]
        rows = cursor.fetchall() if cursor.description else []

        plan_lines: list[str] = []
        if explain:
            try:
                explain_cursor = connection.execute(f'EXPLAIN {sql}')
                explain_rows = explain_cursor.fetchall()
                for row in explain_rows:
                    plan_lines.append(' | '.join(str(item) for item in row))
            except Exception as plan_error:  # pragma: no cover
                plan_lines.append(f'План выполнения недоступен: {plan_error}')

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return ExecutionResult(
            success=True,
            columns=columns,
            rows=[list(row) for row in rows],
            query_ms=elapsed_ms,
            plan=plan_lines,
        )
    except Exception as error:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return ExecutionResult(
            success=False,
            error=str(error),
            query_ms=elapsed_ms,
        )
    finally:
        if connection is not None:
            connection.close()
