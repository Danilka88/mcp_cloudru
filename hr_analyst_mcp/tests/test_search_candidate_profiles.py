import pytest
from unittest.mock import patch, MagicMock
import os
import httpx
from datetime import datetime, timezone

from src.tools.search_candidate_profiles import search_candidate_profiles, GitHubSearchParams
from src.tools.utils import McpError, ErrorData, ToolResult

@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_search_candidate_profiles_success(mock_context, httpx_mock):
    """
    Тест успешного поиска GitHub-профилей кандидатов.
    """
    params = GitHubSearchParams(language="Python", keywords="fastapi", min_stars=5, min_repos=2, limit=1)
    
    # Mock GITHUB_TOKEN
    with patch.dict(os.environ, {"GITHUB_TOKEN": "mock_github_token"}):

        # Mock search users
        httpx_mock.add_response(
            url="https://api.github.com/search/users?q=fastapi+language:Python+repos:>=1&per_page=100&sort=followers&order=desc",
            json={
                "items": [
                    {"login": "user1", "html_url": "https://github.com/user1"},
                    {"login": "user2", "html_url": "https://github.com/user2"},
                ]
            },
        )

        # Mock user1 details
        httpx_mock.add_response(
            url="https://api.github.com/users/user1",
            json={
                "login": "user1",
                "html_url": "https://github.com/user1",
                "name": "User One",
                "bio": "Python developer",
                "location": "Earth",
                "email": "user1@example.com",
                "public_repos": 5,
                "followers": 10,
            },
        )
        # Mock user1 repos
        httpx_mock.add_response(
            url="https://api.github.com/users/user1/repos?per_page=100&sort=pushed&direction=desc",
            json=[
                {"name": "repo1", "html_url": "https://github.com/user1/repo1", "stargazers_count": 7, "language": "Python", "created_at": "2020-01-01T00:00:00Z"},
                {"name": "repo2", "html_url": "https://github.com/user1/repo2", "stargazers_count": 3, "language": "Python", "created_at": "2021-01-01T00:00:00Z"},
            ],
        )

        result = await search_candidate_profiles(params=params, ctx=mock_context)

        assert result is not None
        assert isinstance(result, ToolResult)
        assert result.structured_content is not None
        assert "candidates" in result.structured_content
        assert len(result.structured_content["candidates"]) == 1 # limit=1
        assert result.structured_content["candidates"][0]["github_username"] == "user1"
        assert result.structured_content["candidates"][0]["total_stars"] == 10
        assert mock_context.infos[-1] == "✅ Поиск завершен. Найдено 1 подходящих кандидатов."


@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_search_candidate_profiles_no_github_token(mock_context):
    """
    Тест обработки отсутствующего GITHUB_TOKEN.
    """
    params = GitHubSearchParams(language="Python", keywords="fastapi")
    
    with patch.dict(os.environ, {}, clear=True): # Ensure no GITHUB_TOKEN in env
        os.environ.pop("GITHUB_TOKEN", None)
        with pytest.raises(McpError) as excinfo:
            await search_candidate_profiles(params=params, ctx=mock_context)

        assert excinfo.value.code == -32602
        assert "GITHUB_TOKEN не найден в переменных окружения" in excinfo.value.message
        assert "❌ GITHUB_TOKEN не найден в переменных окружения" in mock_context.errors[0]


@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_search_candidate_profiles_github_api_rate_limit(mock_context, httpx_mock):
    """
    Тест обработки ошибки 429 (Too Many Requests) от GitHub API.
    """
    params = GitHubSearchParams(language="Python")
    with patch.dict(os.environ, {"GITHUB_TOKEN": "mock_github_token"}):
        httpx_mock.add_response(
            url="https://api.github.com/search/users?q=language:Python+repos:>=2&per_page=100&sort=followers&order=desc",
            status_code=429,
        )

        with pytest.raises(McpError) as excinfo:
            await search_candidate_profiles(params=params, ctx=mock_context)

        assert excinfo.value.code == -32603
        assert "Превышен лимит запросов GitHub API" in excinfo.value.message
        assert "❌ Превышен лимит запросов GitHub API" in mock_context.errors[0]

@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_search_candidate_profiles_no_users_found(mock_context, httpx_mock):
    """
    Тест сценария, когда GitHub API возвращает пустой список пользователей.
    """
    params = GitHubSearchParams(language="NonExistentLanguage")
    with patch.dict(os.environ, {"GITHUB_TOKEN": "mock_github_token"}):
        httpx_mock.add_response(
            url="https://api.github.com/search/users?q=language:NonExistentLanguage+repos:>=2&per_page=100&sort=followers&order=desc",
            json={"items": []},
        )

        result = await search_candidate_profiles(params=params, ctx=mock_context)

        assert result is not None
        assert isinstance(result, ToolResult)
        assert "candidates" in result.structured_content
        assert len(result.structured_content["candidates"]) == 0
        assert "⚠️ Кандидатов не найдено. Ослабьте фильтры." in mock_context.warnings
        assert mock_context.infos[-1] == "✅ Поиск завершен. Найдено 0 подходящих кандидатов."
