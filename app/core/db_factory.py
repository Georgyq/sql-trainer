from __future__ import annotations

import duckdb

from app.core.models import Task
from app.core.utils import split_sql_script



def build_connection(task: Task | None = None, *, schema_sql: str = '', seed_sql: str = '') -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(database=':memory:')

    if task is not None:
        schema_sql = task.schema_sql
        seed_sql = task.seed_sql

    for statement in split_sql_script(schema_sql):
        connection.execute(statement)

    for statement in split_sql_script(seed_sql):
        connection.execute(statement)

    return connection
