"""
Инструмент для сбора контекста GitHub-репозитория для генерации вопросов для интервью.
"""
from typing import Dict, Optional, Any, List

from pydantic import Field
from fastmcp import Context
from opentelemetry import trace 
from mcp.shared.exceptions import McpError, ErrorData 

from ..mcp_instance import mcp
from .utils import ToolResult, TextContent
from ..logic.interview_question_generator import generate_interview_questions_logic


# OpenTelemetry tracer
tracer = trace.get_tracer(__name__) 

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

    Raises:
        McpError: Если произошла ошибка при сборе контекста репозитория.
    """
    with tracer.start_as_current_span("generate_interview_questions") as span: 
        span.set_attribute("repo_url", repo_url) 
        if ctx:
            await ctx.info(f"🚀 Вызван инструмент generate_interview_questions для сбора контекста репозитория: {repo_url}") 
            await ctx.report_progress(progress=0, total=100) 
        
        try:
            collected_data = await generate_interview_questions_logic(
                repo_url=repo_url, github_token=github_token, ctx=ctx
            )
            
            status = collected_data.get("status")
            message = collected_data.get("message")
            repository_context = collected_data.get("repository_context", None)

            if status == "error":
                error_message = f"❌ Ошибка при сборе контекста репозитория: {message}"
                if ctx:
                    await ctx.error(error_message)
                span.set_attribute("success", False) 
                span.set_attribute("error.message", message) 
                raise McpError(
                    ErrorData(
                        code=-32603,
                        message=error_message
                    )
                )
            
            # Краткое текстовое представление для content
            content_text = (
                f"✅ Контекст репозитория '{repo_url}' успешно собран. " 
                f"Основной язык: {repository_context.get('primary_language', 'Не определен')}. "
                f"Найдено {len(repository_context.get('detected_dependencies', []))} зависимостей. "
                f"Используйте `structured_content` для получения полной информации и генерации вопросов."
            )
            
            if ctx:
                await ctx.info("✅ Сбор контекста репозитория завершен успешно.") 
                await ctx.report_progress(progress=100, total=100) 
            span.set_attribute("success", True) 

            return ToolResult(
                content=[TextContent(type="text", text=content_text)],
                structured_content=collected_data
            )

        except McpError as e:
            if ctx:
                error_msg_for_log = getattr(e, 'message', getattr(e.data, 'message', str(e)))
                await ctx.error(f"❌ Ошибка в логике generate_interview_questions: {error_msg_for_log}")
            span.set_attribute("success", False)
            span.set_attribute("error.message", getattr(e, 'message', getattr(e.data, 'message', str(e))))
            raise e
        except Exception as e:
            error_message = f"❌ Неизвестная ошибка при сборе контекста репозитория: {e}" 
            if ctx:
                await ctx.error(error_message)
            span.set_attribute("success", False) 
            span.set_attribute("error.message", str(e)) 
            raise McpError( 
                ErrorData(
                    code=-32603,
                    message=error_message
                )
            )