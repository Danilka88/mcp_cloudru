"""Инструмент для парсинга и анализа резюме."""
from typing import Dict, Optional

from pydantic import Field
from fastmcp import Context

from src.mcp_instance import mcp
from src.tools.utils import ToolResult

@mcp.tool()
async def parse_resume(
    file_path: str = Field(description="Путь к файлу с резюме (локальный или URL)."),
    filter_criteria: Optional[str] = Field(default=None, description="Строка с критериями фильтрации в свободной форме, например: 'нужен опыт в Python не менее 3 лет и знание FastAPI'."),
    ctx: Context = None
) -> ToolResult:
    """
    Анализирует файл резюме, извлекает структурированную информацию и проверяет соответствие критериям.
    Поддерживаемые форматы: PDF, DOCX, RTF, TXT, MD.
    """
    # TODO: Реализовать логику парсинга и анализа резюме
    if ctx:
        await ctx.info(f"Инструмент parse_resume еще не реализован. Получен путь: {file_path}")
        
    return ToolResult(
        content=[{"type": "text", "text": "Инструмент parse_resume еще не реализован."}],
        structured_content={
            "status": "not_implemented",
            "file_path": file_path
        }
    )
