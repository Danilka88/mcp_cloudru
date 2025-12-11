"""Инструменты для MCP-сервера 'HR-Аналитик'."""

# Импортируем, чтобы server.py мог их найти
from .parse_resume import parse_resume
from .analyze_github_repo import analyze_github_repository
from .generate_interview_questions import generate_interview_questions
from .candidate_feedback import candidate_feedback_prompt
from .search_candidate_profiles import search_candidate_profiles
