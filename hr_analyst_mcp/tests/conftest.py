import pytest
from unittest.mock import patch, AsyncMock
from typing import List, Dict, Any, Literal, Optional

# Импортируем pytest_httpx, чтобы убедиться, что он загружен
import pytest_httpx

# Mock Context class
class MockContext:
    def __init__(self):
        self.infos = []
        self.warnings = []
        self.errors = []
        self.debugs = []
        self.progress_reports = []

    async def info(self, message: str):
        self.infos.append(message)

    async def warning(self, message: str):
        self.warnings.append(message)

    async def error(self, message: str):
        self.errors.append(message)

    async def debug(self, message: str):
        self.debugs.append(message)

    async def report_progress(self, progress: int, total: int):
        self.progress_reports.append({"progress": progress, "total": total})

    def reset_mocks(self):
        self.infos = []
        self.warnings = []
        self.errors = []
        self.debugs = []
        self.progress_reports = []

@pytest.fixture
async def mock_context():
    """Фикстура для MockContext."""
    ctx = MockContext()
    yield ctx
    ctx.reset_mocks()

# Redefine ToolResult and TextContent for tests to match src/tools/utils.py
class TextContent(AsyncMock):
    def __init__(self, type: Literal["text"] = "text", text: str = "", **kwargs):
        super().__init__(**kwargs)
        self.type = type
        self.text = text

class ToolResult(AsyncMock):
    def __init__(
        self,
        content: List[TextContent],
        structured_content: Optional[Dict[str, Any]] = None,
        meta: Optional[Dict[str, Any]] = None,
        **kwargs
    ):
        super().__init__(**kwargs)
        self.content = content
        self.structured_content = structured_content
        self.meta = meta

# Глобально мокируем @mcp.tool декоратор
def pytest_configure(config):
    # Это позволяет нам мокировать mcp.tool до того, как какие-либо инструменты будут импортированы.
    # Таким образом, analyze_github_repository и другие будут являться функциями, а не FunctionTool объектами.
    
    # Создаем заглушку, которая имитирует поведение декоратора:
    # mcp.tool() возвращает декоратор, который затем применяется к функции.
    # Наша заглушка будет возвращать функцию без изменений.
    def mock_decorator_factory(*args, **kwargs):
        def decorator(func):
            return func # Просто возвращаем оригинальную функцию
        return decorator

    # Патчим mcp.tool. Поскольку mcp импортируется из mcp_instance,
    # нам нужно мокировать mcp_instance.mcp.tool
    # Patching здесь приведет к тому, что все последующие импорты инструментов
    # будут видеть мокированный @mcp.tool
    patch_mcp_tool = patch("src.mcp_instance.mcp.tool", side_effect=mock_decorator_factory)
    patch_mcp_tool.start()
    # Сохраняем патч в config, чтобы мы могли остановить его в pytest_unconfigure
    config._mcp_tool_patch = patch_mcp_tool

def pytest_unconfigure(config):
    # Останавливаем патч после завершения тестов
    if hasattr(config, "_mcp_tool_patch"):
        config._mcp_tool_patch.stop()