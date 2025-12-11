"""Утилиты для инструментов MCP."""

from typing import Dict, Any, Sequence
from dataclasses import dataclass

# Попытка импортировать TextContent и ToolResult из fastmcp.
# Если не удается, создаем свои для совместимости.
try:
    from fastmcp import ToolResult, TextContent
except ImportError:
    @dataclass
    class TextContent:
        """Обёртка для TextContent, если он не доступен в fastmcp."""
        type: str
        text: str

    @dataclass
    class ToolResult:
        """Обёртка для ToolResult, если он не доступен в fastmcp."""
        content: Sequence[TextContent]
        structured_content: Dict[str, Any] | None = None
        meta: Dict[str, Any] | None = None
