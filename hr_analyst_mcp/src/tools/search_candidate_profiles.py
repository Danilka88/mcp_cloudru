from ..mcp_instance import mcp
from typing import Literal, List, Dict, Any, Optional
import httpx 
import os
from pydantic import BaseModel, Field
from datetime import datetime

from fastmcp import Context
from opentelemetry import trace
from mcp.shared.exceptions import McpError, ErrorData
from .utils import _require_env_vars, ToolResult, TextContent

# OpenTelemetry tracer
tracer = trace.get_tracer(__name__)

class GitHubSearchParams(BaseModel):
    language: str | None = Field(None, description="Основной язык, e.g. Python")
    keywords: str | None = Field(None, description="Ключевые слова, e.g. 'fastapi django' (AND), OR для OR")
    location: str | None = Field(None, description="Локация, e.g. Moscow OR Russia")
    min_stars: int = Field(10, ge=0, description="Min total stars по всем репозиториям")
    min_repos: int = Field(3, ge=1, description="Min публичных репозиториев")
    min_followers: int = Field(5, ge=0, description="Min followers (фильтр после поиска)")
    experience_years: int | None = Field(None, ge=1, description="Min лет активности (по oldest repo created_at)")
    limit: int = Field(10, ge=1, le=20, description="Max профилей (для rate limits)")

