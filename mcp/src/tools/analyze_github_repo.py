"""Инструмент для анализа GitHub-репозитория."""
from typing import Dict, Optional
import requests

from pydantic import Field
from fastmcp import Context

from ..mcp_instance import mcp
from .utils import ToolResult, TextContent
from ..logic.github_analyzer import parse_github_url, get_basic_repo_info


def format_basic_info(data: Dict) -> str:
    """Форматирует базовую информацию о репозитории в читаемый текст."""
    repo_info = data.get("repository_info", {})
    tech_stack = data.get("tech_stack_analysis", {})
    
    text = f"### Анализ репозитория: {repo_info.get('full_name', 'Неизвестно')}\n\n"
    text += f"**Описание:** {repo_info.get('description', 'Отсутствует')}\n"
    text += f"**Звёзды:** {repo_info.get('stars', 0)}\n"
    text += f"**Основной язык:** {repo_info.get('primary_language', 'Не определен')}\n\n"
    
    languages = tech_stack.get('language_distribution', {})
    if languages:
        text += "**Распределение языков:**\n"
        for lang, percentage in languages.items():
            text += f"- {lang}: {percentage}%\n"
            
    return text

@mcp.tool()
async def analyze_github_repository(
    repo_url: str = Field(description="URL ссылка на GitHub репозиторий, например: 'https://github.com/owner/repo'."),
    github_token: Optional[str] = Field(default=None, description="Опциональный токен GitHub для повышения лимитов API."),
    ctx: Context = None
) -> ToolResult:
    """
    Анализирует GitHub-репозиторий: определяет стек, зависимости, сложность и формирует структурированный отчет.
    Предназначен для нетехнических специалистов (HR, менеджеров).
    """
    if ctx:
        await ctx.info(f"Начинаем анализ репозитория: {repo_url}")

    try:
        owner, repo = parse_github_url(repo_url)

        # TODO: Передать github_token в get_basic_repo_info
        basic_info = get_basic_repo_info(owner, repo)
        
        # На данный момент возвращаем только базовую информацию
        # Более глубокий анализ будет добавлен на следующих шагах
        
        # Дополняем структуру для соответствия полному дизайну
        basic_info["hr_summary"] = {
            "project_profile": "Базовый анализ выполнен. Требуется глубокий анализ для полного профиля.",
            "complexity_assessment": "Не определена",
            "key_skills_for_vacancy": [],
            "suggested_screening_questions": []
        }
        
        formatted_text = format_basic_info(basic_info)

        if ctx:
            await ctx.info("Базовый анализ завершен успешно.")

        return ToolResult(
            content=[TextContent(type="text", text=formatted_text)],
            structured_content=basic_info
        )

    except (ValueError, requests.exceptions.RequestException) as e:
        error_message = f"Ошибка при анализе репозитория: {e}"
        if ctx:
            await ctx.error(error_message)
        return ToolResult(
            content=[TextContent(type="text", text=error_message)],
            structured_content={"status": "error", "message": str(e)}
        )
