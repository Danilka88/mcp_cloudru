import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.logic.interview_question_generator import generate_interview_questions_logic
from fastmcp import Context
from src.logic.github_analyzer import parse_github_url, analyze_repository_full # Импортируем для мокирования

@pytest.mark.asyncio
async def test_generate_interview_questions_logic_success():
    """
    Тестирует успешный сбор контекста репозитория и демонстрирует, как контекст может быть использован
    для формирования промта для LLM.
    """
    mock_ctx = AsyncMock(spec=Context)
    repo_url = "https://github.com/Danilka88/vtb_app_api"
    github_token = "mock_token"

    mock_analysis_data = {
        "repository_info": {
            "description": "Пример описания проекта.",
            "primary_language": "Python",
            "stars": 100, # Используем 'stars' как в github_analyzer
            "forks_count": 50,
            "license": "MIT",
            "url": "https://github.com/Danilka88/vtb_app_api"
        },
        "tech_stack_analysis": {
            "detected_dependencies": ["FastAPI", "SQLAlchemy"],
            "language_distribution": {"Python": 80.0, "JavaScript": 20.0}
        }
    }
    
    with patch('src.logic.interview_question_generator.parse_github_url', return_value=("Danilka88", "vtb_app_api")):
        with patch('src.logic.interview_question_generator.analyze_repository_full', return_value=mock_analysis_data):
            result = await generate_interview_questions_logic(repo_url, github_token, mock_ctx)

            mock_ctx.info.assert_called()

            assert result["status"] == "success"
            assert "repository_context" in result
            context = result["repository_context"]
            assert context["description"] == "Пример описания проекта."
            assert context["primary_language"] == "Python"
            assert "FastAPI" in context["detected_dependencies"]
            assert context["language_distribution"]["Python"] == 80.0
            assert context["star_gazers_count"] == 100
            assert context["license"] == "MIT"
            assert context["url"] == "https://github.com/Danilka88/vtb_app_api"

            # --- Демонстрация формирования промта для LLM на основе собранного контекста ---
            technologies_list = [f"Основной язык: {context['primary_language']}"]
            if context['language_distribution']:
                other_languages = [
                    f"{lang}: {dist:.2f}%" for lang, dist in context['language_distribution'].items()
                    if lang != context['primary_language']
                ]
                if other_languages:
                    technologies_list.append(f"Другие языки: {', '.join(other_languages)}")
            if context['detected_dependencies']:
                technologies_list.append(f"Зависимости: {', '.join(context['detected_dependencies'])}")
            
            technologies_str = "\n".join(technologies_list)

            hypothetical_llm_prompt = f"""
            На основе следующей информации о GitHub-репозитории, сгенерируй список из 20 вопросов для проведения технического интервью.
            Эти вопросы должны помочь HR-специалисту или техническому рекрутеру оценить кандидата на роль, связанную с разработкой или поддержкой этого проекта.

            **Информация о проекте:**
            Описание: {context['description']}
            Технологии:
            {technologies_str}

            **Требования к вопросам:**
            1.  Вопросы должны быть релевантны проекту и его технологиям.
            2.  Они должны охватывать архитектуру, используемые технологии, потенциальные проблемы и общие инженерные принципы.
            3.  Вопросы должны быть достаточно общими, чтобы кандидат мог продемонстрировать свои знания, не требуя глубокого знания специфической кодовой базы этого конкретного репозитория.
            4.  Формат: пронумерованный список вопросов.
            5.  Количество вопросов: ровно 20.
            """
            
            assert "Пример описания проекта." in hypothetical_llm_prompt
            assert "Основной язык: Python" in hypothetical_llm_prompt
            assert "Другие языки: JavaScript: 20.00%" in hypothetical_llm_prompt
            assert "Зависимости: FastAPI, SQLAlchemy" in hypothetical_llm_prompt
            assert "сгенерируй список из 20 вопросов" in hypothetical_llm_prompt


@pytest.mark.asyncio
async def test_generate_interview_questions_logic_analyze_error():
    """
    Тестирует обработку ошибки при анализе репозитория.
    """
    mock_ctx = AsyncMock(spec=Context)
    repo_url = "invalid_repo_url"

    # Мокируем analyze_repository_full, чтобы она выбросила исключение
    with patch('src.logic.interview_question_generator.parse_github_url', side_effect=ValueError("Неверный формат URL")):
        result = await generate_interview_questions_logic(repo_url, None, mock_ctx)

        mock_ctx.error.assert_called_with("Ошибка парсинга URL или неверный формат: Неверный формат URL")
        assert result["status"] == "error"
        assert result["message"] == "Ошибка парсинга URL или неверный формат: Неверный формат URL"
        assert result["repository_context"] is None
