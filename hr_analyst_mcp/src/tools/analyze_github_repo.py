"""Инструмент для анализа GitHub-репозитория."""
import os
from typing import Dict, Optional

import httpx
from fastmcp import Context
from mcp.shared.exceptions import McpError, ErrorData
from opentelemetry import trace
from pydantic import Field

from ..logic.github_analyzer import analyze_repository_full, parse_github_url
from ..mcp_instance import mcp
from .utils import TextContent, ToolResult

# OpenTelemetry tracer
tracer = trace.get_tracer(__name__)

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
    
    note = tech_stack.get('analysis_note')
    if note:
        text += f"\n**Примечание:** {note}\n"
            
    return text

@mcp.tool()
async def analyze_github_repository(
    repo_url: str = Field(
        description="Полный URL-адрес публичного GitHub-репозитория для анализа."
    ),
    github_token: Optional[str] = Field(
        default=None, 
        description="Опциональный токен GitHub. Если не указан, будет использован GITHUB_TOKEN из переменных окружения."
    ),
    ctx: Context = None
) -> ToolResult:
    """
    Анализирует публичный GitHub-репозиторий для создания его технического профиля.

    Инструмент асинхронно извлекает основную информацию (описание, языки), 
    находит файлы зависимостей (pyproject.toml, requirements.txt, package.json) и 
    парсит их для составления списка используемых библиотек и фреймворков.
    Результат предназначен для быстрой оценки технологического стека проекта.

    Args:
        repo_url (str): Полный и валидный URL репозитория на github.com.
            Пример: 'https://github.com/Danilka88/vtb_app_api'
        github_token (Optional[str]): Персональный токен доступа GitHub. 
            Приоритетнее, чем переменная окружения.
        ctx (Context): Контекст вызова для логирования (передается автоматически).

    Returns:
        ToolResult: Объект с результатами анализа.

    Raises:
        McpError: При ошибках валидации, сетевых запросов или анализа.

    Note:
        Для надежного анализа зависимостей рекомендуется предоставлять `github_token`
        или установить переменную окружения `GITHUB_TOKEN`.
    """
    with tracer.start_as_current_span("analyze_github_repository") as span: 
        span.set_attribute("repo_url", repo_url) 
        if ctx:
            await ctx.info(f"🚀 Начинаем анализ репозитория: {repo_url}") 
            await ctx.report_progress(progress=0, total=100) 

        token = github_token or os.getenv("GITHUB_TOKEN")
        if not token:
            if ctx:
                await ctx.warning("⚠️ GITHUB_TOKEN не найден. Анализ зависимостей может быть неполным или неудачным из-за лимитов API.")
            span.set_attribute("github_token_provided", False)
        else:
            span.set_attribute("github_token_provided", True)

        try:
            if ctx: await ctx.info("📝 Парсинг URL...")
            owner, repo = parse_github_url(repo_url)
            span.set_attribute("repo_owner", owner) 
            span.set_attribute("repo_name", repo) 
            if ctx: await ctx.report_progress(progress=10, total=100) 

            if ctx: await ctx.info("📡 Запрос основной информации, языков и зависимостей...")
            full_analysis_data = await analyze_repository_full(owner, repo, token)
            if ctx: await ctx.report_progress(progress=80, total=100)

            if ctx: await ctx.info("📄 Форматирование отчета...")
            # Дополняем структуру для соответствия полному дизайну
            full_analysis_data["hr_summary"] = {
                "project_profile": "Полный анализ выполнен. Извлечены зависимости.",
                "complexity_assessment": "Требуется интерпретация LLM", 
                "key_skills_for_vacancy": full_analysis_data.get("tech_stack_analysis", {}).get("detected_dependencies", []),
                "suggested_screening_questions": []
            }
            formatted_text = format_full_analysis(full_analysis_data)
            
            if ctx:
                await ctx.info("✅ Анализ завершен успешно.") 
                await ctx.report_progress(progress=100, total=100)
            
            span.set_attribute("success", True) 

            return ToolResult(
                content=[TextContent(type="text", text=formatted_text)],
                structured_content=full_analysis_data
            )

        except (ValueError, httpx.HTTPStatusError, httpx.RequestError) as e:
            error_message = f"❌ Ошибка при анализе репозитория: {e}" 
            if ctx:
                await ctx.error(error_message)
            span.set_attribute("success", False) 
            span.set_attribute("error.message", str(e)) 
            raise McpError( 
                ErrorData(
                    code=-32603, 
                    message=str(e)
                )
            )