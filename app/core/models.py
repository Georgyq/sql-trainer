from __future__ import annotations

from typing import Any, List, Optional

from pydantic import BaseModel, Field


class TaskCheck(BaseModel):
    ordered: bool = False


class TaskTestCase(BaseModel):
    name: str
    seed_sql: str
    schema_sql: str = ''
    solution_sql: str = ''


class Task(BaseModel):
    id: str
    title: str
    difficulty: str
    topic: str
    description: str
    schema_sql: str
    seed_sql: str
    solution_sql: str
    check: TaskCheck = Field(default_factory=TaskCheck)
    hints: List[str] = Field(default_factory=list)
    explanation: str = ''
    test_cases: List[TaskTestCase] = Field(default_factory=list)


class LessonExample(BaseModel):
    title: str
    sql: str
    explanation: str = ''
    description: str = ''
    expected_result_note: str = ''
    key_points: List[str] = Field(default_factory=list)


class LessonSection(BaseModel):
    title: str
    theory: str
    syntax: str = ''
    important_points: List[str] = Field(default_factory=list)
    examples: List[LessonExample] = Field(default_factory=list)
    pitfalls: List[str] = Field(default_factory=list)
    checklist: List[str] = Field(default_factory=list)


class LessonQuizQuestion(BaseModel):
    prompt: str
    options: List[str] = Field(default_factory=list)
    correct_answers: List[int] = Field(default_factory=list)
    explanation: str = ''
    multiple: bool = False
    points: int = 1


class Lesson(BaseModel):
    id: str
    title: str
    topic: str
    summary: str = ''
    body: str = ''
    learning_goals: List[str] = Field(default_factory=list)
    schema_sql: str = ''
    seed_sql: str = ''
    sections: List[LessonSection] = Field(default_factory=list)
    examples: List[LessonExample] = Field(default_factory=list)
    quick_reference: List[str] = Field(default_factory=list)
    common_mistakes: List[str] = Field(default_factory=list)
    interview_notes: List[str] = Field(default_factory=list)
    quiz: List[LessonQuizQuestion] = Field(default_factory=list)


class ExecutionResult(BaseModel):
    success: bool
    columns: List[str] = Field(default_factory=list)
    rows: List[List[Any]] = Field(default_factory=list)
    error: Optional[str] = None
    query_ms: Optional[float] = None
    plan: List[str] = Field(default_factory=list)


class LintIssue(BaseModel):
    code: str = ''
    description: str
    line_no: Optional[int] = None
    line_pos: Optional[int] = None


class CheckResult(BaseModel):
    is_correct: bool
    score: int
    message: str
    user_result: ExecutionResult
    expected_result: Optional[ExecutionResult] = None
    analyzer_hints: List[str] = Field(default_factory=list)
    lint_issues: List[LintIssue] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    passed_tests: int = 0
    total_tests: int = 1
    mismatch_details: List[str] = Field(default_factory=list)