@mcp.tool()
async def search_candidate_profiles(params: GitHubSearchParams, ctx: Context = None) -> ToolResult:
    """Ищет GitHub-профили разработчиков по вкладу в open-source.

    Полезно для HR: объективный sourcing по коду/активности.

    Args:
        params (GitHubSearchParams): Параметры поиска.
        ctx (Context): Контекст вызова для логирования (передается автоматически).

    Returns:
        ToolResult: Объект с результатами поиска, содержащий список найденных профилей.

    Raises:
        McpError: Если произошла ошибка при работе с GitHub API или превышен лимит запросов.
    """
    with tracer.start_as_current_span("search_candidate_profiles") as span:
        span.set_attribute("search_params", str(params.model_dump()))
        if ctx:
            await ctx.info("🚀 Начинаем поиск GitHub-профилей кандидатов.")
            await ctx.report_progress(progress=0, total=100)

        token = os.getenv("GITHUB_TOKEN")
        if not token:
            try:
                env_vars = _require_env_vars(["GITHUB_TOKEN"])
                token = env_vars["GITHUB_TOKEN"]
            except McpError:
                error_message = "❌ GITHUB_TOKEN не найден в переменных окружения. Для полноценного поиска укажите GITHUB_TOKEN."
                if ctx: await ctx.error(error_message)
                span.set_attribute("success", False)
                span.set_attribute("error.message", error_message)
                raise McpError(ErrorData(code=-32602, message=error_message))

        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"token {token}"

        base_url = "https://api.github.com"

        # Build query with qualifiers (GitHub syntax)
        query_parts = []
        if params.keywords:
            query_parts.append(params.keywords)
        if params.language:
            query_parts.append(f"language:{params.language}")
        if params.location:
            query_parts.append(f"location:{params.location}")
        query_parts.append(f"repos:>{params.min_repos - 1}")  # >N-1 для >=N
        query = " ".join(query_parts)  # Spaces = AND; use OR in keywords if needed

        results = []
        try:
            async with httpx.AsyncClient(timeout=60.0) as client: 
                # Search users (per_page=100 for efficiency, but limit results later)
                if ctx:
                    await ctx.report_progress(progress=25, total=100)
                    await ctx.info(f"🔍 Ищем пользователей по запросу: {query}")
                search_url = f"{base_url}/search/users?q={query}&per_page=100&sort=followers&order=desc"
                response = await client.get(search_url, headers=headers)
                
                if response.status_code == 429:
                    error_message = "❌ Превышен лимит запросов GitHub API. Подождите 60 секунд и попробуйте снова."
                    if ctx: await ctx.error(error_message)
                    span.set_attribute("success", False)
                    span.set_attribute("error.message", error_message)
                    raise McpError(ErrorData(code=-32603, message=error_message))
                if response.status_code == 403 and "abuse" in response.text.lower():
                    error_message = "❌ Обнаружено злоупотребление GitHub API. Используйте другой IP или подождите."
                    if ctx: await ctx.error(error_message)
                    span.set_attribute("success", False)
                    span.set_attribute("error.message", error_message)
                    raise McpError(ErrorData(code=-32603, message=error_message))
                response.raise_for_status()
                users = response.json().get("items", [])
                if not users:
                    if ctx: await ctx.warning("⚠️ Кандидатов не найдено. Ослабьте фильтры.")
                    span.set_attribute("success", True) 
                    return []

                if ctx:
                    await ctx.report_progress(progress=50, total=100)
                    await ctx.info(f"✨ Обрабатываем {len(users)} найденных пользователей.")
                
                # Process top candidates (limit * 2 buffer for filtering)
                for i, user in enumerate(users):
                    if len(results) >= params.limit:
                        break
                    
                    if ctx:
                        await ctx.report_progress(progress=50 + int((i / len(users)) * 40), total=100)

                    try:
                        # Get user details
                        user_url = f"{base_url}/users/{user['login']}"
                        user_resp = await client.get(user_url, headers=headers)
                        if user_resp.status_code != 200:
                            if ctx: await ctx.warning(f"⚠️ Пропускаем пользователя {user['login']} из-за ошибки API: {user_resp.status_code}")
                            continue
                        user_detail = user_resp.json()

                        # Skip if followers < min
                        if user_detail.get("followers", 0) < params.min_followers:
                            continue

                        # Get repos
                        repos_url = f"{base_url}/users/{user['login']}/repos?per_page=100&sort=pushed&direction=desc"
                        repos_resp = await client.get(repos_url, headers=headers)
                        if repos_resp.status_code != 200:
                            if ctx: await ctx.warning(f"⚠️ Пропускаем репозитории пользователя {user['login']} из-за ошибки API: {repos_resp.status_code}")
                            continue
                        repos = repos_resp.json()

                        # Calc total_stars
                        total_stars = sum(repo.get("stargazers_count", 0) for repo in repos)

                        if total_stars < params.min_stars:
                            continue

                        # Experience: years since oldest repo (if any)
                        experience_years = 0
                        if repos and params.experience_years:
                            oldest_created_at = min(repo["created_at"] for repo in repos)
                            experience_years = datetime.now().year - datetime.fromisoformat(oldest_created_at.replace("Z", "+00:00")).year 
                            if experience_years < params.experience_years:
                                continue

                        # Top repos (sorted by stars desc)
                        top_repos = sorted(
                            repos, key=lambda r: r.get("stargazers_count", 0), reverse=True
                        )[:5]

                        results.append({
                            "github_username": user_detail["login"],
                            "profile_url": user_detail["html_url"],
                            "name": user_detail.get("name") or user_detail["login"],
                            "bio": user_detail.get("bio") or "",
                            "location": user_detail.get("location") or "",
                            "email": user_detail.get("email") or "",
                            "public_repos": user_detail["public_repos"],
                            "followers": user_detail["followers"],
                            "total_stars": total_stars,
                            "experience_years_approx": experience_years,
                            "top_repos": [
                                {
                                    "name": r["name"],
                                    "url": r["html_url"],
                                    "stars": r["stargazers_count"],
                                    "language": r["language"],
                                    "created_at": r["created_at"]
                                }
                                for r in top_repos
                            ]
                        })

                    except httpx.RequestError as e:
                        if ctx: await ctx.warning(f"⚠️ Ошибка при получении деталей пользователя {user['login']}: {e}. Пропускаем.")
                        continue
                    except Exception as e:
                        if ctx: await ctx.warning(f"⚠️ Неизвестная ошибка при обработке пользователя {user['login']}: {e}. Пропускаем.")
                        continue

            # Sort final results by total_stars desc for usefulness
            results.sort(key=lambda x: x["total_stars"], reverse=True)
            
            if not results:
                if ctx: await ctx.warning("⚠️ После всех фильтров кандидатов не осталось.")
            else:
                if ctx: await ctx.info(f"✅ Поиск завершен. Найдено {len(results)} подходящих кандидатов.")

            if ctx: await ctx.report_progress(progress=100, total=100)
            span.set_attribute("success", True)
            
            # Вместо list[dict] возвращаем ToolResult
            return ToolResult(
                content=[TextContent(type="text", text=f"Найдено {len(results)} GitHub-профилей.")],
                structured_content={"candidates": results}
            )

        except httpx.RequestError as e:
            error_message = f"❌ Ошибка GitHub API: {str(e)}. Проверьте токен/сеть."
            if ctx: await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", str(e))
            raise McpError(ErrorData(code=-32603, message=error_message))
        except Exception as e:
            error_message = f"❌ Неизвестная ошибка при поиске GitHub-профилей: {e}"
            if ctx: await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", str(e))
            raise McpError(ErrorData(code=-32603, message=error_message))