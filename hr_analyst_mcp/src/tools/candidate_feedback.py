import os
from typing import Literal, List, Union, Dict, Any
from pydantic import BaseModel, Field
from opentelemetry import trace

from ..mcp_instance import mcp
from .utils import ToolResult, TextContent
from fastmcp import Context
from mcp.shared.exceptions import McpError, ErrorData

# OpenTelemetry tracer
tracer = trace.get_tracer(__name__)

class FeedbackInput(BaseModel):
    candidate_name: str = Field(description="Имя кандидата")
    strong_points: Union[List[str], str] = Field(description="Сильные стороны кандидата (список строк или одна строка)")
    weak_points: Union[List[str], str, None] = Field(default=None, description="Слабые стороны кандидата (список строк или одна строка)")
    overall_score: Union[int, None] = Field(default=None, ge=1, le=100, description="Итоговый балл кандидата от 1 до 100")
    decision: Literal["reject", "next_stage", "offer"] = Field(default="reject", description="Решение по кандидату: 'reject' (отказ), 'next_stage' (следующий этап), 'offer' (предложение)")
    position: str = Field(default="Software Engineer", description="Название вакансии")
    interviewer_name: Union[str, None] = Field(default=None, description="Имя интервьюера")


@mcp.tool()
async def candidate_feedback_prompt(params: FeedbackInput, ctx: Context = None) -> ToolResult: 
    """Генерирует вежливое и профессиональное письмо-отзыв кандидату после интервью.

    Используется HR-агентом для автоматизации candidate experience.

    Args:
        params (FeedbackInput): Входные параметры для генерации отзыва.
        ctx (Context): Контекст вызова для логирования (передается автоматически).

    Returns:
        ToolResult: Объект с результатами генерации отзыва, содержащий:
            - `content`: Сгенерированный текстовый отзыв.
            - `structured_content`: Входные параметры и сгенерированный отзыв.

    Raises:
        McpError: В случае возникновения непредвиденных ошибок.

    Examples:
        >>> feedback_data = FeedbackInput(
        ...     candidate_name="Иван Иванов",
        ...     strong_points=["Отличные знания Python", "Опыт работы с FastAPI"],
        ...     overall_score=90,
        ...     decision="offer",
        ...     position="Backend Developer"
        ... )
        >>> result = await candidate_feedback_prompt(feedback_data, ctx)
        >>> print(result.content[0].text)
    """
    with tracer.start_as_current_span("candidate_feedback_prompt") as span: 
        span.set_attribute("candidate_name", params.candidate_name) 
        span.set_attribute("decision", params.decision) 

        if ctx:
            await ctx.info(f"🚀 Начинаем генерацию отзыва для кандидата: {params.candidate_name}") 

        try:
            # Нормализуем списки → строки
            if isinstance(params.strong_points, list):
                strong = "• " + "\n• ".join(params.strong_points)
            else:
                strong = params.strong_points

            weak = ""
            if params.weak_points:
                if isinstance(params.weak_points, list):
                    weak = "• " + "\n• ".join(params.weak_points)
                else:
                    weak = params.weak_points

            score_line = ""
            if params.overall_score is not None:
                score_line = f"По итогам интервью мы оценили ваш профиль на {params.overall_score} из 100 баллов."

            interviewer = f"— {params.interviewer_name}" if params.interviewer_name else ""

            # Вариации текста в зависимости от решения
            if params.decision == "offer":
                closing = f"""
Мы очень рады предложить вам позицию {params.position} в нашей команде!
В ближайшее время с вами свяжется HR-менеджер для обсуждения деталей оффера.

Поздравляем и ждём вас в команде!"""
            elif params.decision == "next_stage":
                closing = f"""
Мы приняли решение пригласить вас на следующий этап — {params.position}.
Ожидайте письмо с приглашением и дальнейшими деталями в течение 1–2 рабочих дней.

Спасибо за интерес к нашей компании!"""
            else:  # reject
                closing = """
К сожалению, на этот раз мы не сможем продолжить сотрудничество.
Мы получили много сильных кандидатов, и выбор был очень сложным.

Мы будем рады рассмотреть вас на другие вакансии в будущем и сохраним ваше резюме в нашей базе."""

            generated_feedback = f"""
Уважаемый(ая) {params.candidate_name}!

Благодарим вас за участие в интервью на позицию {params.position}.

{score_line}

Что у вас особенно хорошо получилось:
{strong}

{"Мы также видим точки роста:" if weak else ""}
{weak}

{closing}

Желаем вам успехов в профессиональном развитии и поиске идеальной работы!
Если у вас будут вопросы — пишите, всегда готовы помочь.

С уважением,
{interviewer or "Команда подбора персонала"}
Компания Cloud.ru
""".strip()
            
            if ctx:
                await ctx.info("✅ Генерация отзыва завершена успешно.") 
            span.set_attribute("success", True) 

            return ToolResult(
                content=[TextContent(type="text", text=generated_feedback)],
                structured_content={"input_params": params.model_dump(), "generated_feedback": generated_feedback}
            )
        except Exception as e:
            error_message = f"❌ Непредвиденная ошибка при генерации отзыва: {e}" 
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
