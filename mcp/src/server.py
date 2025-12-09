"""Главный файл для запуска MCP-сервера 'HR-Аналитик'."""
import os
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# Импортируем единый экземпляр FastMCP
from .mcp_instance import mcp

# Импортируем инструменты, чтобы они зарегистрировались в mcp
from .tools import *


def main():
    """Запуск MCP сервера с HTTP транспортом."""
    port = int(os.getenv("PORT", "8000"))
    host = "0.0.0.0"

    print("=" * 60)
    print("🤖 ЗАПУСК MCP-СЕРВЕРА: HR-АНАЛИТИК")
    print("=" * 60)
    print(f"🚀 MCP Endpoint: http://{host}:{port}/mcp")
    print(f"📊 Prometheus Metrics: http://{host}:{port}/metrics")
    print(f"🏥 Health Check: http://{host}:{port}/health")
    print("=" * 60)

    mcp.run(transport="streamable-http", host=host, port=port)


if __name__ == "__main__":
    main()
