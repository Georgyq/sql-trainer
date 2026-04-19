from __future__ import annotations

from decimal import Decimal
from typing import Any


def split_sql_script(script: str) -> list[str]:
    statements: list[str] = []
    current: list[str] = []
    in_single_quote = False
    in_double_quote = False

    for char in script:
        if char == "'" and not in_double_quote:
            in_single_quote = not in_single_quote
        elif char == '"' and not in_single_quote:
            in_double_quote = not in_double_quote

        if char == ';' and not in_single_quote and not in_double_quote:
            statement = ''.join(current).strip()
            if statement:
                statements.append(statement)
            current = []
            continue

        current.append(char)

    tail = ''.join(current).strip()
    if tail:
        statements.append(tail)

    return statements



def normalize_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (list, tuple)):
        return [normalize_value(item) for item in value]
    if value is None:
        return None
    if isinstance(value, (int, float, str, bool)):
        return value
    return str(value)



def normalize_rows(rows: list[list[Any]], ordered: bool) -> list[list[Any]]:
    normalized = [[normalize_value(cell) for cell in row] for row in rows]
    if ordered:
        return normalized
    return sorted(normalized, key=lambda row: repr(row))
