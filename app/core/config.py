from pathlib import Path

APP_TITLE = 'SQL Trainer'
BASE_DIR = Path(__file__).resolve().parents[2]
CONTENT_DIR = BASE_DIR / 'content'
TASKS_DIR = CONTENT_DIR / 'tasks'
LESSONS_DIR = CONTENT_DIR / 'lessons'
SEEDS_DIR = CONTENT_DIR / 'seeds'
DATA_DIR = BASE_DIR / 'data'
DB_PATH = DATA_DIR / 'app.db'
DEFAULT_DUCKDB_DIALECT = 'duckdb'

DATA_DIR.mkdir(parents=True, exist_ok=True)
