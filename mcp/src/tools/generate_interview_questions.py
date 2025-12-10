"""
Инструмент для сбора контекста GitHub-репозитория для генерации вопросов для интервью.
"""
from typing import Dict, Optional, Any, List

from pydantic import Field
from fastmcp import Context

from src.mcp_instance import mcp
from src.tools.utils import ToolResult, TextContent
from src.logic.interview_question_generator import generate_interview_questions_logic


@mcp.tool()
async def generate_interview_questions(
    repo_url: str = Field(
        description="URL GitHub-репозитория для анализа (например, https://github.com/owner/repo)."
    ),
    github_token: Optional[str] = Field(
        default=None,
        description="Опциональный GITHUB_TOKEN для доступа к приватным репозиториям или для получения полной информации о зависимостях в публичных репозиториях."
    ),
    ctx: Context = None
) -> ToolResult:
    """Собирает структурированный контекст о GitHub-репозитории для последующей генерации вопросов для интервью.

    Этот инструмент анализирует предоставленный GitHub-репозиторий и извлекает информацию о его технологическом стеке,
    архитектуре и особенностях. Полученный контекст затем может быть использован вызывающей LLM для самостоятельной
    генерации 20 вопросов для технического интервью.

    Args:
        repo_url (str): Полный URL-адрес GitHub-репозитория.
        github_token (Optional[str]): Токен доступа GitHub. Рекомендуется для полноценного анализа.
        ctx (Context): Контекст вызова для логирования (передается автоматически).

    Returns:
        ToolResult: Объект, содержащий собранный структурированный контекст репозитория.
    """
    if ctx:
        await ctx.info(f"Вызван инструмент generate_interview_questions для сбора контекста репозитория: {repo_url}")
        
    try:
        collected_data = await generate_interview_questions_logic(
            repo_url=repo_url, github_token=github_token, ctx=ctx
        )
        
        status = collected_data.get("status")
        message = collected_data.get("message")
        repository_context = collected_data.get("repository_context", None)

        if status == "error":
            if ctx:
                await ctx.error(f"Ошибка при сборе контекста репозитория: {message}")
            return ToolResult(
                content=[TextContent(type="text", text=f"Ошибка: {message}")],
                structured_content={"status": status, "message": message, "repository_context": repository_context}
            )
        
        # Краткое текстовое представление для content
        content_text = (
            f"Контекст репозитория '{repo_url}' успешно собран. "
            f"Основной язык: {repository_context.get('primary_language', 'Не определен')}. "
            f"Найдено {len(repository_context.get('detected_dependencies', []))} зависимостей. "
            f"Используйте `structured_content` для получения полной информации и генерации вопросов."
        )
        
        if ctx:
            await ctx.info("Сбор контекста репозитория завершен успешно.")

        return ToolResult(
            content=[TextContent(type="text", text=content_text)],
            structured_content=collected_data
        )

    except Exception as e:
        error_message = f"Неизвестная ошибка при сборе контекста репозитория: {e}"
        if ctx:
            await ctx.error(error_message)
        return ToolResult(
            content=[TextContent(type="text", text=error_message)],
            structured_content={"status": "error", "message": str(e), "repository_context": None}
        )