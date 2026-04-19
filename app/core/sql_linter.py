from __future__ import annotations

from typing import List

from app.core.models import LintIssue



def lint_sql(sql: str) -> list[LintIssue]:
    try:
        from sqlfluff.core import Linter
    except Exception as error:  # pragma: no cover
        return [LintIssue(description=f'SQLFluff недоступен: {error}')]

    try:
        linter = Linter(dialect='duckdb')
        lint_result = linter.lint_string(sql)
        violations = lint_result.get_violations()
    except Exception as error:  # pragma: no cover
        return [LintIssue(description=f'Не удалось выполнить lint-проверку: {error}')]

    issues: List[LintIssue] = []
    for violation in violations:
        code = ''
        try:
            code = violation.rule_code() or ''
        except Exception:
            code = getattr(violation, 'rule_code', '') or ''

        issues.append(
            LintIssue(
                code=str(code),
                description=getattr(violation, 'description', str(violation)),
                line_no=getattr(violation, 'line_no', None),
                line_pos=getattr(violation, 'line_pos', None),
            )
        )

    return issues
