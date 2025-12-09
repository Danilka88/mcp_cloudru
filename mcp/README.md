# MCP-сервер 'HR-Аналитик'

Это MCP-сервер, предоставляющий инструменты для HR-агента, разработанный в рамках кейса Cloud.ru "MCP for Business AI Transformation".

## Доступные инструменты:
- **`parse_resume`**: Парсинг и анализ резюме.
- **`analyze_github_repository`**: Анализ GitHub-репозиториев для оценки технологического стека.

## Настройка и запуск
1.  Установите менеджер пакетов `uv` (если еще не установлен).
2.  Создайте виртуальное окружение: `python3 -m venv venv`.
3.  Активируйте виртуальное окружение: `source venv/bin/activate` (для Linux/macOS) или `.\venv\Scripts\activate` (для Windows).
4.  Установите зависимости: `uv sync`.
5.  Создайте файл `.env` на основе `.env.example` и заполните необходимые переменные окружения.
6.  Запустите сервер: `uv run python src/server.py`.

## Структура проекта
```
mcp/
├── .env.example
├── pyproject.toml
├── README.md
├── src/
│   ├── mcp_instance.py
│   ├── server.py
│   └── tools/
│       ├── __init__.py
│       ├── analyze_github_repo.py
│       ├── parse_resume.py
│       └── utils.py
└── venv/
```
