import pytest
import os
from unittest.mock import patch

# Не используем sys.path.insert, так как pytest будет настроен через pyproject.toml

from src.logic.resume_parser import parse_resume_full, ResumeParsingError


@pytest.mark.asyncio
async def test_parse_resume_full_success():
    """
    Тестирует успешное извлечение текста из резюме с использованием мокированных данных.
    """
    file_path = "/mock/path/to/resume.pdf" # Мокированный путь к файлу
    mock_raw_text = "Это очень длинное тестовое резюме, которое содержит достаточно много текста, чтобы его длина превышала сто символов. Здесь есть навыки: Python, FastAPI. Опыт работы: 3 года в крупной компании, разработка высоконагруженных систем."

    # Мокируем функцию load_and_extract_text, так как мы не хотим читать реальные файлы
    # (она находится в том же модуле, что и parse_resume_full, поэтому мокируем ее там)
    with patch('src.logic.resume_parser.load_and_extract_text', return_value=mock_raw_text) as mock_load_extract:
        result_data = parse_resume_full(file_path)

        mock_load_extract.assert_called_once_with(file_path)
        
        assert result_data["status"] == "success"
        assert result_data["message"] == "Сырой текст успешно извлечен из файла."
        assert result_data["raw_text"] == mock_raw_text
        assert len(result_data["raw_text"]) > 100 # Проверка, что текст достаточно длинный

@pytest.mark.asyncio
async def test_parse_resume_full_file_not_found():
    """
    Тестирует обработку ошибки, когда файл резюме не найден.
    """
    file_path = "/nonexistent/path/to/resume.pdf"

    # Мокируем load_and_extract_text, чтобы она выбросила ResumeParsingError
    with patch('src.logic.resume_parser.load_and_extract_text', side_effect=ResumeParsingError("Файл не найден")) as mock_load_extract:
        with pytest.raises(ResumeParsingError, match="Файл не найден"):
            parse_resume_full(file_path)
        mock_load_extract.assert_called_once_with(file_path)

@pytest.mark.asyncio
async def test_parse_resume_full_unsupported_format():
    """
    Тестирует обработку ошибки для неподдерживаемого формата файла.
    """
    file_path = "/mock/path/to/resume.xyz" # Неподдерживаемый формат

    # Мокируем load_and_extract_text, чтобы она выбросила ResumeParsingError
    with patch('src.logic.resume_parser.load_and_extract_text', side_effect=ResumeParsingError("Неподдерживаемый формат файла: '.xyz'")) as mock_load_extract:
        with pytest.raises(ResumeParsingError, match="Неподдерживаемый формат файла: '.xyz'"):
            parse_resume_full(file_path)
        mock_load_extract.assert_called_once_with(file_path)