"Инструмент для анализа GitHub-репозитория."
from typing import Dict, Optional
import requests
import os

from pydantic import Field
from fastmcp import Context

from src.mcp_instance import mcp
from src.tools.utils import ToolResult, TextContent
from src.logic.github_analyzer import parse_github_url, analyze_repository_full


def format_full_analysis(data: Dict) -> str:
    """Форматирует полный результат анализа репозитория в читаемый текст."""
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
        text += "\n"

    dependencies = tech_stack.get('detected_dependencies', [])
    if dependencies:
        text += "**Обнаруженные библиотеки и фреймворки:**\n"
        text += ", ".join(dependencies)
        text += "\n"
            
    return text

@mcp.tool()
async def analyze_github_repository(
    repo_url: str = Field(
        description="Полный URL-адрес публичного GitHub-репозитория для анализа."
    ),
    github_token: Optional[str] = Field(
        default=None, 
        description="Опциональный токен GitHub для аутентифицированных запросов и повышения лимитов API."
    ),
    ctx: Context = None
) -> ToolResult:
    """Анализирует публичный GitHub-репозиторий для создания его технического профиля.

    Инструмент извлекает основную информацию (описание, языки), находит файлы
    зависимостей (такие как pyproject.toml, requirements.txt, package.json) и
    парсит их для составления списка используемых библиотек и фреймворков.
    Результат предназначен для быстрой оценки технологического стека проекта,
    например, для HR-специалистов.

    Args:
        repo_url (str): Полный и валидный URL репозитория на github.com.
            Пример: 'https://github.com/Danilka88/vtb_app_api'
        github_token (Optional[str]): Персональный токен доступа GitHub.
            Критически важен для анализа зависимостей, так как поисковый API
            GitHub требует аутентификации. Если не предоставлен, анализ
            зависимостей будет пропущен.
        ctx (Context): Контекст вызова для логирования (передается автоматически).

    Returns:
        ToolResult: Объект с результатами анализа, содержащий:
            - `content`: Отформатированный в Markdown текстовый отчет.
            - `structured_content`: JSON-объект с детальной информацией,
              включая `repository_info` и `tech_stack_analysis`.

    Raises:
        HTTPError: В случае сетевых проблем или если репозиторий не найден (404).

    Note:
        Для надежного анализа зависимостей настоятельно рекомендуется
        предоставлять `github_token`.
    """
    if ctx:
        await ctx.info(f"Начинаем полный анализ репозитория: {repo_url}")

    # Используем токен из аргументов, если нет - из переменных окружения
    token = github_token or os.getenv("GITHUB_TOKEN")

    try:
        owner, repo = parse_github_url(repo_url)
        
        if ctx:
            await ctx.report_progress(progress=10, total=100)

        full_analysis_data = analyze_repository_full(owner, repo, token)
        
        if ctx:
            await ctx.report_progress(progress=90, total=100)

        # Дополняем структуру для соответствия полному дизайну
        full_analysis_data["hr_summary"] = {
            "project_profile": "Полный анализ выполнен. Извлечены зависимости.",
            "complexity_assessment": "Требуется интерпретация LLM", # Будет добавлено позже
            "key_skills_for_vacancy": full_analysis_data.get("tech_stack_analysis", {}).get("detected_dependencies", []),
            "suggested_screening_questions": []
        }
        
        formatted_text = format_full_analysis(full_analysis_data)

        if ctx:
            await ctx.info("Полный анализ завершен успешно.")

        return ToolResult(
            content=[TextContent(type="text", text=formatted_text)],
            structured_content=full_analysis_data
        )

    except (ValueError, requests.exceptions.RequestException) as e:
        error_message = f"Ошибка при анализе репозитория: {e}"
        if ctx:
            await ctx.error(error_message)
        return ToolResult(
            content=[TextContent(type="text", text=error_message)],
            structured_content={"status": "error", "message": str(e)}
        )