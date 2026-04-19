from app.core.content_loader import get_task_by_id
from app.core.sql_checker import check_solution



def test_solution_matches_reference():
    task = get_task_by_id('select_001')
    assert task is not None
    result = check_solution(task, task.solution_sql)
    assert result.is_correct is True
