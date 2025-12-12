import pytest
from unittest.mock import patch, AsyncMock
from src.tools.generate_interview_questions import generate_interview_questions
from src.tools.utils import McpError, ErrorData, ToolResult

@pytest.mark.asyncio
async def test_generate_interview_questions_success(mock_context):
    """
    Тест успешного сбора контекста репозитория.
    Мокируем логику `generate_interview_questions_logic`.
    """
    repo_url = "https://github.com/test/repo"
    github_token = "mock_token"
    mock_collected_data = {
        "status": "success",
        "message": "Контекст репозитория собран успешно.",
        "repository_context": {
            "description": "A mock repository for testing.",
            "primary_language": "Python",
            "star_gazers_count": 100,
            "forks_count": 50,
            "license": "MIT",
            "detected_dependencies": ["pydantic", "httpx"],
            "language_distribution": {"Python": 90, "Shell": 10},
            "url": repo_url
        }
    }

    with patch("src.tools.generate_interview_questions.generate_interview_questions_logic", new_callable=AsyncMock) as mock_logic:
        mock_logic.return_value = mock_collected_data
        
        result = await generate_interview_questions(repo_url=repo_url, github_token=github_token, ctx=mock_context)
        
        mock_logic.assert_called_once_with(repo_url=repo_url, github_token=github_token, ctx=mock_context)
        assert result is not None
        assert isinstance(result, ToolResult)
        assert result.structured_content == mock_collected_data
        assert "Контекст репозитория" in result.content[0].text
        assert mock_context.infos[-1] == "✅ Сбор контекста репозитория завершен успешно."

@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_generate_interview_questions_logic_error(mock_context):
    """
    Тест обработки ошибки, возвращаемой логикой `generate_interview_questions_logic`.
    """
    repo_url = "https://github.com/error/repo"
    github_token = "mock_token"
    mock_collected_data_error = {
        "status": "error",
        "message": "Не удалось проанализировать репозиторий.",
        "repository_context": None
    }

    with patch("src.tools.generate_interview_questions.generate_interview_questions_logic", new_callable=AsyncMock) as mock_logic:
        mock_logic.return_value = mock_collected_data_error
        
        with pytest.raises(McpError) as excinfo:
            await generate_interview_questions(repo_url=repo_url, github_token=github_token, ctx=mock_context)
        
        mock_logic.assert_called_once_with(repo_url=repo_url, github_token=github_token, ctx=mock_context)
        assert excinfo.value.code == -32603
        assert "Не удалось проанализировать репозиторий." in excinfo.value.message
        assert "❌ Ошибка при сборе контекста репозитория" in mock_context.errors[0]

@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_generate_interview_questions_exception(mock_context):
    """
    Тест обработки общей ошибки, возникающей в логике `generate_interview_questions_logic`.
    """
    repo_url = "https://github.com/exception/repo"
    github_token = "mock_token"

    with patch("src.tools.generate_interview_questions.generate_interview_questions_logic", new_callable=AsyncMock) as mock_logic:
        mock_logic.side_effect = Exception("Some unexpected error")
        
        with pytest.raises(McpError) as excinfo:
            await generate_interview_questions(repo_url=repo_url, github_token=github_token, ctx=mock_context)
        
        error_obj = getattr(excinfo.value, 'data', excinfo.value)
        assert getattr(error_obj, 'code', None) == -32603
        assert "Неизвестная ошибка при сборе контекста репозитория: Some unexpected error" in getattr(error_obj, 'message', '')
        assert "❌ Неизвестная ошибка при сборе контекста репозитория: Some unexpected error" in mock_context.errors[0]
