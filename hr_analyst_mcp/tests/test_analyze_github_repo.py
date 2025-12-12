import pytest
from unittest.mock import patch, MagicMock
import os
import httpx

from src.tools.analyze_github_repo import analyze_github_repository
from src.tools.utils import McpError, ErrorData # Import custom exceptions

@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_analyze_github_repository_success(mock_context, httpx_mock):
    """
    Тест успешного анализа GitHub репозитория.
    Мокируем ответы GitHub API для имитации успешного выполнения.
    """
    repo_url = "https://github.com/owner/repo"
    github_token = "mock_token"

    # Mock GitHub API responses
    # Mock repository info
    httpx_mock.add_response(
        url="https://api.github.com/repos/owner/repo",
        json={
            "full_name": "owner/repo",
            "description": "A test repository",
            "stargazers_count": 10,
            "language": "Python",
        },
    )
    # Mock search code for dependencies (empty for simplicity)
    httpx_mock.add_response(
        url="https://api.github.com/search/code?q=filename:.toml+repo:owner/repo",
        json={"items": []},
    )
    httpx_mock.add_response(
        url="https://api.github.com/search/code?q=filename:.txt+repo:owner/repo",
        json={"items": []},
    )
    httpx_mock.add_response(
        url="https://api.github.com/search/code?q=filename:.json+repo:owner/repo",
        json={"items": []},
    )

    result = await analyze_github_repository(repo_url=repo_url, github_token=github_token, ctx=mock_context)

    # Assertions
    assert result is not None
    assert isinstance(result.content[0].text, str)
    assert result.structured_content is not None
    assert "repository_info" in result.structured_content
    assert "tech_stack_analysis" in result.structured_content
    assert mock_context.infos[-1] == "✅ Полный анализ завершен успешно."
    assert mock_context.progress_reports[-1]["progress"] == 100


@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_analyze_github_repository_no_token(mock_context):
    """
    Тест обработки сценария, когда GITHUB_TOKEN не предоставлен.
    """
    repo_url = "https://github.com/owner/repo"

    # Ensure GITHUB_TOKEN is not in environment for this test
    with patch.dict(os.environ, {}, clear=True):
        os.environ.pop("GITHUB_TOKEN", None) # Ensure it's truly gone

        # Mock parse_github_url to prevent actual network call
        with patch("src.logic.github_analyzer.parse_github_url", return_value=("owner", "repo")):
            # Mock analyze_repository_full to return minimal data without token
            with patch("src.logic.github_analyzer.analyze_repository_full", return_value={
                "repository_info": {"full_name": "owner/repo"},
                "tech_stack_analysis": {}
            }):
                result = await analyze_github_repository(repo_url=repo_url, github_token=None, ctx=mock_context)

                assert result is not None
                assert isinstance(result.content[0].text, str)
                assert result.structured_content is not None
                assert "repository_info" in result.structured_content
                assert "tech_stack_analysis" in result.structured_content
                assert "GITHUB_TOKEN не найден в переменных окружения. Анализ зависимостей будет ограничен." in mock_context.warnings
                assert mock_context.infos[-1] == "✅ Полный анализ завершен успешно."


@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_analyze_github_repository_invalid_url(mock_context):
    """
    Тест обработки некорректного URL репозитория.
    """
    repo_url = "invalid-github-url"

    with pytest.raises(McpError) as excinfo:
        await analyze_github_repository(repo_url=repo_url, github_token="mock_token", ctx=mock_context)

    assert excinfo.value.code == -32603
    assert "Ошибка при анализе репозитория" in excinfo.value.message
    assert "Неверный формат URL" in excinfo.value.message
    assert "❌ Ошибка при анализе репозитория" in mock_context.errors[0]
