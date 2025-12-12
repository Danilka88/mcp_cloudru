import pytest
from src.tools.candidate_feedback import candidate_feedback_prompt, FeedbackInput
from src.tools.utils import ToolResult

@pytest.mark.asyncio
async def test_candidate_feedback_prompt_offer(mock_context):
    """
    Тест успешной генерации отзыва для решения "offer".
    """
    feedback_data = FeedbackInput(
        candidate_name="Анна Иванова",
        strong_points=["Отличные навыки коммуникации", "Опыт работы с Agile"],
        overall_score=95,
        decision="offer",
        position="Проектный менеджер"
    )

    result = await candidate_feedback_prompt(params=feedback_data, ctx=mock_context)

    assert result is not None
    assert isinstance(result, ToolResult)
    assert isinstance(result.content[0].text, str)
    assert result.structured_content is not None
    assert "input_params" in result.structured_content
    assert "generated_feedback" in result.structured_content
    assert "Мы очень рады предложить вам позицию Проектный менеджер" in result.content[0].text
    assert mock_context.infos[-1] == "✅ Генерация отзыва завершена успешно."


@pytest.mark.asyncio
async def test_candidate_feedback_prompt_reject_no_weak_points(mock_context):
    """
    Тест успешной генерации отзыва для решения "reject" без указания слабых сторон.
    """
    feedback_data = FeedbackInput(
        candidate_name="Петр Сидоров",
        strong_points="Глубокие технические знания в Python",
        overall_score=70,
        decision="reject",
        position="Backend Developer"
    )

    result = await candidate_feedback_prompt(params=feedback_data, ctx=mock_context)

    assert result is not None
    assert isinstance(result, ToolResult)
    assert isinstance(result.content[0].text, str)
    assert result.structured_content is not None
    assert "input_params" in result.structured_content
    assert "generated_feedback" in result.structured_content
    assert "К сожалению, на этот раз мы не сможем продолжить сотрудничество." in result.content[0].text
    assert "Мы также видим точки роста:" not in result.content[0].text # Проверяем отсутствие секции слабых сторон
    assert mock_context.infos[-1] == "✅ Генерация отзыва завершена успешно."


@pytest.mark.asyncio
async def test_candidate_feedback_prompt_next_stage_with_weak_points(mock_context):
    """
    Тест успешной генерации отзыва для решения "next_stage" с указанием слабых сторон.
    """
    feedback_data = FeedbackInput(
        candidate_name="Елена Смирнова",
        strong_points=["Быстрое обучение", "Опыт работы с микросервисами"],
        weak_points=["Недостаточно опыта в облачных технологиях", "Требуется улучшение навыков публичных выступлений"],
        overall_score=80,
        decision="next_stage",
        position="DevOps Engineer",
        interviewer_name="Иван Петров"
    )

    result = await candidate_feedback_prompt(params=feedback_data, ctx=mock_context)

    assert result is not None
    assert isinstance(result, ToolResult)
    assert isinstance(result.content[0].text, str)
    assert result.structured_content is not None
    assert "input_params" in result.structured_content
    assert "generated_feedback" in result.structured_content
    assert "Мы приняли решение пригласить вас на следующий этап — DevOps Engineer." in result.content[0].text
    assert "Мы также видим точки роста:" in result.content[0].text
    assert "Недостаточно опыта в облачных технологиях" in result.content[0].text
    assert "— Иван Петров" in result.content[0].text
    assert mock_context.infos[-1] == "✅ Генерация отзыва завершена успешно."
