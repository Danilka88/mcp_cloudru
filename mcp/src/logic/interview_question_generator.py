"""
Модуль с бизнес-логикой для сбора контекста GitHub-репозитория для последующей генерации вопросов для интервью.
"""
import json
from typing import Dict, List, Any, Optional

import requests # Добавлен импорт requests
from fastmcp import Context

# Импорт базовой логики анализа GitHub
from src.logic.github_analyzer import analyze_repository_full, parse_github_url # Добавлен импорт parse_github_url
from src.tools.utils import ToolResult, TextContent


async def generate_interview_questions_logic(
    repo_url: str,
    github_token: Optional[str] = None,
    ctx: Optional[Context] = None,
) -> Dict[str, Any]:
    """
    Собирает и возвращает структурированный контекст о GitHub-репозитории,
    который может быть использован для генерации вопросов для интервью.
    """
    if ctx:
        await ctx.info(f"Начинаем сбор контекста репозитория '{repo_url}' для генерации вопросов.")

    # 1. Используем analyze_repository_full для получения высокоуровневой информации
    # analyze_repository_full не является async, поэтому не используем await
    try:
        owner, repo_name = parse_github_url(repo_url) # Нужен parse_github_url
        analysis_data = analyze_repository_full(owner, repo_name, token=github_token)
    except ValueError as e:
        error_message = f"Ошибка парсинга URL или неверный формат: {e}"
        if ctx:
            await ctx.error(error_message)
        return {
            "status": "error",
            "message": error_message,
            "repository_context": None
        }
    except requests.exceptions.RequestException as e: # Нужно импортировать requests
        error_message = f"Ошибка доступа к GitHub API: {e}"
        if ctx:
            await ctx.error(error_message)
        return {
            "status": "error",
            "message": error_message,
            "repository_context": None
        }
    except Exception as e:
        error_message = f"Неизвестная ошибка при анализе репозитория: {e}"
        if ctx:
            await ctx.error(error_message)
        return {
            "status": "error",
            "message": error_message,
            "repository_context": None
        }

    repo_info = analysis_data.get("repository_info", {})
    tech_stack_analysis = analysis_data.get("tech_stack_analysis", {})

    # Формируем полный контекст репозитория
    repository_context = {
        "description": repo_info.get("description", "Отсутствует описание."),
        "primary_language": repo_info.get("primary_language", "Не определен."),
        "star_gazers_count": repo_info.get("stars"), # Исправлено на 'stars'
        "forks_count": repo_info.get("forks_count"),
        "license": repo_info.get("license"),
        "detected_dependencies": tech_stack_analysis.get("detected_dependencies", []),
        "language_distribution": tech_stack_analysis.get("language_distribution", {}),
        "url": repo_info.get("url")
    }

    if ctx:
        await ctx.info(f"Контекст репозитория '{repo_url}' собран успешно.")

    return {
        "status": "success",
        "message": "Контекст репозитория собран успешно.",
        "repository_context": repository_context
    }