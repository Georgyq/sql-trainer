
from app.core.content_loader import load_tasks



def test_tasks_can_be_loaded() -> None:
    tasks = load_tasks()
    assert tasks
    assert any(task.id == 'select_001' for task in tasks)
    assert any(task.id == 'window_rank_001' for task in tasks)
