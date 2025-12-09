from typing import Dict, Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field

from model_context_protocol import ModelContextProtocol, tool
import uvicorn

app = FastAPI(
    title="HR-Аналитик MCP",
    description="MCP-сервер для HR-агента, предоставляющий инструменты для анализа резюме и GitHub-репозиториев.",
    version="0.1.0",
)

mcp = ModelContextProtocol(app=app)

@mcp.tool()
def parse_resume(
    file_path: str = Field(description="Путь к файлу с резюме (локальный или URL)."),
    filter_criteria: Optional[str] = Field(default=None, description="Строка с критериями фильтрации в свободной форме, например: 'нужен опыт в Python не менее 3 лет и знание FastAPI'.")
) -> Dict:
    """
    Анализирует файл резюме, извлекает структурированную информацию и проверяет соответствие критериям.
    Поддерживаемые форматы: PDF, DOCX, RTF, TXT, MD.
    """
    # TODO: Реализовать логику парсинга и анализа резюме
    print(f"Вызван инструмент parse_resume для файла: {file_path}")
    return {
        "status": "success",
        "message": "Функция parse_resume пока не реализована.",
        "file_path": file_path,
        "filter_criteria": filter_criteria,
        "extracted_data": {},
        "filter_result": {"match": False, "reasoning": "Функция parse_resume пока не реализована."}
    }

@mcp.tool()
def analyze_github_repository(
    repo_url: str = Field(description="URL ссылка на GitHub репозиторий, например: 'https://github.com/owner/repo'."),
    github_token: Optional[str] = Field(default=None, description="Опциональный токен GitHub для повышения лимитов API.")
) -> Dict:
    """
    Анализирует GitHub-репозиторий: определяет стек, зависимости, сложность и формирует структурированный отчет.
    Предназначен для нетехнических специалистов (HR, менеджеров).
    """
    # TODO: Реализовать логику анализа GitHub-репозитория
    print(f"Вызван инструмент analyze_github_repository для репозитория: {repo_url}")
    return {
        "status": "success",
        "message": "Функция analyze_github_repository пока не реализована.",
        "repo_url": repo_url,
        "github_token_provided": bool(github_token),
        "tech_stack_analysis": {},
        "hr_summary": {"project_profile": "Функция analyze_github_repository пока не реализована."}
    }

if __name__ == "__main__":
    # Для локального запуска: uvicorn mcp.app.main:app --reload
    uvicorn.run(app, host="0.0.0.0", port=8000)
