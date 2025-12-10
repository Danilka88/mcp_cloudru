"Инструмент для парсинга и анализа резюме."
from typing import Dict, Optional, Any

from pydantic import Field
from fastmcp import Context

from src.mcp_instance import mcp
from src.tools.utils import ToolResult, TextContent
from src.logic.resume_parser import parse_resume_full, ResumeParsingError


@mcp.tool()
async def parse_resume(
    file_url: str = Field(
        description="URL или локальный путь к файлу с резюме (PDF, DOCX, RTF, TXT)."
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
    """
    if ctx:
        await ctx.info(f"Начинаем извлечение текста из: {file_url}")
        
    try:
        # Вызываем упрощенную логику парсинга
        parsed_data = parse_resume_full(file_url)
        
        raw_text = parsed_data.get("raw_text", "")
        # Для content отдаем только начало текста, чтобы не переполнять вывод
        snippet = raw_text[:700] + "..." if len(raw_text) > 700 else raw_text
        formatted_text = f"Текст успешно извлечен (всего {len(raw_text)} символов):\n\n{snippet}"

        if ctx:
            await ctx.info("Извлечение текста завершено успешно.")

        return ToolResult(
            content=[TextContent(type="text", text=formatted_text)],
            structured_content=parsed_data  # Здесь будет полный raw_text
        )

    except ResumeParsingError as e:
        error_message = f"Ошибка извлечения текста: {e}"
        if ctx:
            await ctx.error(error_message)
        return ToolResult(
            content=[TextContent(type="text", text=error_message)],
            structured_content={"status": "error", "message": str(e)}
        )
    except Exception as e:
        error_message = f"Неизвестная ошибка: {e}"
        if ctx:
            await ctx.error(error_message)
        return ToolResult(
            content=[TextContent(type="text", text=error_message)],
            structured_content={"status": "error", "message": str(e)}
        )