"""MCP сервер для HR-Аналитики."""
# Standard library
import os

# Third-party
from dotenv import load_dotenv, find_dotenv

# Load environment variables
load_dotenv(find_dotenv())

from opentelemetry import trace

# Импортируем единый экземпляр FastMCP
from .mcp_instance import mcp

# Константы
PORT = int(os.getenv("PORT", "8000"))
HOST = os.getenv("HOST", "0.0.0.0")
OTEL_ENDPOINT = os.getenv("OTEL_ENDPOINT") 
SERVICE_NAME = os.getenv("SERVICE_NAME", "hr-analyst-mcp")

# OpenTelemetry tracer
tracer = trace.get_tracer(__name__)

# Инициализация трейсинга
def init_tracing():
    """Инициализация OpenTelemetry для трейсинга."""
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import (
        ConsoleSpanExporter,
        SimpleSpanProcessor,
    )
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    resource = Resource.create(attributes={
        "service.name": SERVICE_NAME,
        "environment": os.getenv("ENVIRONMENT", "development")
    })
    
    provider = TracerProvider(resource=resource)
    
    # Export spans to console for development
    processor = SimpleSpanProcessor(ConsoleSpanExporter())
    provider.add_span_processor(processor)

    # Export spans to OTLP collector if OTEL_ENDPOINT is set
    if OTEL_ENDPOINT:
        otlp_exporter = OTLPSpanExporter(endpoint=OTEL_ENDPOINT)
        otlp_processor = SimpleSpanProcessor(otlp_exporter)
        provider.add_span_processor(otlp_processor)

    trace.set_tracer_provider(provider)

init_tracing()

# Импортируем инструменты, чтобы они зарегистрировались в mcp
from .tools.parse_resume import parse_resume
from .tools.analyze_github_repo import analyze_github_repository
from .tools.generate_interview_questions import generate_interview_questions
from .tools.candidate_feedback import candidate_feedback_prompt
from .tools.search_candidate_profiles import search_candidate_profiles


def main():
    """Запуск MCP сервера с HTTP транспортом."""
    print("=" * 60)
    print("🌐 ЗАПУСК MCP СЕРВЕРА")
    print("=" * 60)
    print(f"🚀 MCP Server: http://{HOST}:{PORT}/mcp")
    print(f"📊 Prometheus Metrics: http://{HOST}:{PORT}/metrics")
    print(f"🏥 Health Check: http://{HOST}:{PORT}/health")
    print("=" * 60)
    
    # Запускаем MCP сервер с streamable-http транспортом
    mcp.run(transport="streamable-http", host=HOST, port=PORT, stateless_http=True)

if __name__ == "__main__":
    main()
