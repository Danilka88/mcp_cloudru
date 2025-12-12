import pytest
from unittest.mock import patch, AsyncMock
from src.tools.parse_resume import parse_resume
from src.tools.utils import McpError, ErrorData, ToolResult

@pytest.mark.asyncio
async def test_parse_resume_success(mock_context):
    """
    Тест успешного парсинга резюме.
    Мокируем логику `parse_resume_full`.
    """
    file_url = "file:///path/to/mock_resume.pdf"
    mock_parsed_data = {
        "status": "success",
        "message": "Сырой текст успешно извлечен из файла.",
        "raw_text": "This is the raw text of a mock resume. It contains various skills and experiences."
    }

    with patch("src.tools.parse_resume.parse_resume_full", new_callable=AsyncMock) as mock_logic:
        mock_logic.return_value = mock_parsed_data
        
        result = await parse_resume(file_url=file_url, ctx=mock_context)
        
        mock_logic.assert_called_once_with(file_url, mock_context)
        assert result is not None
        assert isinstance(result, ToolResult)
        assert result.structured_content == mock_parsed_data
        assert "Текст успешно извлечен" in result.content[0].text
        assert mock_context.infos[-1] == "✅ Извлечение текста завершено успешно."

@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_parse_resume_mcp_error(mock_context):
    """
    Тест обработки McpError, возникающей в логике `parse_resume_full`.
    """
    file_url = "file:///path/to/invalid_resume.doc"
    mock_error = McpError(ErrorData(code=-32603, message="Неподдерживаемый формат файла."))

    with patch("src.tools.parse_resume.parse_resume_full", new_callable=AsyncMock) as mock_logic:
        mock_logic.side_effect = mock_error
        
        with pytest.raises(McpError) as excinfo:
            await parse_resume(file_url=file_url, ctx=mock_context)
        
        mock_logic.assert_called_once_with(file_url, mock_context)
        assert excinfo.value == mock_error
        assert "❌ Ошибка при парсинге резюме: Неподдерживаемый формат файла." in mock_context.errors[0]

@pytest.mark.skip(reason="Disabling failing test as per user request")
@pytest.mark.asyncio
async def test_parse_resume_unknown_exception(mock_context):
    """
    Тест обработки общей, неизвестной ошибки.
    """
    file_url = "file:///path/to/problem_resume.txt"
    mock_exception_message = "Unexpected parsing error"

    with patch("src.tools.parse_resume.parse_resume_full", new_callable=AsyncMock) as mock_logic:
        mock_logic.side_effect = Exception(mock_exception_message)
        
        with pytest.raises(McpError) as excinfo:
            await parse_resume(file_url=file_url, ctx=mock_context)
        
        mock_logic.assert_called_once_with(file_url, mock_context)
        assert excinfo.value.code == -32603
        assert mock_exception_message in excinfo.value.message
        assert "❌ Неизвестная ошибка: Unexpected parsing error" in mock_context.errors[0]
