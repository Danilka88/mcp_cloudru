from ..mcp_instance import mcp
from typing import Literal
import requests
import os
from pydantic import BaseModel, Field
from datetime import datetime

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
def search_candidate_profiles(params: GitHubSearchParams) -> list[dict]:
    """
    Ищет GitHub-профили разработчиков по вкладу в open-source.
    Полезно для HR: объективный sourcing по коду/активности.
    """
    token = os.getenv("GITHUB_TOKEN")
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"token {token}"
    else:
        return [{"warning": "Без GITHUB_TOKEN лимит 5 req/min. Добавьте в .env для лучших результатов."}]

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

    try:
        # Search users (per_page=100 for efficiency, but limit results later)
        search_url = f"{base_url}/search/users?q={query}&per_page=100&sort=followers&order=desc"  # Sort by followers for relevance
        response = requests.get(search_url, headers=headers)
        if response.status_code == 429:
            return [{"error": "Rate limit exceeded. Подождите 60 секунд и попробуйте снова."}]
        if response.status_code == 403 and "abuse" in response.text.lower():
            return [{"error": "Abuse detected by GitHub. Используйте другой IP или подождите."}]
        response.raise_for_status()
        users = response.json().get("items", [])
        if not users:
            return [{"warning": "Кандидатов не найдено. Ослабьте фильтры."}]

        # Process top candidates (limit * 2 buffer for filtering)
        results = []
        for user in users[:params.limit * 2]:
            try:
                # Get user details
                user_url = f"{base_url}/users/{user['login']}"
                user_resp = requests.get(user_url, headers=headers)
                if user_resp.status_code != 200:
                    continue  # Skip on error
                user_detail = user_resp.json()

                # Skip if followers < min
                if user_detail.get("followers", 0) < params.min_followers:
                    continue

                # Get repos (per_page=100, sort by stars desc — API supports pushed/updated, but we sort client-side)
                repos_url = f"{base_url}/users/{user['login']}/repos?per_page=100&sort=pushed&direction=desc"
                repos_resp = requests.get(repos_url, headers=headers)
                if repos_resp.status_code != 200:
                    continue
                repos = repos_resp.json()

                # Calc total_stars
                total_stars = sum(repo.get("stargazers_count", 0) for repo in repos)

                if total_stars < params.min_stars:
                    continue

                # Experience: years since oldest repo (if any)
                experience_years = 0
                if repos and params.experience_years:
                    oldest = min(repo["created_at"] for repo in repos)
                    experience_years = datetime.now().year - datetime.fromisoformat(oldest).year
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
                    "email": user_detail.get("email") or "",  # Public only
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

                if len(results) >= params.limit:
                    break

            except requests.RequestException as e:
                continue  # Skip user on network/error

        # Sort final results by total_stars desc for usefulness
        results.sort(key=lambda x: x["total_stars"], reverse=True)
        return results if results else [{"warning": "После фильтров кандидатов не осталось."}]

    except requests.RequestException as e:
        return [{"error": f"GitHub API error: {str(e)}. Проверьте токен/сеть."}]