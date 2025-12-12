"""Инструмент для парсинга и анализа резюме."""
from typing import Dict, Optional, Any

from pydantic import Field
from fastmcp import Context
from opentelemetry import trace 
from mcp.shared.exceptions import McpError, ErrorData 

from ..mcp_instance import mcp
from .utils import ToolResult, TextContent
from ..logic.resume_parser import parse_resume_full


# OpenTelemetry tracer
tracer = trace.get_tracer(__name__) 

@mcp.tool()
async def parse_resume( 
    file_url: str = Field(
        description="URL или локальный путь к файлу с резюме (PDF, DOCX, RTF, TXT, MD)."
    ),
    ctx: Context = None
) -> ToolResult:
    """Извлекает весь текст из файла с резюме.

    Инструмент принимает ссылку на файл, извлекает из него весь сырой текст и
    возвращает его для дальнейшей обработки LLM (например, для саммаризации).
    Поддерживаемые форматы: PDF, DOCX, RTF, TXT, MD.

    Args:
        file_url (str): URL (http/https/file) или локальный путь к файлу резюме.
        ctx (Context): Контекст вызова для логирования (передается автоматически).

    Returns:
        ToolResult: Объект, содержащий извлеченный сырой текст.

    Raises:
        McpError: Если произошла ошибка при парсинге резюме.
    """
    with tracer.start_as_current_span("parse_resume") as span: 
        span.set_attribute("file_url", file_url) 
        if ctx:
            await ctx.info(f"🚀 Начинаем извлечение текста из: {file_url}") 
            await ctx.report_progress(progress=0, total=100) 
        
        try:
            # Вызываем упрощенную логику парсинга
            parsed_data = await parse_resume_full(file_url, ctx) 
            
            raw_text = parsed_data.get("raw_text", "")
            # Для content отдаем только начало текста, чтобы не переполнять вывод
            snippet = raw_text[:700] + "..." if len(raw_text) > 700 else raw_text
            formatted_text = f"✅ Текст успешно извлечен (всего {len(raw_text)} символов):\n\n{snippet}" 

            if ctx:
                await ctx.info("✅ Извлечение текста завершено успешно.") 
                await ctx.report_progress(progress=100, total=100) 
            span.set_attribute("success", True) 

            return ToolResult(
                content=[TextContent(type="text", text=formatted_text)],
                structured_content=parsed_data  # Здесь будет полный raw_text
            )

        except McpError as e:
            if ctx:
                error_msg_for_log = getattr(e, 'message', getattr(e.data, 'message', str(e)))
                await ctx.error(f"❌ Ошибка при парсинге резюме: {error_msg_for_log}")
            span.set_attribute("success", False)
            span.set_attribute("error.message", getattr(e, 'message', getattr(e.data, 'message', str(e))))
            raise e
        except Exception as e:
            error_message = f"❌ Неизвестная ошибка: {e}" 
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