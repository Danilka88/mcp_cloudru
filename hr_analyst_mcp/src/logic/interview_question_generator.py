"""
Модуль с бизнес-логикой для сбора контекста GitHub-репозитория для последующей генерации вопросов для интервью.
"""
import json
from typing import Dict, Any, Optional

import requests
from fastmcp import Context
from opentelemetry import trace 
from mcp.shared.exceptions import McpError, ErrorData 

# Импорт базовой логики анализа GitHub
from .github_analyzer import analyze_repository_full, parse_github_url
from ..tools.utils import _require_env_vars 

# OpenTelemetry tracer
tracer = trace.get_tracer(__name__) 

async def generate_interview_questions_logic(
    repo_url: str,
    github_token: Optional[str] = None,
    ctx: Optional[Context] = None,
) -> Dict[str, Any]:
    """Собирает и возвращает структурированный контекст о GitHub-репозитории,
    который может быть использован для генерации вопросов для интервью.

    Args:
        repo_url (str): URL GitHub-репозитория для анализа.
        github_token (Optional[str]): Опциональный GITHUB_TOKEN для доступа к приватным репозиториям.
        ctx (Optional[Context]): Контекст вызова для логирования и отслеживания прогресса.

    Returns:
        Dict[str, Any]: Словарь с собранным контекстом репозитория.

    Raises:
        McpError: Если произошла ошибка при парсинге URL, доступе к GitHub API или другая непредвиденная ошибка.
    """
    with tracer.start_as_current_span("generate_interview_questions_logic") as span: 
        span.set_attribute("repo_url", repo_url) 
        if ctx:
            await ctx.info(f"🚀 Начинаем сбор контекста репозитория '{repo_url}' для генерации вопросов.") 
            await ctx.report_progress(progress=0, total=100) 
        
        token = github_token
        if not token:
            try:
                env_vars = _require_env_vars(["GITHUB_TOKEN"]) 
                token = env_vars["GITHUB_TOKEN"]
            except McpError:
                if ctx:
                    await ctx.warning("⚠️ GITHUB_TOKEN не найден в переменных окружения. Анализ зависимостей будет ограничен.") 
                span.set_attribute("github_token_provided", False) 
                token = None
        else:
            span.set_attribute("github_token_provided", True) 

        try:
            owner, repo_name = parse_github_url(repo_url)
            span.set_attribute("repo_owner", owner) 
            span.set_attribute("repo_name", repo_name) 

            if ctx:
                await ctx.report_progress(progress=25, total=100) 
                await ctx.info(f"🔍 Анализируем репозиторий: {owner}/{repo_name}") 

            analysis_data = await analyze_repository_full(owner, repo_name, token=token)
            
            if ctx:
                await ctx.report_progress(progress=75, total=100) 
                await ctx.info("📄 Формируем контекст репозитория.") 

        except ValueError as e:
            error_message = f"❌ Ошибка парсинга URL или неверный формат: {e}" 
            if ctx:
                await ctx.error(error_message)
            span.set_attribute("success", False) 
            span.set_attribute("error.message", str(e)) 
            raise McpError( 
                ErrorData(
                    code=-32602, 
                    message=error_message
                )
            )
        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            error_message = f"❌ Ошибка доступа к GitHub API: {e}" 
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
        except Exception as e:
            error_message = f"❌ Неизвестная ошибка при анализе репозитория: {e}" 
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

    repo_info = analysis_data.get("repository_info", {})
    tech_stack_analysis = analysis_data.get("tech_stack_analysis", {})

    # Формируем полный контекст репозитория
    repository_context = {
        "description": repo_info.get("description", "Отсутствует описание."),
        "primary_language": repo_info.get("primary_language", "Не определен."),
        "star_gazers_count": repo_info.get("stars"),
        "forks_count": repo_info.get("forks_count"),
        "license": repo_info.get("license"),
        "detected_dependencies": tech_stack_analysis.get("detected_dependencies", []),
        "language_distribution": tech_stack_analysis.get("language_distribution", {}),
        "url": repo_info.get("url")
    }

    if ctx:
        await ctx.info(f"✅ Контекст репозитория '{repo_url}' собран успешно.") 
        await ctx.report_progress(progress=100, total=100) 
    span.set_attribute("success", True) 

    return {
        "status": "success",
        "message": "Контекст репозитория собран успешно.",
        "repository_context": repository_context
    }